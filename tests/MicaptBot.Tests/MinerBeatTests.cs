using MicaptBot.Core;
using Xunit;

namespace MicaptBot.Tests;

public sealed class MinerBeatTests
{
    [Theory]
    [InlineData(157, 157)]
    [InlineData(156, 7)]
    [InlineData(306, 157)]
    [InlineData(307, 307)]
    public void LastReset_FindsTheFrameSevenModulo150(int frame, int expected)
    {
        Assert.Equal(expected, MinerBeat.LastReset(frame));
    }

    [Fact]
    public void PredictEnd_GivesAnUndisturbedStint82Frames()
    {
        // Starts at 160, the timer reads 75 at 161 and 0 at 236: the beat after 235 is 160 + 81.
        var beat = new MinerBeat();
        Assert.Equal(241, beat.PredictEnd(1, start: 160, timerZero: 236));
    }

    [Fact]
    public void PredictEnd_WaitsToLearnTheOffsetAfterAReset()
    {
        var beat = new MinerBeat();
        Assert.Null(beat.PredictEnd(1, start: 100, timerZero: 176));
    }

    [Fact]
    public void PredictEnd_UsesTheLearnedOffsetAfterAReset()
    {
        var beat = new MinerBeat();
        // A stint from 100 crosses the reset at 157 and ends at 177: offset (177 - 157) mod 9 = 2.
        beat.Learn(1, start: 100, end: 177, timerZero: 176);
        // Next one crosses 307: beats at 309, 318, ... The first at or after 314 is 318.
        Assert.Equal(318, beat.PredictEnd(1, start: 240, timerZero: 315));
    }

    [Fact]
    public void Learn_IgnoresAStintWithoutAReset()
    {
        var beat = new MinerBeat();
        beat.Learn(1, start: 160, end: 241, timerZero: 236);
        Assert.Null(beat.PredictEnd(1, start: 100, timerZero: 176));
    }
}
