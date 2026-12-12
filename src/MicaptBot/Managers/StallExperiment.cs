using BWAPI.NET;
using MicaptBot.Core;
using MicaptBot.Logging;

namespace MicaptBot.Managers;

/// <summary>
/// One probe repeats short trials: it walks to a spot so that it ends up facing a chosen way,
/// rests, and is ordered to move at an angle from that facing. track.csv records what it does.
/// </summary>
public sealed class StallExperiment : IExperiment
{
    private const int ArrivedFrames = 8;
    private const int WalkTimeoutFrames = 400;
    private const int ProbeHalfWidth = 11;

    private enum Step
    {
        Approach,
        Start,
        Rest,
        Observe,
    }

    private readonly ExperimentConfig _config;
    private readonly StallSettings _settings;
    private readonly RunLog _log;
    private readonly StartBase _base;
    private readonly List<StallTrial> _trials;
    private readonly string _mapHash;
    private readonly string _race;
    private readonly string _enemyRace;
    private readonly string _startClock;

    private int? _probeId;
    private Step _step = Step.Approach;
    private int _current;
    private int _stepFrame = -1;
    private int _stillFrames;
    private int _commands;
    private int? _enemySeenFrame;
    private bool _finished;

    public StallExperiment(Game game, RunLog log, ExperimentConfig config, StallSettings settings)
    {
        _config = config;
        _settings = settings;
        _log = log;
        _mapHash = game.MapHash();
        _race = game.Self().GetRace().ToString();
        _enemyRace = game.Enemy()?.GetRace().ToString() ?? "";
        _base = StartBases.Read(game).FirstOrDefault(b => b.IsOwn)
            ?? throw new InvalidOperationException("No base found at our start position");
        _startClock = BaseSurvey.DescribeBase(game, _base).Clock;
        _trials = StallPlan.Build(settings, Spots(game));
    }

    public void OnFrame(Game game)
    {
        if (_finished) return;

        var frame = game.GetFrameCount();
        var probe = Probe(game);
        if (probe != null && _current < _trials.Count) Advance(probe, frame);
        if (_current < _trials.Count && frame < _config.Frames) return;

        Finish(frame, game.Self().GatheredMinerals(), complete: _current >= _trials.Count);
        game.LeaveGame();
    }

    public void EnemySeen(int frame) => _enemySeenFrame ??= frame;

    public void Forget(int unitId)
    {
        if (_probeId == unitId) _probeId = null;
    }

    public void EndEarly(Game game)
    {
        if (!_finished) Finish(game.GetFrameCount(), game.Self().GatheredMinerals(), complete: false);
    }

    // The nearest mineral field and the Nexus side facing it, at the same height, plus open ground.
    private List<StallSpot> Spots(Game game)
    {
        var depot = _base.Depot;
        var patch = _base.Patches[0].Patch.Box;
        var open = new StallSpot("open", depot.CenterX - 148, depot.CenterY - 224, 180);
        var mineralSide = patch.CenterX > depot.CenterX ? 1 : -1;
        var nexusX = mineralSide > 0 ? depot.Right + 1 + ProbeHalfWidth : depot.Left - 1 - ProbeHalfWidth;
        var patchX = mineralSide > 0 ? patch.Left - 1 - ProbeHalfWidth : patch.Right + 1 + ProbeHalfWidth;

        if (!game.IsWalkable(open.X / 8, open.Y / 8))
            _log.AddRunLines($"warning=open spot {open.X},{open.Y} is not walkable");

        return new List<StallSpot>
        {
            open,
            new("nexus", nexusX, patch.CenterY, mineralSide > 0 ? 180 : 0),
            new("mineral", patchX, patch.CenterY, mineralSide > 0 ? 0 : 180),
        };
    }

    // The first worker does the trials; the others are sent out of the way once.
    private Unit? Probe(Game game)
    {
        Unit? probe = null;
        var first = _probeId == null;
        foreach (var unit in game.Self().GetUnits())
        {
            if (!unit.GetUnitType().IsWorker()) continue;

            if (_probeId == null) _probeId = unit.GetID();
            if (unit.GetID() == _probeId) probe = unit;
            else if (first) unit.Move(new Position(_base.Depot.CenterX - 248, _base.Depot.CenterY + 136));
        }

        return probe;
    }

    private void Advance(Unit probe, int frame)
    {
        var trial = _trials[_current];
        var snapshot = UnitSnapshots.Of(probe);
        var motion = UnitSnapshots.Motion(probe);
        _log.AddRow("track.csv", TrackCsv.Header, TrackCsv.Row(_log.RunId, frame, -1, snapshot, motion));

        switch (_step)
        {
            case Step.Approach:
                Walk(probe, frame, trial.ApproachX, trial.ApproachY, Step.Start);
                break;
            case Step.Start:
                Walk(probe, frame, trial.StartX, trial.StartY, Step.Rest);
                break;
            case Step.Rest:
                if (frame - _stepFrame < _settings.RestFrames) break;
                if (!probe.Move(new Position(trial.TargetX, trial.TargetY))) break;

                _commands++;
                _log.AddRow("trials.csv", TrialCsv.Header, TrialCsv.Row(_log.RunId, trial, frame, snapshot, motion));
                Next(Step.Observe, frame);
                break;
            case Step.Observe:
                if (frame - _stepFrame < _settings.ObserveFrames) break;

                _current++;
                Next(Step.Approach, -1);
                break;
        }
    }

    // Orders the move once, then waits until the probe has been standing still for a while.
    private void Walk(Unit probe, int frame, int x, int y, Step after)
    {
        if (_stepFrame < 0)
        {
            if (!probe.Move(new Position(x, y))) return;

            _commands++;
            _stepFrame = frame;
            _stillFrames = 0;
            return;
        }

        var still = probe.GetVelocityX() == 0 && probe.GetVelocityY() == 0 && !probe.IsMoving();
        _stillFrames = still ? _stillFrames + 1 : 0;

        if (_stillFrames >= ArrivedFrames || frame - _stepFrame >= WalkTimeoutFrames)
            Next(after, after == Step.Rest ? frame : -1);
    }

    private void Next(Step step, int frame)
    {
        _step = step;
        _stepFrame = frame;
    }

    private void Finish(int frame, int gathered, bool complete)
    {
        _finished = true;
        var summary = new RunSummary(
            _log.RunId, _config.Experiment, _config.Variant, _mapHash, _base.StartId, _race,
            _config.Workers, frame, complete, null, null, gathered, null, null,
            0, _commands, _log.BotVersion, _log.GitDirty, _enemyRace, _enemySeenFrame, _startClock);

        _log.AddRow("runs.csv", RunSummary.Header, summary.Row());
        _log.Flush();
        Console.WriteLine($"{_config.Experiment}/{_config.Variant}: {_current}/{_trials.Count} trials at frame {frame}");
    }
}
