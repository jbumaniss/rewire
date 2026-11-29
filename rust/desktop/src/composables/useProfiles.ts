import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { api } from '../api'
import type { Settings } from '../types'

const clone = (settings: Settings): Settings => JSON.parse(JSON.stringify(settings)) as Settings

export function useProfiles() {
  const settings = ref<Settings>()
  const error = ref('')
  const busy = ref(false)
  const saved = ref(false)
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
  onMounted(() => perform(async () => { settings.value = await api.settings() }))
  onUnmounted(() => clearTimeout(timer))
  return { settings, active, saved, error, busy, save, copy, remove }
}
