using System.Globalization;

namespace MicaptBot.Core;

/// <summary>Trạng thái của một worker tại một frame, không phụ thuộc BWAPI để test được.</summary>
public readonly record struct WorkerSnapshot(
    int WorkerId,
    string Order,
    int TargetId,
    string TargetType,
    int X,
    int Y,
    bool Carrying);

/// <summary>Chỉ sinh một dòng CSV khi order hoặc mục tiêu của worker thay đổi.</summary>
public sealed class WorkerEventTracker
{
    public const string Header = "frame,worker,event,order,target_id,target_type,x,y,carrying,gathered";

    private readonly Dictionary<int, (string Order, int TargetId)> _last = new();
    private readonly HashSet<string> _seenOrders = new();

    public IReadOnlyCollection<string> SeenOrders => _seenOrders;

    /// <returns>Dòng CSV mới, hoặc null nếu không có gì đổi.</returns>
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
