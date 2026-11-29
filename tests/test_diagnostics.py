import unittest
from rewire_core.application.diagnostics import TimingMetrics


class TimingTests(unittest.TestCase):
    def test_earliest_pending_event_is_measured_and_intervals_reset(self):
        metrics = TimingMetrics()
        metrics.input(1.0)
        metrics.input(1.001)
        pending = metrics.take_pending()
        self.assertEqual(pending, 1.0)
        metrics.input(1.003)
        metrics.report(1.004, pending, 0.002)
        result = metrics.snapshot()
        self.assertEqual((result.events, result.reports), (3, 1))
        self.assertAlmostEqual(result.worst_wait_ms, 4)
        self.assertAlmostEqual(result.worst_gap_ms, 2)
        self.assertEqual(metrics.take_pending(), 1.003)
        self.assertEqual(metrics.snapshot().reports, 0)

    def test_focus_loss_discards_pending_input(self):
        metrics = TimingMetrics()
        metrics.input(1)
        metrics.reset_pending()
        self.assertIsNone(metrics.take_pending())
