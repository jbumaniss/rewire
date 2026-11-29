"""DualShock 4 virtual controller adapter."""
from .base import VGamepadOutput
from ...domain.controller_state import ControllerState


class PlayStationOutput(VGamepadOutput):
    def __init__(self, pad, api):
        super().__init__(pad)
        b = api.DS4_BUTTONS
        s = api.DS4_SPECIAL_BUTTONS
        d = api.DS4_DPAD_DIRECTIONS
        self._buttons = {
            "CROSS": b.DS4_BUTTON_CROSS, "CIRCLE": b.DS4_BUTTON_CIRCLE,
            "SQUARE": b.DS4_BUTTON_SQUARE, "TRIANGLE": b.DS4_BUTTON_TRIANGLE,
            "L1": b.DS4_BUTTON_SHOULDER_LEFT, "R1": b.DS4_BUTTON_SHOULDER_RIGHT,
            "L3": b.DS4_BUTTON_THUMB_LEFT, "R3": b.DS4_BUTTON_THUMB_RIGHT,
            "OPTIONS": b.DS4_BUTTON_OPTIONS, "SHARE": b.DS4_BUTTON_SHARE,
        }
        self._special = {"PS": s.DS4_SPECIAL_BUTTON_PS, "TOUCHPAD": s.DS4_SPECIAL_BUTTON_TOUCHPAD}
        self._dpad = {
            (0, 1): d.DS4_BUTTON_DPAD_NORTH, (1, 1): d.DS4_BUTTON_DPAD_NORTHEAST,
            (1, 0): d.DS4_BUTTON_DPAD_EAST, (1, -1): d.DS4_BUTTON_DPAD_SOUTHEAST,
            (0, -1): d.DS4_BUTTON_DPAD_SOUTH, (-1, -1): d.DS4_BUTTON_DPAD_SOUTHWEST,
            (-1, 0): d.DS4_BUTTON_DPAD_WEST, (-1, 1): d.DS4_BUTTON_DPAD_NORTHWEST,
            (0, 0): d.DS4_BUTTON_DPAD_NONE,
        }
        self._left_trigger = b.DS4_BUTTON_TRIGGER_LEFT
        self._right_trigger = b.DS4_BUTTON_TRIGGER_RIGHT

    def _write(self, state: ControllerState) -> None:
        pad = self._pad
        for button in state.buttons:
            if button in self._buttons:
                pad.press_button(self._buttons[button])
            elif button in self._special:
                pad.press_special_button(self._special[button])
        if state.lt > 0:
            pad.press_button(self._left_trigger)
            pad.left_trigger_float(state.lt)
        if state.rt > 0:
            pad.press_button(self._right_trigger)
            pad.right_trigger_float(state.rt)
        hx = int("DRIGHT" in state.buttons) - int("DLEFT" in state.buttons)
        hy = int("DUP" in state.buttons) - int("DDOWN" in state.buttons)
        pad.directional_pad(self._dpad[hx, hy])
        pad.left_joystick_float(state.lx, -state.ly)
        pad.right_joystick_float(state.rx, -state.ry)
