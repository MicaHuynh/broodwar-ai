using BWAPI.NET;
using BWEM.NET;
using MicaptBot.Core;

namespace MicaptBot.Managers;

/// <summary>The base of one start position, as BWEM sees it.</summary>
public sealed record StartBase(
    int StartId,
    TilePosition Start,
    PixelBox Depot,
    Base Base,
    IReadOnlyList<PatchMetrics> Patches,
    bool IsOwn);

public static class StartBases
{
    /// <summary>Analyses the map; do this once per match. Start ids go clockwise from 12h.</summary>
    public static IReadOnlyList<StartBase> Read(Game game)
    {
        var map = new Map(game);
        map.Initialize();
        map.FindBasesForStartingLocations();

        var depotType = game.Self().GetRace().GetResourceDepot();
        var ownStart = game.Self().GetStartLocation();
        var result = new List<StartBase>();
        var startId = 0;

        var clockwise = game.GetStartLocations()
            .OrderBy(s => BaseGeometry.Angle(s.x - (game.MapWidth() / 2.0), s.y - (game.MapHeight() / 2.0)));
        foreach (var start in clockwise)
        {
            var found = map.Bases.FirstOrDefault(b => b.Starting && b.Location.x == start.x && b.Location.y == start.y);
            if (found == null)
            {
                Console.Error.WriteLine($"No BWEM base for start position {start.x},{start.y}");
                startId++;
                continue;
            }

            var depot = Box(depotType, start.ToPosition() + depotType.TileSize().ToPosition() / 2);
            var patches = PatchAnalysis.Analyze(depot, found.Minerals.Select(m => Input(m.Unit)).ToList());
            var isOwn = start.x == ownStart.x && start.y == ownStart.y;
            result.Add(new StartBase(startId, start, depot, found, patches, isOwn));
            startId++;
        }

        return result;
    }

    public static PixelBox Box(UnitType type, Position center) => PixelBox.Around(
        center.x, center.y,
        type.DimensionLeft(), type.DimensionUp(), type.DimensionRight(), type.DimensionDown());

    public static Position MineralCenter(IReadOnlyList<PatchMetrics> patches) => new(
        (patches.Min(p => p.Patch.Box.Left) + patches.Max(p => p.Patch.Box.Right)) / 2,
        (patches.Min(p => p.Patch.Box.Top) + patches.Max(p => p.Patch.Box.Bottom)) / 2);

    private static PatchInput Input(Unit mineral)
    {
        var type = mineral.GetInitialType();
        var tile = mineral.GetInitialTilePosition();
        return new PatchInput(
            mineral.GetID(), type.ToString(), tile.x, tile.y, mineral.GetInitialResources(),
            Box(type, mineral.GetInitialPosition()));
    }
}
