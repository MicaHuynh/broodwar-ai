using System.Diagnostics;
using BWAPI.NET;
using MicaptBot.Logging;
using MicaptBot.Managers;

namespace MicaptBot;

/// <summary>The only place that receives BWAPI events; managers are called from here.</summary>
public sealed class Bot : DefaultBWListener
{
    private const int LocalSpeedMs = 20; // 0 = as fast as possible, 42 = Fastest
    private const int FlushIntervalFrames = 240;

    private readonly BotOptions _options;
    private BWClient _client = null!;
    private Game _game = null!;
    private RunLog? _log;
    private WorkerRecorder? _recorder;
    private BaseSurvey? _survey;
    private IExperiment? _experiment;
    private FrameTimer _timer = new();
    private int _finishedRuns;
    private bool _enemySeen;

    public Bot(BotOptions options) => _options = options;

    public void Run()
    {
        // Keep buffered data when the bot is stopped with Ctrl+C.
        Console.CancelKeyPress += (_, _) => _log?.Flush();
        AppDomain.CurrentDomain.ProcessExit += (_, _) => _log?.Flush();

        _client = new BWClient(this);
        _client.StartGame(); // blocks until a match starts
    }

    public override void OnStart()
    {
        _game = _client.Game;
        _game.SetLocalSpeed(_options.Experiment?.LocalSpeedMs ?? LocalSpeedMs);
        _game.EnableFlag(Flag.UserInput); // keep mouse input available while debugging

        _log?.Dispose();
        _log = null;
        _recorder = null;
        _survey = null;
        _experiment = null;
        _enemySeen = false;
        _timer = new FrameTimer();

        if (_options.Experiment is { } settings && !settings.AllowsMap(_game.MapFileName()))
        {
            Console.Error.WriteLine($"Experiment needs map {settings.Map}, but {_game.MapFileName()} is loaded.");
            return;
        }

        var expectedEnemy = _options.Experiment?.EnemyRace;
        var enemy = _game.Enemy()?.GetRace().ToString();
        if (expectedEnemy != null && expectedEnemy != enemy)
        {
            Console.Error.WriteLine($"Experiment needs a {expectedEnemy} opponent, but it is {enemy ?? "missing"}.");
            return;
        }

        _log = new RunLog(DescribeRun());
        if (_options.Experiment is { Stall: { } stall } test) _experiment = new StallExperiment(_game, _log, test, stall);
        else if (_options.Experiment is { } config) _experiment = new MiningExperiment(_game, _log, config);
        else if (_options.Survey) _survey = new BaseSurvey(_game, _log);
        else _recorder = new WorkerRecorder(_log, _options.Debug);
        Console.WriteLine($"Match started: {_game.MapFileName()}, logging to {_log.Folder}");
    }

    public override void OnFrame()
    {
        var started = Stopwatch.GetTimestamp();
        var frame = _game.GetFrameCount();
        try
        {
            _recorder?.OnFrame(_game);
            _survey?.OnFrame(_game);
            _experiment?.OnFrame(_game);
            if (_options.Debug) _game.DrawTextScreen(10, 10, $"MicaptBot | frame {frame}");
            if (frame % FlushIntervalFrames == 0) _log?.Flush();
        }
        catch (Exception ex)
        {
            // An error in one frame must not stop the bot.
            Console.Error.WriteLine($"[frame {frame}] {ex}");
        }

        _timer.Record(frame, Stopwatch.GetElapsedTime(started).TotalMilliseconds);
    }

    // An enemy near our base spoils a measurement, so run.txt records that it happened.
    public override void OnUnitShow(Unit unit)
    {
        if (_log == null || _enemySeen || !unit.GetPlayer().IsEnemy(_game.Self())) return;

        _enemySeen = true;
        _experiment?.EnemySeen(_game.GetFrameCount());
        _log.AddRunLines($"enemy_seen_frame={_game.GetFrameCount()}", $"enemy_seen_type={unit.GetUnitType()}");
    }

    public override void OnUnitDestroy(Unit unit)
    {
        if (_log != null && unit.GetPlayer().GetID() == _game.Self().GetID())
            _log.AddRunLines($"lost_unit={unit.GetUnitType()} frame={_game.GetFrameCount()}");
        _recorder?.Forget(unit.GetID());
        _experiment?.Forget(unit.GetID());
    }

    public override void OnEnd(bool isWinner)
    {
        if (_log == null) return;

        if (_recorder != null)
            Console.WriteLine($"Match ended at frame {_game.GetFrameCount()}. Orders seen: {string.Join(", ", _recorder.SeenOrders)}");
        _survey?.Finish();
        _experiment?.EndEarly(_game);
        _log.AddRunLines($"winner={(isWinner ? 1 : 0)}");
        _log.Finish(_game.GetFrameCount(), _timer);
        _log.Dispose();
        _log = null;

        if (_experiment == null || ++_finishedRuns < _options.Runs) return;

        Console.WriteLine($"Finished {_finishedRuns} run(s). Exiting.");
        Environment.Exit(0);
    }

    private RunInfo DescribeRun()
    {
        var self = _game.Self();
        var workers = 0;
        foreach (var unit in self.GetUnits())
        {
            if (unit.GetUnitType().IsWorker()) workers++;
        }

        var config = _options.Experiment;
        return new RunInfo(
            _game.MapFileName(),
            _game.MapHash(),
            self.GetRace().ToString(),
            self.GetStartLocation().ToString() ?? "",
            Experiment: config?.Experiment ?? (_options.Survey ? "base-survey" : "order-recording"),
            Variant: config?.Variant ?? "default",
            config?.Workers ?? workers);
    }
}
