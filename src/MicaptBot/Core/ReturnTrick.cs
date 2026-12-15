namespace MicaptBot.Core;

/// <summary>
/// Orders for the way back to the resource depot (docs/decisions/0062). An SCV brakes to a full stop
/// at the depot's edge before it delivers, while a probe delivers on contact still moving.
/// </summary>
/// <param name="Mode">
/// "resend": order the return again once, when the worker gets this close to the depot.
/// "queue": order the return again once with a gather on the own field queued after it (shift), so the
/// worker has an order waiting while it heads for the depot (docs/decisions/0065).
/// "queueonly": only queue that order (no new return order). "queuesplit": order the return again, and
/// queue the order one frame later (docs/decisions/0068).
/// "center": move to the depot's center from this distance, so the worker does not brake, and order the
/// return once it touches the depot.
/// </param>
/// <param name="TriggerPixels">Edge gap between the worker and the depot at which the trick starts.</param>
/// <param name="TouchPixels">Edge gap that counts as touching, for "center".</param>
/// <param name="Queued">For "queue": the order queued after the return, gather, stop or move (to the own field).
/// Only orders whose orders.dat flag 7 is clear (stop, move) let the worker skip braking (docs/decisions/0067).</param>
/// <param name="TriggerByRank">Trigger per own field by distance rank, instead of TriggerPixels;
/// 0 turns the trick off for that field (docs/decisions/0070, 0075).</param>
public sealed record ReturnTrickSettings(
    string Mode, int TriggerPixels, int TouchPixels = 1, string Queued = "gather", Dictionary<int, int>? TriggerByRank = null)
{
    public int TriggerFor(int homeRank) =>
        TriggerByRank != null && TriggerByRank.TryGetValue(homeRank, out var pixels) ? pixels : TriggerPixels;
}

/// <summary>What the worker on the way back should be told this frame.</summary>
public enum ReturnAction { None, ReturnCargo, MoveToCenter, ReturnAndQueueGather, QueueOnly }

/// <summary>Remembers which carrying workers got the trick on this trip.</summary>
public sealed class ReturnTrick
{
    // Worker collision boxes reach this far from the center on every side (SCV, probe and drone).
    public const int WorkerHalfSize = 11;

    // A worker sent to the center gets the return order by then even if it never touched the depot.
    private const int TimeoutFrames = 40;

    private readonly ReturnTrickSettings _settings;
    private readonly Dictionary<int, int> _started = new(); // worker id to the frame the trick began
    private readonly HashSet<int> _done = new();
    private readonly HashSet<int> _queueNext = new(); // "queuesplit": the return was ordered, the queued order is due

    public ReturnTrick(ReturnTrickSettings settings) => _settings = settings;

    /// <summary>The order queued after the return in the "queue" mode.</summary>
    public string Queued => _settings.Queued;

    /// <summary>Edge gap in pixels between a worker centered at (x, y) and the depot's box.</summary>
    public static int Gap(PixelBox depot, int x, int y)
    {
        var gx = Math.Max(depot.Left - (x + WorkerHalfSize), (x - WorkerHalfSize) - depot.Right);
        var gy = Math.Max(depot.Top - (y + WorkerHalfSize), (y - WorkerHalfSize) - depot.Bottom);
        return Math.Max(Math.Max(gx, gy), 0);
    }

    /// <summary>Forgets the worker once it no longer carries minerals, ready for the next trip.</summary>
    public void Delivered(int workerId)
    {
        _started.Remove(workerId);
        _done.Remove(workerId);
        _queueNext.Remove(workerId);
    }

    /// <returns>The order to give, or None. The caller reports back with <see cref="Ordered"/>.</returns>
    public ReturnAction Decide(int workerId, bool carrying, string order, int gap, int frame, int homeRank = 0)
    {
        if (!carrying || _done.Contains(workerId)) return ReturnAction.None;
        if (_queueNext.Contains(workerId)) return ReturnAction.QueueOnly;

        if (_started.TryGetValue(workerId, out var start))
            return gap <= _settings.TouchPixels || frame - start >= TimeoutFrames ? ReturnAction.ReturnCargo : ReturnAction.None;

        var trigger = _settings.TriggerFor(homeRank);
        if (order != "ReturnMinerals" || trigger == 0 || gap > trigger) return ReturnAction.None;

        return _settings.Mode switch
        {
            "center" => ReturnAction.MoveToCenter,
            "queue" => ReturnAction.ReturnAndQueueGather,
            "queueonly" => ReturnAction.QueueOnly,
            _ => ReturnAction.ReturnCargo,
        };
    }

    /// <summary>Records an order the game accepted.</summary>
    public void Ordered(int workerId, ReturnAction action, int frame)
    {
        if (action == ReturnAction.MoveToCenter)
        {
            _started[workerId] = frame;
            return;
        }

        if (action == ReturnAction.ReturnCargo && _settings.Mode == "queuesplit")
        {
            _queueNext.Add(workerId);
            return;
        }

        _queueNext.Remove(workerId);
        _started.Remove(workerId);
        _done.Add(workerId);
    }

    /// <summary>True while a worker sent to the center still waits for its return order.</summary>
    public bool Owns(int workerId) => _started.ContainsKey(workerId);
}
