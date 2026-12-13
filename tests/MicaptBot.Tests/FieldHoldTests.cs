using MicaptBot.Core;
using Xunit;

namespace MicaptBot.Tests;

public sealed class FieldHoldTests
{
    private const int Field = 3;

    // Release 82 - 13 = 69 frames after the miner started.
    private static FieldHold New() => new(holdPixels: 80, releaseLeadFrames: 13, stintFrames: 82);

    [Fact]
    public void Decide_LetsAWorkerWalkOnToAFreeField()
    {
        var hold = New();
        Assert.Equal(HoldDecision.None, hold.Decide(2, Field, "MoveToMinerals", false, 60, 100));
    }

    [Fact]
    public void Decide_HoldsAWorkerCloseToABusyField()
    {
        var hold = New();
        hold.ObserveMiner(Field, 1, mining: true, frame: 100);
        Assert.Equal(HoldDecision.None, hold.Decide(2, Field, "MoveToMinerals", false, 81, 110));
        Assert.Equal(HoldDecision.Hold, hold.Decide(2, Field, "MoveToMinerals", false, 80, 111));
        Assert.Equal(HoldDecision.Keep, hold.Decide(2, Field, "Stop", false, 80, 112));
    }

    [Fact]
    public void Decide_ReleasesTheLeadBeforeTheMinerIsDue()
    {
        var hold = New();
        hold.ObserveMiner(Field, 1, mining: true, frame: 100);
        hold.Decide(2, Field, "MoveToMinerals", false, 70, 120);
        Assert.Equal(HoldDecision.Keep, hold.Decide(2, Field, "Stop", false, 70, 168));
        Assert.Equal(HoldDecision.Release, hold.Decide(2, Field, "Stop", false, 70, 169));
        Assert.Equal(HoldDecision.None, hold.Decide(2, Field, "MoveToMinerals", false, 60, 170));
    }

    [Fact]
    public void Decide_ReleasesAtOnceWhenTheMinerLeaves()
    {
        var hold = New();
        hold.ObserveMiner(Field, 1, mining: true, frame: 100);
        hold.Decide(2, Field, "MoveToMinerals", false, 70, 120);
        hold.ObserveMiner(Field, 1, mining: false, frame: 130);
        Assert.Equal(HoldDecision.Release, hold.Decide(2, Field, "Stop", false, 70, 130));
    }

    [Fact]
    public void Decide_DoesNotHoldTooLateToWait()
    {
        var hold = New();
        hold.ObserveMiner(Field, 1, mining: true, frame: 100);
        Assert.Equal(HoldDecision.None, hold.Decide(2, Field, "MoveToMinerals", false, 70, 169));
    }

    [Fact]
    public void Decide_NeverHoldsTheMinerItselfOrACarrier()
    {
        var hold = New();
        hold.ObserveMiner(Field, 1, mining: true, frame: 100);
        Assert.Equal(HoldDecision.None, hold.Decide(1, Field, "MoveToMinerals", false, 50, 110));
        Assert.Equal(HoldDecision.None, hold.Decide(2, Field, "MoveToMinerals", true, 50, 110));
        Assert.Equal(HoldDecision.None, hold.Decide(2, Field, "ReturnMinerals", false, 50, 110));
    }

