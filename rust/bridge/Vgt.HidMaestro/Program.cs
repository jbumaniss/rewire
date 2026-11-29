using HIDMaestro;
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

    if (args is ["--install-driver"])
    {
        using var context = new HMContext(HMBackend.Umdf2);
        context.InstallDriver();
        output.WriteLine("HIDMaestro driver installation requested successfully.");
        return 0;
    }
    if (args.Length != 0)
        throw new ArgumentException("Only --install-driver is supported.");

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
