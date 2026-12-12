using MicaptBot.Logging;

namespace MicaptBot.Tests;

public class BufferedLineWriterTests
{
    [Fact]
    public void NothingIsWrittenBeforeFlush()
    {
        var output = new StringWriter();
        var writer = new BufferedLineWriter(output);

        writer.Add("a");

        Assert.Equal("", output.ToString());
    }

    [Fact]
    public void FlushWritesEachLineOnce()
    {
        var output = new StringWriter();
        var writer = new BufferedLineWriter(output);
        writer.Add("a");
        writer.Flush();
        writer.Add("b");
        writer.Flush();

        Assert.Equal($"a{Environment.NewLine}b{Environment.NewLine}", output.ToString());
    }

    [Fact]
    public void DisposeWritesPendingLinesAndIgnoresLaterCalls()
    {
        var output = new StringWriter();
        var writer = new BufferedLineWriter(output);
        writer.Add("a");

        writer.Dispose();
        writer.Add("b");
        writer.Flush();

        Assert.Equal($"a{Environment.NewLine}", output.ToString());
    }
}
