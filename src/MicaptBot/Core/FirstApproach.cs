namespace MicaptBot.Core;

/// <summary>
/// Brings a worker to a field the way the field's first miner came, so it mines from the same
/// spot. A worker that first reaches a field from another side mines from another corner and keeps
/// that corner, with a stall at the depot on every trip (docs/decisions/0046). The first miner's
/// spot is learned; a later worker is first moved to a point next to that spot on the depot side,
/// and only then ordered to gather.
/// </summary>
public sealed class FirstApproach
{
    /// <summary>Order the gather once the worker is this close to the waypoint.</summary>
    public const int ArrivePixels = 6;

    private readonly int _pixels;
    private readonly Dictionary<int, (int X, int Y)> _spots = new(); // field -> first mining spot
    private readonly Dictionary<int, (int X, int Y)> _waypoints = new(); // worker -> where it is sent

    /// <param name="pixels">Distance of the waypoint from the spot, towards the depot.</param>
    public FirstApproach(int pixels) => _pixels = pixels;

    /// <summary>Call for every worker each frame.</summary>
    public void ObserveMiner(int fieldId, bool mining, int x, int y)
    {
        if (mining) _spots.TryAdd(fieldId, (x, y));
    }

    /// <returns>The waypoint for a worker newly sent to the field, or null when the field has no spot yet.</returns>
    public (int X, int Y)? Start(int workerId, int fieldId, int depotX, int depotY)
    {
        if (!_spots.TryGetValue(fieldId, out var spot)) return null;

        var dx = depotX - spot.X;
        var dy = depotY - spot.Y;
        var length = Math.Sqrt(dx * dx + dy * dy);
        if (length < 1) return null;

        var point = ((int)Math.Round(spot.X + dx / length * _pixels), (int)Math.Round(spot.Y + dy / length * _pixels));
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

    public void Finish(int workerId) => _waypoints.Remove(workerId);
}
