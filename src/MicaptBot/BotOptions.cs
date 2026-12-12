using MicaptBot.Core;
using MicaptBot.Logging;

namespace MicaptBot;

/// <summary>Command line: [--debug] [--survey | --experiment &lt;name&gt; [--runs &lt;n&gt;]].</summary>
public sealed record BotOptions(bool Debug, bool Survey, ExperimentConfig? Experiment, int Runs)
{
    public static BotOptions Parse(string[] args)
    {
        var name = Value(args, "--experiment");
        var experiment = name == null
            ? null
            : ExperimentConfig.Parse(File.ReadAllText(
                Path.Combine(RunLog.FindRepoRoot(), "experiments", $"{name}.json")));

        var runs = int.TryParse(Value(args, "--runs"), out var parsed) && parsed > 0 ? parsed : 1;
        return new BotOptions(args.Contains("--debug"), args.Contains("--survey"), experiment, runs);
    }

    private static string? Value(string[] args, string flag)
    {
        var index = Array.IndexOf(args, flag);
        if (index < 0) return null;
        if (index + 1 >= args.Length) throw new ArgumentException($"{flag} needs a value");

        return args[index + 1];
    }
}
