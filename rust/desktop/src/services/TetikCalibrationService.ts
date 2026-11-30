import type { TetikSettings } from '../types'

// Tetik on-foot defaults from bcb421030e63f5ad7c81b534085dc0ba6fecfeb3,
// src/config.js (MIT; see docs/licenses/tetik-MIT.txt).
export function tetikDefaults(): TetikSettings {
  return { sensitivity: 14, ads_multiplier: 0.6, y_ratio: 1, smoothing_ms: 10, carry_ms: 40 }
}
