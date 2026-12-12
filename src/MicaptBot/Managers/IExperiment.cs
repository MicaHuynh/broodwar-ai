using BWAPI.NET;

namespace MicaptBot.Managers;

/// <summary>What the bot needs from a running experiment.</summary>
public interface IExperiment
{
    void OnFrame(Game game);

    void EnemySeen(int frame);

    void Forget(int unitId);

    /// <summary>Writes the results if the match ended before the experiment did.</summary>
    void EndEarly(Game game);
}
