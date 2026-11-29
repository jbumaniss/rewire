"""Virtual controller construction; hardware dependency is loaded only here."""
from .base import VGamepadOutput
from .playstation import PlayStationOutput
from .xbox import XboxOutput


def create_output(console: str) -> VGamepadOutput:
    if console not in ("xbox", "ps"):
        raise ValueError(f"Unsupported console: {console}")
    import vgamepad

    if console == "xbox":
        return XboxOutput(vgamepad.VX360Gamepad(), vgamepad)
    return PlayStationOutput(vgamepad.VDS4Gamepad(), vgamepad)
