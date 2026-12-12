using BWAPI.NET;
using MicaptBot.Core;
using MicaptBot.Managers;

namespace MicaptBot;

/// <summary>The only place that receives BWAPI events; managers are called from here.</summary>
public sealed class Bot : DefaultBWListener
{
    private BWClient _client = null!;
    private Game _game = null!;
    private RunLog? _log;
    private WorkerRecorder? _workers;

    public void Run()
    {
        _client = new BWClient(this);
        _client.StartGame(); // blocks until a match starts
    }

    public override void OnStart()
    {
        _game = _client.Game;
        _game.SetLocalSpeed(20);          // ms per frame: 0 = as fast as possible, 42 = Fastest
        _game.EnableFlag(Flag.UserInput); // keep mouse input available while debugging

        _log?.Dispose();
        _log = new RunLog(
            _game.MapFileName(),
            _game.MapHash(),
            _game.Self().GetRace().ToString(),
            _game.Self().GetStartLocation().ToString() ?? "");
        _workers = new WorkerRecorder(_log);
        Console.WriteLine($"Match started: {_game.MapFileName()}, logging to {_log.Directory}");
    }

    public override void OnFrame()
    {
        try
        {
            _workers?.OnFrame(_game);
            _game.DrawTextScreen(10, 10, $"MicaptBot | frame {_game.GetFrameCount()}");
        }
        catch (Exception ex)
        {
            // An error in one frame must not stop the bot.
            Console.Error.WriteLine($"[frame {_game.GetFrameCount()}] {ex}");
        }
    }

    public override void OnEnd(bool isWinner)
    {
        if (_workers != null)
            Console.WriteLine($"Match ended at frame {_game.GetFrameCount()}. Orders seen: {string.Join(", ", _workers.SeenOrders)}");
        _log?.Dispose();
        _log = null;
        _workers = null;
    }
}
