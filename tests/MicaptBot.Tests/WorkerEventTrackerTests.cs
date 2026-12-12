using MicaptBot.Core;

namespace MicaptBot.Tests;

public class WorkerEventTrackerTests
{
    private const string RunId = "run-1";

    private static WorkerSnapshot Probe(string order, int target, int x = 100) =>
        new(7, order, target, "Resource_Mineral_Field", x, 200, false);

    private static WorkerEventTracker NewTracker() => new(RunId);

    [Fact]
    public void FirstObservationIsRecorded()
    {
        var line = NewTracker().Observe(5, Probe("MoveToMinerals", 3), 50);

        Assert.Equal("5,7,order,MoveToMinerals,3,Resource_Mineral_Field,100,200,0,50,run-1", line);
    }

    [Fact]
    public void MovingWithSameOrderAndTargetIsNotRecorded()
    {
        var tracker = NewTracker();
        tracker.Observe(1, Probe("MoveToMinerals", 3), 50);

        Assert.Null(tracker.Observe(2, Probe("MoveToMinerals", 3, x: 104), 50));
    }

    [Theory]
    [InlineData("MiningMinerals", 3)]
    [InlineData("MoveToMinerals", 4)]
    public void ChangeOfOrderOrTargetIsRecorded(string order, int target)
    {
        var tracker = NewTracker();
        tracker.Observe(1, Probe("MoveToMinerals", 3), 50);

        Assert.NotNull(tracker.Observe(2, Probe(order, target), 50));
    }

    [Fact]
    public void ForgottenWorkerIsRecordedAgain()
    {
        var tracker = NewTracker();
        tracker.Observe(1, Probe("MoveToMinerals", 3), 50);
        tracker.Forget(7);

        Assert.NotNull(tracker.Observe(2, Probe("MoveToMinerals", 3), 50));
    }

    [Fact]
    public void SeenOrdersListsEachOrderOnce()
    {
        var tracker = NewTracker();
        tracker.Observe(1, Probe("MoveToMinerals", 3), 50);
        tracker.Observe(2, Probe("MiningMinerals", 3), 50);
        tracker.Observe(3, Probe("MoveToMinerals", 3), 58);

        Assert.Equal(2, tracker.SeenOrders.Count);
    }

    [Fact]
    public void HeaderMatchesColumnCount()
    {
        var line = NewTracker().Format(1, "command", Probe("PlayerGuard", -1), 50);

        Assert.Equal(WorkerEventTracker.Header.Split(',').Length, line.Split(',').Length);
    }
}
