using System.Globalization;

namespace MicaptBot.Core;

/// <summary>Formats the rows of trips.csv.</summary>
public static class TripCsv
{
    public const string Header =
        "run_id,start_id,worker_id,patch_id,patch_tile_x,patch_tile_y,dist_rank,edge_dist,trip_index,"
        + "start_frame,end_frame,trip_frames,move_frames,wait_frames,mine_frames,return_frames,other_frames,retargets";

    public static string Row(string runId, int startId, PatchMetrics patch, Trip trip) => string.Create(
        CultureInfo.InvariantCulture,
        $"{runId},{startId},{trip.WorkerId},{trip.PatchId},{patch.Patch.TileX},{patch.Patch.TileY},{patch.DistanceRank},{patch.EdgeDistance},{trip.Index},{trip.StartFrame},{trip.EndFrame},{trip.Frames},{trip.MoveFrames},{trip.WaitFrames},{trip.MineFrames},{trip.ReturnFrames},{trip.OtherFrames},{trip.Retargets}");
}
