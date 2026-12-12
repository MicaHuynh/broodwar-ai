namespace MicaptBot.Logging;

/// <summary>
/// Keeps lines in memory and writes them in batches, so the frame path does no file I/O.
/// Locked because the process-exit handler flushes from another thread.
/// </summary>
public sealed class BufferedLineWriter : IDisposable
{
    private readonly List<string> _pending = new();
    private readonly object _gate = new();
    private readonly TextWriter _writer;
    private bool _disposed;

    public BufferedLineWriter(TextWriter writer) => _writer = writer;

    public void Add(string line)
    {
        lock (_gate)
        {
            if (!_disposed) _pending.Add(line);
        }
    }

    public void Flush()
    {
        lock (_gate)
        {
            if (_disposed) return;
            foreach (var line in _pending) _writer.WriteLine(line);
            _pending.Clear();
            _writer.Flush();
        }
    }

    public void Dispose()
    {
        lock (_gate)
        {
            if (_disposed) return;
            Flush();
            _writer.Dispose();
            _disposed = true;
        }
    }
}
