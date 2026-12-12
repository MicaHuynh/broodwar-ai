using System.Globalization;

namespace MicaptBot.Core;

/// <summary>The single row of runs.csv. Frame and gathered fields stay empty when never reached.</summary>
public sealed record RunSummary(
    string RunId,
    string Experiment,
    string Variant,
    string MapHash,
    int StartId,
    string Race,
    int Workers,
    int Frames,
    bool Complete,
    int? Gathered2000,
    int? Gathered4000,
    int Gathered,
    int? Frame500,
    int? Frame1000,
    int Deliveries,
    int Commands,
    string Bot,
    string GitDirty,
    string EnemyRace,
    int? EnemySeenFrame,
    string StartClock)
{
    public const int StartingMinerals = 50;
    public const int MineralsPerTrip = 8;

    public const string Header =
        "run_id,experiment,variant,map_hash,start_id,race,workers,frames,complete,gathered_2000,gathered_4000,"
        + "gathered,frame_500,frame_1000,deliveries,gathered_expected,commands,bot,git_dirty,"
        + "enemy_race,enemy_seen_frame,start_clock";

    /// <summary>Equals Gathered when no delivery was missed.</summary>
    public int GatheredExpected => StartingMinerals + (Deliveries * MineralsPerTrip);

    public string Row() => string.Create(
        CultureInfo.InvariantCulture,
        $"{RunId},{Experiment},{Variant},{MapHash},{StartId},{Race},{Workers},{Frames},{(Complete ? 1 : 0)},{Gathered2000},{Gathered4000},{Gathered},{Frame500},{Frame1000},{Deliveries},{GatheredExpected},{Commands},{Bot},{GitDirty},{EnemyRace},{EnemySeenFrame},{StartClock}");
}
