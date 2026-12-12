using MicaptBot.Core;

namespace MicaptBot.Tests;

public sealed class StallPlanTests
{
    private static readonly StallSettings Settings = new(Repeats: 2, TurnDegrees: new[] { 0.0, 90, 180 }, 24, 48);

    [Fact]
    public void Build_CoversEverySpotTurnAndRepeat()
    {
        var spots = new[] { new StallSpot("a", 500, 500, 180), new StallSpot("b", 900, 500, 0) };

        var trials = StallPlan.Build(Settings, spots);

        Assert.Equal(2 * 3 * 2, trials.Count);
        Assert.Equal(Enumerable.Range(0, trials.Count), trials.Select(t => t.Index));
    }

    [Fact]
    public void Build_ApproachesFromBehindAndAimsAtTheTurn()
    {
        var trials = StallPlan.Build(Settings, new[] { new StallSpot("a", 500, 500, 180) });

        // Facing left: the approach comes from the right.
        var straight = trials.First(t => t.TurnDegrees == 0);
        Assert.Equal((564, 500), (straight.ApproachX, straight.ApproachY));
        Assert.Equal((452, 500), (straight.TargetX, straight.TargetY));

        // A quarter turn clockwise from "left" is "up" on screen, the other way is "down".
        var quarter = trials.Where(t => Math.Abs(t.TurnDegrees) == 90).ToList();
        Assert.Equal(new[] { 90.0, -90.0 }, quarter.Select(t => t.TurnDegrees));
        Assert.Equal(new[] { (500, 452), (500, 548) }, quarter.Select(t => (t.TargetX, t.TargetY)));
    }
}
