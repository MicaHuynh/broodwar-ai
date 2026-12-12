using BWAPI.NET;
using MicaptBot.Core;

namespace MicaptBot.Tests;

public class BaseGeometryTests
{
    private static readonly PixelBox Depot = new(0, 0, 99, 79);

    [Theory]
    [InlineData(132, 0, 32)] // right of the depot
    [InlineData(0, 112, 32)] // below
    [InlineData(-64, 0, 32)] // left, 32 px wide box
    [InlineData(50, 40, 0)] // overlapping
    public void EdgeDistanceMeasuresTheGap(int left, int top, int expected)
    {
        var other = new PixelBox(left, top, left + 31, top + 31);

        Assert.Equal(expected, BaseGeometry.EdgeDistance(Depot, other));
    }

    [Theory]
    [InlineData(0, -1, 0, "top", "12h")]
    [InlineData(1, 0, 90, "right", "3h")]
    [InlineData(0, 1, 180, "bottom", "6h")]
    [InlineData(-1, 0, 270, "left", "9h")]
    [InlineData(1, 1, 135, "bottom_right", "5h")]
    [InlineData(-1, -1, 315, "top_left", "11h")]
    public void DirectionsAreClockwiseFromNorth(int dx, int dy, double angle, string side, string clock)
    {
        var actual = BaseGeometry.Angle(dx, dy);

        Assert.Equal(angle, actual, 6);
        Assert.Equal(side, BaseGeometry.Side(actual));
        Assert.Equal(clock, BaseGeometry.Clock(actual));
    }

    [Fact]
    public void OppositePointLiesAwayFromTheAvoidedOne()
    {
        var point = BaseGeometry.Opposite(new Position(1000, 1000), new Position(1300, 1400), 100);

        Assert.Equal((940, 920), (point.x, point.y));
    }

    [Fact]
    public void BoxAroundAPointKeepsItsCenter()
    {
        var box = PixelBox.Around(200, 100, 32, 16, 31, 15);

        Assert.Equal(new PixelBox(168, 84, 231, 115), box);
        Assert.Equal((200, 100), (box.CenterX, box.CenterY));
    }
}
