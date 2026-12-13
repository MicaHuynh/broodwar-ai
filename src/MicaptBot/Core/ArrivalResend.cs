namespace MicaptBot.Core;

/// <summary>
/// Orders the gather again shortly before a worker reaches its field, so the order timer comes
/// round when it arrives (Stardust's mining optimisation). For each field it learns where workers
/// stop and how far they still had to go a given number of frames before stopping, then fires once
/// per trip when a worker gets that close.
/// </summary>
public sealed class ArrivalResend
{
    private const string MoveToMinerals = "MoveToMinerals";

    // The game shows a re-ordered worker as ResetCollision for one frame; it is still on its way.
    private const string ResetCollision = "ResetCollision";

    // Frames of the approach kept per worker; more than any lead worth trying.
    private const int HistoryFrames = 40;

    private readonly int _leadFrames;
    private readonly double? _fixedLeadPixels;
    private readonly Dictionary<int, FieldStops> _fields = new();
    private readonly Dictionary<int, string> _lastOrder = new();
    private readonly Dictionary<int, List<(int Frame, int X, int Y)>> _approach = new();
    private readonly HashSet<int> _sentThisTrip = new();

    /// <param name="leadFrames">Resend this many frames before the worker would stop.</param>
    /// <param name="fixedLeadPixels">When set, use this distance instead of the one learned per field.</param>
    public ArrivalResend(int leadFrames, double? fixedLeadPixels = null)
    {
        _leadFrames = leadFrames;
        _fixedLeadPixels = fixedLeadPixels;
    }

    /// <summary>Feeds one frame of one worker; returns true when the gather should be ordered again now.</summary>
    public bool Observe(int workerId, int patchId, string order, bool carrying, int x, int y, int frame)
    {
        _lastOrder.TryGetValue(workerId, out var previous);
        _lastOrder[workerId] = order;
        var approach = Approach(workerId);

        if (order != MoveToMinerals && order != ResetCollision)
        {
            if (previous is MoveToMinerals or ResetCollision && IsArrival(order)) Learn(patchId, approach, x, y, frame);
            approach.Clear();
            _sentThisTrip.Remove(workerId);
            return false;
        }

        if (carrying) return false;
        approach.Add((frame, x, y));
        if (approach.Count > HistoryFrames) approach.RemoveAt(0);

        if (order != MoveToMinerals || _sentThisTrip.Contains(workerId)) return false;
        if (!_fields.TryGetValue(patchId, out var field) || field.Stops == 0) return false;

        var lead = _fixedLeadPixels ?? field.MeanLeadDistance;
        if (lead is not { } pixels) return false;
        return field.DistanceToStop(x, y) <= pixels;
    }

    /// <summary>Call once the game accepted the resend, so it is not sent twice in one trip.</summary>
    public void Sent(int workerId) => _sentThisTrip.Add(workerId);

    public void Forget(int workerId)
    {
        _lastOrder.Remove(workerId);
        _approach.Remove(workerId);
        _sentThisTrip.Remove(workerId);
    }

    private static bool IsArrival(string order) => order is "WaitForMinerals" or "MiningMinerals";

    private List<(int Frame, int X, int Y)> Approach(int workerId)
    {
        if (!_approach.TryGetValue(workerId, out var list)) _approach[workerId] = list = new List<(int, int, int)>(HistoryFrames + 1);
        return list;
    }

    private void Learn(int patchId, List<(int Frame, int X, int Y)> approach, int x, int y, int frame)
    {
        if (!_fields.TryGetValue(patchId, out var field)) _fields[patchId] = field = new FieldStops();
        field.AddStop(x, y);

        // The stop is the first frame of the still stretch at the end of the approach,
        // or the arrival frame itself when the worker never stood still.
        var stop = approach.Count;
        while (stop > 0 && approach[stop - 1].X == x && approach[stop - 1].Y == y) stop--;
        var stopFrame = stop < approach.Count ? approach[stop].Frame : frame;

        for (var i = stop - 1; i >= 0; i--)
        {
            if (approach[i].Frame > stopFrame - _leadFrames) continue;
            if (approach[i].Frame < stopFrame - _leadFrames) return; // a frame is missing

            var (_, leadX, leadY) = approach[i];
            field.AddLead(Math.Sqrt(((leadX - x) * (leadX - x)) + ((leadY - y) * (leadY - y))));
            return;
        }
    }

    private sealed class FieldStops
    {
        private double _sumX, _sumY, _sumLead;
        private int _leads;

        public int Stops { get; private set; }

        public double? MeanLeadDistance => _leads == 0 ? null : _sumLead / _leads;

        public void AddStop(int x, int y)
        {
            _sumX += x;
            _sumY += y;
            Stops++;
        }

        public void AddLead(double pixels)
        {
            _sumLead += pixels;
            _leads++;
        }

        public double DistanceToStop(int x, int y)
        {
            double dx = x - (_sumX / Stops), dy = y - (_sumY / Stops);
            return Math.Sqrt((dx * dx) + (dy * dy));
        }
    }
}
