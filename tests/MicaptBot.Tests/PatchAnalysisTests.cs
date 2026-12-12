using MicaptBot.Core;

namespace MicaptBot.Tests;

public class PatchAnalysisTests
{
    // Depot at the origin with mineral fields (64x32) to its left.
    private static readonly PixelBox Depot = PixelBox.Around(0, 0, 63, 47, 63, 47);

    private static PatchInput Patch(int id, int x, int y) =>
        new(id, "Resource_Mineral_Field", x / 32, y / 32, 1500, PixelBox.Around(x, y, 32, 16, 31, 15));

    private static readonly PatchInput[] Patches =
    {
        Patch(1, -160, 0), // nearest
        Patch(2, -168, 32), // touches 1
        Patch(3, -240, 0), // behind 1
        Patch(4, -160, 640), // far below
    };

    [Fact]
    public void NearestPatchComesFirst()
    {
        var result = PatchAnalysis.Analyze(Depot, Patches);

        Assert.Equal(new[] { 1, 2, 3, 4 }, result.Select(m => m.Patch.Id));
        Assert.Equal(new[] { 1, 2, 3, 4 }, result.Select(m => m.DistanceRank));
    }

    [Fact]
    public void RowsSplitOnDistanceFromTheNearestPatch()
    {
        var result = PatchAnalysis.Analyze(Depot, Patches);

        Assert.Equal(new[] { "front", "front", "back", "back" }, result.Select(m => m.Row));
    }

    [Fact]
    public void NeighborsAndSwitchTargetsUseDifferentRanges()
    {
        var first = PatchAnalysis.Analyze(Depot, Patches)[0];

        Assert.Equal(new[] { 2, 3 }, first.Neighbors);
        Assert.Equal(new[] { 2, 3 }, first.SwitchTargets);

        var behind = PatchAnalysis.Analyze(Depot, new[] { Patch(1, -160, 0), Patch(5, -360, 0) })[0];
        Assert.Empty(behind.Neighbors);
        Assert.Equal(new[] { 5 }, behind.SwitchTargets);
    }

    [Fact]
    public void BaseWithoutMineralsGivesNoRows()
    {
        Assert.Empty(PatchAnalysis.Analyze(Depot, Array.Empty<PatchInput>()));
    }
}
