using BWAPI.NET;
using MicaptBot.Core;
using MicaptBot.Logging;

namespace MicaptBot.Managers;

/// <summary>Feeds the game's state to <see cref="CoopQueue"/> and gives its orders.</summary>
public sealed class CoopDriver
{
    private readonly CoopQueue _queue;
    private readonly CoopWaypoint[] _waypoints;
    private readonly IReadOnlyList<PatchMetrics> _patches;
    private readonly Dictionary<int, Unit> _minerals;
    private readonly Dictionary<int, int> _indexById = new();
    private readonly List<(int Id, (int X, int Y) Cell)> _cells = new();
    private readonly RunLog _log;

    public CoopDriver(CoopQueueSettings settings, StartBase home, Dictionary<int, Unit> minerals, RunLog log)
    {
        _log = log;
        _patches = home.Patches;
        _minerals = minerals;
        for (var i = 0; i < _patches.Count; i++) _indexById[_patches[i].Patch.Id] = i;

        var boxes = _patches.Select(p => p.Patch.Box).ToList();
        _waypoints = settings.Waypoints switch
        {
            "paper" => CoopWaypoints.Paper(home.Depot.CenterX, home.Depot.CenterY, boxes),
            "code" => CoopWaypoints.Code(home.Depot.CenterX, home.Depot.CenterY, boxes),
            _ => Enumerable.Repeat(new CoopWaypoint(-1, null), boxes.Count).ToArray(),
        };
        var file = Path.Combine(RunLog.FindRepoRoot(), "experiments", settings.TravelTimes);
        _queue = new CoopQueue(_waypoints, TravelTime.Parse(File.ReadLines(file)));
        Console.WriteLine("Waypoints by field rank: " + string.Join(", ", _waypoints.Select((w, i) =>
            $"{i + 1}->{(w.ViaField >= 0 ? (w.ViaField + 1).ToString() : w.Point?.ToString() ?? "-")}")));
    }

    /// <summary>Call once per frame before the workers are handled.</summary>
    public void BeginFrame(List<Unit> workers)
    {
        _cells.Clear();
        foreach (var worker in workers)
            _cells.Add((worker.GetID(), Crowding.Cell(worker.GetX(), worker.GetY(), worker.GetVelocityX(), worker.GetVelocityY())));
    }

    public CoopOrder Step(Unit worker, WorkerSnapshot snapshot, int frame)
    {
        var field = _queue.FieldOf(snapshot.WorkerId);
        var point = field < 0 ? null : _waypoints[field].Point;
        var order = _queue.Step(
            new CoopView(
                snapshot.WorkerId, snapshot.Order, snapshot.Carrying, worker.IsIdle(), snapshot.X, snapshot.Y,
                _indexById.TryGetValue(snapshot.TargetId, out var target) ? target : -1,
                field < 0 ? 0 : worker.GetDistance(_minerals[_patches[field].Patch.Id]),
                point is { } p ? worker.GetDistance(new Position(p.X, p.Y)) : 0,
                point != null && IsCrowded(snapshot.WorkerId)),
            frame);
        if (_queue.Finished is { } time) _log.AddRow("travel.csv", TravelTime.Header, time.Row());
        return order;
    }

    /// <summary>The field the worker belongs to since the last Step.</summary>
    public PatchMetrics FieldOf(int workerId) => _patches[_queue.FieldOf(workerId)];

    public bool Send(Unit worker, CoopOrder order) => order.Kind == CoopOrderKind.Move
        ? worker.Move(new Position(order.X, order.Y))
        : worker.Gather(_minerals[_patches[order.Field].Patch.Id]);

    public void Forget(int workerId) => _queue.Forget(workerId);

    private bool IsCrowded(int workerId)
    {
        var own = _cells.Find(c => c.Id == workerId).Cell;
        foreach (var (id, cell) in _cells)
            if (id != workerId && Crowding.Overlap(own, cell)) return true;
        return false;
    }
}
