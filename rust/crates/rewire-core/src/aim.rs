//! Mouse velocity to stick translation. Calibration is user data.
use crate::controller::Stick;
use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Copy, PartialEq, Serialize, Deserialize)]
pub struct AimSettings {
    pub horizontal: f32,
    pub vertical: f32,
    pub full_scale_cps: f32,
    pub deadzone: f32,
    pub curve: f32,
    pub smoothing_ms: f32,
    pub invert_y: bool,
}

impl Default for AimSettings {
    fn default() -> Self {
        Self { horizontal: 1.0, vertical: 1.0, full_scale_cps: 12000.0,
            deadzone: 0.0, curve: 1.0, smoothing_ms: 4.0, invert_y: false }
    }
}

impl AimSettings {
    pub fn valid(self) -> bool {
        (0.05..=100.0).contains(&self.horizontal)
            && (0.05..=100.0).contains(&self.vertical)
            && (100.0..=100000.0).contains(&self.full_scale_cps)
            && (0.0..=0.9).contains(&self.deadzone)
            && (0.2..=5.0).contains(&self.curve)
            && (0.0..=100.0).contains(&self.smoothing_ms)
    }
}

#[derive(Default)]
pub struct Aim {
    x: i64,
    y: i64,
    vx: f32,
    vy: f32,
}

impl Aim {
    pub fn feed(&mut self, dx: i32, dy: i32) {
        self.x = self.x.saturating_add(i64::from(dx));
        self.y = self.y.saturating_add(i64::from(dy));
    }

    pub fn clear(&mut self) {
        *self = Self::default();
    }

    /// Consume only counts accumulated since the last tick. No motion debt.
    /// A no-count tick returns neutral; smoothing affects moving samples only.
    pub fn tick(&mut self, seconds: f32, settings: AimSettings) -> Stick {
        let (x, y) = (std::mem::take(&mut self.x), std::mem::take(&mut self.y));
        if !settings.valid() || !seconds.is_finite() || seconds <= 0.0
            || seconds > 0.1 || (x == 0 && y == 0)
        {
            self.clear();
            return Stick::default();
        }
        let vx = x as f32 / seconds;
        let vy = y as f32 / seconds;
        let alpha = if settings.smoothing_ms == 0.0 { 1.0 }
            else { -(-seconds * 1000.0 / settings.smoothing_ms).exp_m1() };
        // A reversal must not continue commanding the previous direction.
        if vx * self.vx <= 0.0 { self.vx = 0.0; }
        if vy * self.vy <= 0.0 { self.vy = 0.0; }
        self.vx += (vx - self.vx) * alpha;
        self.vy += (vy - self.vy) * alpha;
        let x = self.vx * settings.horizontal / settings.full_scale_cps;
        let y = self.vy * settings.vertical / settings.full_scale_cps;
        let length = x.hypot(y);
        if length == 0.0 || !length.is_finite() {
            return Stick::default();
        }
        let tilt = settings.deadzone + (1.0 - settings.deadzone) * length.min(1.0).powf(settings.curve);
        Stick::new(x / length * tilt, y / length * tilt * if settings.invert_y { 1.0 } else { -1.0 })
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn small_counts_are_preserved_without_implicit_deadzone() {
        let mut aim = Aim::default();
        aim.feed(1, 0);
        let settings = AimSettings { smoothing_ms: 0.0, ..Default::default() };
        let stick = aim.tick(0.01, settings);
        assert!(stick.x() > 0.0 && stick.x() < 0.01);
        assert_eq!(aim.tick(0.01, settings), Stick::default());
    }
    #[test]
    fn direction_reversal_and_reset_do_not_replay_old_motion() {
        let mut aim = Aim::default();
        aim.feed(100, 10);
        assert!(aim.tick(0.004, AimSettings::default()).x() > 0.0);
        aim.feed(-1, 0);
        assert!(aim.tick(0.004, AimSettings::default()).x() < 0.0);
        aim.feed(20, 0);
        aim.clear();
        assert_eq!(aim.tick(0.004, AimSettings::default()), Stick::default());
    }
    #[test]
    fn large_diagonal_is_bounded() {
        let mut aim = Aim::default();
        aim.feed(100000, 100000);
        let stick = aim.tick(0.004, AimSettings::default());
        assert!((stick.x().hypot(stick.y()) - 1.0).abs() < 0.00001);
        assert!(stick.y() < 0.0);
    }
}
