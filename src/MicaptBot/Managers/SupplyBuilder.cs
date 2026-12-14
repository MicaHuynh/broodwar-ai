using BWAPI.NET;
using MicaptBot.Core;

namespace MicaptBot.Managers;

/// <summary>
/// Takes one worker off the minerals to build the single supply building of a build-up run
/// (docs/decisions/0056) and gives it back when the building is finished.
/// </summary>
public sealed class SupplyBuilder
{
    private const int CommandCooldownFrames = 8;
    private const int SupplyCost = 100;

    private readonly SupplySettings _settings;
    private readonly UnitType _type;
    private readonly TilePosition _tile;
    private readonly Position _spot;
    private readonly List<int> _ids = new();
    private int _builderId = -1;
    private int _lastCommandFrame = -CommandCooldownFrames;
    private bool _placed;
    private bool _released;

    public SupplyBuilder(Game game, SupplySettings settings, TilePosition depotTile)
    {
        _settings = settings;
        _type = game.Self().GetRace().GetSupplyProvider();
        _tile = new TilePosition(depotTile.x + settings.OffsetX, depotTile.y + settings.OffsetY);
        _spot = new Position(_tile.x * 32 + (_type.TileWidth() * 16), _tile.y * 32 + (_type.TileHeight() * 16));
        if (!game.CanBuildHere(_tile, _type))
            Console.Error.WriteLine($"Supply: {_type} cannot be built at tile {_tile.x},{_tile.y}");
    }

    public int Cost => SupplyCost;

    /// <summary>True from the builder's pick until the building is placed: its price is spoken for.</summary>
    public bool Pending => _builderId >= 0 && !_placed;

    /// <summary>True while the worker belongs to the build, not to mining.</summary>
    public bool Holds(int workerId) => workerId == _builderId && !_released;

    /// <returns>"supply_pick", "supply_command", "supply_placed" or "supply_released" when that happened now, else null.</returns>
    public string? Step(Game game, int frame, IReadOnlyList<Unit> completedWorkers, out Unit? builder)
    {
        builder = null;
        if (_released) return null;

        if (_builderId < 0)
        {
            _ids.Clear();
            for (var i = 0; i < completedWorkers.Count; i++) _ids.Add(completedWorkers[i].GetID());
            _builderId = SupplyPlan.PickBuilder(_ids, _settings.AtWorkers);
            if (_builderId < 0) return null;

            builder = Find(completedWorkers);
            return "supply_pick";
        }

        builder = Find(completedWorkers);
        if (builder == null) return null;

        if (!_placed)
        {
            if (Started(game))
            {
                _placed = true;
                return "supply_placed";
            }

            return Command(game, frame, builder) ? "supply_command" : null;
        }

        if (builder.IsConstructing()) return null;

        _released = true;
        return "supply_released";
    }

    private bool Command(Game game, int frame, Unit builder)
    {
        if (frame - _lastCommandFrame < CommandCooldownFrames) return false;

        var order = builder.GetOrder();
        bool sent;
        if (game.Self().Minerals() >= SupplyCost)
        {
            if (order == Order.PlaceBuilding) return false;
            sent = builder.Build(_type, _tile);
        }
        else
        {
            if (order == Order.Move && builder.GetTargetPosition() == _spot) return false;
            sent = builder.Move(_spot);
        }

        if (sent) _lastCommandFrame = frame;
        return sent;
    }

    private bool Started(Game game)
    {
        foreach (var unit in game.Self().GetUnits())
            if (unit.GetUnitType() == _type) return true;
        return false;
    }

    private Unit? Find(IReadOnlyList<Unit> workers)
    {
        for (var i = 0; i < workers.Count; i++)
            if (workers[i].GetID() == _builderId) return workers[i];
        return null;
    }
}
