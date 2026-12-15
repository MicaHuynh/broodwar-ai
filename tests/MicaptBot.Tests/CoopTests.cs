using MicaptBot.Core;

namespace MicaptBot.Tests;

public class CoopTests
{
    // The fields of Astral Balance at 2 o'clock, nearest first, and the Command Center's centre.
    private static readonly (int X, int Y)[] Centers =
        [(3968, 432), (3840, 560), (3968, 496), (3936, 560), (3968, 528), (4000, 400), (4000, 464), (3904, 592)];

    private static readonly List<PixelBox> Fields = Centers.Select(c => PixelBox.Around(c.X, c.Y, 32, 16, 31, 15)).ToList();

    [Fact]
    public void CodeWaypoints_AreFieldsSharedByTwoAndOnePoint()
    {
        var result = CoopWaypoints.Code(3776, 400, Fields);

        Assert.Equal([6, 7, 6, 7, -1, -1, -1, -1], result.Select(w => w.ViaField));
        Assert.Equal((4032, 368), result[5].Point);
        Assert.Equal(1, result.Count(w => w.Point != null));
    }

    [Fact]
    public void CodeWaypoints_AreMirroredForFieldsLeftAndAbove()
    {
        // The same base turned around a depot at (320, 2672), as at 8 o'clock.
        var turned = Centers.Select(c => PixelBox.Around(320 - (c.X - 3776), 2672 - (c.Y - 400), 32, 16, 31, 15)).ToList();
        var result = CoopWaypoints.Code(320, 2672, turned);

        Assert.Equal([6, 7, 6, 7, -1, -1, -1, -1], result.Select(w => w.ViaField));
        Assert.Equal((64, 2704), result[5].Point);
    }

    [Fact]
    public void PaperWaypoints_UseAPointOnlyWithoutAViaField()
    {
        var result = CoopWaypoints.Paper(3776, 400, Fields);

        Assert.Equal(5, result[0].ViaField);
        Assert.Null(result[0].Point);
        Assert.Equal((4032, 368), result[5].Point); // away from the neighbour below
        Assert.Null(result[6].Point); // two neighbours
    }

    private static CoopQueue TwoFields(CoopWaypoint first = default)
    {
        var none = new CoopWaypoint(-1, null);
        var times = new[]
        {
            new TravelTime(1, true, -1, -1, 40), new TravelTime(1, false, 0, 0, 40),
            new TravelTime(2, true, -1, -1, 50), new TravelTime(2, false, 0, 0, 50),
        };
        return new CoopQueue([first == default ? none : first, none], times);
    }

    private static CoopView View(int id, string order = "Guard", bool carrying = false, int target = -1, int distance = 100,
        int pointDistance = 100, bool crowded = false) =>
        new(id, order, carrying, order == "Guard", 0, 0, target, distance, pointDistance, crowded);

    [Fact]
    public void Queue_AvoidsAFieldWithAWorkerAhead()
    {
        var queue = TwoFields();
        Assert.Equal(new CoopOrder(CoopOrderKind.Gather, 0), queue.Step(View(1), 0));
        Assert.Equal(new CoopOrder(CoopOrderKind.Gather, 1), queue.Step(View(2), 0));
    }

    [Fact]
    public void Queue_WaitsWhenTheFieldIsAlmostFree()
    {
        var queue = TwoFields();
        queue.Step(View(1), 0);
        queue.Step(View(1, "MiningMinerals", target: 0), 40);

        // 45 frames of mining are left at frame 75: 5 to wait on top of 40, less than the 20 the far field costs.
        Assert.Equal(0, queue.Step(View(2), 75).Field);
    }

    [Fact]
    public void Queue_ChoosesAgainAfterEveryDelivery()
    {
        var queue = TwoFields();
        queue.Step(View(1), 0);
        queue.Step(View(1, "MiningMinerals", target: 0), 40);
        Assert.Equal(default, queue.Step(View(1, "ReturnMinerals", carrying: true), 121));
        queue.Step(View(2), 122);

        Assert.Equal(1, queue.Step(View(1, "MoveToMinerals", target: 0), 123).Field);
        Assert.Equal(new TravelTime(1, false, 0, 0, 2), queue.Finished);
    }

    [Fact]
    public void Via_TurnsToTheOwnFieldWhenClose()
    {
        var queue = TwoFields(new CoopWaypoint(1, null));
        Assert.Equal(1, queue.Step(View(1), 0).Field);
        Assert.Equal(default, queue.Step(View(1, "MoveToMinerals", target: 1, distance: 40), 10));
        Assert.Equal(new CoopOrder(CoopOrderKind.Gather, 0), queue.Step(View(1, "MoveToMinerals", target: 1, distance: 39), 11));
    }

    [Theory]
    [InlineData(100, 100, true)]
    [InlineData(39, 100, false)]
    [InlineData(100, 19, false)]
    public void Point_IsGivenUpWhenCrowdedOrClose(int distance, int pointDistance, bool crowded)
    {
        var queue = TwoFields(new CoopWaypoint(-1, (7, 8)));
        Assert.Equal(new CoopOrder(CoopOrderKind.Move, X: 7, Y: 8), queue.Step(View(1), 0));
        Assert.Equal(default, queue.Step(View(1, "Move"), 5));
        Assert.Equal(new CoopOrder(CoopOrderKind.Gather, 0), queue.Step(View(1, "Move", false, -1, distance, pointDistance, crowded), 6));
    }

    [Fact]
    public void Crowding_IsFiveCellsOrLess()
    {
        Assert.True(Crowding.Overlap(Crowding.Cell(80, 80, 0, 0), Crowding.Cell(120, 80, 0, 0)));
        Assert.False(Crowding.Overlap(Crowding.Cell(80, 80, 0, 0), Crowding.Cell(120, 80, 2, 0)));
    }
}
