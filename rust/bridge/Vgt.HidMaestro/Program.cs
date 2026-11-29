using System.Security.Principal;
using System.Text;

const string protocol = "VGT/1";
// Keep the line protocol separate from any SDK console diagnostics.
using var output = new StreamWriter(Console.OpenStandardOutput(), new UTF8Encoding(false)) { AutoFlush = true };
Console.SetOut(Console.Error);
try
{
    using var identity = WindowsIdentity.GetCurrent();
    if (!new WindowsPrincipal(identity).IsInRole(WindowsBuiltInRole.Administrator))
        throw new InvalidOperationException("HIDMaestro controller creation requires an elevated headless console. No automatic elevation.");

    using (var session = new ControllerSession())
    {
        session.Submit(default);
        output.WriteLine(protocol + " ready");
        while (Console.ReadLine() is { } line)
        {
            if (line == "quit") break;
            session.Submit(Report.Parse(line));
            output.WriteLine("ok");
        }
    }
    output.WriteLine("closed");
    return 0;
}
catch (Exception error)
{
    Console.Error.WriteLine(error);
    output.WriteLine("error " + error.Message.Replace('\r', ' ').Replace('\n', ' '));
    return 1;
}
