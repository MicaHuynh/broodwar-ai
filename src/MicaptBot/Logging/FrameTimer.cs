namespace MicaptBot.Logging;

/// <summary>Tracks how long the bot takes per frame.</summary>
public sealed class FrameTimer
{
    /// <summary>Common tournament limit per frame.</summary>
    public const double SlowFrameMs = 55;

    public double SlowestMs { get; private set; }
    public int SlowestFrame { get; private set; }
    public int SlowFrames { get; private set; }

    public void Record(int frame, double elapsedMs)
    {
        if (elapsedMs > SlowFrameMs) SlowFrames++;
        if (elapsedMs <= SlowestMs) return;

        SlowestMs = elapsedMs;
        SlowestFrame = frame;
    }
}
