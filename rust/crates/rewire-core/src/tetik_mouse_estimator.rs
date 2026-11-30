//! Rust adaptation of Tetik's MouseAim (MIT), using its measured curves.
//! https://github.com/rudeboy53/tetik/blob/bcb421030e63f5ad7c81b534085dc0ba6fecfeb3/src/mouse.js
//! https://github.com/rudeboy53/tetik/blob/bcb421030e63f5ad7c81b534085dc0ba6fecfeb3/src/mapper.js
//! Copyright (c) 2026 rudeboy53. See docs/licenses/tetik-MIT.txt.
use crate::controller::Stick;
use crate::tetik_measured_curve::curve;
use serde::{Deserialize, Serialize};
use std::time::Duration;

const FULL_RATE: f64 = 4.0;
const EPS: f64 = 1e-4;
const MAX_DT: f64 = 100.0;

#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
#[serde(default)]
pub struct TetikSettings {
    pub sensitivity: f32,
    pub ads_multiplier: f32,
    pub y_ratio: f32,
    pub smoothing_ms: f32,
    pub carry_ms: f32,
}

impl Default for TetikSettings {
    fn default() -> Self {
        // Upstream on-foot profile and global mouse defaults, not VGT tuning.
        Self {
            sensitivity: 14.0,
            ads_multiplier: 0.6,
            y_ratio: 1.0,
            smoothing_ms: 10.0,
            carry_ms: 40.0,
        }
    }
}

impl TetikSettings {
    pub fn valid(self) -> bool {
        (0.05..=20.0).contains(&self.sensitivity)
            && (0.05..=5.0).contains(&self.ads_multiplier)
            && (0.1..=5.0).contains(&self.y_ratio)
            && (0.0..=80.0).contains(&self.smoothing_ms)
            && (0.0..=300.0).contains(&self.carry_ms)
    }
}

#[derive(Default)]
pub(crate) struct TetikMouseEstimator {
    pending: [f64; 2],
    output: Stick,
}

impl TetikMouseEstimator {
    pub(crate) fn add(&mut self, dx: i32, dy: i32) {
        self.pending[0] += f64::from(dx);
        self.pending[1] += f64::from(dy);
    }

    pub(crate) fn step(
        &mut self,
        elapsed: Duration,
        settings: TetikSettings,
        aiming: bool,
        invert_y: bool,
    ) -> Stick {
        let dt = elapsed.as_secs_f64() * 1000.0;
        if dt <= 0.0 {
            return self.output;
        }
        if dt > MAX_DT {
            *self = Self::default();
            return self.output;
        }

        let look = curve(false);
        let model = curve(aiming);
        let ads_scale = if aiming {
            f64::from(settings.ads_multiplier) * look.horizontal_max / model.horizontal_max
        } else {
            1.0
        };
        let sx = f64::from(settings.sensitivity) * ads_scale / FULL_RATE;
        let sy = sx * f64::from(settings.y_ratio) * model.horizontal_max / model.vertical_max;
        let smoothing = f64::from(settings.smoothing_ms);
        let k = if smoothing > 0.0 {
            1.0 - (-dt / smoothing).exp()
        } else {
            1.0
        };
        let dx = self.pending[0] * k;
        let dy = self.pending[1] * k;
        let mut rx = dx / dt * sx;
        let mut ry = dy / dt * sy;
        let mut rate = rx.hypot(ry);

        let used = if rate > 1.0 {
            let used = 1.0 / rate;
            rx *= used;
            ry *= used;
            rate = 1.0;
            used
        } else {
            1.0
        };
        self.pending[0] -= dx * used;
        self.pending[1] -= dy * used;

        // Upstream bounded residual: never accumulate unlimited turning debt.
        let cap_ms = smoothing + f64::from(settings.carry_ms);
        let pending_rate = (self.pending[0] * sx).hypot(self.pending[1] * sy);
        if pending_rate > cap_ms && pending_rate > 0.0 {
            let factor = cap_ms / pending_rate;
            self.pending[0] *= factor;
            self.pending[1] *= factor;
        }

        self.output = if rate < EPS {
            Stick::default()
        } else {
            let magnitude = model.stick_for_rate(rate);
            // Browser Gamepad API Y is down; VGT's controller Y is up.
            Stick::new(
                (rx / rate * magnitude) as f32,
                (ry / rate * magnitude * if invert_y { 1.0 } else { -1.0 }) as f32,
            )
        };
        self.output
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn ms(value: u64) -> Duration {
        Duration::from_millis(value)
    }

    fn unsmoothed() -> TetikSettings {
        TetikSettings { sensitivity: 1.0, smoothing_ms: 0.0, ads_multiplier: 1.0, ..Default::default() }
    }

    #[test]
    fn measured_curve_and_axes_match_upstream_mapper() {
        let settings = unsmoothed();
        let mut aim = TetikMouseEstimator::default();
        aim.add(1, 0);
        let look = aim.step(ms(4), settings, false, false);
        assert!((f64::from(look.x()) - curve(false).stick_for_rate(0.0625)).abs() < 1e-6);
        aim.add(1, 0);
        let ads = aim.step(ms(4), settings, true, false);
        assert!((f64::from(ads.x()) - curve(true).stick_for_rate(0.0625 * 170.0 / 57.0)).abs() < 1e-6);
        aim.add(0, 1);
        let vertical = aim.step(ms(4), settings, false, false);
        assert!((-f64::from(vertical.y()) - curve(false).stick_for_rate(0.0625 * 170.0 / 105.0)).abs() < 1e-6);
        assert_eq!(aim.step(ms(4), settings, false, false), Stick::default());
    }

    #[test]
    fn equal_distance_at_different_speeds_produces_equal_modelled_turn() {
        fn simulate(count: i32, steps: usize) -> f64 {
            let settings = TetikSettings { smoothing_ms: 10.0, ..unsmoothed() };
            let mut aim = TetikMouseEstimator::default();
            let mut turn = 0.0;
            for i in 0..400 {
                if i < steps {
                    aim.add(count, 0);
                }
                let output = aim.step(ms(4), settings, false, false);
                turn += curve(false).rate_for_stick(f64::from(output.x())) * 4.0;
            }
            turn
        }
        let slow = simulate(2, 100);
        let fast = simulate(8, 25);
        assert!((slow - 50.0).abs() < 0.1);
        assert!((fast - slow).abs() < 0.1);
    }

    #[test]
    fn saturated_carry_is_bounded_and_stale_input_is_discarded() {
        let mut aim = TetikMouseEstimator::default();
        let settings = unsmoothed();
        aim.add(100000, 0);
        assert_eq!(aim.step(ms(4), settings, false, false).x(), 1.0);
        for _ in 0..10 {
            aim.step(ms(4), settings, false, false);
        }
        assert_eq!(aim.step(ms(4), settings, false, false), Stick::default());
        aim.add(10, 10);
        assert_eq!(aim.step(ms(101), settings, false, false), Stick::default());
        assert_eq!(aim.step(ms(4), settings, false, false), Stick::default());
    }
}
