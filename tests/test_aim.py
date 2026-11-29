import math
import unittest
from dataclasses import replace

from rewire_core.aim import Aim
from rewire_core.domain.settings import AimSettings


class AimTests(unittest.TestCase):
    def setUp(self):
        self.settings = AimSettings(sensitivity=11, window_ms=16, smoothing_ms=0)

    def sample(self, dx, dy, settings=None, aiming=False):
        aim = Aim()
        aim.feed(1.0, dx, dy)
        return aim.step(1.001, 0.001, settings or self.settings, aiming=aiming)

    def test_reset_discards_previous_movement(self):
        aim = Aim()
        aim.feed(1, 20, -10)
        self.assertNotEqual(aim.step(1.001, 0.01, self.settings), (0, 0))
        aim.reset()
        self.assertEqual(aim.step(1.002, 0.01, self.settings), (0, 0))

    def test_sub_byte_precision_and_small_motion(self):
        config = replace(self.settings, sensitivity=1, full_scale_cps=100000, anti_deadzone=0)
        x, y = self.sample(1, 0, config)
        self.assertGreater(x, 0)
        self.assertLess(x, 1 / 127)
        self.assertEqual(y, 0)
        self.assertNotEqual(x, round(x * 127) / 127)

    def test_direction_and_radial_saturation(self):
        x, y = self.sample(-10000, 10000)
        self.assertLess(x, 0)
        self.assertGreater(y, 0)
        self.assertAlmostEqual(math.hypot(x, y), 1)
        self.assertAlmostEqual(abs(x), abs(y))

    def test_aim_sensitivity_is_independent(self):
        config = replace(self.settings, anti_deadzone=0, aim_horizontal=2, aim_vertical=0.5)
        look_x, look_y = self.sample(1, 1, config)
        aim_x, aim_y = self.sample(1, 1, config, aiming=True)
        self.assertAlmostEqual(aim_x, look_x * 2)
        self.assertAlmostEqual(aim_y, look_y * 0.5)

    def test_idle_stops_immediately_at_window_expiry(self):
        aim = Aim()
        config = replace(self.settings, smoothing_ms=6)
        aim.feed(1, 5, 2)
        self.assertNotEqual(aim.step(1.001, 0.001, config), (0, 0))
        self.assertEqual(aim.step(1.017, 0.016, config), (0, 0))
        self.assertEqual(aim.step(2, 0.01, config), (0, 0))

    def test_smoothing_reduces_initial_velocity_not_direction(self):
        config = replace(self.settings, anti_deadzone=0, smoothing_ms=6)
        raw_x, _ = self.sample(2, 0, replace(config, smoothing_ms=0))
        smooth_x, y = self.sample(2, 0, config)
        self.assertGreater(smooth_x, 0)
        self.assertLess(smooth_x, raw_x)
        self.assertEqual(y, 0)

    def test_rolling_counts_expire_independently(self):
        aim = Aim()
        config = replace(self.settings, anti_deadzone=0)
        aim.feed(1.0, 2, 0)
        aim.feed(1.010, 1, 0)
        first, _ = aim.step(1.011, 0.001, config)
        second, _ = aim.step(1.017, 0.006, config)
        self.assertAlmostEqual(first, second * 3)
        self.assertEqual(aim.step(1.027, 0.010, config), (0, 0))

    def test_invalid_events_do_not_produce_motion(self):
        aim = Aim()
        aim.feed(1, float("nan"), 0)
        aim.feed(1, 0, 0)
        self.assertEqual(aim.step(1.001, 0.001, self.settings), (0, 0))

    def test_opposing_counts_cancel_without_filter_drift(self):
        aim = Aim()
        config = replace(self.settings, smoothing_ms=6)
        aim.feed(1, 5, 0)
        self.assertGreater(aim.step(1.001, 0.001, config)[0], 0)
        aim.feed(1.002, -5, 0)
        self.assertEqual(aim.step(1.003, 0.002, config), (0, 0))
