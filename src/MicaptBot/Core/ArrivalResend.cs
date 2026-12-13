namespace MicaptBot.Core;

/// <summary>
/// Orders the gather again shortly before a worker reaches its field, so the order timer comes
/// round when it arrives (Stardust's mining optimisation). Learns where workers stop at each
/// field from the trips it sees, then fires once per trip when a worker gets within a lead
/// distance of that spot.
/// </summary>
public sealed class ArrivalResend
{
    private const string MoveToMinerals = "MoveToMinerals";

    private readonly double _leadPixels;
    private readonly Dictionary<int, (double SumX, double SumY, int Count)> _stops = new();
    private readonly Dictionary<int, string> _lastOrder = new();
    private readonly HashSet<int> _sentThisTrip = new();

    /// <param name="leadPixels">Resend when the worker is this close to where it usually stops.</param>
    public ArrivalResend(double leadPixels) => _leadPixels = leadPixels;

    /// <summary>Feeds one frame of one worker; returns true when the gather should be ordered again now.</summary>
    public bool Observe(int workerId, int patchId, string order, bool carrying, int x, int y)
    {
        _lastOrder.TryGetValue(workerId, out var previous);
        _lastOrder[workerId] = order;

        if (order != MoveToMinerals)
        {
            if (previous == MoveToMinerals && IsArrival(order)) AddStop(patchId, x, y);
            _sentThisTrip.Remove(workerId);
            return false;
        }

        if (carrying || _sentThisTrip.Contains(workerId) || !_stops.TryGetValue(patchId, out var stop)) return false;

        double dx = x - (stop.SumX / stop.Count), dy = y - (stop.SumY / stop.Count);
        return (dx * dx) + (dy * dy) <= _leadPixels * _leadPixels;
    }

    /// <summary>Call once the game accepted the resend, so it is not sent twice in one trip.</summary>
    public void Sent(int workerId) => _sentThisTrip.Add(workerId);

    public void Forget(int workerId)
    {
        _lastOrder.Remove(workerId);
        _sentThisTrip.Remove(workerId);
    }

    private static bool IsArrival(string order) => order is "WaitForMinerals" or "MiningMinerals";

    private void AddStop(int patchId, int x, int y)
    {
        _stops.TryGetValue(patchId, out var stop);
        _stops[patchId] = (stop.SumX + x, stop.SumY + y, stop.Count + 1);
    }
}
