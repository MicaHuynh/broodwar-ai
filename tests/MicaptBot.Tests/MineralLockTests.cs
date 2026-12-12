using MicaptBot.Core;

namespace MicaptBot.Tests;

public class MineralLockTests
{
    [Theory]
    [InlineData("MoveToMinerals", 3, false, false, false)] // on its way to the right patch
    [InlineData("MoveToMinerals", 9, false, false, true)] // wandering
    [InlineData("WaitForMinerals", 9, false, false, true)]
    [InlineData("MiningMinerals", 9, false, false, false)] // never interrupt mining
    [InlineData("MoveToMinerals", 9, true, false, false)] // carrying
    [InlineData("PlayerGuard", -1, false, true, true)] // idle
    public void GathersOnlyWhenNeeded(string order, int target, bool carrying, bool idle, bool expected)
    {
        var worker = new WorkerSnapshot(7, order, target, "", 0, 0, carrying);

        Assert.Equal(expected, MineralLock.NeedsGather(worker, 3, idle));
    }
}
