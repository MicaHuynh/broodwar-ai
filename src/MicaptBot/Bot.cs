using BWAPI.NET;
using MicaptBot.Core;
using MicaptBot.Managers;

namespace MicaptBot;

/// <summary>Nơi duy nhất nhận sự kiện BWAPI; các manager được gọi từ đây.</summary>
public sealed class Bot : DefaultBWListener
{
    private BWClient _client = null!;
    private Game _game = null!;
    private RunLog? _log;
    private WorkerRecorder? _workers;

    public void Run()
    {
        _client = new BWClient(this);
        _client.StartGame(); // chờ tới khi game vào trận
    }

    public override void OnStart()
    {
        _game = _client.Game;
        _game.SetLocalSpeed(20);          // ms mỗi frame: 0 = nhanh nhất, 42 = Fastest
        _game.EnableFlag(Flag.UserInput); // vẫn click chuột được khi debug

        _log?.Dispose();
        _log = new RunLog(
            _game.MapFileName(),
            _game.MapHash(),
            _game.Self().GetRace().ToString(),
            _game.Self().GetStartLocation().ToString() ?? "");
        _workers = new WorkerRecorder(_log);
        Console.WriteLine($"Đã vào trận: {_game.MapFileName()}, ghi vào {_log.Directory}");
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
            // Lỗi trong một frame không được làm bot dừng.
            Console.Error.WriteLine($"[frame {_game.GetFrameCount()}] {ex}");
        }
    }

    public override void OnEnd(bool isWinner)
    {
        if (_workers != null)
            Console.WriteLine($"Hết trận ở frame {_game.GetFrameCount()}. Order đã thấy: {string.Join(", ", _workers.SeenOrders)}");
        _log?.Dispose();
        _log = null;
        _workers = null;
    }
}
