using System.Globalization;

namespace MicaptBot.Core;

/// <summary>One row of track.csv: one worker in one frame.</summary>
public static class TrackCsv
{
    public const string Header = "run_id,frame,worker_id,patch_id,x,y,vx,vy,angle,order,order_timer,target_id,carrying,move_x,move_y,order_x,order_y";

    public static string Row(string runId, int frame, int patchId, WorkerSnapshot worker, WorkerMotion motion) =>
        string.Create(CultureInfo.InvariantCulture,
            $"{runId},{frame},{worker.WorkerId},{patchId},{worker.X},{worker.Y},{motion.VelocityX:F3},{motion.VelocityY:F3},{motion.Angle:F4},{worker.Order},{motion.OrderTimer},{worker.TargetId},{(worker.Carrying ? 1 : 0)},{motion.MoveX},{motion.MoveY},{motion.OrderX},{motion.OrderY}");
}
