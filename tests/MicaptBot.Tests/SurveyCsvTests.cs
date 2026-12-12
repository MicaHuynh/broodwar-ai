using MicaptBot.Core;

namespace MicaptBot.Tests;

public class SurveyCsvTests
{
    private static readonly SurveyCsv Csv = new("(4)Map.scx", "abc", "run-1");

    private static readonly BaseRow OtherStart =
        new(2, "5h", 10, 20, 384, 688, "left", 9, 1, Spawn: null, Gas: (8, 17, 40), IsOwnStart: false);

    [Fact]
    public void UnknownSpawnLeavesEmptyFields()
    {
        Assert.Equal("(4)Map.scx,abc,2,5h,10,20,384,688,left,9,1,,,8,17,40,0,run-1", Csv.Base(OtherStart));
    }

    [Fact]
    public void PatchRowHasOffsetsAndJoinedLists()
    {
        var patch = new PatchInput(3, "Resource_Mineral_Field", 6, 21, 1500, PixelBox.Around(224, 688, 32, 16, 31, 15));
        var metrics = new PatchMetrics(patch, 64, 160.04, 270, 1, "front", new[] { 4, 5 }, new[] { 4, 5, 6 });

        Assert.Equal(
            "(4)Map.scx,abc,2,3,6,21,224,688,1500,64,160.0,270.0,1,front,4;5,,-4,1,4;5;6,Resource_Mineral_Field,run-1",
            Csv.Patch(OtherStart, metrics));
    }

    [Fact]
    public void RowsMatchTheirHeaders()
    {
        var patch = new PatchInput(3, "Resource_Mineral_Field", 6, 21, 1500, default);
        var metrics = new PatchMetrics(patch, 0, 0, 0, 1, "front", Array.Empty<int>(), Array.Empty<int>());

        Assert.Equal(SurveyCsv.BasesHeader.Split(',').Length, Csv.Base(OtherStart).Split(',').Length);
        Assert.Equal(SurveyCsv.PatchesHeader.Split(',').Length, Csv.Patch(OtherStart, metrics).Split(',').Length);
    }

    [Fact]
    public void MapNameWithCommaIsQuoted()
    {
        var csv = new SurveyCsv("a,b.scx", "abc", "run-1");

        Assert.StartsWith("\"a,b.scx\",abc,", csv.Base(OtherStart));
    }
}
