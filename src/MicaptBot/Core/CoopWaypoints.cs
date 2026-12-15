namespace MicaptBot.Core;

/// <summary>Where a field's workers head first: another field, a point on the ground, or neither.</summary>
/// <param name="ViaField">Index of the field to gather first, -1 for none.</param>
/// <param name="Point">Empty ground beyond the field to move to first.</param>
public readonly record struct CoopWaypoint(int ViaField, (int X, int Y)? Point);

/// <summary>
/// The waypoints of the cooperative pathfinding of Rooijackers and Winands (CIG 2017), in the two versions
/// the authors published, which differ (docs/decisions/0072): the pseudocode of the paper (Algorithms 6
/// and 7) and the source code released with it.
/// </summary>
public static class CoopWaypoints
{
    private const int PointOffset = 32;
    private const double PaperNeighbourPixels = 64; // between centres
    private const int CodeNeighbourPixels = 16; // between edges

    public static CoopWaypoint[] Paper(double depotX, double depotY, IReadOnlyList<PixelBox> fields)
    {
        var centers = fields.Select(f => ((double)f.CenterX, (double)f.CenterY)).ToList();
        var result = new CoopWaypoint[fields.Count];
        for (var i = 0; i < fields.Count; i++)
        {
            var via = MineralPath.Waypoint(depotX, depotY, centers, i);
            result[i] = new CoopWaypoint(via, via >= 0 ? null : PaperPoint(depotX, depotY, fields, i));
        }

        return result;
    }

    /// <summary>
    /// The released code handles only bases whose fields lie right of and below the depot; a base with its
    /// fields on the left or above is mirrored onto that case. A field is a waypoint only when exactly two
    /// nearer neighbours can share it.
    /// </summary>
    public static CoopWaypoint[] Code(double depotX, double depotY, IReadOnlyList<PixelBox> fields)
    {
        var via = new int[fields.Count];
        Array.Fill(via, -1);
        var flipX = fields.Average(f => f.CenterX) < depotX ? -1 : 1;
        var flipY = fields.Average(f => f.CenterY) < depotY ? -1 : 1;
        bool Below(int i) => (fields[i].CenterY - depotY) * flipY >= (fields[i].CenterX - depotX) * flipX;

        for (var i = 0; i < fields.Count; i++)
        {
            var below = Below(i);
            var nearer = Neighbours(fields, i).Where(k => via[k] < 0 && Below(k) == below
                && (below ? (fields[k].CenterY - fields[i].CenterY) * flipY < 0 : (fields[k].CenterX - fields[i].CenterX) * flipX < 0)).ToList();
            if (nearer.Count == 2) via[nearer[0]] = via[nearer[1]] = i;
        }

        var result = new CoopWaypoint[fields.Count];
        for (var i = 0; i < fields.Count; i++)
        {
            (int, int)? point = null;
            if (via[i] < 0 && Neighbours(fields, i).Count() == 1)
            {
                var side = Below(i) ? -PointOffset : PointOffset;
                point = (fields[i].CenterX + (side * flipX), fields[i].CenterY - (side * flipY));
            }

            result[i] = new CoopWaypoint(via[i], point);
        }

        return result;
    }

    private static IEnumerable<int> Neighbours(IReadOnlyList<PixelBox> fields, int index)
    {
        var a = fields[index];
        for (var k = 0; k < fields.Count; k++)
        {
            var b = fields[k];
            var gapX = Math.Max(b.Left - a.Right, a.Left - b.Right) - 1;
            var gapY = Math.Max(b.Top - a.Bottom, a.Top - b.Bottom) - 1;
            if (k != index && Math.Max(gapX, gapY) <= CodeNeighbourPixels) yield return k;
        }
    }

    // Algorithm 7: beyond the field and away from its only neighbour; none when two fields are close.
    private static (int X, int Y)? PaperPoint(double depotX, double depotY, IReadOnlyList<PixelBox> fields, int index)
    {
        int x = fields[index].CenterX, y = fields[index].CenterY;
        var side = MineralPath.SideOf(depotX, depotY, x, y);
        var adjacent = 0;
        var neighbourAhead = false; // below a field on the left or right, right of a field above or below
        for (var k = 0; k < fields.Count; k++)
        {
            int kx = fields[k].CenterX, ky = fields[k].CenterY;
            if (k == index || Math.Sqrt(Math.Pow(kx - x, 2) + Math.Pow(ky - y, 2)) >= PaperNeighbourPixels) continue;

            adjacent++;
            neighbourAhead |= side switch
            {
                MineralPath.Side.Left => y > ky,
                MineralPath.Side.Right => y < ky,
                _ => x < kx,
            };
        }

        if (adjacent > 1) return null;

        var across = neighbourAhead ? -PointOffset : PointOffset;
        return side switch
        {
            MineralPath.Side.Left => (x - PointOffset, y - across),
            MineralPath.Side.Right => (x + PointOffset, y + across),
            MineralPath.Side.Up => (x + across, y - PointOffset),
            _ => (x + across, y + PointOffset),
        };
    }
}
