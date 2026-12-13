namespace MicaptBot.Core;

/// <summary>Chooses the mineral field of a new worker.</summary>
public static class PatchPicker
{
    /// <param name="workersPerPatch">Workers already on each field, fields ordered nearest first.</param>
    /// <param name="firstIndex">Fields before this one are never used.</param>
    /// <param name="preferred">
    /// Field indexes that win ties, first one first; other fields come after them, nearest first.
    /// </param>
    /// <returns>The index of a field with the fewest workers.</returns>
    public static int Pick(IReadOnlyList<int> workersPerPatch, int firstIndex = 0, IReadOnlyList<int>? preferred = null)
    {
        var best = -1;
        if (preferred != null)
        {
            foreach (var i in preferred)
                if (i >= firstIndex && i < workersPerPatch.Count && (best < 0 || workersPerPatch[i] < workersPerPatch[best]))
                    best = i;
        }

        for (var i = firstIndex; i < workersPerPatch.Count; i++)
            if (best < 0 || workersPerPatch[i] < workersPerPatch[best]) best = i;

        return best;
    }
}
