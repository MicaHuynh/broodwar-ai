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
    string? EnemyRace = null, // a late attacker keeps the measurement clean
    bool Track = false, // also write track.csv, one row per worker per frame
    bool RegatherOnDelivery = false, // order the gather again in the frame the minerals are delivered
    bool ReturnOnPickup = false, // order the return in the frame the minerals are picked up
    StallSettings? Stall = null, // set for the departure stall test instead of mining
    int FirstPatchRank = 1, // the first worker takes this field, counted from the nearest
    DetourSettings? Detour = null, // extra orders at delivery, see DetourSettings
    bool LockMinerals = true, // false leaves the game's own behaviour after the first order
    int[]? PatchOrder = null, // distance ranks that win ties when workers are spread, first one first
    int? ResendLeadFrames = null, // order the gather again this many frames before the worker stops
    bool ResendLearned = false, // learn the lead distance per field; false turns frames into pixels at top speed
    bool PatchOrderOnly = false, // workers go only to the fields in patchOrder
    HoldSettings? Hold = null, // stop short of a busy field, see FieldHold
    int? FirstApproachPixels = null, // bring a field's later workers in beside its first miner, see FirstApproach
    bool SwapOnRetarget = false, // keep the field the game moves a worker to and send one of its workers back, see FieldSwap
    SupplySettings? Supply = null, // build one supply building during the build-up, see SupplyBuilder
    int? MineralPathPixels = null, // the CIG 2017 mineral-path trick, turning to the own field this close to it, see MineralPath
    ReturnTrickSettings? ReturnTrick = null, // orders on the way back to the depot, see ReturnTrick
    CoopQueueSettings? CoopQueue = null, // the best algorithm of the CIG 2017 paper; replaces the lock, see CoopQueue
    Dictionary<int, PathStep>? MineralPathByRank = null) // own waypoints per field by distance rank, instead of mineralPathPixels
{
    private static readonly JsonSerializerOptions Options = new()
    {
        PropertyNameCaseInsensitive = true,
        ReadCommentHandling = JsonCommentHandling.Skip,
    };

    /// <summary>Map may hold one '*', for a set of maps such as one file per start position.</summary>
    public bool AllowsMap(string fileName)
    {
        var star = Map.IndexOf('*');
        if (star < 0) return fileName == Map;

        return fileName.Length >= Map.Length - 1
            && fileName.StartsWith(Map[..star], StringComparison.Ordinal)
            && fileName.EndsWith(Map[(star + 1)..], StringComparison.Ordinal);
    }

    public static ExperimentConfig Parse(string json)
    {
        var config = JsonSerializer.Deserialize<ExperimentConfig>(json, Options)
            ?? throw new FormatException("Empty experiment file");

        if (string.IsNullOrEmpty(config.Experiment) || string.IsNullOrEmpty(config.Variant) || string.IsNullOrEmpty(config.Map))
            throw new FormatException("experiment, variant and map are required");
        if (config.Frames <= 0 || config.Workers <= 0 || config.LocalSpeedMs < 0)
            throw new FormatException("frames and workers must be positive, localSpeedMs not negative");

        if (config.FirstPatchRank < 1)
            throw new FormatException("firstPatchRank starts at 1");
        if (config.PatchOrder != null && Array.Exists(config.PatchOrder, rank => rank < 1))
            throw new FormatException("patchOrder ranks start at 1");
        if (config.PatchOrderOnly && (config.PatchOrder == null || config.PatchOrder.Length == 0))
            throw new FormatException("patchOrderOnly needs patchOrder");
        if (config.Hold is { } hold && (hold.Pixels <= 0 || hold.ReleaseLeadFrames < 0 || hold.StintFrames <= hold.ReleaseLeadFrames
            || hold.SpamEveryFrames < 0))
            throw new FormatException("hold needs positive pixels and a release lead shorter than the stint");
        if (config.FirstApproachPixels is <= 0)
            throw new FormatException("firstApproachPixels must be positive");
        if (config.ResendLeadFrames is < 0)
            throw new FormatException("resendLeadFrames must not be negative");
        if (config.ReturnTrick is { } rt && (rt.Mode is not ("resend" or "center" or "queue" or "queueonly" or "queuesplit") || rt.TriggerPixels <= 0
            || rt.TriggerByRank?.Values.Any(pixels => pixels <= 0) == true
            || rt.Queued is not ("gather" or "stop" or "move")))
            throw new FormatException("returnTrick needs mode resend, center or queue and a positive triggerPixels");
        if (config.MineralPathPixels is <= 0)
            throw new FormatException("mineralPathPixels must be positive");
        if (config.MineralPathByRank is { } paths
            && (config.MineralPathPixels != null || paths.Any(p => p.Key < 1 || p.Value.Via < 1 || p.Value.Via == p.Key || p.Value.Pixels <= 0)))
            throw new FormatException("mineralPathByRank needs another field's rank and positive pixels, and no mineralPathPixels");
        if (config.CoopQueue is { } coop && (coop.Waypoints is not ("code" or "paper" or "none") || string.IsNullOrEmpty(coop.TravelTimes)))
            throw new FormatException("coopQueue needs waypoints code, paper or none and a travelTimes file");
        if (config.Supply is { AtWorkers: < 1 })
            throw new FormatException("supply.atWorkers must be positive");

        return config;
    }
}
