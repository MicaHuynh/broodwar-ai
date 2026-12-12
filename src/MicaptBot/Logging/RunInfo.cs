namespace MicaptBot.Logging;

/// <summary>Facts about one run that are known when the match starts.</summary>
public sealed record RunInfo(
    string Map,
    string MapHash,
    string Race,
    string StartLocation,
    string Experiment,
    string Variant,
    int Workers);
