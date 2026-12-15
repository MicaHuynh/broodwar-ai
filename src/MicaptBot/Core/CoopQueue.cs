using System.Globalization;

namespace MicaptBot.Core;

/// <summary>The best algorithm of the CIG 2017 paper, for comparison (docs/decisions/0072).</summary>
/// <param name="Waypoints">"code" or "paper", see CoopWaypoints; "none" leaves only the queue.</param>
/// <param name="TravelTimes">File in experiments/ with travel times measured beforehand, see TravelTime.Parse.</param>
public sealed record CoopQueueSettings(string Waypoints, string TravelTimes);

/// <summary>One measured trip leg. X and Y are where a leg to the field began, -1 when only the field counts.</summary>
public readonly record struct TravelTime(int Rank, bool ToField, int X, int Y, int Frames)
{
    public const string Header = "dist_rank,to_field,x,y,frames";

    public string Row() => string.Create(CultureInfo.InvariantCulture, $"{Rank},{(ToField ? 1 : 0)},{X},{Y},{Frames}");

    public static List<TravelTime> Parse(IEnumerable<string> lines)
    {
        var result = new List<TravelTime>();
        foreach (var line in lines.Skip(1))
        {
            if (line.Length == 0) continue;

            var v = line.Split(',').Select(part => int.Parse(part, CultureInfo.InvariantCulture)).ToArray();
            result.Add(new TravelTime(v[0], v[1] == 1, v[2], v[3], v[4]));
        }

        return result;
    }
}

public enum CoopOrderKind { None, Gather, Move }

/// <param name="Field">Field index for Gather.</param>
/// <param name="Repeat">The worker strayed from an order it already has; may wait for the command cooldown.</param>
public readonly record struct CoopOrder(CoopOrderKind Kind, int Field = -1, int X = 0, int Y = 0, bool Repeat = false);

/// <summary>What the algorithm needs to see of one worker in one frame.</summary>
/// <param name="FieldDistance">Edge distance to the worker's field; ignored before it has one.</param>
/// <param name="PointDistance">Distance to the field's waypoint on the ground, if it has one.</param>
/// <param name="TargetField">Index of the field the worker is ordered to, -1 for none.</param>
public readonly record struct CoopView(
    int WorkerId, string Order, bool Carrying, bool Idle, int X, int Y, int TargetField,
    int FieldDistance, int PointDistance, bool Crowded);

/// <summary>
/// Cooperative pathfinding and queue based scheduling (Algorithm 9) after the source code released with the
/// paper: on every delivery the worker takes the field from which it will be back soonest, given the
/// workers already queued there, and heads for it by the field's waypoint.
/// </summary>
public sealed class CoopQueue
{
    private enum Leg { ToField, ToVia, ToPoint, Mining, Returning }

    private sealed class Worker
    {
        public int Field;
        public Leg Leg;
        public int StartedMoving;
        public int StartedMining = -1;
        public bool Timing;
        public int StartX, StartY;
    }

    private const int MiningFrames = 80;
    private const int TurnPixels = 40;
    private const int PointReachedPixels = 20;

    private readonly IReadOnlyList<CoopWaypoint> _waypoints;
    private readonly Dictionary<int, Worker> _workers = new();
    private readonly List<int>[] _queues;
    private readonly Dictionary<(int Field, int X, int Y), (int Sum, int Count)> _toField = new();
    private readonly (int Sum, int Count)[] _toDepot;
    private readonly (int Sum, int Count)[] _toFieldAny;

    /// <param name="times">Must hold at least one leg each way for every field.</param>
    public CoopQueue(IReadOnlyList<CoopWaypoint> waypoints, IEnumerable<TravelTime> times)
    {
        _waypoints = waypoints;
        _queues = new List<int>[waypoints.Count];
        for (var i = 0; i < _queues.Length; i++) _queues[i] = new List<int>();
        _toDepot = new (int, int)[waypoints.Count];
        _toFieldAny = new (int, int)[waypoints.Count];
        foreach (var time in times)
        {
            if (time.Rank > waypoints.Count) continue;
            if (time.ToField && time.X < 0) Add(ref _toFieldAny[time.Rank - 1], time.Frames);
            else Learn(time);
        }

        for (var i = 0; i < waypoints.Count; i++)
            if (_toDepot[i].Count == 0 || _toFieldAny[i].Count == 0)
                throw new FormatException($"No travel times for the field of rank {i + 1}");
    }

    /// <summary>The leg finished in the last Step, for the travel time file.</summary>
    public TravelTime? Finished { get; private set; }

    /// <returns>The worker's field index, or -1 for a worker not seen yet.</returns>
    public int FieldOf(int workerId) => _workers.TryGetValue(workerId, out var worker) ? worker.Field : -1;

