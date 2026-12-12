using System.Globalization;

namespace MicaptBot.Core;

/// <summary>Formats the rows of bases.csv and patches.csv.</summary>
public sealed class SurveyCsv
{
    public const string BasesHeader =
        "map,map_hash,start_id,clock,depot_tile_x,depot_tile_y,depot_px_x,depot_px_y,mineral_side,"
        + "n_patches,n_geysers,spawn_px_x,spawn_px_y,gas_tile_x,gas_tile_y,gas_edge_dist,is_own_start,run_id";

    // path_len stays empty: BWEM only gives straight-line distance inside one area.
    public const string PatchesHeader =
        "map,map_hash,start_id,patch_id,tile_x,tile_y,px_x,px_y,initial_resources,edge_dist,center_dist,"
        + "angle_deg,dist_rank,row,neighbors,path_len,dx,dy,switch_targets,patch_type,run_id";

    private readonly string _map;
    private readonly string _mapHash;
    private readonly string _runId;

    public SurveyCsv(string map, string mapHash, string runId)
    {
        _map = Escape(map);
        _mapHash = mapHash;
        _runId = runId;
    }

    public string Base(BaseRow row) => Join(
        _map, _mapHash, row.StartId, row.Clock, row.DepotTileX, row.DepotTileY, row.DepotX, row.DepotY,
        row.MineralSide, row.Patches, row.Geysers, row.Spawn?.X, row.Spawn?.Y,
        row.Gas?.TileX, row.Gas?.TileY, row.Gas?.EdgeDistance, row.IsOwnStart ? 1 : 0, _runId);

    public string Patch(BaseRow row, PatchMetrics metrics)
    {
        var patch = metrics.Patch;
        return Join(
            _map, _mapHash, row.StartId, patch.Id, patch.TileX, patch.TileY, patch.Box.CenterX, patch.Box.CenterY,
            patch.InitialResources, metrics.EdgeDistance, OneDecimal(metrics.CenterDistance),
            OneDecimal(metrics.AngleDegrees), metrics.DistanceRank, metrics.Row,
            string.Join(';', metrics.Neighbors), "", patch.TileX - row.DepotTileX, patch.TileY - row.DepotTileY,
            string.Join(';', metrics.SwitchTargets), patch.Type, _runId);
    }

    private static string OneDecimal(double value) => value.ToString("F1", CultureInfo.InvariantCulture);

    private static string Join(params object?[] fields) =>
        string.Join(',', fields.Select(f => Convert.ToString(f, CultureInfo.InvariantCulture)));

    private static string Escape(string text) =>
        text.Contains(',') || text.Contains('"') ? $"\"{text.Replace("\"", "\"\"")}\"" : text;
}
