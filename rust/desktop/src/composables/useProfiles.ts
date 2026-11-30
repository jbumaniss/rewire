import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { api } from '../api'
import type { Settings } from '../types'

const clone = (settings: Settings): Settings => JSON.parse(JSON.stringify(settings)) as Settings

export function useProfiles() {
  const settings = ref<Settings>()
  const error = ref('')
  const busy = ref(false)
  const saved = ref(false)
  const path = ref('')
  const notice = ref('')
  const active = computed(() => settings.value?.profiles.find(p => p.id === settings.value?.active_profile))
  let timer: ReturnType<typeof setTimeout> | undefined
  let queue: Promise<void> = Promise.resolve()
  let revision = 0
  let persisted = -1
  function save(): Promise<void> {
    clearTimeout(timer)
    if (!settings.value) return Promise.reject(new Error('Profiles not loaded'))
    const draft = clone(settings.value)
    const version = revision
    queue = queue.catch(() => {}).then(async () => {
      try {
        await api.save(draft)
        persisted = version
        saved.value = revision === persisted
        error.value = ''
      } catch (e) {
        saved.value = false
        error.value = String(e)
        throw e
      }
    })
    return queue
  }
  async function perform(action: () => Promise<void>) {
    busy.value = true
    error.value = ''
    try { await action() }
    catch (e) { error.value = String(e) }
    finally { busy.value = false }
  }
  async function reload() {
    // Flush in-flight writes, not the old draft: an agent may have edited disk.
    clearTimeout(timer)
    await queue.catch(() => {})
    settings.value = await api.settings()
  }
  function reloadFromDisk() {
    if (!window.confirm('Reload settings from disk and discard unsaved edits?')) return
    void perform(reload)
  }
  function exportSettings() {
    if (settings.value) void perform(async () => {
      notice.value = 'Exported: ' + await api.exportSettings(clone(settings.value!))
    })
  }
  function importSettings(file: File) {
    if (!settings.value) return
    void perform(async () => {
      if (file.size > 4 * 1024 * 1024) throw new Error('Settings import exceeds 4 MiB')
      const imported = await api.importSettings(await file.text())
      if (!window.confirm('Replace all profiles and runtime settings with this import? A backup will be exported first.')) return
      await save()
      const backup = await api.exportSettings(clone(settings.value!))
      await api.save(imported)
      settings.value = imported
      notice.value = 'Imported. Previous settings: ' + backup
    })
  }
  function copy(blank: boolean) {
    if (settings.value) void perform(async () => { settings.value = await api.copyProfile(clone(settings.value!), blank) })
  }
  function remove() {
    if (!active.value || !window.confirm('Delete profile "' + active.value.name + '"?')) return
    if (settings.value) void perform(async () => { settings.value = await api.removeProfile(clone(settings.value!)) })
  }
  watch(settings, () => {
    revision++
    saved.value = false
    clearTimeout(timer)
    timer = setTimeout(() => { void save().catch(() => {}) }, 350)
  }, { deep: true })
  onMounted(() => perform(async () => { path.value = await api.settingsPath(); settings.value = await api.settings() }))
  onUnmounted(() => clearTimeout(timer))
  return { settings, active, saved, error, busy, save, copy, remove, path, notice, reload, reloadFromDisk, exportSettings, importSettings }
}
