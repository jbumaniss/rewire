//! Aggregate native pipeline timing; raw traces are owned by a separate writer.
use serde::{Deserialize, Serialize};
use std::time::Duration;

pub const LATENCY_BUCKET_UPPER_MS: [f64; 9] = [0.25, 0.5, 1.0, 2.0, 4.0, 8.0, 16.0, 32.0, 64.0];

#[derive(Debug, Default, Clone, Serialize, Deserialize)]
pub struct Timing {
    pub count: u64,
    pub total_ms: f64,
    pub max_ms: f64,
    pub buckets: [u64; 10],
}

impl Timing {
    pub(crate) fn record(&mut self, duration: Duration) {
        let ms = duration.as_secs_f64() * 1000.0;
        self.count += 1;
        self.total_ms += ms;
        self.max_ms = self.max_ms.max(ms);
        let index = LATENCY_BUCKET_UPPER_MS
            .iter()
            .position(|bound| ms <= *bound)
            .unwrap_or(LATENCY_BUCKET_UPPER_MS.len());
        self.buckets[index] += 1;
    }
}

#[derive(Debug, Default, Clone, Serialize, Deserialize)]
pub struct Diagnostics {
    pub target_hz: u16,
    pub trace_available: bool,
    pub trace_dropped: u64,
    pub fine_timer_acquired: bool,
    pub active_ticks: u64,
    pub motion_ticks: u64,
    pub motion_packets: u64,
    pub mouse_distance_counts: f64,
    pub input_queue: Timing,
    pub motion_packet_gap: Timing,
    pub active_tick_interval: Timing,
    pub translation: Timing,
    pub bridge_submission: Timing,
    pub motion_to_report: Timing,
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn histogram_accounts_for_boundaries_and_overflow() {
        let mut timing = Timing::default();
        for ms in [250, 251, 2000, 65000] {
            timing.record(Duration::from_micros(ms));
        }
        assert_eq!(timing.count, 4);
        assert_eq!(timing.buckets[0], 1);
        assert_eq!(timing.buckets[1], 1);
        assert_eq!(timing.buckets[3], 1);
        assert_eq!(timing.buckets[9], 1);
        assert_eq!(timing.max_ms, 65.0);
        assert_eq!(timing.buckets.iter().sum::<u64>(), timing.count);
    }
}
