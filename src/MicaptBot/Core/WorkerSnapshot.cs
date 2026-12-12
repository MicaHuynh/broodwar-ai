namespace MicaptBot.Core;

/// <summary>State of one worker at one frame, independent of BWAPI so it can be tested.</summary>
public readonly record struct WorkerSnapshot(
    int WorkerId,
    string Order,
    int TargetId,
    string TargetType,
    int X,
    int Y,
    bool Carrying);
