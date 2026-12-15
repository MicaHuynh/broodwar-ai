using MicaptBot.Core;

namespace MicaptBot.Tests;

public class ExperimentConfigTests
{
    [Fact]
    public void CommentsAndExtraKeysAreAllowed()
    {
        var config = ExperimentConfig.Parse("""
            {
              // comment
              "experiment": "E0", "variant": "v", "map": "m.scx",
              "frames": 100, "workers": 9, "localSpeedMs": 0,
              "thresholds": { "h3": {} }
            }
            """);

        Assert.Equal(new ExperimentConfig("E0", "v", "m.scx", 100, 9, 0), config);
    }

    [Theory]
    [InlineData("a.scx", "a.scx", true)]
    [InlineData("a.scx", "b.scx", false)]
    [InlineData("lab-*.scx", "lab-10h.scx", true)]
    [InlineData("lab-*.scx", "other-10h.scx", false)]
    [InlineData("lab-*.scx", "lab-10h.scm", false)]
    public void MapMayContainOneWildcard(string pattern, string fileName, bool expected)
    {
        var config = new ExperimentConfig("E0", "v", pattern, 100, 9, 0);

        Assert.Equal(expected, config.AllowsMap(fileName));
    }

    [Theory]
    [InlineData("""{"variant":"v","map":"m","frames":100,"workers":9}""")]
    [InlineData("""{"experiment":"E0","variant":"v","map":"m","frames":0,"workers":9}""")]
    [InlineData("""{"experiment":"E0","variant":"v","map":"m","frames":100,"workers":0}""")]
    public void IncompleteSettingsAreRejected(string json)
    {
        Assert.Throws<FormatException>(() => ExperimentConfig.Parse(json));
    }

    [Fact]
    public void MineralPathByRankIsRead()
    {
        var config = ExperimentConfig.Parse("""
            {"experiment":"E0","variant":"v","map":"m","frames":100,"workers":9,
             "mineralPathByRank":{"8":{"via":2,"pixels":96}}}
            """);

        Assert.Equal(new PathStep(2, 96), config.MineralPathByRank![8]);
    }

    [Theory]
    [InlineData("\"mineralPathByRank\":{\"8\":{\"via\":0,\"pixels\":96}}")]
    [InlineData("\"mineralPathByRank\":{\"8\":{\"via\":2,\"pixels\":0}}")]
    [InlineData("\"mineralPathPixels\":40,\"mineralPathByRank\":{\"8\":{\"via\":2,\"pixels\":96}}")]
    public void BadMineralPathByRankIsRejected(string setting)
    {
        Assert.Throws<FormatException>(() => ExperimentConfig.Parse(
            "{\"experiment\":\"E0\",\"variant\":\"v\",\"map\":\"m\",\"frames\":100,\"workers\":9," + setting + "}"));
    }
}
