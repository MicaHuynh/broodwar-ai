namespace MicaptBot.Core;

/// <summary>Settings of the departure stall test, part of the experiment file.</summary>
/// <param name="TurnDegrees">How far the ordered direction is from the facing.</param>
/// <param name="RestFrames">Standing still before the measured order.</param>
/// <param name="ObserveFrames">Recorded after the measured order.</param>
public sealed record StallSettings(int Repeats, double[] TurnDegrees, int RestFrames, int ObserveFrames);

/// <summary>A place to test from, and the direction the probe faces there (0 = right, clockwise).</summary>
public sealed record StallSpot(string Name, int X, int Y, double FacingDegrees);

/// <summary>One trial: walk to the approach point, then to the start, rest, then move to the target.</summary>
public sealed record StallTrial(
    int Index, string Setting, double TurnDegrees, int Repeat,
    int ApproachX, int ApproachY, int StartX, int StartY, int TargetX, int TargetY);

public static class StallPlan
{
    // Far enough behind the start for the probe to arrive facing the wanted way.
    private const int ApproachDistance = 64;

    // Near enough that a target behind a probe touching the Nexus or a mineral stays free ground.
    private const int TargetDistance = 48;

    /// <summary>
    /// Every turn at every spot, repeated. Odd repeats turn clockwise, even repeats the other
    /// way; the signed turn is stored.
    /// </summary>
    public static List<StallTrial> Build(StallSettings settings, IReadOnlyList<StallSpot> spots)
    {
        var trials = new List<StallTrial>();
        foreach (var spot in spots)
        {
            var (backX, backY) = Offset(spot.FacingDegrees, -ApproachDistance);
            foreach (var turn in settings.TurnDegrees)
            {
                for (var repeat = 1; repeat <= settings.Repeats; repeat++)
                {
                    var signed = repeat % 2 == 1 ? turn : -turn;
                    var (aheadX, aheadY) = Offset(spot.FacingDegrees + signed, TargetDistance);
                    trials.Add(new StallTrial(
                        trials.Count, spot.Name, signed, repeat,
                        spot.X + backX, spot.Y + backY, spot.X, spot.Y, spot.X + aheadX, spot.Y + aheadY));
                }
            }
        }

        return trials;
    }

    private static (int X, int Y) Offset(double degrees, int distance)
    {
        var radians = degrees * Math.PI / 180;
        return ((int)Math.Round(Math.Cos(radians) * distance), (int)Math.Round(Math.Sin(radians) * distance));
    }
}
