namespace MicaptBot.Core;

/// <summary>What <see cref="FieldHold"/> wants done with a worker this frame.</summary>
public enum HoldDecision
{
    None, // not held: other rules apply
    Hold, // stop it now, short of the field
    Keep, // it is held: give no order
    Regather, // order the gather again and keep holding
    Release, // order the gather now and stop holding
}

/// <summary>
/// Keeps a worker from being pushed off its spot while another worker mines its field. A worker
/// that walks up to a busy field is pushed off by the miner a pixel or two at a time and then
/// mines from the wrong spot, which makes it stall at the depot (docs/decisions/0035). It either
/// stops short of the field or, with a spam interval, has its gather ordered again every few
/// frames so it never drops into ResetCollision, where the push happens (docs/decisions/0037).
/// Either way it is sent on shortly before the miner is due to finish.
/// </summary>
public sealed class FieldHold
{
    private readonly double _holdPixels;
    private readonly int _releaseFrame;
    private readonly int _spamEveryFrames;
    private readonly Dictionary<int, (int Worker, int Start)> _miners = new();
    private readonly Dictionary<int, int> _held = new(); // worker -> frame of its last order

    /// <param name="holdPixels">Act when this close to the field centre; the miner pushes at about 48.</param>
    /// <param name="releaseLeadFrames">Send the worker on this many frames before the miner should finish.</param>
    /// <param name="stintFrames">Frames a worker mines when nothing disturbs it.</param>
    /// <param name="spamEveryFrames">0 stops the worker; more orders the gather again this often.</param>
    public FieldHold(double holdPixels, int releaseLeadFrames, int stintFrames, int spamEveryFrames = 0)
    {
        _holdPixels = holdPixels;
        _releaseFrame = stintFrames - releaseLeadFrames;
        _spamEveryFrames = spamEveryFrames;
    }

    /// <summary>Call for every worker on a field each frame, before <see cref="Decide"/>.</summary>
    public void ObserveMiner(int fieldId, int workerId, bool mining, int frame)
    {
        var known = _miners.TryGetValue(fieldId, out var miner);
        if (mining && !known) _miners[fieldId] = (workerId, frame);
        else if (!mining && known && miner.Worker == workerId) _miners.Remove(fieldId);
    }

    public HoldDecision Decide(int workerId, int fieldId, string order, bool carrying, double distanceToField, int frame)
    {
        var busyUntilRelease = _miners.TryGetValue(fieldId, out var miner) && miner.Worker != workerId
            && frame - miner.Start < _releaseFrame;

        if (_held.TryGetValue(workerId, out var lastOrder))
        {
            if (!busyUntilRelease || carrying)
            {
                _held.Remove(workerId);
                return carrying ? HoldDecision.None : HoldDecision.Release;
            }

            if (_spamEveryFrames <= 0 || frame - lastOrder < _spamEveryFrames) return HoldDecision.Keep;

            _held[workerId] = frame;
            return HoldDecision.Regather;
        }

        if (carrying || order != "MoveToMinerals" || distanceToField > _holdPixels || !busyUntilRelease)
            return HoldDecision.None;

        _held[workerId] = frame;
        return _spamEveryFrames > 0 ? HoldDecision.Regather : HoldDecision.Hold;
    }

    public void Forget(int workerId)
    {
        _held.Remove(workerId);
        foreach (var (field, miner) in _miners)
            if (miner.Worker == workerId) _miners.Remove(field);
    }
}
