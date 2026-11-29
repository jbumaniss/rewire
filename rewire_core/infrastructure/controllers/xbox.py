"""Xbox 360 virtual controller adapter."""
from .base import VGamepadOutput
from ...domain.controller_state import ControllerState


class XboxOutput(VGamepadOutput):
    def __init__(self, pad, api):
        super().__init__(pad)
        xb = api.XUSB_BUTTON
        self._buttons = {
            "CROSS": xb.XUSB_GAMEPAD_A, "CIRCLE": xb.XUSB_GAMEPAD_B,
            "SQUARE": xb.XUSB_GAMEPAD_X, "TRIANGLE": xb.XUSB_GAMEPAD_Y,
            "L1": xb.XUSB_GAMEPAD_LEFT_SHOULDER, "R1": xb.XUSB_GAMEPAD_RIGHT_SHOULDER,
            "L3": xb.XUSB_GAMEPAD_LEFT_THUMB, "R3": xb.XUSB_GAMEPAD_RIGHT_THUMB,
            "OPTIONS": xb.XUSB_GAMEPAD_START, "SHARE": xb.XUSB_GAMEPAD_BACK,
            "TOUCHPAD": xb.XUSB_GAMEPAD_BACK, "PS": xb.XUSB_GAMEPAD_GUIDE,
            "DUP": xb.XUSB_GAMEPAD_DPAD_UP, "DDOWN": xb.XUSB_GAMEPAD_DPAD_DOWN,
            "DLEFT": xb.XUSB_GAMEPAD_DPAD_LEFT, "DRIGHT": xb.XUSB_GAMEPAD_DPAD_RIGHT,
        }

    def _write(self, state: ControllerState) -> None:
        pad = self._pad
        for button in state.buttons:
            if button in self._buttons:
                pad.press_button(self._buttons[button])
        pad.left_trigger_float(state.lt)
        pad.right_trigger_float(state.rt)
        pad.left_joystick_float(*state.left_stick)
        pad.right_joystick_float(*state.right_stick)
