import type { Aim } from '../types'

// Explicit opt-in tuning; do not silently overwrite an existing profile.
export function responsiveCalibration(aim: Aim): Aim {
  return {
    ...aim,
    full_scale_cps: 2000,
    smoothing_ms: 1,
    window_ms: 16,
    left_trigger_gain: 1.25,
  }
}
