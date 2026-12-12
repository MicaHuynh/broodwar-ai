using BWAPI.NET;
using MicaptBot.Core;

namespace MicaptBot.Managers;

/// <summary>
/// Milestone 2, step 1: sends idle probes to the nearest mineral field (default game behaviour)
/// and logs every order change to settle how trips are split into phases. No mineral locking yet.
/// </summary>
public sealed class WorkerRecorder
{
    private const int CommandCooldown = 8;

    private readonly WorkerEventTracker _tracker = new();
    private readonly Dictionary<int, int> _lastCommandFrame = new();
    private readonly RunLog _log;

    public WorkerRecorder(RunLog log) => _log = log;

    public IReadOnlyCollection<string> SeenOrders => _tracker.SeenOrders;

    public void OnFrame(Game game)
    {
        var self = game.Self();
        var frame = game.GetFrameCount();

        foreach (var worker in self.GetUnits())
        {
            if (!worker.GetUnitType().IsWorker() || !worker.IsCompleted()) continue;

            var snapshot = Snapshot(worker);
            var seenBefore = _tracker.SeenOrders.Count;
            var line = _tracker.Observe(frame, snapshot, self.GatheredMinerals());
            if (line != null) _log.WriteEvent(line);
            if (_tracker.SeenOrders.Count > seenBefore) Console.WriteLine($"New order: {snapshot.Order}");

            if (worker.IsIdle()) GatherNearest(game, worker, frame, self.GatheredMinerals());
        }
    }

    private void GatherNearest(Game game, Unit worker, int frame, int gathered)
    {
        var id = worker.GetID();
        if (_lastCommandFrame.TryGetValue(id, out var last) && frame - last < CommandCooldown) return;

        var mineral = game.GetMinerals().OrderBy(m => worker.GetDistance(m)).FirstOrDefault();
        if (mineral == null || !worker.Gather(mineral)) return;

        _lastCommandFrame[id] = frame;
        _log.WriteEvent(WorkerEventTracker.Format(frame, "command", Snapshot(worker), gathered));
    }

    private static WorkerSnapshot Snapshot(Unit worker)
    {
        var target = worker.GetOrderTarget();
        var position = worker.GetPosition();
        return new WorkerSnapshot(
            worker.GetID(),
            worker.GetOrder().ToString(),
            target?.GetID() ?? -1,
            target?.GetUnitType().ToString() ?? "",
            position.x,
            position.y,
            worker.IsCarryingMinerals());
    }
}