    public CoopOrder Step(in CoopView view, int frame)
    {
        Finished = null;
        if (!_workers.TryGetValue(view.WorkerId, out var worker))
        {
            _workers[view.WorkerId] = worker = new Worker();
            return Choose(view, worker, frame);
        }

        if (view.Carrying)
        {
            if (worker.Leg != Leg.Returning)
            {
                worker.Leg = Leg.Returning;
                _queues[worker.Field].Remove(view.WorkerId);
                StartTiming(view, worker, frame);
            }

            return default;
        }

        if (worker.Leg == Leg.Returning)
        {
            FinishTiming(worker, toField: false, frame);
            return Choose(view, worker, frame);
        }

        if (worker.Leg == Leg.ToVia) return StepVia(view, worker);
        if (worker.Leg == Leg.ToPoint) return StepPoint(view, worker);

        var mining = view.Order == "MiningMinerals";
        if (worker.Leg == Leg.ToField && (mining || view.Order == "WaitForMinerals")) FinishTiming(worker, toField: true, frame);
        if (mining && worker.Leg == Leg.ToField)
        {
            worker.Leg = Leg.Mining;
            worker.StartedMining = frame;
        }

        var strayed = view.Idle || view.Order == "Move"
            || (view.Order is "MoveToMinerals" or "WaitForMinerals" && view.TargetField != worker.Field);
        return strayed ? new CoopOrder(CoopOrderKind.Gather, worker.Field, Repeat: true) : default;
    }

    public void Forget(int workerId)
    {
        if (_workers.Remove(workerId, out var worker)) _queues[worker.Field].Remove(workerId);
    }

    private CoopOrder StepVia(in CoopView view, Worker worker)
    {
        if (view.FieldDistance < TurnPixels) return TurnToField(worker);

        var via = _waypoints[worker.Field].ViaField;
        var strayed = view.Idle || (view.Order is "MoveToMinerals" or "WaitForMinerals" && view.TargetField != via);
        return strayed ? new CoopOrder(CoopOrderKind.Gather, via, Repeat: true) : default;
    }

    private CoopOrder StepPoint(in CoopView view, Worker worker)
    {
        // A move order does not pass through other workers, so the trick ends when one is near.
        if (view.Crowded || view.FieldDistance < TurnPixels || view.PointDistance < PointReachedPixels)
            return TurnToField(worker);
        if (view.Order is "Move" or "ResetCollision") return default;

        var (x, y) = _waypoints[worker.Field].Point!.Value;
        return new CoopOrder(CoopOrderKind.Move, X: x, Y: y, Repeat: true);
    }

    private static CoopOrder TurnToField(Worker worker)
    {
        worker.Leg = Leg.ToField;
        return new CoopOrder(CoopOrderKind.Gather, worker.Field);
    }

    private CoopOrder Choose(in CoopView view, Worker worker, int frame)
    {
        var best = 0;
        var bestFrames = int.MaxValue;
        for (var field = 0; field < _queues.Length; field++)
        {
            var frames = BackAfter(field, view.X, view.Y, frame);
            if (frames >= bestFrames) continue;

            best = field;
            bestFrames = frames;
        }

        worker.Field = best;
        worker.StartedMoving = frame;
        worker.StartedMining = -1;
        _queues[best].Add(view.WorkerId);
        StartTiming(view, worker, frame);

        var waypoint = _waypoints[best];
        if (waypoint.ViaField >= 0)
        {
            worker.Leg = Leg.ToVia;
            return new CoopOrder(CoopOrderKind.Gather, waypoint.ViaField);
        }

        if (waypoint.Point is { } point)
        {
            worker.Leg = Leg.ToPoint;
            return new CoopOrder(CoopOrderKind.Move, X: point.X, Y: point.Y);
        }

        return TurnToField(worker);
    }

    /// <summary>Frames until a worker leaving from here now would be back from the field (Algorithm 3).</summary>
    private int BackAfter(int field, int x, int y, int frame)
    {
        var travel = _toField.TryGetValue((field, x, y), out var known) ? Mean(known) : Mean(_toFieldAny[field]);
        var work = 0;
        foreach (var id in _queues[field])
        {
            var ahead = _workers[id];
            var mined = ahead.StartedMining >= 0 ? frame - ahead.StartedMining : 0;
            work += Math.Max(0, travel - (frame - ahead.StartedMoving) - work) + MiningFrames - mined;
        }

        return Math.Max(0, travel - work) + work + MiningFrames + Mean(_toDepot[field]);
    }

    private static void StartTiming(in CoopView view, Worker worker, int frame)
    {
        worker.Timing = true;
        worker.StartedMoving = frame;
        (worker.StartX, worker.StartY) = (view.X, view.Y);
    }

    private void FinishTiming(Worker worker, bool toField, int frame)
    {
        if (!worker.Timing) return;

        worker.Timing = false;
        var time = new TravelTime(worker.Field + 1, toField, worker.StartX, worker.StartY, frame - worker.StartedMoving);
        Learn(time);
        Finished = time;
    }

    private void Learn(TravelTime time)
    {
        if (!time.ToField)
        {
            Add(ref _toDepot[time.Rank - 1], time.Frames);
            return;
        }

        var key = (time.Rank - 1, time.X, time.Y);
        _toField.TryGetValue(key, out var sum);
        Add(ref sum, time.Frames);
        _toField[key] = sum;
    }

    private static void Add(ref (int Sum, int Count) mean, int frames) => mean = (mean.Sum + frames, mean.Count + 1);

    private static int Mean((int Sum, int Count) mean) => mean.Sum / mean.Count;
}
