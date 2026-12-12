namespace MicaptBot.Core;

/// <summary>One full trip of a worker, from one delivery to the next.</summary>
public sealed record Trip(
    int WorkerId,
    int PatchId,
    int Index,
    int StartFrame,
    int EndFrame,
    int MoveFrames,
    int WaitFrames,
    int MineFrames,
    int ReturnFrames,
    int OtherFrames,
    int Retargets)
{
    public int Frames => EndFrame - StartFrame;
}
