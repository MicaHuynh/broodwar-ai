namespace MicaptBot.Core;

/// <summary>
/// Predicts the last frame of a mining stint from the miner's 9 frame order beat. A stint ends on
/// the first beat at or after the frame before the order timer reads 0. Beats run every 9 frames
/// from the start of the stint until the frame that is 7 modulo 150, where every unit gets a new
/// beat whose offset from that frame stays the same for each worker all match long
/// (docs/decisions/0044). The offset is learned from the first stint that crosses such a frame.
/// </summary>
public sealed class MinerBeat
{
    public const int BeatFrames = 9;
    public const int ResetPeriod = 150;
    public const int ResetAt = 7;

    private readonly Dictionary<int, int> _phase = new(); // worker -> beat offset after a reset

    /// <summary>The last reset frame at or before <paramref name="frame"/>.</summary>
    public static int LastReset(int frame) => frame - Modulo(frame - ResetAt, ResetPeriod);

    /// <param name="start">First frame of the stint.</param>
    /// <param name="timerZero">First frame the miner's order timer reads 0.</param>
    /// <returns>The last frame of the stint, or null while the worker's offset after a reset is unknown.</returns>
    public int? PredictEnd(int workerId, int start, int timerZero)
    {
        var from = timerZero - 1;
        var reset = LastReset(from);
        int anchor;
        if (reset <= start) anchor = start;
        else if (_phase.TryGetValue(workerId, out var phase)) anchor = reset + phase;
        else return null;

        return from + Modulo(anchor - from, BeatFrames);
    }

    /// <summary>Call when a stint has ended, with its last frame.</summary>
    public void Learn(int workerId, int start, int end, int timerZero)
    {
        var reset = LastReset(timerZero - 1);
        if (reset > start) _phase[workerId] = Modulo(end - reset, BeatFrames);
    }

    public void Forget(int workerId) => _phase.Remove(workerId);

    private static int Modulo(int value, int divisor) => ((value % divisor) + divisor) % divisor;
}