    [Fact]
    public void Decide_OrdersTheGatherAgainOnScheduleWhenSpamming()
    {
        var hold = new FieldHold(holdPixels: 80, releaseLeadFrames: 13, stintFrames: 82, spamEveryFrames: 8);
        hold.ObserveMiner(Field, 1, mining: true, frame: 100);
        Assert.Equal(HoldDecision.Regather, hold.Decide(2, Field, "MoveToMinerals", false, 70, 150));
        Assert.Equal(HoldDecision.Keep, hold.Decide(2, Field, "MoveToMinerals", false, 50, 157));
        Assert.Equal(HoldDecision.Regather, hold.Decide(2, Field, "MoveToMinerals", false, 50, 158));
        Assert.Equal(HoldDecision.Keep, hold.Decide(2, Field, "MoveToMinerals", false, 50, 165));
        Assert.Equal(HoldDecision.Keep, hold.Decide(2, Field, "MoveToMinerals", false, 50, 166)); // release in 3
        Assert.Equal(HoldDecision.Keep, hold.Decide(2, Field, "MoveToMinerals", false, 50, 168));
        Assert.Equal(HoldDecision.Release, hold.Decide(2, Field, "MoveToMinerals", false, 50, 169));
        Assert.Equal(HoldDecision.None, hold.Decide(2, Field, "MoveToMinerals", false, 50, 170));
    }

    [Fact]
    public void Decide_ReleasesByTheMinersOrderTimer()
    {
        var hold = new FieldHold(holdPixels: 80, releaseLeadFrames: 12, stintFrames: 82, spamEveryFrames: 8, byTimer: true);
        hold.ObserveMiner(Field, 1, mining: true, frame: 100, orderTimer: 0);
        Assert.Equal(HoldDecision.Regather, hold.Decide(2, Field, "MoveToMinerals", false, 70, 101));

        // Ends at 110 + 70 + 5 = 185, so release once 12 frames or fewer are left, at 173.
        hold.ObserveMiner(Field, 1, mining: true, frame: 110, orderTimer: 70);
        Assert.Equal(HoldDecision.Regather, hold.Decide(2, Field, "MoveToMinerals", false, 50, 110));
        hold.ObserveMiner(Field, 1, mining: true, frame: 168, orderTimer: 12);
        Assert.Equal(HoldDecision.Regather, hold.Decide(2, Field, "MoveToMinerals", false, 50, 168));
        hold.ObserveMiner(Field, 1, mining: true, frame: 172, orderTimer: 8);
        Assert.Equal(HoldDecision.Keep, hold.Decide(2, Field, "MoveToMinerals", false, 50, 172)); // release next frame
        hold.ObserveMiner(Field, 1, mining: true, frame: 173, orderTimer: 7);
        Assert.Equal(HoldDecision.Release, hold.Decide(2, Field, "MoveToMinerals", false, 50, 173));
    }

    [Fact]
    public void Decide_KeepsSpammingUntilTheMinersTimerIsSet()
    {
        var hold = new FieldHold(holdPixels: 80, releaseLeadFrames: 12, stintFrames: 82, spamEveryFrames: 8, byTimer: true);
        hold.ObserveMiner(Field, 1, mining: true, frame: 100, orderTimer: 0);
        hold.Decide(2, Field, "MoveToMinerals", false, 70, 100);
        hold.ObserveMiner(Field, 1, mining: true, frame: 300, orderTimer: 0);
        Assert.Equal(HoldDecision.Regather, hold.Decide(2, Field, "MoveToMinerals", false, 50, 300));
    }

    [Fact]
    public void Decide_SpamAlsoCatchesAWorkerThatComesInLate()
    {
        var hold = new FieldHold(holdPixels: 80, releaseLeadFrames: 9, stintFrames: 82, spamEveryFrames: 8, byTimer: true);
        hold.ObserveMiner(Field, 1, mining: true, frame: 170, orderTimer: 3); // ends at 178
        Assert.Equal(HoldDecision.Regather, hold.Decide(2, Field, "MoveToMinerals", false, 70, 170));
        Assert.Equal(HoldDecision.Release, hold.Decide(2, Field, "MoveToMinerals", false, 60, 171));
        Assert.Equal(HoldDecision.None, hold.Decide(2, Field, "MoveToMinerals", false, 55, 172));
    }

