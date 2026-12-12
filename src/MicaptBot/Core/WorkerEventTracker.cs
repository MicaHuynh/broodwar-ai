using System.Globalization;

namespace MicaptBot.Core;

/// <summary>State of one worker at one frame, independent of BWAPI so it can be tested.</summary>
public readonly record struct WorkerSnapshot(
    int WorkerId,
    string Order,
    int TargetId,
    string TargetType,
    int X,
    int Y,
    bool Carrying);

/// <summary>Produces a CSV line only when a worker's order or target changes.</summary>
public sealed class WorkerEventTracker
{
    public const string Header = "frame,worker,event,order,target_id,target_type,x,y,carrying,gathered";

    private readonly Dictionary<int, (string Order, int TargetId)> _last = new();
    private readonly HashSet<string> _seenOrders = new();

    public IReadOnlyCollection<string> SeenOrders => _seenOrders;

    /// <returns>The new CSV line, or null when nothing changed.</returns>
    public string? Observe(int frame, WorkerSnapshot worker, int gathered)
    {
        var state = (worker.Order, worker.TargetId);
        if (_last.TryGetValue(worker.WorkerId, out var previous) && previous == state)
            return null;

        _last[worker.WorkerId] = state;
        _seenOrders.Add(worker.Order);
        return Format(frame, "order", worker, gathered);
    }

    public static string Format(int frame, string eventName, WorkerSnapshot worker, int gathered) =>
        string.Create(CultureInfo.InvariantCulture,
            $"{frame},{worker.WorkerId},{eventName},{worker.Order},{worker.TargetId},{worker.TargetType},{worker.X},{worker.Y},{(worker.Carrying ? 1 : 0)},{gathered}");
}
