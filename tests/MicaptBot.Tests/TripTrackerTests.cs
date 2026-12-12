using MicaptBot.Core;

namespace MicaptBot.Tests;

public class TripTrackerTests
{
    private const int Patch = 3;

    private static WorkerSnapshot Probe(string order, bool carrying = false, int target = Patch) =>
        new(7, order, target, "Resource_Mineral_Field", 0, 0, carrying);

    private static List<Trip> Run(TripTracker tracker, params WorkerSnapshot[] frames)
    {
        var trips = new List<Trip>();
        for (var frame = 0; frame < frames.Length; frame++)
        {
            var trip = tracker.Observe(frame, frames[frame], Patch);
            if (trip != null) trips.Add(trip);
        }

        return trips;
    }

    [Fact]
    public void TripRunsFromOneDeliveryToTheNext()
    {
        var tracker = new TripTracker();

        var trips = Run(tracker,
            Probe("ReturnMinerals", carrying: true),
            Probe("MoveToMinerals"), // first delivery, frame 1
            Probe("MoveToMinerals"),
            Probe("WaitForMinerals"),
            Probe("MiningMinerals"),
            Probe("MiningMinerals"),
            Probe("ResetCollision", carrying: true),
            Probe("ReturnMinerals", carrying: true),
            Probe("MoveToMinerals")); // second delivery, frame 8

        var trip = Assert.Single(trips);
        Assert.Equal((1, 1, 8, 7), (trip.Index, trip.StartFrame, trip.EndFrame, trip.Frames));
        Assert.Equal((2, 1, 2, 2, 0), (trip.MoveFrames, trip.WaitFrames, trip.MineFrames, trip.ReturnFrames, trip.OtherFrames));
        Assert.Equal(2, tracker.Deliveries);
    }

    [Fact]
    public void FramesBeforeTheFirstDeliveryAreNotATrip()
    {
        var tracker = new TripTracker();

        var trips = Run(tracker, Probe("MoveToMinerals"), Probe("MiningMinerals"), Probe("ReturnMinerals", true), Probe("MoveToMinerals"));

        Assert.Empty(trips);
        Assert.Equal(1, tracker.Deliveries);
    }

    [Fact]
    public void MovingTowardsAnotherPatchCountsAsRetarget()
    {
        var trips = Run(new TripTracker(),
            Probe("ReturnMinerals", carrying: true),
            Probe("MoveToMinerals", target: 9),
            Probe("ReturnMinerals", carrying: true),
            Probe("MoveToMinerals"));

        Assert.Equal(1, Assert.Single(trips).Retargets);
    }

    [Fact]
    public void RowMatchesHeader()
    {
        var patch = new PatchMetrics(
            new PatchInput(Patch, "Resource_Mineral_Field", 1, 2, 1500, default),
            103, 0, 0, 1, "front", Array.Empty<int>(), Array.Empty<int>());
        var row = TripCsv.Row("run-1", 1, patch, new Trip(7, Patch, 1, 10, 170, 37, 1, 82, 37, 3, 0));

        Assert.Equal("run-1,1,7,3,1,2,1,103,1,10,170,160,37,1,82,37,3,0", row);
        Assert.Equal(TripCsv.Header.Split(',').Length, row.Split(',').Length);
    }
}
