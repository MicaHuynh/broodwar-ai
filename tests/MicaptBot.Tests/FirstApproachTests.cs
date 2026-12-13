using MicaptBot.Core;
using Xunit;

namespace MicaptBot.Tests;

public sealed class FirstApproachTests
{
    private const int Field = 17;

    // The first miner walks east along y = 3875 at 5 pixels a frame and mines at (3956, 3875).
    private static FirstApproach Learned(int pixels = 48)
    {
        var approach = new FirstApproach(pixels);
        for (var x = 3856; x < 3956; x += 5) approach.Observe(1, Field, mining: false, x, 3875);
        approach.Observe(1, Field, mining: true, 3956, 3875);
        return approach;
    }

    [Fact]
    public void Start_GivesNoWaypointBeforeTheFieldWasMined()
    {
        var approach = new FirstApproach(48);
        Assert.Null(approach.Start(2, Field, 3600, 3800));
        Assert.False(approach.IsApproaching(2));
    }

    [Fact]
    public void Start_SendsALaterWorkerToWhereTheFirstMinerWas48PixelsOut()
    {
        var approach = Learned();
        approach.Observe(2, Field, mining: true, 3956, 3837); // a later miner does not move the spot
        Assert.Equal((3906, 3875), approach.Start(2, Field, 3600, 3800));
        Assert.True(approach.IsApproaching(2));
    }

    [Theory]
    [InlineData(3945, 3875, false)] // already at the field: left alone
    [InlineData(3892, 3875, false)] // 64 pixels out, within 48 + 16
    [InlineData(3891, 3875, true)]
    public void Start_LeavesAWorkerThatIsAlreadyClose(int x, int y, bool started)
    {
        var approach = Learned();
        Assert.Equal(started, approach.Start(2, Field, x, y) != null);
        Assert.Equal(started, approach.IsApproaching(2));
    }

    [Theory]
    [InlineData(3900, 3875, false, true)] // 6 pixels short
    [InlineData(3899, 3875, false, false)]
    [InlineData(3800, 3800, true, true)] // stopped somewhere else
    public void Arrived_WhenCloseOrIdle(int x, int y, bool idle, bool expected)
    {
        var approach = Learned();
        approach.Start(2, Field, 3600, 3800);
        Assert.Equal(expected, approach.Arrived(2, x, y, idle));
    }

    [Fact]
    public void Finish_EndsTheApproach()
    {
        var approach = Learned();
        approach.Start(2, Field, 3600, 3800);
        approach.Finish(2);
        Assert.False(approach.IsApproaching(2));
        Assert.False(approach.Arrived(2, 3906, 3875, idle: true));
    }
}
