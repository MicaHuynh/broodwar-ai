namespace MicaptBot.Core;

/// <summary>A mineral field described relative to the depot of its base.</summary>
public sealed record PatchMetrics(
    PatchInput Patch,
    int EdgeDistance,
    double CenterDistance,
    double AngleDegrees,
    int DistanceRank,
    string Row,
    IReadOnlyList<int> Neighbors,
    IReadOnlyList<int> SwitchTargets);
