using MicaptBot.Core;

namespace MicaptBot.Tests;

public class ReturnTrickTests
{
    private static readonly PixelBox Depot = new(100, 100, 200, 180);

    [Theory]
    [InlineData(150, 140, 0)]   // inside
    [InlineData(211, 140, 0)]   // touching the right edge
    [InlineData(241, 140, 30)]  // 30 pixels right
    [InlineData(150, 61, 28)]   // above
    public void Gap_IsTheEdgeGap(int x, int y, int expected)
    {
        Assert.Equal(expected, ReturnTrick.Gap(Depot, x, y));
    }

    [Fact]
    public void Resend_FiresOncePerTrip()
    {
        var trick = new ReturnTrick(new ReturnTrickSettings("resend", 45));
        Assert.Equal(ReturnAction.None, trick.Decide(1, true, "ReturnMinerals", 60, 0));
        Assert.Equal(ReturnAction.ReturnCargo, trick.Decide(1, true, "ReturnMinerals", 44, 1));
        trick.Ordered(1, ReturnAction.ReturnCargo, 1);
        Assert.Equal(ReturnAction.None, trick.Decide(1, true, "ReturnMinerals", 30, 2));
        trick.Delivered(1);
        Assert.Equal(ReturnAction.ReturnCargo, trick.Decide(1, true, "ReturnMinerals", 40, 90));
    }

    [Fact]
    public void Center_MovesThenReturnsOnTouch()
    {
        var trick = new ReturnTrick(new ReturnTrickSettings("center", 60));
        Assert.Equal(ReturnAction.MoveToCenter, trick.Decide(1, true, "ReturnMinerals", 55, 0));
        trick.Ordered(1, ReturnAction.MoveToCenter, 0);
        Assert.True(trick.Owns(1));
        Assert.Equal(ReturnAction.None, trick.Decide(1, true, "Move", 20, 5));
        Assert.Equal(ReturnAction.ReturnCargo, trick.Decide(1, true, "Move", 1, 9));
        trick.Ordered(1, ReturnAction.ReturnCargo, 9);
        Assert.False(trick.Owns(1));
    }

    [Fact]
    public void Center_ReturnsAfterTimeout()
    {
        var trick = new ReturnTrick(new ReturnTrickSettings("center", 60));
        trick.Ordered(1, ReturnAction.MoveToCenter, 0);
        Assert.Equal(ReturnAction.ReturnCargo, trick.Decide(1, true, "Move", 10, 40));
    }

    [Fact]
    public void Queue_ReturnsWithAQueuedGatherOnce()
    {
        var trick = new ReturnTrick(new ReturnTrickSettings("queue", 300));
        Assert.Equal(ReturnAction.ReturnAndQueueGather, trick.Decide(1, true, "ReturnMinerals", 120, 0));
        trick.Ordered(1, ReturnAction.ReturnAndQueueGather, 0);
        Assert.Equal(ReturnAction.None, trick.Decide(1, true, "ReturnMinerals", 60, 1));
    }

    [Fact]
    public void QueueSplit_QueuesOneFrameAfterTheReturn()
    {
        var trick = new ReturnTrick(new ReturnTrickSettings("queuesplit", 300, Queued: "stop"));
        Assert.Equal(ReturnAction.ReturnCargo, trick.Decide(1, true, "ReturnMinerals", 120, 0));
        trick.Ordered(1, ReturnAction.ReturnCargo, 0);
        Assert.Equal(ReturnAction.QueueOnly, trick.Decide(1, true, "ReturnMinerals", 115, 1));
        trick.Ordered(1, ReturnAction.QueueOnly, 1);
        Assert.Equal(ReturnAction.None, trick.Decide(1, true, "ReturnMinerals", 110, 2));
    }

    [Fact]
    public void QueueOnly_QueuesWithoutAReturn()
    {
        var trick = new ReturnTrick(new ReturnTrickSettings("queueonly", 300, Queued: "stop"));
        Assert.Equal(ReturnAction.QueueOnly, trick.Decide(1, true, "ReturnMinerals", 120, 0));
        trick.Ordered(1, ReturnAction.QueueOnly, 0);
        Assert.Equal(ReturnAction.None, trick.Decide(1, true, "ReturnMinerals", 110, 1));
    }

    [Fact]
    public void TriggerByRank_ZeroTurnsTheTrickOff()
    {
        var trick = new ReturnTrick(new ReturnTrickSettings("resend", 45, TriggerByRank: new() { [4] = 0 }));
        Assert.Equal(ReturnAction.None, trick.Decide(1, true, "ReturnMinerals", 0, 0, homeRank: 4));
    }

    [Fact]
    public void TriggerByRank_OverridesTheCommonTrigger()
    {
        var trick = new ReturnTrick(new ReturnTrickSettings("resend", 45, TriggerByRank: new() { [4] = 73 }));
        Assert.Equal(ReturnAction.ReturnCargo, trick.Decide(1, true, "ReturnMinerals", 70, 0, homeRank: 4));
        Assert.Equal(ReturnAction.None, trick.Decide(2, true, "ReturnMinerals", 70, 0, homeRank: 5));
        Assert.Equal(ReturnAction.ReturnCargo, trick.Decide(2, true, "ReturnMinerals", 45, 1, homeRank: 5));
    }
}
