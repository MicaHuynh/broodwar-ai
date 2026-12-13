using MicaptBot.Core;

namespace MicaptBot.Tests;

public class FieldSwapTests
{
    private static readonly Dictionary<int, int> Fields = new() { [1] = 10, [2] = 20, [3] = 20, [4] = 20, [5] = 30 };

    [Fact]
    public void PickPartner_PrefersAWorkerThatCarries()
    {
        var carrying = new Dictionary<int, bool> { [2] = false, [3] = false, [4] = true };
        Assert.Equal(4, FieldSwap.PickPartner(1, 20, Fields, carrying));
    }

    [Fact]
    public void PickPartner_TakesTheLowestIdWhenNoneCarries()
    {
        Assert.Equal(2, FieldSwap.PickPartner(1, 20, Fields, new Dictionary<int, bool>()));
    }

    [Theory]
    [InlineData(5, 30)] // the only worker of the field is the one moved
    [InlineData(1, 40)] // nobody works the field
    public void PickPartner_ReturnsMinusOneWithoutAnotherWorker(int worker, int toField)
    {
        Assert.Equal(-1, FieldSwap.PickPartner(worker, toField, Fields, new Dictionary<int, bool>()));
    }
}