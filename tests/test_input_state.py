import unittest

from rewire_core.domain.input_state import InputState


class InputStateTests(unittest.TestCase):
    def test_held_key_repeats_do_not_restart(self):
        state = InputState()
        self.assertTrue(state.press("W", True, accept=True).started)
        self.assertFalse(state.press("W", True, accept=True).started)
        self.assertEqual(state.held(), {"W"})
        self.assertTrue(state.press("W", False, accept=False).swallowed)
        self.assertFalse(state.held())

    def test_focus_loss_neutralizes_input_without_losing_release_ownership(self):
        state = InputState()
        state.press("W", True, accept=True)
        state.release_game_inputs()
        self.assertFalse(state.active(0))
        self.assertTrue(state.press("W", True, accept=False).swallowed)
        self.assertFalse(state.press("W", True, accept=True).started)
        self.assertFalse(state.held())
        self.assertTrue(state.press("W", False, accept=False).swallowed)
        self.assertTrue(state.press("W", True, accept=True).started)

    def test_unowned_release_is_never_swallowed(self):
        state = InputState()
        self.assertFalse(state.press("W", True, accept=False).swallowed)
        self.assertFalse(state.press("W", False, accept=True).swallowed)

    def test_wheel_pulses_expire_and_clear_on_focus_loss(self):
        state = InputState()
        self.assertFalse(state.pulse("WheelUp", 0, 0.07, accept=False))
        self.assertTrue(state.pulse("WheelUp", 0, 0.07, accept=True))
        self.assertEqual(state.active(0.06), {"WheelUp"})
        self.assertFalse(state.active(0.07))
        state.pulse("WheelDown", 1, 0.07, accept=True)
        state.release_game_inputs()
        self.assertFalse(state.active(1))

    def test_key_passed_to_windows_before_activation_cannot_be_stolen_by_repeat(self):
        state = InputState()
        self.assertFalse(state.press("W", True, accept=False).swallowed)
        self.assertFalse(state.press("W", True, accept=True).swallowed)
        self.assertFalse(state.active(0))
        self.assertFalse(state.press("W", False, accept=True).swallowed)
        self.assertTrue(state.press("W", True, accept=True).started)
