using BWAPI.NET;

namespace MicaptBot;

/// <summary>Nơi duy nhất nhận sự kiện BWAPI; các manager sẽ được gọi từ đây.</summary>
public sealed class Bot : DefaultBWListener
{
    private BWClient _client = null!;
    private Game _game = null!;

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
        _game.SendText("gl hf");
        Console.WriteLine($"Đã vào trận: {_game.MapFileName()}");
    }

    public override void OnEnd(bool isWinner)
    {
        Console.WriteLine($"Hết trận ở frame {_game.GetFrameCount()}: {(isWinner ? "thắng" : "thua")}");
    }

    public override void OnFrame()
    {
        try
        {
            _game.DrawTextScreen(10, 10, $"MicaptBot | frame {_game.GetFrameCount()}");
        }
        catch (Exception ex)
        {
            // Lỗi trong một frame không được làm bot dừng.
            Console.Error.WriteLine($"[frame {_game.GetFrameCount()}] {ex}");
        }
    }
}
