using System.Globalization;
using HIDMaestro;

internal readonly record struct Report(ushort Mask, float Lx, float Ly, float Rx, float Ry, float Lt, float Rt)
{
    public static Report Parse(string line)
    {
        var fields = line.Split(' ', StringSplitOptions.RemoveEmptyEntries);
        if (fields.Length != 8 || fields[0] != "report")
            throw new FormatException("Invalid VGT/1 report");
        var mask = ushort.Parse(fields[1], CultureInfo.InvariantCulture);
        if ((mask & 0x8000) != 0) throw new FormatException("Unknown button bit");
        return new Report(mask, Number(fields[2], -1, 1), Number(fields[3], -1, 1),
            Number(fields[4], -1, 1), Number(fields[5], -1, 1),
            Number(fields[6], 0, 1), Number(fields[7], 0, 1));
    }

    private static float Number(string field, float min, float max)
    {
        var value = float.Parse(field, CultureInfo.InvariantCulture);
        if (!float.IsFinite(value) || value < min || value > max)
            throw new FormatException("Axis out of range");
        return value;
    }

    private bool Pressed(int bit) => (Mask & (1 << bit)) != 0;

    public HMButton Buttons
    {
        get
        {
            var buttons = HMButton.None;
            foreach (var (bit, button) in ButtonMap)
                if (Pressed(bit)) buttons |= button;
            return buttons;
        }
    }

    private static readonly (int, HMButton)[] ButtonMap =
    [
        (0, HMButton.A), (1, HMButton.B), (2, HMButton.X), (3, HMButton.Y),
        (4, HMButton.LeftBumper), (5, HMButton.RightBumper), (6, HMButton.Back),
        (7, HMButton.Start), (8, HMButton.LeftStick), (9, HMButton.RightStick),
        (10, HMButton.Guide)
    ];

    public HMHat Hat => ((Pressed(14) ? 1 : 0) - (Pressed(13) ? 1 : 0),
                         (Pressed(11) ? 1 : 0) - (Pressed(12) ? 1 : 0)) switch
    {
        (0, 1) => HMHat.North, (1, 1) => HMHat.NorthEast,
        (1, 0) => HMHat.East, (1, -1) => HMHat.SouthEast,
        (0, -1) => HMHat.South, (-1, -1) => HMHat.SouthWest,
        (-1, 0) => HMHat.West, (-1, 1) => HMHat.NorthWest,
        _ => HMHat.None
    };
}
