using BWAPI.NET;
using MicaptBot.Core;

namespace MicaptBot.Managers;

/// <summary>Copies the state of a BWAPI unit into the plain data used by the core logic.</summary>
public static class UnitSnapshots
{
    public static WorkerSnapshot Of(Unit worker)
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

    public static WorkerMotion Motion(Unit worker) =>
        new(worker.GetVelocityX(), worker.GetVelocityY(), worker.GetAngle(), worker.GetOrderTimer(),
            worker.GetTargetPosition().X, worker.GetTargetPosition().Y,
            worker.GetOrderTargetPosition().X, worker.GetOrderTargetPosition().Y);
}
