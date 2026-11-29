using HIDMaestro;

internal sealed class ControllerSession : IDisposable
{
    private const string ProfileId = "xbox-360-wired";
    private readonly HMContext context;
    private readonly HMController controller;
    private readonly HMProfile profile;
    private readonly Dictionary<HMAxis, float> axes;

    public ControllerSession()
    {
        // Explicit UMDF2 on Windows x64. Never switch to a different USB driver
        // transport automatically. The SDK may deploy its UMDF2 packages.
        context = new HMContext(HMBackend.Umdf2);
        try
        {
            if (!context.IsDriverInstalled)
                throw new InvalidOperationException("HIDMaestro driver missing. Run vgt-hidmaestro.exe --install-driver explicitly from an elevated console.");
            context.LoadDefaultProfiles();
            profile = context.GetProfile(ProfileId)
                ?? throw new InvalidOperationException("Missing official Xbox 360 profile");
            if (profile.Sticks.Count != 2 || profile.Triggers.Count != 2)
                throw new InvalidOperationException("Unexpected Xbox profile axes");
            axes = HMGamepadStateHelpers.StandardAxes(profile);
            controller = context.CreateController(profile, null, HMBackend.Umdf2);
        }
        catch
        {
            context.Dispose();
            throw;
        }
    }

    public void Submit(Report report)
    {
        // The SDK accepts normalized 0..1 axes and owns native encoding.
        // VGT coordinates use Y-up; HID convention is Y-down.
        // Actual sign and resolution must be confirmed with XInput on Windows.
        axes[profile.Sticks[0].XAxis] = (report.Lx + 1f) / 2f;
        axes[profile.Sticks[0].YAxis] = (1f - report.Ly) / 2f;
        axes[profile.Sticks[1].XAxis] = (report.Rx + 1f) / 2f;
        axes[profile.Sticks[1].YAxis] = (1f - report.Ry) / 2f;
        axes[profile.Triggers[0].Axis] = report.Lt;
        axes[profile.Triggers[1].Axis] = report.Rt;
        controller.SubmitState(new HMGamepadState {
            Axes = axes, Buttons = report.Buttons, Hat = report.Hat
        });
    }

    public void Dispose()
    {
        try { Submit(default); }
        finally
        {
            try { controller.Dispose(); }
            finally { context.Dispose(); }
        }
    }
}
