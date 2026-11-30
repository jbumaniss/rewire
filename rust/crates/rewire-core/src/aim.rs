//! Time-based velocity estimation; independent of controller report frequency.
use crate::controller::Stick;
use crate::response_curve::{accelerated_radius, response, valid_gains, valid_points};
use serde::{Deserialize, Serialize};
use std::collections::VecDeque;
use std::time::Duration;

const DEFAULT_WINDOW_MS: f32 = 16.0;

#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
#[serde(default)]
pub struct AimSettings {
    pub horizontal: f32,
    pub vertical: f32,
    pub full_scale_cps: f32,
    pub left_trigger_gain: f32,
    pub deadzone: f32,
    pub curve: f32,
    pub response_points: Option<[f32; 3]>,
    pub precision_gain: f32,
    pub fast_turn_gain: f32,
    pub smoothing_ms: f32,
    pub window_ms: f32,
    pub invert_y: bool,
}

impl Default for AimSettings {
    fn default() -> Self {
        Self {
            horizontal: 1.0,
            vertical: 1.0,
            full_scale_cps: 12000.0,
            left_trigger_gain: 1.0,
            deadzone: 0.0,
            curve: 1.0,
            response_points: None,
            precision_gain: 1.0,
            fast_turn_gain: 1.0,
            smoothing_ms: 4.0,
            window_ms: DEFAULT_WINDOW_MS,
            invert_y: false,
        }
    }
}

impl AimSettings {
    // Convert in f64 so an integral millisecond window is not rounded
    // one nanosecond above its intended expiry boundary by f32 division.
    fn sample_window(self) -> Duration {
        Duration::from_secs_f64(f64::from(self.window_ms) / 1000.0)
    }

    pub fn valid(self) -> bool {
        (0.05..=100.0).contains(&self.horizontal)
            && (0.05..=100.0).contains(&self.vertical)
            && (100.0..=100000.0).contains(&self.full_scale_cps)
            && (0.25..=4.0).contains(&self.left_trigger_gain)
            && (0.0..=0.9).contains(&self.deadzone)
            && (0.2..=5.0).contains(&self.curve)
            && self.response_points.is_none_or(valid_points)
            && valid_gains(self.precision_gain, self.fast_turn_gain)
            && (0.0..=100.0).contains(&self.smoothing_ms)
            && (2.0..=60.0).contains(&self.window_ms)
    }
}

/// One direction of recent counts. Reset on reversal, so a previous stroke
/// cannot delay or cancel a new stroke in the opposite direction.
#[derive(Default)]
struct Axis {
    samples: VecDeque<(Duration, i32)>,
    sum: i64,
    filtered: f32,
}

impl Axis {
    fn expire(&mut self, now: Duration, window: Duration) {
        while self
            .samples
            .front()
            .is_some_and(|(at, _)| now.saturating_sub(*at) >= window)
        {
            if let Some((_, count)) = self.samples.pop_front() {
                self.sum -= i64::from(count);
            }
        }
        if self.samples.is_empty() {
            self.sum = 0;
            self.filtered = 0.0;
        }
    }

    fn feed(&mut self, at: Duration, count: i32, window: Duration) {
        if count == 0 {
            return;
        }
        self.expire(at, window);
        if self.sum.signum() != 0 && self.sum.signum() != i64::from(count.signum()) {
            *self = Self::default();
        }
        // The runtime supplies monotonically ordered timestamps.
        let at = self.samples.back().map_or(at, |(last, _)| at.max(*last));
        self.samples.push_back((at, count));
        self.sum += i64::from(count);
    }

    fn velocity(&mut self, now: Duration, window: Duration, alpha: f32) -> f32 {
        self.expire(now, window);
        if self.samples.is_empty() {
            return 0.0;
        }
        let target = self.sum as f32 / window.as_secs_f32();
        self.filtered += (target - self.filtered) * alpha;
        self.filtered
    }
}

