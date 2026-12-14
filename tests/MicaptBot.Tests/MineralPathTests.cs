using MicaptBot.Core;

namespace MicaptBot.Tests;

public class MineralPathTests
{
    [Theory]
    [InlineData(0, 100, MineralPath.Side.Down)]
    [InlineData(0, -100, MineralPath.Side.Up)]
    [InlineData(100, 20, MineralPath.Side.Right)]
    [InlineData(-100, -20, MineralPath.Side.Left)]
    public void SideOf_SplitsByTheDiagonals(double dx, double dy, MineralPath.Side expected)
    {
        Assert.Equal(expected, MineralPath.SideOf(1000, 1000, 1000 + dx, 1000 + dy));
    }

    [Fact]
    public void Waypoint_IsTheNeighbourFurtherFromTheDepot()
    {
        // A column of fields to the right of the depot, 32 pixels apart.
        var fields = new List<(double X, double Y)> { (1200, 1000), (1232, 1000), (1200, 1032), (1300, 1000) };
        Assert.Equal(1, MineralPath.Waypoint(1000, 1000, fields, 0));
    }

    [Fact]
    public void Waypoint_IsMinusOneWithoutANeighbourBeyond()
    {
        var fields = new List<(double X, double Y)> { (1232, 1000), (1200, 1000), (1232, 1100) };
        Assert.Equal(-1, MineralPath.Waypoint(1000, 1000, fields, 0));
    }

    [Fact]
    public void Waypoint_TakesTheClosestOfSeveral()
    {
        var fields = new List<(double X, double Y)> { (1200, 1000), (1250, 1030), (1232, 1010) };
        Assert.Equal(2, MineralPath.Waypoint(1000, 1000, fields, 0));
    }
}
