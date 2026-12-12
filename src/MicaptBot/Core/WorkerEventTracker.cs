using System.Globalization;

namespace MicaptBot.Core;

/// <summary>Produces a CSV line only when a worker's order or target changes.</summary>
public sealed class WorkerEventTracker
{
    public const string Header = "frame,worker,event,order,target_id,target_type,x,y,carrying,gathered,run_id";

    private readonly Dictionary<int, (string Order, int TargetId)> _last = new();
    private readonly HashSet<string> _seenOrders = new();
    private readonly string _runId;

    public WorkerEventTracker(string runId) => _runId = runId;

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

    public void Forget(int workerId) => _last.Remove(workerId);

    public string Format(int frame, string eventName, WorkerSnapshot worker, int gathered) =>
        string.Create(CultureInfo.InvariantCulture,
            $"{frame},{worker.WorkerId},{eventName},{worker.Order},{worker.TargetId},{worker.TargetType},{worker.X},{worker.Y},{(worker.Carrying ? 1 : 0)},{gathered},{_runId}");
}