#[derive(Default)]
pub struct Aim {
    x: Axis,
    y: Axis,
    last_tick: Option<Duration>,
}

impl Aim {
    pub fn feed(&mut self, at: Duration, dx: i32, dy: i32, settings: AimSettings) {
        if !settings.valid() {
            self.clear();
            return;
        }
        let window = settings.sample_window();
        self.x.feed(at, dx, window);
        self.y.feed(at, dy, window);
    }

    pub fn clear(&mut self) {
        *self = Self::default();
    }

    /// Keep recent motion across output ticks, including ticks with no new
    /// input packet. Expire it by input time, not the output scheduler.
    pub fn tick(&mut self, now: Duration, settings: AimSettings) -> Stick {
        self.tick_with_trigger(now, settings, false)
    }

    /// Apply the optional LT gain before radial saturation and the response curve.
    pub fn tick_with_trigger(
        &mut self,
        now: Duration,
        settings: AimSettings,
        left_trigger: bool,
    ) -> Stick {
        if !settings.valid() {
            self.clear();
            return Stick::default();
        }
        let window = settings.sample_window();
        let elapsed = self
            .last_tick
            .replace(now)
            .map_or(window, |last| now.saturating_sub(last));
        let alpha = if settings.smoothing_ms == 0.0 {
            1.0
        } else {
            -(-elapsed.as_secs_f32() * 1000.0 / settings.smoothing_ms).exp_m1()
        };
        let gain = if left_trigger { settings.left_trigger_gain } else { 1.0 };
        let x = self.x.velocity(now, window, alpha) * settings.horizontal * gain
            / settings.full_scale_cps;
        let y = self.y.velocity(now, window, alpha) * settings.vertical * gain
            / settings.full_scale_cps;
        let length = x.hypot(y);
        if length == 0.0 || !length.is_finite() {
            return Stick::default();
        }
        // Optional calibrated anti-deadzone intentionally has a jump at zero.
        // It is disabled by default; no game-specific value is assumed.
        let radius = accelerated_radius(length, settings.precision_gain, settings.fast_turn_gain);
        let tilt = settings.deadzone + (1.0 - settings.deadzone)
            * response(radius, settings.curve, settings.response_points);
        Stick::new(
            x / length * tilt,
            y / length * tilt * if settings.invert_y { 1.0 } else { -1.0 },
        )
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    fn ms(value: u64) -> Duration {
        Duration::from_millis(value)
    }
    fn linear() -> AimSettings {
        AimSettings {
            smoothing_ms: 0.0,
            ..Default::default()
        }
    }

    #[test]
    fn sample_window_preserves_exact_millisecond_boundaries() {
        let settings = AimSettings::default();
        assert_eq!(settings.sample_window(), Duration::from_millis(16));
        let fractional = AimSettings {
            window_ms: 2.5,
            ..settings
        };
        assert_eq!(fractional.sample_window(), Duration::from_micros(2500));
    }

    #[test]
    fn retains_small_counts_until_time_window_expires() {
        let mut aim = Aim::default();
        aim.feed(ms(0), 1, 0, linear());
        let first = aim.tick(ms(1), linear());
        assert!(first.x() > 0.0 && first.x() < 0.01);
        assert_eq!(aim.tick(ms(8), linear()), first);
        assert_eq!(aim.tick(ms(16), linear()), Stick::default());
    }

    #[test]
    fn slow_mouse_does_not_pulse_neutral_at_fast_output_rate() {
        let mut aim = Aim::default();
        for t in 0..80 {
            if t % 8 == 0 {
                aim.feed(ms(t), 8, 0, linear());
            }
            assert!(aim.tick(ms(t), linear()).x() > 0.0);
        }
        assert_eq!(aim.tick(ms(88), linear()), Stick::default());
    }

    #[test]
    fn ten_ms_window_preserves_periodic_slow_mouse_input_and_releases_early() {
        let settings = AimSettings { window_ms: 10.0, ..linear() };
        let mut aim = Aim::default();
        for t in 0..=32 {
            if t % 8 == 0 {
                aim.feed(ms(t), 2, 0, settings);
            }
            assert!(aim.tick(ms(t), settings).x() > 0.0);
        }
        assert!(aim.tick(ms(41), settings).x() > 0.0);
        assert_eq!(aim.tick(ms(42), settings), Stick::default());
    }

    #[test]
    fn steady_velocity_is_independent_of_input_and_output_frequency() {
        fn measure(mouse_ms: u64, output_ms: u64) -> Stick {
            let mut aim = Aim::default();
            for t in 0..=80 {
                if t % mouse_ms == 0 {
                    aim.feed(ms(t), mouse_ms as i32, 0, linear());
                }
                if t % output_ms == 0 {
                    aim.tick(ms(t), linear());
                }
            }
            aim.tick(ms(80), linear())
        }
        let fast = measure(1, 1).x();
        for output in [1, 4, 8] {
            assert!((fast - measure(8, output).x()).abs() < 0.000001);
        }
    }

    #[test]
    fn direction_reversal_and_reset_do_not_replay_old_motion() {
        let mut aim = Aim::default();
        let settings = AimSettings::default();
        aim.feed(ms(0), 100, 10, settings);
        assert!(aim.tick(ms(1), settings).x() > 0.0);
        aim.feed(ms(2), -1, 0, settings);
        assert!(aim.tick(ms(3), settings).x() < 0.0);
        aim.clear();
        assert_eq!(aim.tick(ms(4), settings), Stick::default());
    }

    #[test]
    fn trigger_gain_is_reversible_and_does_not_create_idle_motion() {
        let settings = AimSettings {
            left_trigger_gain: 1.5,
            ..linear()
        };
        let mut aim = Aim::default();
        aim.feed(ms(0), 20, 10, settings);
        let normal = aim.tick(ms(1), settings);
        let aimed = aim.tick_with_trigger(ms(2), settings, true);
        assert!((aimed.x() - normal.x() * 1.5).abs() < 0.000001);
        assert!((aimed.y() - normal.y() * 1.5).abs() < 0.000001);
        assert_eq!(aim.tick_with_trigger(ms(3), settings, false), normal);
        assert_eq!(aim.tick_with_trigger(ms(16), settings, true), Stick::default());
    }

    #[test]
    fn fast_turn_gain_preserves_small_motion_and_reaches_full_deflection() {
        let base = AimSettings { full_scale_cps: 1000.0, window_ms: 10.0, ..linear() };
        let fast = AimSettings { fast_turn_gain: 2.0, ..base };
        let mut a = Aim::default();
        let mut b = Aim::default();
        a.feed(ms(0), 1, 0, base);
        b.feed(ms(0), 1, 0, fast);
        assert_eq!(a.tick(ms(1), base), b.tick(ms(1), fast));
        a.clear();
        b.clear();
        a.feed(ms(2), 7, 0, base);
        b.feed(ms(2), 7, 0, fast);
        assert!(a.tick(ms(3), base).x() < 1.0);
        assert!((b.tick(ms(3), fast).x() - 1.0).abs() < 0.000001);
        assert_eq!(b.tick(ms(12), fast), Stick::default());
    }

    #[test]
    fn large_diagonal_is_bounded_and_inversion_is_explicit() {
        let mut aim = Aim::default();
        aim.feed(ms(0), 100000, 100000, linear());
        let stick = aim.tick(ms(1), linear());
        assert!((stick.x().hypot(stick.y()) - 1.0).abs() < 0.00001);
        assert!(stick.y() < 0.0);
        let inverted = AimSettings {
            invert_y: true,
            ..linear()
        };
        assert!(aim.tick(ms(2), inverted).y() > 0.0);
    }
}
