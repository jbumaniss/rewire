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
  let agentRevision = 0
  let replacing = false
  let agentTimer: ReturnType<typeof setTimeout> | undefined
  let disposed = false
  function save(): Promise<void> {
    clearTimeout(timer)
    if (!settings.value) return Promise.reject(new Error('Profiles not loaded'))
    const draft = clone(settings.value)
    const version = revision
    const expected = agentRevision
    queue = queue.catch(() => {}).then(async () => {
      try {
        await api.save(draft, expected)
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
    const [draft, version] = await api.settings()
    replaceFromDisk(draft, version)
  }
  function reloadFromDisk() { void perform(reload) }
  function replaceFromDisk(draft: Settings, version: number) {
    replacing = true
    agentRevision = version
    settings.value = draft
    revision++
    persisted = revision
    saved.value = true
    replacing = false
  }
  async function watchAgent() {
    try {
      if (!busy.value && await api.settingsRevision() !== agentRevision) {
        await reload()
        notice.value = 'Settings updated by local agent'
        error.value = ''
      }
    } catch (e) { error.value = String(e) }
    if (!disposed) agentTimer = setTimeout(watchAgent, 500)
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
      await save()
      const backup = await api.exportSettings(clone(settings.value!))
      await api.save(imported, agentRevision)
      replaceFromDisk(imported, agentRevision)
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
    if (replacing) return
    revision++
    saved.value = false
    clearTimeout(timer)
    timer = setTimeout(() => { void save().catch(() => {}) }, 350)
  }, { deep: true, flush: 'sync' })
  onMounted(async () => {
    await perform(async () => { path.value = await api.settingsPath(); await reload() })
    if (!disposed) void watchAgent()
  })
  onUnmounted(() => { disposed = true; clearTimeout(timer); clearTimeout(agentTimer) })
  return { settings, active, saved, error, busy, save, copy, remove, path, notice, reload, reloadFromDisk, exportSettings, importSettings }
}
