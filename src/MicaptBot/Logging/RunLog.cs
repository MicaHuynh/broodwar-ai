using System.Globalization;
using System.Reflection;
using MicaptBot.Core;

namespace MicaptBot.Logging;

/// <summary>Output folder of one match: data/raw/&lt;run_id&gt;/ at the repo root. Never overwrites.</summary>
public sealed class RunLog : IDisposable
{
    private readonly BufferedLineWriter _events;
    private readonly string _runFile;

    public string RunId { get; }
    public string Folder { get; }

    public RunLog(RunInfo info)
    {
        RunId = DateTime.Now.ToString("yyyyMMdd-HHmmss-fff", CultureInfo.InvariantCulture);
        Folder = Path.Combine(FindRepoRoot(), "data", "raw", RunId);
        Directory.CreateDirectory(Folder);

        _runFile = Path.Combine(Folder, "run.txt");
        AppendRunLines(
            $"run_id={RunId}",
            $"time={DateTime.Now:s}",
            $"map={info.Map}",
            $"map_hash={info.MapHash}",
            $"race={info.Race}",
            $"start={info.StartLocation}",
            $"experiment={info.Experiment}",
            $"variant={info.Variant}",
            $"workers={info.Workers}",
            $"bot={ReadVersion()}",
            $"git_dirty={ReadMetadata("GitDirty")}");

        var stream = new FileStream(Path.Combine(Folder, "events.csv"), FileMode.CreateNew, FileAccess.Write, FileShare.Read);
        _events = new BufferedLineWriter(new StreamWriter(stream));
        _events.Add(WorkerEventTracker.Header);
    }

    public void AddEvent(string line) => _events.Add(line);

    public void Flush() => _events.Flush();

    public void Finish(int frames, FrameTimer timer)
    {
        _events.Flush();
        AppendRunLines(string.Create(CultureInfo.InvariantCulture,
            $"frames={frames}\nslowest_frame_ms={timer.SlowestMs:F1}\nslowest_frame={timer.SlowestFrame}\nslow_frames={timer.SlowFrames}"));
    }

    public void Dispose() => _events.Dispose();

    private void AppendRunLines(params string[] lines) => File.AppendAllLines(_runFile, lines);

    // The SDK appends the commit hash to InformationalVersion ("1.0.0+<sha>").
    private static string ReadVersion() => typeof(RunLog).Assembly
        .GetCustomAttribute<AssemblyInformationalVersionAttribute>()?.InformationalVersion ?? "unknown";

    private static string ReadMetadata(string key) => typeof(RunLog).Assembly
        .GetCustomAttributes<AssemblyMetadataAttribute>()
        .FirstOrDefault(a => a.Key == key)?.Value ?? "unknown";

    private static string FindRepoRoot()
    {
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir != null; dir = dir.Parent)
        {
            if (File.Exists(Path.Combine(dir.FullName, "MicaptBot.slnx")))
                return dir.FullName;
        }

        Console.Error.WriteLine($"Repo root not found; writing data next to the executable: {AppContext.BaseDirectory}");
        return AppContext.BaseDirectory;
    }
}
