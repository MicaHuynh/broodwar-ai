namespace MicaptBot.Core;

/// <summary>Collision box of a unit in pixels, edges included.</summary>
public readonly record struct PixelBox(int Left, int Top, int Right, int Bottom)
{
    public static PixelBox Around(int x, int y, int left, int up, int right, int down) =>
        new(x - left, y - up, x + right, y + down);

    public int CenterX => (Left + Right + 1) / 2;
    public int CenterY => (Top + Bottom + 1) / 2;
}
