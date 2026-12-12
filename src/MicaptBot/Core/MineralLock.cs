namespace MicaptBot.Core;

/// <summary>Decides when a worker must be told to gather its assigned patch again.</summary>
public static class MineralLock
{
    /// <summary>Never touches a worker that is mining or bringing minerals back.</summary>
    public static bool NeedsGather(WorkerSnapshot worker, int patchId, bool idle)
    {
        if (worker.Carrying) return false;
        if (idle) return true;

        return (worker.Order is "MoveToMinerals" or "WaitForMinerals") && worker.TargetId != patchId;
    }
}
