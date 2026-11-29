import { invoke } from '@tauri-apps/api/core'
import type { Settings } from './types'

export const api = {
  settings: () => invoke<Settings>('get_settings'),
  save: (settings: Settings) => invoke<void>('save_settings', { settings }),
  copyProfile: (settings: Settings, blank: boolean) => invoke<Settings>('copy_profile', { settings, blank }),
  removeProfile: (settings: Settings) => invoke<Settings>('remove_profile', { settings }),
}
