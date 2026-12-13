namespace MicaptBot.Core;

/// <summary>
/// Brings a worker to a field the way the field's first miner came, so it mines from the same
/// spot. A worker that first reaches a field from another side mines from another corner and keeps
/// that corner, with a stall at the depot on every trip (docs/decisions/0046). The point the first
/// miner passed a set distance before its spot is learned; a later worker that is still far away is
/// first moved there, and only then ordered to gather.
/// </summary>
public sealed class FirstApproach
{
    /// <summary>Order the gather once the worker is this close to the waypoint.</summary>
    public const int ArrivePixels = 6;

    /// <summary>
    /// A worker already this much closer to the spot than the waypoint is left alone: a move order
    /// does not pass through the miner, which then pushes the worker about (S33, docs/decisions/0046).
    /// </summary>
    public const int CloseMarginPixels = 16;

    /// <summary>Positions kept per worker before its first stint; about 5 pixels a frame at top speed.</summary>
    public const int HistoryFrames = 24;

    private readonly int _pixels;
    private readonly Dictionary<int, (int X, int Y, int WaypointX, int WaypointY)> _fields = new(); // field -> spot and waypoint
    private readonly Dictionary<int, Queue<(int X, int Y)>> _history = new(); // worker -> recent positions
    private readonly Dictionary<int, (int X, int Y)> _waypoints = new(); // worker -> where it is sent

    /// <param name="pixels">How far before the first miner's spot the waypoint lies on its path.</param>
    public FirstApproach(int pixels) => _pixels = pixels;

    /// <summary>Call for every worker each frame.</summary>
    public void Observe(int workerId, int fieldId, bool mining, int x, int y)
    {
        if (_fields.ContainsKey(fieldId)) return;

        if (!_history.TryGetValue(workerId, out var history)) _history[workerId] = history = new Queue<(int, int)>();
        if (!mining)
        {
            if (history.Count == HistoryFrames) history.Dequeue();
            history.Enqueue((x, y));
            return;
        }

        var waypoint = history.Count > 0 ? history.Peek() : (x, y);
        foreach (var point in history)
            if (Distance(point.X, point.Y, x, y) >= _pixels) waypoint = point;
        _fields[fieldId] = (x, y, waypoint.Item1, waypoint.Item2);
        _history.Remove(workerId);
    }

    /// <returns>The waypoint for a worker on its way to the field, or null to leave it alone.</returns>
    public (int X, int Y)? Start(int workerId, int fieldId, int workerX, int workerY)
    {
        if (!_fields.TryGetValue(fieldId, out var field)) return null;
        if (Distance(workerX, workerY, field.X, field.Y) <= _pixels + CloseMarginPixels) return null;

        var point = (field.WaypointX, field.WaypointY);
        _waypoints[workerId] = point;
        return point;
    }

    public bool IsApproaching(int workerId) => _waypoints.ContainsKey(workerId);

    /// <returns>True when the worker should now be ordered to gather.</returns>
    public bool Arrived(int workerId, int x, int y, bool idle)
    {
        if (!_waypoints.TryGetValue(workerId, out var point)) return false;

        return idle || Math.Abs(x - point.X) + Math.Abs(y - point.Y) <= ArrivePixels;
    }

    public void Finish(int workerId)
    {
        _waypoints.Remove(workerId);
        _history.Remove(workerId);
    }

    private static double Distance(int ax, int ay, int bx, int by) => Math.Sqrt(Math.Pow(ax - bx, 2) + Math.Pow(ay - by, 2));
}
