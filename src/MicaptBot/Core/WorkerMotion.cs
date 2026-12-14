namespace MicaptBot.Core;

/// <summary>Movement state of a worker in one frame.</summary>
/// <param name="Angle">Facing in radians, as BWAPI reports it.</param>
/// <param name="OrderTimer">BWAPI's countdown until the game processes the current order again.</param>
/// <param name="MoveX">Where the unit is moving to (BWAPI getTargetPosition), likewise MoveY.</param>
/// <param name="OrderX">The position of the current order's target (BWAPI getOrderTargetPosition), likewise OrderY.</param>
public readonly record struct WorkerMotion(double VelocityX, double VelocityY, double Angle, int OrderTimer,
    int MoveX = 0, int MoveY = 0, int OrderX = 0, int OrderY = 0);
