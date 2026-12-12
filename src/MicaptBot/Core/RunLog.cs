using System.Reflection;

namespace MicaptBot.Core;

/// <summary>Output folder of one match: results/&lt;timestamp&gt;/ at the repo root.</summary>
public sealed class RunLog : IDisposable
{
    private readonly StreamWriter _events;

    public string Directory { get; }

    public RunLog(string map, string mapHash, string race, string startLocation)
    {
        Directory = Path.Combine(FindRepoRoot(), "results", DateTime.Now.ToString("yyyyMMdd-HHmmss"));
        System.IO.Directory.CreateDirectory(Directory);

        // The SDK appends the commit hash to InformationalVersion ("1.0.0+<sha>").
        var version = typeof(RunLog).Assembly
            .GetCustomAttribute<AssemblyInformationalVersionAttribute>()?.InformationalVersion ?? "unknown";

        File.WriteAllLines(Path.Combine(Directory, "run.txt"), new[]
        {
            $"time={DateTime.Now:s}",
            $"map={map}",
            $"mapHash={mapHash}",
            $"race={race}",
            $"start={startLocation}",
            $"bot={version}",
        });

        _events = new StreamWriter(Path.Combine(Directory, "events.csv")) { AutoFlush = true };
        _events.WriteLine(WorkerEventTracker.Header);
    }

    public void WriteEvent(string line) => _events.WriteLine(line);

    public void Dispose() => _events.Dispose();

    private static string FindRepoRoot()
    {
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir != null; dir = dir.Parent)
        {
            if (File.Exists(Path.Combine(dir.FullName, "MicaptBot.slnx")))
                return dir.FullName;
        }

        return AppContext.BaseDirectory;
    }
}
