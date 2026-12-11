using MicaptBot.Core;

namespace MicaptBot.Tests;

public class WorkerEventTrackerTests
{
    private static WorkerSnapshot Probe(string order, int target, int x = 100) =>
        new(7, order, target, "Resource_Mineral_Field", x, 200, false);

    [Fact]
    public void FirstObservationIsRecorded()
    {
        var line = new WorkerEventTracker().Observe(5, Probe("MoveToMinerals", 3), 50);

        Assert.Equal("5,7,order,MoveToMinerals,3,Resource_Mineral_Field,100,200,0,50", line);
    }

    [Fact]
    public void MovingWithSameOrderAndTargetIsNotRecorded()
    {
        var tracker = new WorkerEventTracker();
        tracker.Observe(1, Probe("MoveToMinerals", 3), 50);

        Assert.Null(tracker.Observe(2, Probe("MoveToMinerals", 3, x: 104), 50));
    }

    [Theory]
    [InlineData("MiningMinerals", 3)]
    [InlineData("MoveToMinerals", 4)]
    public void ChangeOfOrderOrTargetIsRecorded(string order, int target)
    {
        var tracker = new WorkerEventTracker();
        tracker.Observe(1, Probe("MoveToMinerals", 3), 50);

        Assert.NotNull(tracker.Observe(2, Probe(order, target), 50));
    }

    [Fact]
    public void SeenOrdersListsEachOrderOnce()
    {
        var tracker = new WorkerEventTracker();
        tracker.Observe(1, Probe("MoveToMinerals", 3), 50);
        tracker.Observe(2, Probe("MiningMinerals", 3), 50);
        tracker.Observe(3, Probe("MoveToMinerals", 3), 58);

        Assert.Equal(2, tracker.SeenOrders.Count);
    }

    [Fact]
    public void HeaderMatchesColumnCount()
    {
        var line = WorkerEventTracker.Format(1, "command", Probe("PlayerGuard", -1), 50);

        Assert.Equal(WorkerEventTracker.Header.Split(',').Length, line.Split(',').Length);
    }
}