    [Theory]
    [InlineData(3, 180)] // the field stood idle 3 frames: ends at the timer, 110 + 70 + 0
    [InlineData(4, 185)] // idle 4 frames: 5 frames after the timer
    public void ObserveMiner_EndsAStintAfterAQuickChangeWithTheTimer(int idleFrames, int end)
    {
        var hold = new FieldHold(holdPixels: 80, releaseLeadFrames: 11, stintFrames: 82, spamEveryFrames: 200,
            byTimer: true, quickChangeFrames: 3);
        hold.ObserveMiner(Field, 1, mining: true, frame: 10, orderTimer: 0);
        hold.ObserveMiner(Field, 1, mining: false, frame: 100 - idleFrames, orderTimer: 0);
        hold.ObserveMiner(Field, 3, mining: true, frame: 100, orderTimer: 0);
        hold.ObserveMiner(Field, 3, mining: true, frame: 110, orderTimer: 70);
        hold.Decide(2, Field, "MoveToMinerals", false, 70, 110);
        Assert.Equal(HoldDecision.Keep, hold.Decide(2, Field, "MoveToMinerals", false, 50, end - 12));
        Assert.Equal(HoldDecision.Release, hold.Decide(2, Field, "MoveToMinerals", false, 50, end - 11));
    }

    [Theory]
    [InlineData(21, HoldDecision.None)] // ends in 20 frames: not worth holding
    [InlineData(22, HoldDecision.Regather)] // ends in 21 frames
    public void Decide_HoldsOnlyALongWaitWhenAsked(int timer, HoldDecision expected)
    {
        var hold = new FieldHold(holdPixels: 80, releaseLeadFrames: 11, stintFrames: 82, spamEveryFrames: 8,
            byTimer: true, minWaitFrames: 20);
        hold.ObserveMiner(Field, 1, mining: true, frame: 100, orderTimer: timer - 6); // ends at 100 + timer - 1
        Assert.Equal(expected, hold.Decide(2, Field, "MoveToMinerals", false, 70, 100));
    }

    [Fact]
    public void Decide_ReleasesByTheMinersBeat()
    {
        var hold = new FieldHold(holdPixels: 80, releaseLeadFrames: 11, stintFrames: 82, spamEveryFrames: 200,
            byTimer: true, byBeat: true);
        hold.ObserveMiner(Field, 1, mining: true, frame: 160, orderTimer: 0);
        hold.ObserveMiner(Field, 1, mining: true, frame: 161, orderTimer: 75); // ends at 241
        hold.Decide(2, Field, "MoveToMinerals", false, 70, 161);
        Assert.Equal(HoldDecision.Keep, hold.Decide(2, Field, "MoveToMinerals", false, 50, 229));
        Assert.Equal(HoldDecision.Release, hold.Decide(2, Field, "MoveToMinerals", false, 50, 230));
    }

    [Theory]
    [InlineData(false, HoldDecision.None)] // reached its own busy field: left to the game's queue
    [InlineData(true, HoldDecision.Regather)] // the game sent it to another field
    public void Decide_HoldsOnlyASwitchedWorkerWhenAsked(bool switched, HoldDecision expected)
    {
        var hold = new FieldHold(holdPixels: 80, releaseLeadFrames: 11, stintFrames: 82, spamEveryFrames: 8,
            byTimer: true, onlySwitched: true);
        hold.ObserveMiner(Field, 1, mining: true, frame: 100, orderTimer: 60);
        Assert.Equal(expected, hold.Decide(2, Field, "MoveToMinerals", false, 50, 100, switched));
    }

    [Fact]
    public void ObserveMiner_KeepsTheFirstMinerUntilItStops()
    {
        var hold = New();
        hold.ObserveMiner(Field, 1, mining: true, frame: 100);
        hold.ObserveMiner(Field, 2, mining: true, frame: 150);
        hold.ObserveMiner(Field, 2, mining: false, frame: 151);
        Assert.Equal(HoldDecision.Hold, hold.Decide(3, Field, "MoveToMinerals", false, 70, 152));
    }
}
