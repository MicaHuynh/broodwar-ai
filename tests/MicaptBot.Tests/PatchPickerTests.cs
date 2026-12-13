using MicaptBot.Core;
using Xunit;

namespace MicaptBot.Tests;

public sealed class PatchPickerTests
{
    [Theory]
    [InlineData(new[] { 0, 0, 0 }, 0, 0)]
    [InlineData(new[] { 1, 0, 0 }, 0, 1)]
    [InlineData(new[] { 1, 1, 1 }, 0, 0)]
    [InlineData(new[] { 2, 2, 1 }, 0, 2)]
    [InlineData(new[] { 0, 0, 0 }, 2, 2)]
    public void Pick_TakesTheNearestOfTheLeastUsedFields(int[] counts, int firstIndex, int expected)
    {
        Assert.Equal(expected, PatchPicker.Pick(counts, firstIndex));
    }

    [Theory]
    [InlineData(new[] { 0, 0, 0 }, new[] { 2, 1 }, 2)]
    [InlineData(new[] { 0, 0, 1 }, new[] { 2, 1 }, 1)]
    [InlineData(new[] { 0, 1, 1 }, new[] { 2, 1 }, 0)]
    [InlineData(new[] { 1, 1, 1 }, new[] { 2 }, 2)]
    public void Pick_LetsPreferredFieldsWinTies(int[] counts, int[] preferred, int expected)
    {
        Assert.Equal(expected, PatchPicker.Pick(counts, 0, preferred));
    }

    [Theory]
    [InlineData(new[] { 0, 0, 0 }, new[] { 1 }, 1)]
    [InlineData(new[] { 0, 3, 0 }, new[] { 1 }, 1)]
    [InlineData(new[] { 0, 2, 1 }, new[] { 1, 2 }, 2)]
    [InlineData(new[] { 0, 0, 0 }, new int[0], -1)]
    public void Pick_UsesOnlyPreferredFieldsWhenAsked(int[] counts, int[] preferred, int expected)
    {
        Assert.Equal(expected, PatchPicker.Pick(counts, 0, preferred, preferredOnly: true));
    }
}
