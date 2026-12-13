using MicaptBot.Core;
using Xunit;

namespace MicaptBot.Tests;

public sealed class ArrivalResendTests
{
    private const int Patch = 7;

    private static ArrivalResend WithStopAt(int x, int y)
    {
        var resend = new ArrivalResend(leadPixels: 20);
        resend.Observe(1, Patch, "MoveToMinerals", false, x, y + 30);
        resend.Observe(1, Patch, "WaitForMinerals", false, x, y);
        return resend;
    }

    [Fact]
    public void Observe_DoesNothingBeforeAStopIsKnown()
    {
        var resend = new ArrivalResend(leadPixels: 20);
        Assert.False(resend.Observe(1, Patch, "MoveToMinerals", false, 100, 100));
    }

    [Theory]
    [InlineData(100, 140, false)]
    [InlineData(100, 119, true)]
    [InlineData(100, 100, true)]
    public void Observe_FiresWithinTheLeadDistance(int x, int y, bool expected)
    {
        var resend = WithStopAt(100, 100);
        Assert.Equal(expected, resend.Observe(2, Patch, "MoveToMinerals", false, x, y));
    }

    [Fact]
    public void Observe_FiresOncePerTrip()
    {
        var resend = WithStopAt(100, 100);
        Assert.True(resend.Observe(2, Patch, "MoveToMinerals", false, 100, 110));
        resend.Sent(2);
        Assert.False(resend.Observe(2, Patch, "MoveToMinerals", false, 100, 105));

        resend.Observe(2, Patch, "MiningMinerals", false, 100, 100);
        Assert.True(resend.Observe(2, Patch, "MoveToMinerals", false, 100, 110));
    }

    [Fact]
    public void Observe_IgnoresWorkersCarryingMinerals()
    {
        var resend = WithStopAt(100, 100);
        Assert.False(resend.Observe(2, Patch, "MoveToMinerals", true, 100, 105));
    }

    [Fact]
    public void Observe_AveragesTheStops()
    {
        var resend = WithStopAt(100, 100);
        resend.Observe(3, Patch, "MoveToMinerals", false, 140, 140);
        resend.Observe(3, Patch, "WaitForMinerals", false, 140, 100);

        // The stop is now (120, 100): 25 pixels from here, 15 from the second point.
        Assert.False(resend.Observe(4, Patch, "MoveToMinerals", false, 95, 100));
        Assert.True(resend.Observe(4, Patch, "MoveToMinerals", false, 105, 100));
    }
}
