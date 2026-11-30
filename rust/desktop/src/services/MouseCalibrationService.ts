import type { Aim } from '../types'

const REFERENCE_CPS = 12000

export function mouseSpeed(aim: Aim): number {
  return REFERENCE_CPS / aim.full_scale_cps
}

export function countsForSpeed(speed: number): number {
  return Math.max(100, Math.min(100000, REFERENCE_CPS / speed))
}

// Explicit opt-in tuning; do not silently overwrite an existing profile.
export function responsiveCalibration(aim: Aim): Aim {
  return {
    ...aim,
    full_scale_cps: countsForSpeed(16),
    smoothing_ms: 0,
    window_ms: 10,
    left_trigger_gain: 1.5,
    deadzone: 0.10,
    curve: 0.80,
    response_points: null,
    precision_gain: 1,
    fast_turn_gain: 1,
  }
}

// Latency-only preset keeps the user's calibrated gain, deadzone and curve.
export function lowLatencyCalibration(aim: Aim): Aim {
  return { ...aim, smoothing_ms: 0, window_ms: 10 }
}

// Rust serializes f32 values; compare scalar and nested calibration fields.
function sameValue(a: unknown, b: unknown): boolean {
  if (typeof a === 'number' && typeof b === 'number') {
    return Math.abs(a - b) <= 0.000001 * Math.max(1, Math.abs(a), Math.abs(b))
  }
  if (a === b) return true
  if (a === null || b === null || typeof a !== 'object' || typeof b !== 'object') return false
  const left = a as Record<string, unknown>
  const right = b as Record<string, unknown>
  const keys = Object.keys(left)
  return keys.length === Object.keys(right).length && keys.every(key => sameValue(left[key], right[key]))
}

export function sameCalibration(a: Aim, b: Aim | null): boolean {
  return b !== null && sameValue(a, b)
}
