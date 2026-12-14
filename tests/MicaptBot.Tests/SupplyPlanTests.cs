using MicaptBot.Core;

namespace MicaptBot.Tests;

public class SupplyPlanTests
{
    [Fact]
    public void PickBuilder_TakesTheNewestWorkerOnceThereAreEnough()
    {
        Assert.Equal(31, SupplyPlan.PickBuilder(new[] { 4, 5, 6, 7, 20, 31, 22, 25, 28 }, 9));
    }

    [Fact]
    public void PickBuilder_WaitsForTheLastWorker()
    {
        Assert.Equal(-1, SupplyPlan.PickBuilder(new[] { 4, 5, 6, 7, 20, 22, 25, 28 }, 9));
    }

    [Theory]
    [InlineData(149, true, false)]
    [InlineData(150, true, true)]
    [InlineData(50, false, true)]
    [InlineData(49, false, false)]
    public void CanTrain_KeepsTheSupplyPriceAside(int minerals, bool pending, bool expected)
    {
        Assert.Equal(expected, SupplyPlan.CanTrain(minerals, 50, pending, 100));
    }
}
