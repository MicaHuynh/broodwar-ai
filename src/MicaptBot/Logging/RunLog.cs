using System.Globalization;
using System.Reflection;
using MicaptBot.Core;

namespace MicaptBot.Logging;

/// <summary>Output folder of one match: data/raw/&lt;run_id&gt;/ at the repo root. Never overwrites.</summary>
public sealed class RunLog : IDisposable
{
    private readonly string _runFile;
    private BufferedLineWriter? _events;

    public string RunId { get; }
    public string Folder { get; }

    public RunLog(RunInfo info)
    {
        RunId = DateTime.Now.ToString("yyyyMMdd-HHmmss-fff", CultureInfo.InvariantCulture);
        Folder = Path.Combine(FindRepoRoot(), "data", "raw", RunId);
        Directory.CreateDirectory(Folder);

        _runFile = Path.Combine(Folder, "run.txt");
        AddRunLines(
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
    }

    /// <summary>Adds a line to events.csv, creating the file on the first call.</summary>
    public void AddEvent(string line)
    {
        if (_events == null)
        {
            _events = new BufferedLineWriter(CreateNew("events.csv"));
            _events.Add(WorkerEventTracker.Header);
        }

        _events.Add(line);
    }

    /// <summary>Writes a whole CSV file at once. Meant for one-off results, not for every frame.</summary>
    public void WriteCsv(string fileName, string header, IEnumerable<string> rows)
    {
        using var writer = CreateNew(fileName);
        writer.WriteLine(header);
        foreach (var row in rows) writer.WriteLine(row);
    }

    public void AddRunLines(params string[] lines) => File.AppendAllLines(_runFile, lines);

    public void Flush() => _events?.Flush();

    public void Finish(int frames, FrameTimer timer)
    {
        Flush();
        AddRunLines(string.Create(CultureInfo.InvariantCulture,
            $"frames={frames}\nslowest_frame_ms={timer.SlowestMs:F1}\nslowest_frame={timer.SlowestFrame}\nslow_frames={timer.SlowFrames}"));
    }

    public void Dispose() => _events?.Dispose();

    private StreamWriter CreateNew(string fileName) =>
        new(new FileStream(Path.Combine(Folder, fileName), FileMode.CreateNew, FileAccess.Write, FileShare.Read));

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
