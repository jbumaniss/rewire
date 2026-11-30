//! Monotonic radial response with optional piecewise-linear control points.
pub fn valid_points(points: [f32; 3]) -> bool {
    points.iter().all(|point| (0.0..=1.0).contains(point))
        && points[0] <= points[1]
        && points[1] <= points[2]
}

pub fn valid_gains(precision: f32, fast: f32) -> bool {
    (0.25..=4.0).contains(&precision)
        && (0.25..=4.0).contains(&fast)
        && precision <= fast
}

/// Gain increases continuously between 20% and 75% of reference velocity.
pub fn accelerated_radius(radius: f32, precision: f32, fast: f32) -> f32 {
    let t = ((radius - 0.2) / 0.55).clamp(0.0, 1.0);
    let smooth = t * t * (3.0 - 2.0 * t);
    radius * (precision + (fast - precision) * smooth)
}

pub fn response(radius: f32, exponent: f32, points: Option<[f32; 3]>) -> f32 {
    let radius = radius.clamp(0.0, 1.0);
    match points {
        None => radius.powf(exponent),
        Some(points) => {
            let values = [0.0, points[0], points[1], points[2], 1.0];
            let segment = radius * 4.0;
            let index = (segment as usize).min(3);
            let fraction = segment - index as f32;
            values[index] + (values[index + 1] - values[index]) * fraction
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn interpolates_exact_points_and_endpoints() {
        let p = Some([0.10, 0.30, 0.80]);
        for (x, y) in [(0.0, 0.0), (0.25, 0.10), (0.5, 0.30), (0.75, 0.80), (1.0, 1.0), (2.0, 1.0)] {
            assert!((response(x, 1.0, p) - y).abs() < 0.000001);
        }
        assert!((response(0.375, 1.0, p) - 0.20).abs() < 0.000001);
    }

    #[test]
    fn curve_and_gain_are_monotonic_and_reject_invalid_values() {
        assert!(!valid_points([0.4, 0.2, 0.8]));
        assert!(!valid_points([0.1, f32::NAN, 0.8]));
        assert!(!valid_gains(2.0, 1.0));
        assert!(!valid_gains(f32::NAN, 1.0));
        let mut previous = 0.0;
        for i in 0..=1000 {
            let radius = accelerated_radius(i as f32 / 1000.0, 1.0, 1.75);
            let value = response(radius, 1.0, Some([0.15, 0.45, 0.80]));
            assert!(value >= previous && value <= 1.0);
            previous = value;
        }
    }

    #[test]
    fn low_velocity_is_unchanged_by_fast_gain() {
        assert_eq!(accelerated_radius(0.1, 1.0, 2.0), 0.1);
        assert_eq!(accelerated_radius(0.8, 1.0, 2.0), 1.6);
        assert_eq!(response(0.5, 2.0, None), 0.25);
    }
}
