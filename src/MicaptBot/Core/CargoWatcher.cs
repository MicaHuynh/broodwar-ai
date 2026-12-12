namespace MicaptBot.Core;

/// <summary>What happened to a worker's cargo since the previous frame.</summary>
public enum CargoChange
{
    None,
    PickedUp,
    Delivered,
}

/// <summary>Spots the frame in which each worker picks up or delivers its minerals.</summary>
public sealed class CargoWatcher
{
    private readonly Dictionary<int, bool> _carrying = new();

    public CargoChange Observe(int workerId, bool carrying)
    {
        var known = _carrying.TryGetValue(workerId, out var before);
        _carrying[workerId] = carrying;

        if (!known || before == carrying) return CargoChange.None;
        return carrying ? CargoChange.PickedUp : CargoChange.Delivered;
    }

    public void Forget(int workerId) => _carrying.Remove(workerId);
}
