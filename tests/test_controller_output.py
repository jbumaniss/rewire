import unittest
from dataclasses import FrozenInstanceError
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

from rewire_core.domain.controller_state import ControllerState
from rewire_core.infrastructure.controllers import create_output
from rewire_core.infrastructure.controllers.playstation import PlayStationOutput
from rewire_core.infrastructure.controllers.xbox import XboxOutput


class FakeEnum:
    def __getattr__(self, name):
        return name


def fake_api():
    return SimpleNamespace(
        XUSB_BUTTON=FakeEnum(),
        DS4_BUTTONS=FakeEnum(),
        DS4_SPECIAL_BUTTONS=FakeEnum(),
        DS4_DPAD_DIRECTIONS=FakeEnum(),
        VX360Gamepad=Mock(),
        VDS4Gamepad=Mock(),
    )


class ControllerStateTests(unittest.TestCase):
    def test_normalized_immutable_state_and_indicators(self):
        state = ControllerState(
            buttons={"CROSS", "MODE", "LS_UP", "unknown"},
            lx=-1.5, ly=0.7, rx=0.123456, ry=float("nan"), lt=0.08, rt=2,
        )
        self.assertEqual(state.buttons, frozenset({"CROSS"}))
        self.assertEqual(state.left_stick, (-1.0, 0.7))
        self.assertEqual(state.right_stick, (0.123456, 0.0))
        self.assertEqual((state.lt, state.rt), (0.0, 1.0))
        self.assertEqual(state.active_indicators, {"CROSS", "R2", "LS_UP", "LS_LEFT"})
        with self.assertRaises(FrozenInstanceError):
            state.rx = 0

    def test_neutral_state(self):
        state = ControllerState()
        self.assertEqual(state.active_indicators, frozenset())
        self.assertEqual(state.left_stick, (0.0, 0.0))
        self.assertEqual(state.right_stick, (0.0, 0.0))


class ControllerOutputTests(unittest.TestCase):
    def test_xbox_preserves_axis_direction_and_float_precision(self):
        pad = Mock()
        output = XboxOutput(pad, fake_api())
        output.send(ControllerState(
            buttons={"CROSS", "TOUCHPAD"}, lx=-0.5, ly=1, rx=0.123456,
            ry=-0.234567, lt=0.6, rt=0.8,
        ))
        pad.press_button.assert_has_calls(
            [call("XUSB_GAMEPAD_A"), call("XUSB_GAMEPAD_BACK")], any_order=True
        )
        pad.left_joystick_float.assert_called_once_with(-0.5, 1)
        pad.right_joystick_float.assert_called_once_with(0.123456, -0.234567)
        pad.left_trigger_float.assert_called_once_with(0.6)
        pad.right_trigger_float.assert_called_once_with(0.8)
        self.assertEqual(pad.mock_calls[0], call.reset())
        self.assertEqual(pad.mock_calls[-1], call.update())
        pad.update.assert_called_once()

    def test_playstation_inverts_y_and_handles_special_buttons_and_dpad(self):
        pad = Mock()
        output = PlayStationOutput(pad, fake_api())
        output.send(ControllerState(
            buttons={"CROSS", "TOUCHPAD", "DUP", "DRIGHT"},
            lx=0.5, ly=0.7, rx=-0.25, ry=-0.4, lt=0.6, rt=0.04,
        ))
        pad.press_button.assert_has_calls(
            [call("DS4_BUTTON_CROSS"), call("DS4_BUTTON_TRIGGER_LEFT")], any_order=True
        )
        pad.press_special_button.assert_called_once_with("DS4_SPECIAL_BUTTON_TOUCHPAD")
        pad.directional_pad.assert_called_once_with("DS4_BUTTON_DPAD_NORTHEAST")
        pad.left_joystick_float.assert_called_once_with(0.5, -0.7)
        pad.right_joystick_float.assert_called_once_with(-0.25, 0.4)
        pad.left_trigger_float.assert_called_once_with(0.6)
        pad.right_trigger_float.assert_not_called()
        pad.update.assert_called_once()

    def test_neutral_report_releases_buttons_for_both_adapters(self):
        for adapter in (XboxOutput, PlayStationOutput):
            with self.subTest(adapter=adapter.__name__):
                pad = Mock()
                output = adapter(pad, fake_api())
                output.send(ControllerState(buttons={"CROSS"}, rt=1, lx=1))
                pad.reset_mock()
                output.send(ControllerState())
                pad.press_button.assert_not_called()
                pad.press_special_button.assert_not_called()
                pad.left_joystick_float.assert_called_once_with(0, 0)
                pad.right_joystick_float.assert_called_once_with(0, 0)
                self.assertEqual(pad.mock_calls[0], call.reset())
                self.assertEqual(pad.mock_calls[-1], call.update())

    def test_factory_selects_backend_without_real_driver(self):
        api = fake_api()
        with patch.dict("sys.modules", {"vgamepad": api}):
            self.assertIsInstance(create_output("xbox"), XboxOutput)
            self.assertIsInstance(create_output("ps"), PlayStationOutput)
            api.VX360Gamepad.assert_called_once()
            api.VDS4Gamepad.assert_called_once()
        with self.assertRaises(ValueError):
            create_output("invalid")

    def test_rumble_handler_forwards_values(self):
        pad = Mock()
        handler = Mock()
        output = PlayStationOutput(pad, fake_api())
        output.set_rumble_handler(handler)
        callback = pad.register_notification.call_args.kwargs["callback_function"]
        callback(None, None, 200, 100, None, None)
        handler.assert_called_once_with(200, 100)

    def test_close_neutralizes_output_once(self):
        pad = Mock()
        output = XboxOutput(pad, fake_api())
        output.close()
        output.close()
        self.assertEqual(pad.mock_calls, [call.reset(), call.update()])
