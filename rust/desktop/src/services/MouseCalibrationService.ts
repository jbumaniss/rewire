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

// Rust serializes f32 values; compare with a small relative tolerance.
export function sameCalibration(a: Aim, b: Aim | null): boolean {
  if (!b) return false
  return (Object.keys(a) as (keyof Aim)[]).every(key => {
    const left = a[key]
    const right = b[key]
    if (typeof left === 'number' && typeof right === 'number') {
      return Math.abs(left - right) <= 0.000001 * Math.max(1, Math.abs(left), Math.abs(right))
    }
    if (Array.isArray(left) && Array.isArray(right)) {
      return left.length === right.length && left.every((value, i) => Math.abs(value - right[i]) <= 0.000001)
    }
    return left === right
  })
}
