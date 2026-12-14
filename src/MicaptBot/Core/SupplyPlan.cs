namespace MicaptBot.Core;

/// <summary>Decisions of the supply build that need no game: who builds, and what money is spoken for.</summary>
public static class SupplyPlan
{
    /// <returns>The newest complete worker (highest id) once there are enough of them, otherwise -1.</returns>
    public static int PickBuilder(IReadOnlyList<int> completedWorkerIds, int atWorkers)
    {
        if (completedWorkerIds.Count < atWorkers) return -1;

        var newest = -1;
        for (var i = 0; i < completedWorkerIds.Count; i++)
            if (completedWorkerIds[i] > newest) newest = completedWorkerIds[i];
        return newest;
    }

    /// <summary>While the building is not placed yet, its price stays out of reach of worker training.</summary>
    public static bool CanTrain(int minerals, int workerCost, bool supplyPending, int supplyCost) =>
        minerals - (supplyPending ? supplyCost : 0) >= workerCost;
}
