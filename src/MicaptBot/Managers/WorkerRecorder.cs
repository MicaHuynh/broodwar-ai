using BWAPI.NET;
using MicaptBot.Core;
using MicaptBot.Logging;

namespace MicaptBot.Managers;

/// <summary>
/// Milestone 2, step 1: sends idle probes to the nearest mineral field (default game behaviour)
/// and logs every order change to settle how trips are split into phases. No mineral locking yet.
/// </summary>
public sealed class WorkerRecorder
{
    private const int CommandCooldownFrames = 8;

    private readonly WorkerEventTracker _tracker;
    private readonly Dictionary<int, int> _lastCommandFrame = new();
    private readonly RunLog _log;
    private readonly bool _debug;

    public WorkerRecorder(RunLog log, bool debug)
    {
        _log = log;
        _debug = debug;
        _tracker = new WorkerEventTracker(log.RunId);
    }

    public IReadOnlyCollection<string> SeenOrders => _tracker.SeenOrders;

    public void OnFrame(Game game)
    {
        var self = game.Self();
        var frame = game.GetFrameCount();
        var gathered = self.GatheredMinerals();

        foreach (var worker in self.GetUnits())
        {
            if (!worker.GetUnitType().IsWorker() || !worker.IsCompleted()) continue;

            Record(frame, worker, gathered);
            if (worker.IsIdle()) GatherNearest(game, worker, frame, gathered);
        }
    }

    public void Forget(int unitId)
    {
        _tracker.Forget(unitId);
        _lastCommandFrame.Remove(unitId);
    }

    private void Record(int frame, Unit worker, int gathered)
    {
        var snapshot = Snapshot(worker);
        var seenBefore = _tracker.SeenOrders.Count;
        var line = _tracker.Observe(frame, snapshot, gathered);
        if (line != null) _log.AddEvent(line);
        if (_debug && _tracker.SeenOrders.Count > seenBefore) Console.WriteLine($"New order: {snapshot.Order}");
    }

    private void GatherNearest(Game game, Unit worker, int frame, int gathered)
    {
        var id = worker.GetID();
        if (_lastCommandFrame.TryGetValue(id, out var last) && frame - last < CommandCooldownFrames) return;

        var mineral = FindNearestMineral(game, worker);
        if (mineral == null || !worker.Gather(mineral)) return;

        _lastCommandFrame[id] = frame;
        _log.AddEvent(_tracker.Format(frame, "command", Snapshot(worker), gathered));
    }

    private static Unit? FindNearestMineral(Game game, Unit worker)
    {
        Unit? nearest = null;
        var nearestDistance = int.MaxValue;
        foreach (var mineral in game.GetMinerals())
        {
            var distance = worker.GetDistance(mineral);
            if (distance >= nearestDistance) continue;

            nearest = mineral;
            nearestDistance = distance;
        }

        return nearest;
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
