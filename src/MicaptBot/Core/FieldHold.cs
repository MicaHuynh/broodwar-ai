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
/// length, by the miner's order timer (docs/decisions/0038 and 0039) or by its order beat (0044).
/// </summary>
public sealed class FieldHold
{
    /// <summary>A miner stops this many frames after its order timer reads the frames left (S23 tracks: 4 to 6).</summary>
    public const int TimerEndOffset = 5;

    /// <summary>After a quick change of miner the stint ends with the order timer instead (S26 tracks, docs/decisions/0040).</summary>
    public const int QuickTimerEndOffset = 0;

    /// <summary>
    /// No spammed gather this close before the release: BWAPI drops a repeat of a command still in
    /// flight, so the release would be lost (S30 tracks, docs/decisions/0045).
    /// </summary>
    public const int ReleaseGuardFrames = 3;

    private readonly double _holdPixels;
    private readonly int _releaseLeadFrames;
    private readonly int _stintFrames;
    private readonly int _spamEveryFrames;
    private readonly bool _byTimer;
    private readonly int _quickChangeFrames;
    private readonly int _minWaitFrames;
    private readonly MinerBeat? _beat;
    private readonly bool _onlySwitched;
    private readonly Dictionary<int, (int Worker, int Start, int End, int Offset, int TimerZero)> _miners = new();
    private readonly Dictionary<int, int> _lastMined = new(); // field -> last frame it was mined
    private readonly Dictionary<int, int> _held = new(); // worker -> frame of its last order
    private readonly Dictionary<int, int> _released = new(); // worker -> start frame of the miner it waited for

    /// <param name="holdPixels">Act when this close to the field centre; the miner pushes at about 48.</param>
    /// <param name="releaseLeadFrames">Send the worker on this many frames before the miner should finish.</param>
    /// <param name="stintFrames">Frames a worker mines when nothing disturbs it.</param>
    /// <param name="spamEveryFrames">0 stops the worker; more orders the gather again this often.</param>
    /// <param name="byTimer">Judge the miner's finish by its order timer instead of the stint length.</param>
    /// <param name="quickChangeFrames">
    /// With the timer: a stint that starts after the field stood idle at most this long ends with the
    /// timer, a later one 5 frames after it. 0 always assumes 5.
    /// </param>
    /// <param name="minWaitFrames">
    /// With a spammed gather: hold only a worker that would wait longer than this for the miner; 0 holds
    /// every worker that reaches a busy field (docs/decisions/0043).
    /// </param>
    /// <param name="byBeat">With the timer: find the end on the miner's order beat (docs/decisions/0044).</param>
    /// <param name="onlySwitched">
    /// Hold only a worker whose target the game moved to another field because its own was busy
    /// (docs/decisions/0048, 0050); a worker that reaches its field in time is left to the game's queue.
    /// </param>
    public FieldHold(double holdPixels, int releaseLeadFrames, int stintFrames, int spamEveryFrames = 0,
        bool byTimer = false, int quickChangeFrames = 0, int minWaitFrames = 0, bool byBeat = false,
        bool onlySwitched = false)
    {
        _onlySwitched = onlySwitched;
        _beat = byBeat ? new MinerBeat() : null;
        _minWaitFrames = minWaitFrames;
        _quickChangeFrames = quickChangeFrames;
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
            miner = (workerId, frame, int.MaxValue, EndOffset(fieldId, frame), 0);
            known = true;
        }
        else if (!mining && known && miner.Worker == workerId)
        {
            if (miner.TimerZero > 0) _beat?.Learn(workerId, miner.Start, frame - 1, miner.TimerZero);
            _miners.Remove(fieldId);
            _lastMined[fieldId] = frame - 1;
            return;
        }

        if (!known || miner.Worker != workerId) return;

        if (!_byTimer) miner.End = miner.Start + _stintFrames;
        else if (orderTimer > 0)
        {
            miner.TimerZero = frame + orderTimer;
            miner.End = _beat?.PredictEnd(workerId, miner.Start, miner.TimerZero) ?? miner.TimerZero + miner.Offset;
        }

        _miners[fieldId] = miner;
    }

    private int EndOffset(int fieldId, int start)
    {
        var quick = _quickChangeFrames > 0 && _lastMined.TryGetValue(fieldId, out var last)
            && start - last - 1 <= _quickChangeFrames;
        return quick ? QuickTimerEndOffset : TimerEndOffset;
    }

    /// <param name="switched">The worker's target is not its field: the game sent it elsewhere.</param>
    public HoldDecision Decide(int workerId, int fieldId, string order, bool carrying, double distanceToField, int frame,
        bool switched = false)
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
            if (miner.End != int.MaxValue && miner.End - _releaseLeadFrames - frame <= ReleaseGuardFrames)
                return HoldDecision.Keep;

            _held[workerId] = frame;
            return HoldDecision.Regather;
        }

        // A spammed gather also holds a worker that comes in late: the order resets its timer, so the
        // game looks at the field again only after the miner has left (docs/decisions/0039).
        var waitedForThisMiner = otherMiner && _released.TryGetValue(workerId, out var start) && start == miner.Start;
        var longWait = otherMiner && (miner.End == int.MaxValue || miner.End - frame > _minWaitFrames);
        var mustWait = !waitedForThisMiner && (_spamEveryFrames > 0 ? longWait : busyUntilRelease);
        if (carrying || order != "MoveToMinerals" || distanceToField > _holdPixels || !mustWait)
            return HoldDecision.None;
        if (_onlySwitched && !switched) return HoldDecision.None;

        _held[workerId] = frame;
        return _spamEveryFrames > 0 ? HoldDecision.Regather : HoldDecision.Hold;
    }

    public void Forget(int workerId)
    {
        _held.Remove(workerId);
        _released.Remove(workerId);
        _beat?.Forget(workerId);
        foreach (var (field, miner) in _miners)
            if (miner.Worker == workerId) _miners.Remove(field);
    }
}
