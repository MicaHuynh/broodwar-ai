namespace MicaptBot.Core;

/// <summary>
/// The collision check of the CIG 2017 source code: every worker covers a square of 8 pixel cells, shifted
/// one cell the way it moves; two workers whose squares overlap are too close for a move order.
/// </summary>
public static class Crowding
{
    private const int CellPixels = 8;
    private const int SquareCells = 6;
    private const double MovingSpeed = 1.1;

    public static (int X, int Y) Cell(int x, int y, double velocityX, double velocityY) =>
        ((x / CellPixels) + Step(velocityX), (y / CellPixels) + Step(velocityY));

    public static bool Overlap((int X, int Y) a, (int X, int Y) b) =>
        Math.Abs(a.X - b.X) < SquareCells && Math.Abs(a.Y - b.Y) < SquareCells;

    private static int Step(double velocity) => velocity > MovingSpeed ? 1 : velocity < -MovingSpeed ? -1 : 0;
}
