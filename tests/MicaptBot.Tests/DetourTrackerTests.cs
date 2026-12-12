using MicaptBot.Core;

namespace MicaptBot.Tests;

public sealed class DetourTrackerTests
{
    [Theory]
    [InlineData(101, 200, 110, false)] // 1 pixel
    [InlineData(102, 200, 110, true)]
    [InlineData(100, 200, 148, true)] // not moved, but too long
    public void ShouldResume_WhenFarEnoughOrLate(int x, int y, int frame, bool expected)
    {
        var tracker = new DetourTracker();
        tracker.Start(1, 100, 200, 100);

        Assert.Equal(expected, tracker.ShouldResume(1, x, y, frame, resumePixels: 2));
    }

    [Fact]
    public void Finish_EndsTheDetour()
    {
        var tracker = new DetourTracker();
        tracker.Start(1, 0, 0, 0);

        tracker.Finish(1);

        Assert.False(tracker.IsOnDetour(1));
        Assert.False(tracker.ShouldResume(1, 50, 50, 500, 2));
    }
}
