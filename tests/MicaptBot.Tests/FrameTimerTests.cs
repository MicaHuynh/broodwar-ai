using MicaptBot.Logging;

namespace MicaptBot.Tests;

public class FrameTimerTests
{
    [Fact]
    public void KeepsSlowestFrameAndCountsSlowOnes()
    {
        var timer = new FrameTimer();

        timer.Record(1, 3);
        timer.Record(2, 80);
        timer.Record(3, FrameTimer.SlowFrameMs);
        timer.Record(4, 60);

        Assert.Equal(80, timer.SlowestMs);
        Assert.Equal(2, timer.SlowestFrame);
        Assert.Equal(2, timer.SlowFrames);
    }
}
