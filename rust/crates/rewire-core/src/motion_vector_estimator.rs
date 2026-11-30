//! Shared, time-based X/Y motion history. Both axes expire and reset together.
use std::collections::VecDeque;
use std::time::Duration;

#[derive(Default)]
pub(crate) struct MotionVectorEstimator {
    samples: VecDeque<(Duration, i32, i32)>,
    sum: [i64; 2],
    filtered: [f32; 2],
}

impl MotionVectorEstimator {
    fn expire(&mut self, now: Duration, window: Duration) {
        while self
            .samples
            .front()
            .is_some_and(|(at, _, _)| now.saturating_sub(*at) >= window)
        {
            if let Some((_, dx, dy)) = self.samples.pop_front() {
                self.sum[0] -= i64::from(dx);
                self.sum[1] -= i64::from(dy);
            }
        }
        if self.samples.is_empty() || self.sum == [0, 0] {
            self.filtered = [0.0; 2];
        }
    }

    pub(crate) fn feed(&mut self, at: Duration, dx: i32, dy: i32, window: Duration) {
        if dx == 0 && dy == 0 {
            return;
        }
        self.expire(at, window);
        if is_reversal(self.sum, dx, dy) {
            // Drop the entire previous stroke, not one coordinate of it.
            *self = Self::default();
        }
        let at = self.samples.back().map_or(at, |(last, _, _)| at.max(*last));
        self.samples.push_back((at, dx, dy));
        self.sum[0] += i64::from(dx);
        self.sum[1] += i64::from(dy);
    }

    pub(crate) fn velocity(&mut self, now: Duration, window: Duration, alpha: f32) -> [f32; 2] {
        self.expire(now, window);
        if self.sum == [0, 0] {
            return [0.0; 2];
        }
        let seconds = window.as_secs_f32();
        for (filtered, sum) in self.filtered.iter_mut().zip(self.sum) {
            let target = sum as f32 / seconds;
            *filtered += (target - *filtered) * alpha;
        }
        self.filtered
    }
}

/// Only strongly opposed vectors count as a reversal. A minor correction on
/// one axis must not erase the dominant movement. Cosine below -0.5 means an
/// angle greater than 120 degrees; the test is invariant under rotation.
fn is_reversal(sum: [i64; 2], dx: i32, dy: i32) -> bool {
    let (x, y) = (sum[0] as f64, sum[1] as f64);
    let (dx, dy) = (f64::from(dx), f64::from(dy));
    let dot = x * dx + y * dy;
    dot < -0.5 * x.hypot(y) * dx.hypot(dy)
}

#[cfg(test)]
mod tests {
    use super::*;

    const WINDOW: Duration = Duration::from_millis(8);

    #[test]
    fn axis_correction_keeps_paired_history_and_expiration() {
        let mut estimator = MotionVectorEstimator::default();
        estimator.feed(Duration::ZERO, 8, 4, WINDOW);
        estimator.feed(Duration::from_millis(2), 8, -1, WINDOW);
        let [x, y] = estimator.velocity(Duration::from_millis(3), WINDOW, 1.0);
        assert!((y / x - 3.0 / 16.0).abs() < 0.000001);
        let [x, y] = estimator.velocity(Duration::from_millis(8), WINDOW, 1.0);
        assert!((y / x + 1.0 / 8.0).abs() < 0.000001);
        assert_eq!(estimator.velocity(Duration::from_millis(10), WINDOW, 0.5), [0.0; 2]);
    }

    #[test]
    fn perpendicular_minor_correction_does_not_erase_dominant_motion() {
        let mut estimator = MotionVectorEstimator::default();
        estimator.feed(Duration::ZERO, 30, 1, WINDOW);
        estimator.feed(Duration::from_millis(1), 0, -1, WINDOW);
        let [x, y] = estimator.velocity(Duration::from_millis(2), WINDOW, 1.0);
        assert!(x > 0.0);
        assert_eq!(y, 0.0);
    }

    #[test]
    fn reversal_resets_both_axes_and_the_filter() {
        let mut estimator = MotionVectorEstimator::default();
        estimator.feed(Duration::ZERO, 30, 10, WINDOW);
        estimator.velocity(Duration::from_millis(1), WINDOW, 1.0);
        estimator.feed(Duration::from_millis(2), -3, 0, WINDOW);
        let [x, y] = estimator.velocity(Duration::from_millis(3), WINDOW, 0.5);
        assert!(x < 0.0);
        assert_eq!(y, 0.0);
    }

    #[test]
    fn rotation_preserves_reversal_policy_and_velocity() {
        let mut a = MotionVectorEstimator::default();
        let mut b = MotionVectorEstimator::default();
        for (i, (dx, dy)) in [(8, 4), (8, -1), (0, 1), (-4, -2)].into_iter().enumerate() {
            let at = Duration::from_millis(i as u64);
            a.feed(at, dx, dy, WINDOW);
            b.feed(at, -dy, dx, WINDOW);
            let [x, y] = a.velocity(at, WINDOW, 0.5);
            let [rx, ry] = b.velocity(at, WINDOW, 0.5);
            assert!((rx + y).abs() < 0.0001);
            assert!((ry - x).abs() < 0.0001);
        }
    }
}
