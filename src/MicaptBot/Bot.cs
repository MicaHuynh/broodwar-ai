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

    private readonly bool _debug;
    private BWClient _client = null!;
    private Game _game = null!;
    private RunLog? _log;
    private WorkerRecorder? _workers;
    private FrameTimer _timer = new();

    public Bot(bool debug) => _debug = debug;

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
        _game.SetLocalSpeed(LocalSpeedMs);
        _game.EnableFlag(Flag.UserInput); // keep mouse input available while debugging

        _log?.Dispose();
        _log = new RunLog(DescribeRun());
        _workers = new WorkerRecorder(_log, _debug);
        _timer = new FrameTimer();
        Console.WriteLine($"Match started: {_game.MapFileName()}, logging to {_log.Folder}");
    }

    public override void OnFrame()
    {
        var started = Stopwatch.GetTimestamp();
        var frame = _game.GetFrameCount();
        try
        {
            _workers?.OnFrame(_game);
            if (_debug) _game.DrawTextScreen(10, 10, $"MicaptBot | frame {frame}");
            if (frame % FlushIntervalFrames == 0) _log?.Flush();
        }
        catch (Exception ex)
        {
            // An error in one frame must not stop the bot.
            Console.Error.WriteLine($"[frame {frame}] {ex}");
        }

        _timer.Record(frame, Stopwatch.GetElapsedTime(started).TotalMilliseconds);
    }

    public override void OnUnitDestroy(Unit unit) => _workers?.Forget(unit.GetID());

    public override void OnEnd(bool isWinner)
    {
        if (_workers != null)
            Console.WriteLine($"Match ended at frame {_game.GetFrameCount()}. Orders seen: {string.Join(", ", _workers.SeenOrders)}");
        _log?.Finish(_game.GetFrameCount(), _timer);
        _log?.Dispose();
        _log = null;
        _workers = null;
    }

    private RunInfo DescribeRun()
    {
        var self = _game.Self();
        var workers = 0;
        foreach (var unit in self.GetUnits())
        {
            if (unit.GetUnitType().IsWorker()) workers++;
        }

        return new RunInfo(
            _game.MapFileName(),
            _game.MapHash(),
            self.GetRace().ToString(),
            self.GetStartLocation().ToString() ?? "",
            Experiment: "order-recording",
            Variant: "default",
            workers);
    }
}
