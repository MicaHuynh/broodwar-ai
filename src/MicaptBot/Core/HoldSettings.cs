namespace MicaptBot.Core;

/// <summary>Settings of <see cref="FieldHold"/>, read from the experiment file.</summary>
/// <param name="Pixels">Stop a worker this close to the centre of a busy field.</param>
/// <param name="ReleaseLeadFrames">Send it on this many frames before the miner should finish.</param>
/// <param name="StintFrames">Frames a worker mines when nothing disturbs it.</param>
public sealed record HoldSettings(int Pixels, int ReleaseLeadFrames, int StintFrames);