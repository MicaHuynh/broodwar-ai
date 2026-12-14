namespace MicaptBot.Core;

/// <summary>
/// A short detour ordered when the minerals are delivered, to get round the stall at departure.
/// </summary>
/// <param name="ViaPatchRank">Gather this other field first (distance rank). Probes on a gather order do not collide.</param>
/// <param name="MoveX">Used without a via field: move this far from the delivery spot first.</param>
/// <param name="ResumePixels">Order the own field again once the probe is this far from the delivery spot.</param>
/// <param name="ResumeFrames">When set, order the own field again this many frames after the detour order, moved or not.</param>
/// <param name="Routes">Several orders per own field instead of the single detour, see RouteStep.</param>
/// <param name="ViaByRank">Via field per own field, both as distance ranks; <see cref="DetourSettings.ViaGeyser"/> goes by the geyser. Fields not listed get no detour.</param>
public sealed record DetourSettings(
    int? ViaPatchRank = null, int MoveX = 0, int MoveY = 0, int ResumePixels = 2,
    Dictionary<int, int>? ViaByRank = null, int? ResumeFrames = null, Dictionary<int, RouteStep[]>? Routes = null)
{
    /// <summary>Stands for the geyser where a via field rank is expected.</summary>
    public const int ViaGeyser = 0;

    /// <summary>Whether the worker on this field detours at all.</summary>
    public bool AppliesTo(int homeRank) =>
        RouteFor(homeRank) == null && (ViaByRank == null || ViaByRank.ContainsKey(homeRank));

    public RouteStep[]? RouteFor(int homeRank) => Routes != null && Routes.TryGetValue(homeRank, out var steps) ? steps : null;

    /// <returns>The field to go through or ViaGeyser, or null when the detour is a plain move.</returns>
    public int? ViaFor(int homeRank) =>
        ViaByRank != null && ViaByRank.TryGetValue(homeRank, out var via) ? via : ViaPatchRank;
}

/// <summary>Remembers which workers are on a detour and tells when to send them back.</summary>
public sealed class DetourTracker
{
    // Send the worker back even if it has not moved, so a failed detour cannot strand it.
    private const int TimeoutFrames = 48;

    private readonly Dictionary<int, (int X, int Y, int Frame)> _started = new();

    public void Start(int workerId, int x, int y, int frame) => _started[workerId] = (x, y, frame);

    public bool IsOnDetour(int workerId) => _started.ContainsKey(workerId);

    public bool ShouldResume(int workerId, int x, int y, int frame, int resumePixels, int? resumeFrames = null)
    {
        if (!_started.TryGetValue(workerId, out var start)) return false;
        if (resumeFrames is { } wait) return frame - start.Frame >= wait;

        double dx = x - start.X, dy = y - start.Y;
        return Math.Sqrt((dx * dx) + (dy * dy)) >= resumePixels || frame - start.Frame >= TimeoutFrames;
    }

    public void Finish(int workerId) => _started.Remove(workerId);

    /// <returns>The frame the detour was ordered, or -1 when the worker is not on one.</returns>
    public int StartFrame(int workerId) => _started.TryGetValue(workerId, out var start) ? start.Frame : -1;
}
