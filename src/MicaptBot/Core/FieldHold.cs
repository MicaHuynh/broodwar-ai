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
/// Either way it is sent on shortly before the miner is due to finish, judged by a fixed stint
/// length or by the miner's order timer (docs/decisions/0038 and 0039).
/// </summary>
public sealed class FieldHold
{
    /// <summary>A miner stops this many frames after its order timer reads the frames left (S23 tracks: 4 to 6).</summary>
    public const int TimerEndOffset = 5;

    private readonly double _holdPixels;
    private readonly int _releaseLeadFrames;
    private readonly int _stintFrames;
    private readonly int _spamEveryFrames;
    private readonly bool _byTimer;
    private readonly Dictionary<int, (int Worker, int Start, int End)> _miners = new();
    private readonly Dictionary<int, int> _held = new(); // worker -> frame of its last order
    private readonly Dictionary<int, int> _released = new(); // worker -> start frame of the miner it waited for

    /// <param name="holdPixels">Act when this close to the field centre; the miner pushes at about 48.</param>
    /// <param name="releaseLeadFrames">Send the worker on this many frames before the miner should finish.</param>
    /// <param name="stintFrames">Frames a worker mines when nothing disturbs it.</param>
    /// <param name="spamEveryFrames">0 stops the worker; more orders the gather again this often.</param>
    /// <param name="byTimer">Judge the miner's finish by its order timer instead of the stint length.</param>
    public FieldHold(double holdPixels, int releaseLeadFrames, int stintFrames, int spamEveryFrames = 0,
        bool byTimer = false)
    {
        _holdPixels = holdPixels;
        _releaseLeadFrames = releaseLeadFrames;
        _stintFrames = stintFrames;
        _spamEveryFrames = spamEveryFrames;
        _byTimer = byTimer;
    }

    /// <summary>Call for every worker on a field each frame, before <see cref="Decide"/>.</summary>
    public void ObserveMiner(int fieldId, int workerId, bool mining, int frame, int orderTimer = 0)
    {
        var known = _miners.TryGetValue(fieldId, out var miner);
        if (mining && !known)
        {
            miner = (workerId, frame, int.MaxValue);
            known = true;
        }
        else if (!mining && known && miner.Worker == workerId)
        {
            _miners.Remove(fieldId);
            return;
        }

        if (!known || miner.Worker != workerId) return;

        if (!_byTimer) miner.End = miner.Start + _stintFrames;
        else if (orderTimer > 0) miner.End = frame + orderTimer + TimerEndOffset;
        _miners[fieldId] = miner;
    }

    public HoldDecision Decide(int workerId, int fieldId, string order, bool carrying, double distanceToField, int frame)
    {
        var otherMiner = _miners.TryGetValue(fieldId, out var miner) && miner.Worker != workerId;
        var busyUntilRelease = otherMiner && (miner.End == int.MaxValue || miner.End - frame > _releaseLeadFrames);

        if (_held.TryGetValue(workerId, out var lastOrder))
        {
            if (!busyUntilRelease || carrying)
            {
                _held.Remove(workerId);
                if (carrying) return HoldDecision.None;

                if (otherMiner) _released[workerId] = miner.Start;
                return HoldDecision.Release;
            }

            if (_spamEveryFrames <= 0 || frame - lastOrder < _spamEveryFrames) return HoldDecision.Keep;

            _held[workerId] = frame;
            return HoldDecision.Regather;
        }

        // A spammed gather also holds a worker that comes in late: the order resets its timer, so the
        // game looks at the field again only after the miner has left (docs/decisions/0039).
        var waitedForThisMiner = otherMiner && _released.TryGetValue(workerId, out var start) && start == miner.Start;
        var mustWait = !waitedForThisMiner && (_spamEveryFrames > 0 ? otherMiner : busyUntilRelease);
        if (carrying || order != "MoveToMinerals" || distanceToField > _holdPixels || !mustWait)
            return HoldDecision.None;

        _held[workerId] = frame;
        return _spamEveryFrames > 0 ? HoldDecision.Regather : HoldDecision.Hold;
    }

    public void Forget(int workerId)
    {
        _held.Remove(workerId);
        _released.Remove(workerId);
        foreach (var (field, miner) in _miners)
            if (miner.Worker == workerId) _miners.Remove(field);
    }
}
