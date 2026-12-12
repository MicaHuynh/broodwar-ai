using MicaptBot.Core;
using Xunit;

namespace MicaptBot.Tests;

public sealed class RouteTrackerTests
{
    private static readonly RouteStep[] Steps = [new(Via: 8), new(After: 4, X: 80, Y: -64), new(After: 8)];

    [Fact]
    public void Due_GivesTheFirstStepAtDeliveryAndKeepsTheSpot()
    {
        var tracker = new RouteTracker();
        tracker.Start(1, Steps, 100, 200, 50);

        Assert.Equal((Steps[0], 100, 200), tracker.Due(1, 50));
    }

    [Theory]
    [InlineData(55, false)]
    [InlineData(56, true)]
    public void Due_WaitsAfterThePreviousOrderWasSent(int frame, bool expected)
    {
        var tracker = new RouteTracker();
        tracker.Start(1, Steps, 100, 200, 50);
        tracker.Sent(1, 52); // the first order was accepted two frames late

        Assert.Equal(expected, tracker.Due(1, frame) != null);
    }

    [Fact]
    public void Sent_EndsTheRouteAfterTheLastStep()
    {
        var tracker = new RouteTracker();
        tracker.Start(1, Steps, 100, 200, 50);

        for (var i = 0; i < Steps.Length; i++) tracker.Sent(1, 60 + i);

        Assert.False(tracker.IsActive(1));
        Assert.Null(tracker.Due(1, 100));
    }
}
