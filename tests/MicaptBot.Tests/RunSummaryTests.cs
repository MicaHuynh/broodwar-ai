using MicaptBot.Core;

namespace MicaptBot.Tests;

public class RunSummaryTests
{
    [Fact]
    public void RowHasExpectedMineralsAndEmptyUnreachedFields()
    {
        var summary = new RunSummary(
            "run-1", "E0", "v", "abc", 1, "Protoss", 9, 1800, false,
            Gathered2000: null, Gathered4000: null, Gathered: 506, Frame500: 1700, Frame1000: null,
            Deliveries: 57, Commands: 12, "1.0.0", "false", "Terran", EnemySeenFrame: null, "5h");

        Assert.Equal("run-1,E0,v,abc,1,Protoss,9,1800,0,,,506,1700,,57,506,12,1.0.0,false,Terran,,5h", summary.Row());
        Assert.Equal(RunSummary.Header.Split(',').Length, summary.Row().Split(',').Length);
    }
}
