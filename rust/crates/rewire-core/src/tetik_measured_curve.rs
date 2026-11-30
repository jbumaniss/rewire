//! GTA VI Xbox Series X measurements from Tetik (MIT).
//! Source: https://github.com/rudeboy53/tetik/blob/bcb421030e63f5ad7c81b534085dc0ba6fecfeb3/src/mouse.js
//! Copyright (c) 2026 rudeboy53. See docs/licenses/tetik-MIT.txt.
pub(crate) struct MeasuredCurve {
    pub(crate) horizontal_max: f64,
    pub(crate) vertical_max: f64,
    points: &'static [(f64, f64)],
}

const LOOK: MeasuredCurve = MeasuredCurve {
    horizontal_max: 170.0,
    vertical_max: 105.0,
    points: &[
        (0.3, 0.0),
        (0.4, 0.016),
        (0.5, 0.055),
        (0.6, 0.115),
        (0.7, 0.2),
        (0.8, 0.32),
        (0.9, 0.53),
        (0.95, 0.75),
        (1.0, 1.0),
    ],
};

const ADS: MeasuredCurve = MeasuredCurve {
    horizontal_max: 57.0,
    vertical_max: 94.0,
    points: &[
        (0.45, 0.0),
        (0.5, 0.018),
        (0.6, 0.07),
        (0.75, 0.21),
        (0.8, 0.33),
        (0.9, 0.51),
        (0.95, 0.84),
        (1.0, 1.0),
    ],
};

pub(crate) fn curve(aiming: bool) -> &'static MeasuredCurve {
    if aiming { &ADS } else { &LOOK }
}

impl MeasuredCurve {
    /// Invert the published normalized turn-rate table by linear interpolation.
    pub(crate) fn stick_for_rate(&self, rate: f64) -> f64 {
        if rate >= 1.0 {
            return 1.0;
        }
        for pair in self.points.windows(2) {
            let (low, high) = (pair[0], pair[1]);
            if rate <= high.1 {
                let span = high.1 - low.1;
                return if span > 0.0 {
                    low.0 + (rate - low.1) / span * (high.0 - low.0)
                } else {
                    high.0
                };
            }
        }
        1.0
    }

    #[cfg(test)]
    pub(crate) fn rate_for_stick(&self, stick: f64) -> f64 {
        if stick <= self.points[0].0 {
            return 0.0;
        }
        for pair in self.points.windows(2) {
            let (low, high) = (pair[0], pair[1]);
            if stick <= high.0 {
                return low.1 + (stick - low.0) / (high.0 - low.0) * (high.1 - low.1);
            }
        }
        1.0
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn measured_points_round_trip() {
        for model in [&LOOK, &ADS] {
            for &(stick, rate) in model.points {
                assert!((model.stick_for_rate(rate) - stick).abs() < 1e-10);
            }
            for pair in model.points.windows(2) {
                assert!(pair[0].0 < pair[1].0 && pair[0].1 < pair[1].1);
            }
        }
        assert!((LOOK.stick_for_rate(0.0355) - 0.45).abs() < 1e-10);
    }
}
