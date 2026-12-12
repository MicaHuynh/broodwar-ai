using BWAPI.NET;

namespace MicaptBot.Core;

/// <summary>Distances and directions on the map. Screen coordinates: y grows downwards.</summary>
public static class BaseGeometry
{
    private const double SectorDegrees = 45;
    private const double HourDegrees = 30;

    private static readonly string[] Sides =
        { "top", "top_right", "right", "bottom_right", "bottom", "bottom_left", "left", "top_left" };

    /// <summary>Same result as BWAPI's Unit.GetDistance(Unit), but usable for units under fog.</summary>
    public static int EdgeDistance(PixelBox from, PixelBox to)
    {
        var x = from.Left - (to.Right + 1);
        if (x < 0) x = Math.Max(to.Left - 1 - from.Right, 0);

        var y = from.Top - (to.Bottom + 1);
        if (y < 0) y = Math.Max(to.Top - 1 - from.Bottom, 0);

        return Position.Origin.GetApproxDistance(new Position(x, y));
    }

    public static double CenterDistance(PixelBox from, PixelBox to) =>
        Math.Sqrt(Math.Pow(to.CenterX - from.CenterX, 2) + Math.Pow(to.CenterY - from.CenterY, 2));

    /// <returns>The point at the given distance from the origin, on the other side from <paramref name="avoid"/>.</returns>
    public static Position Opposite(Position origin, Position avoid, int distance)
    {
        double dx = origin.x - avoid.x, dy = origin.y - avoid.y;
        var length = Math.Sqrt((dx * dx) + (dy * dy));
        if (length == 0) return origin;

        return new Position(
            origin.x + (int)Math.Round(dx / length * distance),
            origin.y + (int)Math.Round(dy / length * distance));
    }

    /// <summary>Direction of an offset in degrees, clockwise from north (the top of the map).</summary>
    public static double Angle(double dx, double dy)
    {
        var degrees = Math.Atan2(dx, -dy) * 180 / Math.PI;
        return degrees < 0 ? degrees + 360 : degrees;
    }

    public static string Side(double angle) =>
        Sides[(int)Math.Round(angle / SectorDegrees, MidpointRounding.AwayFromZero) % Sides.Length];

    public static string Clock(double angle)
    {
        var hour = (int)Math.Round(angle / HourDegrees, MidpointRounding.AwayFromZero) % 12;
        return $"{(hour == 0 ? 12 : hour)}h";
    }
}
