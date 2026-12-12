using System.Text.Json;

namespace MicaptBot.Core;

/// <summary>Settings of one experiment variant, read from experiments/&lt;name&gt;.json.</summary>
public sealed record ExperimentConfig(
    string Experiment,
    string Variant,
    string Map,
    int Frames,
    int Workers,
    int LocalSpeedMs,
    string? EnemyRace = null) // a late attacker keeps the measurement clean
{
    private static readonly JsonSerializerOptions Options = new()
    {
        PropertyNameCaseInsensitive = true,
        ReadCommentHandling = JsonCommentHandling.Skip,
    };

    public static ExperimentConfig Parse(string json)
    {
        var config = JsonSerializer.Deserialize<ExperimentConfig>(json, Options)
            ?? throw new FormatException("Empty experiment file");

        if (string.IsNullOrEmpty(config.Experiment) || string.IsNullOrEmpty(config.Variant) || string.IsNullOrEmpty(config.Map))
            throw new FormatException("experiment, variant and map are required");
        if (config.Frames <= 0 || config.Workers <= 0 || config.LocalSpeedMs < 0)
            throw new FormatException("frames and workers must be positive, localSpeedMs not negative");

        return config;
    }
}
