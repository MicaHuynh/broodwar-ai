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
    public void Settings_DetourOnlyTheListedFields()
    {
        var settings = ExperimentConfig.Parse("""
            { "experiment": "S4", "variant": "v", "map": "m", "frames": 1, "workers": 1, "localSpeedMs": 0,
              "detour": { "viaByRank": { "5": 7 } } }
            """).Detour!;

        Assert.True(settings.AppliesTo(5));
        Assert.Equal(7, settings.ViaFor(5));
        Assert.False(settings.AppliesTo(2));
    }

    [Theory]
    [InlineData(102, false)]
    [InlineData(103, true)]
    public void ShouldResume_AfterTheGivenFramesEvenWithoutMoving(int frame, bool expected)
    {
        var tracker = new DetourTracker();
        tracker.Start(1, 100, 200, 100);

        Assert.Equal(expected, tracker.ShouldResume(1, 100, 200, frame, resumePixels: 2, resumeFrames: 3));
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
