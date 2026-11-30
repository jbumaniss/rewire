import type { Aim } from '../types'

export const responsePresets = {
  Linear: { response_points: [0.25, 0.50, 0.75], precision_gain: 1, fast_turn_gain: 1 },
  Precision: { response_points: [0.15, 0.35, 0.65], precision_gain: 1, fast_turn_gain: 1.25 },
  Balanced: { response_points: [0.25, 0.50, 0.75], precision_gain: 1, fast_turn_gain: 1.75 },
  Aggressive: { response_points: [0.25, 0.55, 0.85], precision_gain: 1, fast_turn_gain: 2.5 },
} satisfies Record<string, Pick<Aim, 'response_points' | 'precision_gain' | 'fast_turn_gain'>>

export function curvePreset(name: keyof typeof responsePresets): Pick<Aim, 'response_points' | 'precision_gain' | 'fast_turn_gain'> {
  const preset = responsePresets[name]
  return { ...preset, response_points: [...preset.response_points] as [number, number, number] }
}

export function curvePath(aim: Aim): string {
  const p = aim.response_points
  if (p) return [0, ...p, 1].map((y, i) => `${i === 0 ? 'M' : 'L'}${30 + i * 70} ${160 - y * 140}`).join(' ')
  return Array.from({ length: 61 }, (_, i) => `${i === 0 ? 'M' : 'L'}${30 + i / 60 * 280} ${160 - Math.pow(i / 60, aim.curve) * 140}`).join(' ')
}
