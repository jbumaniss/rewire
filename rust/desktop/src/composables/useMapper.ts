import { computed, onMounted, onUnmounted, ref } from 'vue'
import { api } from '../api'
import { stoppedSnapshot } from '../types'
import type { Aim } from '../types'

export function useMapper() {
  const snapshot = ref(stoppedSnapshot())
  const error = ref('')
  const busy = ref(false)
  const available = ref(false)
  let timer: ReturnType<typeof setTimeout> | undefined
  let disposed = false
  const connected = computed(() => !['Stopped', 'Failed'].includes(snapshot.value.phase))
  const enabled = computed(() => snapshot.value.phase === 'Active')
  async function refresh() {
    try {
      snapshot.value = await api.runtimeStatus()
      available.value = true
    } catch (e) {
      available.value = false
      error.value = String(e)
    }
  }
  async function poll() {
    await refresh()
    if (!disposed) timer = setTimeout(poll, 33)
  }
  async function toggle(beforeStart: () => Promise<void>) {
    busy.value = true
    error.value = ''
    try {
      if (!connected.value) await beforeStart()
      await api.setEnabled(!enabled.value)
      await refresh()
    } catch (e) { error.value = String(e) }
    finally { busy.value = false }
  }
  async function applyAim(aim: Aim, beforeApply: () => Promise<void>) {
    busy.value = true
    error.value = ''
    try {
      const draft = JSON.parse(JSON.stringify(aim)) as Aim
      await beforeApply()
      await api.setAim(draft)
      await refresh()
    } catch (e) { error.value = String(e) }
    finally { busy.value = false }
  }
  async function stop() {
    busy.value = true
    error.value = ''
    try { await api.stop(); await refresh() }
    catch (e) { error.value = String(e) }
    finally { busy.value = false }
  }
  async function connect() {
    busy.value = true
    error.value = ''
    try { await api.connect(); await refresh() }
    catch (e) { error.value = String(e) }
    finally { busy.value = false }
  }
  onMounted(async () => {
    await refresh()
    if (!disposed && available.value && snapshot.value.phase === 'Stopped') await connect()
    if (!disposed) void poll()
  })
  onUnmounted(() => { disposed = true; clearTimeout(timer) })
  return { snapshot, error, busy, available, connected, enabled, toggle, connect, stop, applyAim }
}
