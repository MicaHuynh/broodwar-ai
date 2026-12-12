namespace MicaptBot.Core;

/// <summary>Ranks the mineral fields of one base and relates them to each other.</summary>
public static class PatchAnalysis
{
    /// <summary>A patch this close to the nearest one still counts as the front row.</summary>
    public const int FrontRowSlack = 32;

    /// <summary>Largest gap between two patches that still makes them neighbors.</summary>
    public const int NeighborGap = 32;

    /// <summary>A worker finding its patch busy may switch to one within 8 tiles.</summary>
    public const int SwitchRange = 8 * 32;

    /// <returns>One entry per patch, nearest first.</returns>
    public static IReadOnlyList<PatchMetrics> Analyze(PixelBox depot, IReadOnlyList<PatchInput> patches)
    {
        var ordered = patches
            .Select(p => (Patch: p, Edge: BaseGeometry.EdgeDistance(depot, p.Box), Center: BaseGeometry.CenterDistance(depot, p.Box)))
            .OrderBy(p => p.Edge)
            .ThenBy(p => p.Center)
            .ThenBy(p => p.Patch.TileY)
            .ThenBy(p => p.Patch.TileX)
            .ToList();

        return ordered
            .Select((p, index) => new PatchMetrics(
                p.Patch,
                p.Edge,
                p.Center,
                BaseGeometry.Angle(p.Patch.Box.CenterX - depot.CenterX, p.Patch.Box.CenterY - depot.CenterY),
                index + 1,
                p.Edge <= ordered[0].Edge + FrontRowSlack ? "front" : "back",
                Within(p.Patch, patches, NeighborGap),
                Within(p.Patch, patches, SwitchRange)))
            .ToList();
    }

    private static List<int> Within(PatchInput patch, IReadOnlyList<PatchInput> all, int range) => all
        .Where(other => other.Id != patch.Id && BaseGeometry.EdgeDistance(patch.Box, other.Box) <= range)
        .Select(other => other.Id)
        .Order()
        .ToList();
}
