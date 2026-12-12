namespace MicaptBot.Core;

/// <summary>Movement state of a worker in one frame.</summary>
/// <param name="Angle">Facing in radians, as BWAPI reports it.</param>
/// <param name="OrderTimer">BWAPI's countdown until the game processes the current order again.</param>
public readonly record struct WorkerMotion(double VelocityX, double VelocityY, double Angle, int OrderTimer);
