namespace MicaptBot.Core;

/// <summary>
/// One order on the way from the depot back to the field. With X and Y it is a move to that offset
/// from the delivery spot; otherwise it gathers Via (a distance rank or the geyser) or the own field.
/// </summary>
/// <param name="After">Frames to wait after the previous order; 0 for the first step sends it at delivery.</param>
public sealed record RouteStep(int After = 0, int? Via = null, int? X = null, int? Y = null);

/// <summary>Walks each worker through its route, one order at a time.</summary>
public sealed class RouteTracker
{
    private readonly Dictionary<int, Progress> _active = new();

    private readonly record struct Progress(IReadOnlyList<RouteStep> Steps, int Next, int X, int Y, int Frame);

    public void Start(int workerId, IReadOnlyList<RouteStep> steps, int x, int y, int frame)
    {
        if (steps.Count > 0) _active[workerId] = new Progress(steps, 0, x, y, frame);
    }

    public bool IsActive(int workerId) => _active.ContainsKey(workerId);

    /// <returns>The order to send now with the delivery spot, or null when nothing is due.</returns>
    public (RouteStep Step, int X, int Y)? Due(int workerId, int frame)
    {
        if (!_active.TryGetValue(workerId, out var progress)) return null;

        var step = progress.Steps[progress.Next];
        return frame - progress.Frame >= step.After ? (step, progress.X, progress.Y) : null;
    }

    /// <summary>Call once the game has accepted the due order.</summary>
    public void Sent(int workerId, int frame)
    {
        if (!_active.TryGetValue(workerId, out var progress)) return;

        if (progress.Next + 1 >= progress.Steps.Count) _active.Remove(workerId);
        else _active[workerId] = progress with { Next = progress.Next + 1, Frame = frame };
    }

    public void Forget(int workerId) => _active.Remove(workerId);
}
