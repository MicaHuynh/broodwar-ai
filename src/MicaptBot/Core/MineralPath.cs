namespace MicaptBot.Core;

/// <summary>The waypoint of one field's workers (docs/decisions/0071).</summary>
/// <param name="Via">
/// Distance rank of the field to gather first. The own rank orders the own field again once it is close
/// (docs/decisions/0075).
/// </param>
/// <param name="Pixels">Turn to the own field once it is closer than this.</param>
public sealed record PathStep(int Via, int Pixels);

/// <summary>
/// The mineral-path trick of Rooijackers and Winands (CIG 2017, Algorithms 5 and 6): a worker heading
/// for its field first gathers a neighbouring field further from the depot, so it does not slow down
/// near its own, and turns to its own field once it is close (docs/decisions/0060).
/// </summary>
public static class MineralPath
{
    public enum Side { Down, Left, Up, Right }

    // Half the side of the square whose diagonals split the map into the four sides (Algorithm 5).
    private const double CornerOffset = 320;

    // A neighbour must have its centre closer than this to the field's centre (Algorithm 6).
    private const double NeighbourPixels = 64;

    /// <summary>
    /// Which side of the depot the field lies on, split by the depot's two diagonals. The paper's
    /// isLeft tests assume y grows upwards; here y grows downwards as in the game, so the sides are
    /// named by where the field really is.
    /// </summary>
    public static Side SideOf(double depotX, double depotY, double x, double y)
    {
        double dx = x - depotX, dy = y - depotY;
        var belowMain = dy > dx;   // below the top-left to bottom-right diagonal
        var belowAnti = dy > -dx;  // below the bottom-left to top-right diagonal
        if (belowMain && belowAnti) return Side.Down;
        if (belowMain) return Side.Left;
        if (belowAnti) return Side.Right;
        return Side.Up;
    }

    /// <returns>
    /// The index of the waypoint field for field <paramref name="index"/>: a neighbour further from the
    /// depot along the field's side, the closest one if there are several; -1 when there is none.
    /// </returns>
    public static int Waypoint(double depotX, double depotY, IReadOnlyList<(double X, double Y)> fields, int index)
    {
        var (x, y) = fields[index];
        var side = SideOf(depotX, depotY, x, y);
        var best = -1;
        var bestDistance = NeighbourPixels;
        for (var i = 0; i < fields.Count; i++)
        {
            if (i == index) continue;

            var (mx, my) = fields[i];
            var distance = Math.Sqrt(((mx - x) * (mx - x)) + ((my - y) * (my - y)));
            if (distance >= bestDistance || !Beyond(side, x, y, mx, my)) continue;

            best = i;
            bestDistance = distance;
        }

        return best;
    }

    private static bool Beyond(Side side, double x, double y, double mx, double my) => side switch
    {
        Side.Down => my > y,
        Side.Up => my < y,
        Side.Right => mx > x,
        _ => mx < x,
    };
}
