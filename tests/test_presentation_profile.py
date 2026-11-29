import unittest

from rewire_core.mappings import TARGETS
from rewire_core.presentation.theme import PresentationProfile


class PresentationProfileTests(unittest.TestCase):
    def test_console_profiles_do_not_mutate_domain_mappings_or_each_other(self):
        before = dict(TARGETS)
        xbox = PresentationProfile("xbox")
        ps = PresentationProfile("ps")
        self.assertEqual(xbox.glyphs["CROSS"], "A")
        self.assertEqual(ps.glyphs["CROSS"], "✕")
        self.assertEqual(TARGETS, before)
        self.assertEqual(xbox.describe("foot", ("CROSS",))[0], "Jump")
        self.assertEqual(xbox.describe("foot", ("CROSS",))[2], "A")
