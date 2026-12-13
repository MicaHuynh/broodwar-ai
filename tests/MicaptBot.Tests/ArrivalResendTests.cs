using MicaptBot.Core;
using Xunit;

namespace MicaptBot.Tests;

public sealed class ArrivalResendTests
{
    private const int Patch = 7;

    // Worker 1 walks down 5 pixels a frame from y = 150 to a stop at (100, 100) in frame 10,
    // stands still for two frames and starts waiting in frame 12.
    private static void Arrive(ArrivalResend resend, int worker = 1, int firstFrame = 0)
    {
        for (var i = 0; i <= 10; i++)
            resend.Observe(worker, Patch, "MoveToMinerals", false, 100, 150 - (5 * i), firstFrame + i);
        resend.Observe(worker, Patch, "MoveToMinerals", false, 100, 100, firstFrame + 11);
        resend.Observe(worker, Patch, "WaitForMinerals", false, 100, 100, firstFrame + 12);
    }

    [Fact]
    public void Observe_DoesNothingBeforeAStopIsKnown()
    {
        var resend = new ArrivalResend(leadFrames: 4);
        Assert.False(resend.Observe(1, Patch, "MoveToMinerals", false, 100, 100, 0));
    }

    [Theory]
    [InlineData(121, false)]
    [InlineData(120, true)]
    [InlineData(110, true)]
    public void Observe_LearnsTheDistanceCoveredInTheLeadFrames(int y, bool expected)
    {
        // Four frames before the stop the worker was 20 pixels away.
        var resend = new ArrivalResend(leadFrames: 4);
        Arrive(resend);
        Assert.Equal(expected, resend.Observe(2, Patch, "MoveToMinerals", false, 100, y, 50));
    }

    [Fact]
    public void Observe_UsesTheFixedDistanceWhenGiven()
    {
        var resend = new ArrivalResend(leadFrames: 4, fixedLeadPixels: 40);
        Arrive(resend);
        Assert.True(resend.Observe(2, Patch, "MoveToMinerals", false, 100, 140, 50));
    }

    [Fact]
    public void Observe_FiresOncePerTrip()
    {
        var resend = new ArrivalResend(leadFrames: 4);
        Arrive(resend);
        Assert.True(resend.Observe(2, Patch, "MoveToMinerals", false, 100, 115, 50));
        resend.Sent(2);
        Assert.False(resend.Observe(2, Patch, "ResetCollision", false, 100, 112, 51));
        Assert.False(resend.Observe(2, Patch, "MoveToMinerals", false, 100, 110, 52));

        resend.Observe(2, Patch, "MiningMinerals", false, 100, 100, 55);
        Assert.True(resend.Observe(2, Patch, "MoveToMinerals", false, 100, 110, 200));
    }

    [Fact]
    public void Observe_IgnoresWorkersCarryingMinerals()
    {
        var resend = new ArrivalResend(leadFrames: 4);
        Arrive(resend);
        Assert.False(resend.Observe(2, Patch, "MoveToMinerals", true, 100, 105, 50));
    }

    [Fact]
    public void Observe_TakesTheArrivalFrameAsTheStopWhenTheWorkerNeverStoodStill()
    {
        var resend = new ArrivalResend(leadFrames: 2);
        for (var i = 0; i <= 10; i++)
            resend.Observe(1, Patch, "MoveToMinerals", false, 100, 150 - (5 * i), i);
        resend.Observe(1, Patch, "MiningMinerals", false, 100, 95, 11);

        // Stop (100, 95) in frame 11; frame 9 was at y = 105, 10 pixels away.
        Assert.False(resend.Observe(2, Patch, "MoveToMinerals", false, 100, 106, 50));
        Assert.True(resend.Observe(2, Patch, "MoveToMinerals", false, 100, 105, 51));
    }
}
