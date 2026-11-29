import unittest

from rewire_core.aim import Aim
from rewire_core.domain.settings import AimSettings


class AimResetTests(unittest.TestCase):
    def test_reset_discards_previous_movement(self):
        aim = Aim()
        config = AimSettings(sensitivity=11, window_ms=24)
        aim.feed(1.0, 20, -10)
        self.assertNotEqual(aim.step(1.001, 0.01, config), (0, 0))
        aim.reset()
        self.assertEqual(aim.step(1.002, 0.01, config), (0, 0))
        self.assertEqual(aim.ev, [])
        self.assertEqual((aim.debt_x, aim.debt_y, aim.sx, aim.sy), (0, 0, 0, 0))
