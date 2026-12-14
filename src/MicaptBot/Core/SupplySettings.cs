namespace MicaptBot.Core;

/// <summary>The one supply building of a build-up run, read from the experiment file.</summary>
/// <param name="AtWorkers">Start once this many workers are complete; the newest of them builds.</param>
/// <param name="OffsetX">Columns from the depot's top left tile to the building's top left tile.</param>
/// <param name="OffsetY">Rows from the depot's top left tile to the building's top left tile.</param>
public sealed record SupplySettings(int AtWorkers, int OffsetX, int OffsetY);
