using MicaptBot.Core;

namespace MicaptBot.Tests;

public sealed class CargoWatcherTests
{
    [Fact]
    public void Observe_ReportsEachChangeOnce()
    {
        var watcher = new CargoWatcher();

        Assert.Equal(CargoChange.None, watcher.Observe(1, false));
        Assert.Equal(CargoChange.PickedUp, watcher.Observe(1, true));
        Assert.Equal(CargoChange.None, watcher.Observe(1, true));
        Assert.Equal(CargoChange.Delivered, watcher.Observe(1, false));
    }

    [Fact]
    public void Observe_KeepsWorkersApartAndForgets()
    {
        var watcher = new CargoWatcher();
        watcher.Observe(1, true);

        Assert.Equal(CargoChange.None, watcher.Observe(2, false));

        watcher.Forget(1);
        Assert.Equal(CargoChange.None, watcher.Observe(1, false));
    }
}
