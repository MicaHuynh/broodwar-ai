using System.Globalization;

namespace MicaptBot.Core;

/// <summary>One row of trials.csv: what was ordered and from where. The result is in track.csv.</summary>
public static class TrialCsv
{
    public const string Header =
        "run_id,trial,setting,turn_deg,repeat,command_frame,x,y,facing_rad,target_x,target_y";

    public static string Row(string runId, StallTrial trial, int commandFrame, WorkerSnapshot worker, WorkerMotion motion) =>
        string.Create(CultureInfo.InvariantCulture,
            $"{runId},{trial.Index},{trial.Setting},{trial.TurnDegrees},{trial.Repeat},{commandFrame},{worker.X},{worker.Y},{motion.Angle:F4},{trial.TargetX},{trial.TargetY}");
}
