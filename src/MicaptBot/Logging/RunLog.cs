using System.Globalization;
using System.Reflection;
using MicaptBot.Core;

namespace MicaptBot.Logging;

/// <summary>Output folder of one match: data/raw/&lt;run_id&gt;/ at the repo root. Never overwrites.</summary>
public sealed class RunLog : IDisposable
{
    private readonly string _runFile;
    private readonly Dictionary<string, BufferedLineWriter> _writers = new();

    public string RunId { get; }
    public string Folder { get; }
    public string BotVersion { get; } = ReadVersion();
    public string GitDirty { get; } = ReadMetadata("GitDirty");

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
            $"bot={BotVersion}",
            $"git_dirty={GitDirty}");
    }

    public void AddEvent(string line) => AddRow("events.csv", WorkerEventTracker.Header, line);

    /// <summary>Buffers a CSV row; the file is created with its header on the first one.</summary>
    public void AddRow(string fileName, string header, string row)
    {
        if (!_writers.TryGetValue(fileName, out var writer))
        {
            _writers[fileName] = writer = new BufferedLineWriter(CreateNew(fileName));
            writer.Add(header);
        }

        writer.Add(row);
    }

    /// <summary>Writes a whole CSV file at once. Meant for one-off results, not for every frame.</summary>
    public void WriteCsv(string fileName, string header, IEnumerable<string> rows)
    {
        using var writer = CreateNew(fileName);
        writer.WriteLine(header);
        foreach (var row in rows) writer.WriteLine(row);
    }

    public void AddRunLines(params string[] lines) => File.AppendAllLines(_runFile, lines);

    public void Flush()
    {
        foreach (var writer in _writers.Values) writer.Flush();
    }

    public void Finish(int frames, FrameTimer timer)
    {
        Flush();
        AddRunLines(string.Create(CultureInfo.InvariantCulture,
            $"frames={frames}\nslowest_frame_ms={timer.SlowestMs:F1}\nslowest_frame={timer.SlowestFrame}\nslow_frames={timer.SlowFrames}"));
    }

    public void Dispose()
    {
        foreach (var writer in _writers.Values) writer.Dispose();
    }

    public static string FindRepoRoot()
    {
        for (var dir = new DirectoryInfo(AppContext.BaseDirectory); dir != null; dir = dir.Parent)
        {
            if (File.Exists(Path.Combine(dir.FullName, "MicaptBot.slnx")))
                return dir.FullName;
        }

        Console.Error.WriteLine($"Repo root not found; using the executable's folder: {AppContext.BaseDirectory}");
        return AppContext.BaseDirectory;
    }

    private StreamWriter CreateNew(string fileName) =>
        new(new FileStream(Path.Combine(Folder, fileName), FileMode.CreateNew, FileAccess.Write, FileShare.Read));

    // The SDK appends the commit hash to InformationalVersion ("1.0.0+<sha>").
    private static string ReadVersion() => typeof(RunLog).Assembly
        .GetCustomAttribute<AssemblyInformationalVersionAttribute>()?.InformationalVersion ?? "unknown";

    private static string ReadMetadata(string key) => typeof(RunLog).Assembly
        .GetCustomAttributes<AssemblyMetadataAttribute>()
        .FirstOrDefault(a => a.Key == key)?.Value ?? "unknown";
}
