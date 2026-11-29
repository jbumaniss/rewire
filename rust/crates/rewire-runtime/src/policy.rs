//! Runtime safety budgets, not hardware latency guarantees or game tuning.
use std::time::Duration;

pub(crate) const INPUT_AGE_LIMIT: Duration = Duration::from_millis(100);
// Budget for two 100 ms bursts at 8 kHz, plus keyboard edges. Overflow fails closed.
pub(crate) const INPUT_QUEUE_CAPACITY: usize = 2048;
pub(crate) const CAPTURE_START_TIMEOUT: Duration = Duration::from_secs(5);
pub(crate) const CAPTURE_JOIN_TIMEOUT: Duration = Duration::from_secs(2);
// Covers SDK startup, capture startup, and bounded backend/capture cleanup.
pub(crate) const SESSION_JOIN_TIMEOUT: Duration = Duration::from_secs(90);
pub(crate) const JOIN_POLL: Duration = Duration::from_millis(10);
pub(crate) const SNAPSHOT_INTERVAL: Duration = Duration::from_millis(50);
pub(crate) const MAX_RECEIVE_WAIT: Duration = Duration::from_millis(5);
