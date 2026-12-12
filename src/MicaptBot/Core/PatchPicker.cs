namespace MicaptBot.Core;

/// <summary>Chooses the mineral field of a new worker.</summary>
public static class PatchPicker
{
    /// <param name="workersPerPatch">Workers already on each field, fields ordered nearest first.</param>
    /// <param name="firstIndex">Fields before this one are never used.</param>
    /// <returns>The index of the field with the fewest workers; ties go to the nearest.</returns>
    public static int Pick(IReadOnlyList<int> workersPerPatch, int firstIndex = 0)
    {
        var best = firstIndex;
        for (var i = firstIndex + 1; i < workersPerPatch.Count; i++)
            if (workersPerPatch[i] < workersPerPatch[best]) best = i;

        return best;
    }
}
