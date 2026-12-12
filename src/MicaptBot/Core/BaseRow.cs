namespace MicaptBot.Core;

/// <summary>One start position. Spawn is null unless a worker was built there in this run.</summary>
public sealed record BaseRow(
    int StartId,
    string Clock,
    int DepotTileX,
    int DepotTileY,
    int DepotX,
    int DepotY,
    string MineralSide,
    int Patches,
    int Geysers,
    (int X, int Y)? Spawn,
    (int TileX, int TileY, int EdgeDistance)? Gas,
    bool IsOwnStart);
