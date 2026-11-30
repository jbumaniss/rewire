import { invoke } from '@tauri-apps/api/core'
import type { Aim, Settings, Snapshot } from './types'

export const api = {
  connect: () => invoke<void>('connect_mapper'),
  runtimeStatus: () => invoke<Snapshot>('runtime_status'),
  setEnabled: (enabled: boolean) => invoke<void>('set_mapper_enabled', { enabled }),
  setAim: (aim: Aim) => invoke<void>('set_mapper_aim', { aim }),
  stop: () => invoke<void>('stop_mapper'),
  settings: () => invoke<Settings>('get_settings'),
  settingsPath: () => invoke<string>('settings_path'),
  exportSettings: (settings: Settings) => invoke<string>('export_settings', { settings }),
  importSettings: (json: string) => invoke<Settings>('import_settings_json', { json }),
  save: (settings: Settings) => invoke<void>('save_settings', { settings }),
  copyProfile: (settings: Settings, blank: boolean) => invoke<Settings>('copy_profile', { settings, blank }),
  removeProfile: (settings: Settings) => invoke<Settings>('remove_profile', { settings }),
}
