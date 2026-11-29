import unittest
from rewire_core.detection.service import ConsecutiveEvidence, DetectionTarget


class DetectionTests(unittest.TestCase):
    def test_requires_two_consecutive_positive_frames(self):
        evidence = ConsecutiveEvidence()
        target = DetectionTarget(1, 1)
        self.assertFalse(evidence.observe(target, True))
        self.assertFalse(evidence.observe(target, None))
        self.assertFalse(evidence.observe(target, True))
        self.assertTrue(evidence.observe(target, True))

    def test_evidence_never_crosses_window_or_generation(self):
        evidence = ConsecutiveEvidence()
        for target in (DetectionTarget(1, 1), DetectionTarget(2, 1), DetectionTarget(2, 2), None):
            self.assertFalse(evidence.observe(target, True))
