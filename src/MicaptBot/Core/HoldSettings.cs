namespace MicaptBot.Core;

/// <summary>Settings of <see cref="FieldHold"/>, read from the experiment file.</summary>
/// <param name="Pixels">Stop a worker this close to the centre of a busy field.</param>
/// <param name="ReleaseLeadFrames">Send it on this many frames before the miner should finish.</param>
/// <param name="StintFrames">Frames a worker mines when nothing disturbs it.</param>
/// <param name="SpamEveryFrames">0 stops the worker; more orders its gather again this often instead.</param>
/// <param name="ByTimer">Judge when the miner finishes by its order timer instead of the stint length.</param>
/// <param name="QuickChangeFrames">A stint after at most this many idle frames ends with the timer; 0 never.</param>
/// <param name="MinWaitFrames">Hold only a worker that would wait longer than this; 0 holds every one.</param>
/// <param name="ByBeat">With the timer: find the miner's end on its order beat (docs/decisions/0044).</param>
/// <param name="OnlySwitched">Hold only a worker the game sent to another field (docs/decisions/0050).</param>
public sealed record HoldSettings(int Pixels, int ReleaseLeadFrames, int StintFrames, int SpamEveryFrames = 0,
    bool ByTimer = false, int QuickChangeFrames = 0, int MinWaitFrames = 0, bool ByBeat = false,
    bool OnlySwitched = false);