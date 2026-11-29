import unittest

from rewire_core.activation import WindowActivation, WindowIdentity


class ActivationTests(unittest.TestCase):
    def setUp(self):
        self.activation = WindowActivation(own_pid=1)
        self.game = WindowIdentity(10, 2)
        self.other = WindowIdentity(11, 3)

    def test_hotkey_binds_and_does_not_repeat_while_held(self):
        self.assertTrue(self.activation.update(True, self.game))
        self.assertTrue(self.activation.update(True, self.game))
        self.assertTrue(self.activation.armed)
        self.assertTrue(self.activation.update(False, self.game))
        self.assertFalse(self.activation.update(True, self.game))
        self.assertFalse(self.activation.armed)

    def test_switching_windows_releases_and_resumes_only_same_window(self):
        self.activation.update(True, self.game)
        self.assertFalse(self.activation.update(False, self.other))
        self.assertTrue(self.activation.armed)
        self.assertFalse(self.activation.update(False, WindowIdentity(10, 3)))
        self.assertFalse(self.activation.update(False, WindowIdentity(11, 2)))
        self.assertTrue(self.activation.update(False, self.game))

    def test_no_target_or_own_window_does_not_arm(self):
        for target in (None, WindowIdentity(12, 1)):
            self.assertFalse(self.activation.update(True, target))
            self.assertFalse(self.activation.armed)
            self.activation.update(False, target)

    def test_disarm_while_away_and_error_reset(self):
        self.activation.update(True, self.game)
        self.activation.update(False, self.other)
        self.assertFalse(self.activation.update(True, self.other))
        self.activation.update(False, self.game)
        self.activation.update(True, self.game)
        self.activation.disarm()
        self.assertFalse(self.activation.update(True, self.game))
