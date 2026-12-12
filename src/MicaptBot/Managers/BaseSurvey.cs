using BWAPI.NET;
using MicaptBot.Core;
using MicaptBot.Logging;

namespace MicaptBot.Managers;

/// <summary>
/// Milestone 2, step 2: describes the base of every start position (bases.csv, patches.csv),
/// numbers the mineral fields on screen and builds one worker to see where it appears.
/// </summary>
public sealed class BaseSurvey
{
    // Middle of the part of the 640x480 screen that the control panel does not cover.
    private const int ViewCenterX = 320;
    private const int ViewCenterY = 160;

    // Far enough from the depot that no idle worker can block the spawn point.
    private const int ClearDistance = 8 * 32;

    private readonly RunLog _log;
    private readonly SurveyCsv _csv;
    private readonly List<BaseRow> _bases = new();
    private readonly List<(Position At, string Text)> _labels = new();
    private readonly HashSet<int> _initialWorkers = new();
    private bool _trainingStarted;
    private bool _basesWritten;
    private Position? _camera;
    private Position? _waitingSpot;
    private bool _workersSentAway;

    public BaseSurvey(Game game, RunLog log)
    {
        _log = log;
        _csv = new SurveyCsv(game.MapFileName(), game.MapHash(), log.RunId);

        foreach (var unit in game.Self().GetUnits())
        {
            if (unit.GetUnitType().IsWorker()) _initialWorkers.Add(unit.GetID());
        }

        Survey(game);
    }

    public void OnFrame(Game game)
    {
        foreach (var label in _labels) game.DrawTextMap(label.At, label.Text);
        if (_basesWritten) return;

        // Held until the survey is done, so every own mineral field is in the screenshot.
        if (_camera is { } camera) game.SetScreenPosition(camera.x, camera.y);

        // A new worker appears elsewhere when its usual spot is taken.
        if (!_workersSentAway) SendWorkersAway(game.Self());
        if (!_trainingStarted) _trainingStarted = TrainWorker(game.Self());

        foreach (var unit in game.Self().GetUnits())
        {
            if (!unit.GetUnitType().IsWorker() || !unit.IsCompleted() || _initialWorkers.Contains(unit.GetID())) continue;

            var position = unit.GetPosition();
            WriteBases((position.x, position.y));
            Console.WriteLine("Survey complete. Take the screenshot, then quit the match.");
            return;
        }
    }

    /// <summary>Keeps the base rows even when the match ends before the worker appears.</summary>
    public void Finish()
    {
        if (!_basesWritten) WriteBases(spawn: null);
    }

    /// <summary>The bases.csv data of one start position, without the spawn point.</summary>
    public static BaseRow DescribeBase(Game game, StartBase start)
    {
        var mapCenter = new Position(game.MapWidth() * 16, game.MapHeight() * 16);
        var depot = start.Depot;
        var patches = start.Patches;
        var clock = BaseGeometry.Clock(BaseGeometry.Angle(depot.CenterX - mapCenter.x, depot.CenterY - mapCenter.y));
        var side = patches.Count == 0
            ? ""
            : BaseGeometry.Side(BaseGeometry.Angle(
                patches.Average(p => p.Patch.Box.CenterX) - depot.CenterX,
                patches.Average(p => p.Patch.Box.CenterY) - depot.CenterY));

        (int, int, int)? gas = null;
        if (start.Base.Geysers.Count > 0)
        {
            var geyser = start.Base.Geysers[0].Unit;
            var tile = geyser.GetInitialTilePosition();
            var box = StartBases.Box(geyser.GetInitialType(), geyser.GetInitialPosition());
            gas = (tile.x, tile.y, BaseGeometry.EdgeDistance(depot, box));
        }

        return new BaseRow(
            start.StartId, clock, start.Start.x, start.Start.y, depot.CenterX, depot.CenterY, side,
            patches.Count, start.Base.Geysers.Count, Spawn: null, gas, start.IsOwn);
    }

    private void Survey(Game game)
    {
        var patchRows = new List<string>();

        foreach (var start in StartBases.Read(game))
        {
            var row = DescribeBase(game, start);
            _bases.Add(row);
            patchRows.AddRange(start.Patches.Select(p => _csv.Patch(row, p)));
            _labels.AddRange(start.Patches.Select(p =>
                (new Position(p.Patch.Box.CenterX, p.Patch.Box.CenterY), p.DistanceRank.ToString())));
            if (start.IsOwn) PrepareOwnBase(game, start);
        }

        _log.WriteCsv("patches.csv", SurveyCsv.PatchesHeader, patchRows);
    }

    private void PrepareOwnBase(Game game, StartBase own)
    {
        CheckDistances(game, own);
        if (own.Patches.Count == 0) return;

        var minerals = StartBases.MineralCenter(own.Patches);
        _camera = new Position(Math.Max(minerals.x - ViewCenterX, 0), Math.Max(minerals.y - ViewCenterY, 0));
        _waitingSpot = BaseGeometry.Opposite(
            new Position(own.Depot.CenterX, own.Depot.CenterY), minerals, ClearDistance);
    }

    private void SendWorkersAway(Player self)
    {
        if (_waitingSpot is not { } spot) return;

        foreach (var unit in self.GetUnits())
        {
            if (_initialWorkers.Contains(unit.GetID())) unit.Move(spot);
        }

        _workersSentAway = true;
    }

    // Compares our own distance with the game's, which needs a real depot unit.
    private void CheckDistances(Game game, StartBase own)
    {
        var depotType = game.Self().GetRace().GetResourceDepot();
        var depot = game.Self().GetUnits().FirstOrDefault(u => u.GetUnitType() == depotType);
        if (depot == null) return;

        var mismatches = 0;
        foreach (var mineral in own.Base.Minerals)
        {
            var computed = own.Patches.First(p => p.Patch.Id == mineral.Unit.GetID()).EdgeDistance;
            var actual = depot.GetDistance(mineral.Unit);
            if (computed == actual) continue;

            mismatches++;
            Console.WriteLine($"Distance mismatch for patch {mineral.Unit.GetID()}: computed {computed}, game {actual}");
        }

        _log.AddRunLines($"distance_checked={own.Base.Minerals.Count}", $"distance_mismatches={mismatches}");
    }

    private void WriteBases((int X, int Y)? spawn)
    {
        _basesWritten = true;
        _log.WriteCsv("bases.csv", SurveyCsv.BasesHeader,
            _bases.Select(row => _csv.Base(row.IsOwnStart ? row with { Spawn = spawn } : row)));
    }

    private static bool TrainWorker(Player self)
    {
        var depotType = self.GetRace().GetResourceDepot();
        foreach (var unit in self.GetUnits())
        {
            if (unit.GetUnitType() == depotType) return unit.Train(self.GetRace().GetWorker());
        }

        return false;
    }
}
