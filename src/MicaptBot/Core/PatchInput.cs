namespace MicaptBot.Core;

/// <summary>What the game tells us about one mineral field.</summary>
public readonly record struct PatchInput(
    int Id,
    string Type,
    int TileX,
    int TileY,
    int InitialResources,
    PixelBox Box);
