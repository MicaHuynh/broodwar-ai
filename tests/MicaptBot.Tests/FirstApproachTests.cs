using MicaptBot.Core;
using Xunit;

namespace MicaptBot.Tests;

public sealed class FirstApproachTests
{
    private const int Field = 17;

    [Fact]
    public void Start_GivesNoWaypointBeforeTheFieldWasMined()
    {
        var approach = new FirstApproach(24);
        Assert.Null(approach.Start(1, Field, 3700, 3875));
        Assert.False(approach.IsApproaching(1));
    }

    [Fact]
    public void Start_PutsTheWaypointNextToTheFirstSpotTowardsTheDepot()
    {
        var approach = new FirstApproach(24);
        approach.ObserveMiner(Field, mining: false, 3900, 3800);
        approach.ObserveMiner(Field, mining: true, 3956, 3875);
        approach.ObserveMiner(Field, mining: true, 3956, 3837); // a later miner does not move the spot
        Assert.Equal((3932, 3875), approach.Start(2, Field, 3700, 3875));
        Assert.True(approach.IsApproaching(2));
    }

    [Theory]
    [InlineData(3926, 3875, false, true)] // 6 pixels short
    [InlineData(3925, 3875, false, false)]
    [InlineData(3800, 3800, true, true)] // stopped somewhere else
    public void Arrived_WhenCloseOrIdle(int x, int y, bool idle, bool expected)
    {
        var approach = new FirstApproach(24);
        approach.ObserveMiner(Field, mining: true, 3956, 3875);
        approach.Start(2, Field, 3700, 3875);
        Assert.Equal(expected, approach.Arrived(2, x, y, idle));
    }

    [Fact]
    public void Finish_EndsTheApproach()
    {
        var approach = new FirstApproach(24);
        approach.ObserveMiner(Field, mining: true, 3956, 3875);
        approach.Start(2, Field, 3700, 3875);
        approach.Finish(2);
        Assert.False(approach.IsApproaching(2));
        Assert.False(approach.Arrived(2, 3932, 3875, idle: true));
    }
}
