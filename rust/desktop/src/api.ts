import { invoke } from '@tauri-apps/api/core'
import type { Settings, Status } from './types'

export const api = {
  settings: () => invoke<Settings>('get_settings'),
  save: (settings: Settings) => invoke<void>('save_settings', { settings }),
  start: () => invoke<void>('start_mapper'),
  stop: () => invoke<void>('stop_mapper'),
  status: () => invoke<Status>('status'),
}
