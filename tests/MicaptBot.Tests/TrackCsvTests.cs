using MicaptBot.Core;

namespace MicaptBot.Tests;

public sealed class TrackCsvTests
{
    [Fact]
    public void Row_HasOneValuePerColumn()
    {
        var worker = new WorkerSnapshot(7, "MiningMinerals", 42, "Resource_Mineral_Field", 3956, 387, false);
        var motion = new WorkerMotion(-1.5, 0, 3.14159, 8, 3900, 400, 3776, 400);

        var row = TrackCsv.Row("run", 120, 42, worker, motion);

        Assert.Equal("run,120,7,42,3956,387,-1.500,0.000,3.1416,MiningMinerals,8,42,0,3900,400,3776,400", row);
        Assert.Equal(TrackCsv.Header.Split(',').Length, row.Split(',').Length);
    }
}
