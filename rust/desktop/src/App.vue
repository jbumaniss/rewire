<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { api } from './api'
import type { Settings, Status } from './types'
import ProfileEditor from './components/ProfileEditor.vue'
import ControllerPreview from './components/ControllerPreview.vue'

const settings = ref<Settings>()
const status = ref<Status>()
const error = ref('')
const busy = ref(false)
const active = computed(() => settings.value?.profiles.find(p => p.id === settings.value?.active_profile))
const locked = computed(() => busy.value || !!status.value?.running)
let timer: ReturnType<typeof setInterval> | undefined
let polling = false
async function refresh() {
  if (polling) return
  polling = true
  try { status.value = await api.status() }
  catch (e) { error.value = String(e) }
  finally { polling = false }
}
async function perform(action: () => Promise<void>) {
  busy.value = true
  error.value = ''
  try { await action(); await refresh() }
  catch (e) { error.value = String(e) }
  finally { busy.value = false }
}
async function save() {
  if (settings.value) await api.save(JSON.parse(JSON.stringify(settings.value)) as Settings)
}
function copyProfile(blank: boolean) {
  if (!settings.value || !active.value) return
  const profile = JSON.parse(JSON.stringify(active.value)) as Settings['profiles'][number]
  profile.id = Math.max(...settings.value.profiles.map(p => p.id)) + 1
  profile.name = blank ? 'New profile' : profile.name + ' copy'
  if (blank) profile.bindings = []
  settings.value.profiles.push(profile)
  settings.value.active_profile = profile.id
}
function removeProfile() {
  if (!settings.value || settings.value.profiles.length === 1 || !active.value) return
  if (!window.confirm('Delete profile "' + active.value.name + '"?')) return
  settings.value.profiles = settings.value.profiles.filter(p => p.id !== settings.value?.active_profile)
  settings.value.active_profile = settings.value.profiles[0].id
}
onMounted(async () => {
  await perform(async () => { settings.value = await api.settings() })
  timer = setInterval(refresh, 200)
})
onUnmounted(() => { if (timer) clearInterval(timer) })
</script>

<template>
  <main>
    <header class="section-head"><div><h1>Rewire Native</h1><p class="muted">Universal keyboard and mouse controller mapper</p></div><strong>{{ status?.snapshot.phase ?? 'Connecting' }}</strong></header>
    <p v-if="error || status?.snapshot.error" class="error">{{ error || status?.snapshot.error }}</p>
    <template v-if="settings && active">
      <section class="panel">
        <div class="section-head"><h2>Session</h2><div class="actions"><button :disabled="locked" @click="perform(save)">Save profiles</button><button class="primary" :disabled="locked" @click="perform(async () => { await save(); await api.start() })">Start mapper</button><button :disabled="busy || !status?.running" @click="perform(api.stop)">Stop</button></div></div>
        <p>Focus the Remote Play window and press F{{ settings.hotkey - 111 }}. Alt+Tab releases the controller; the same hotkey disarms.</p>
        <fieldset :disabled="locked">
          <legend>Settings</legend>
          <div class="settings-grid"><label>Active profile<select v-model.number="settings.active_profile"><option v-for="profile in settings.profiles" :key="profile.id" :value="profile.id">{{ profile.name }}</option></select></label>
          <label>Activation key<select v-model.number="settings.hotkey"><option v-for="n in 24" :key="n" :value="111+n">F{{ n }}</option></select></label>
          <label>Report frequency (Hz)<select v-model.number="settings.report_hz"><option v-for="n in [125,250,500,1000]" :key="n" :value="n">{{ n }}</option></select></label></div>
          <div class="actions"><button @click="copyProfile(true)">New empty</button><button @click="copyProfile(false)">Duplicate</button><button :disabled="settings.profiles.length === 1" @click="removeProfile">Delete</button></div>
        </fieldset>
        <p v-if="status?.running" class="muted">Stop before editing or switching profiles.</p>
      </section>
      <ControllerPreview v-if="status" :snapshot="status.snapshot"/>
      <section class="panel"><ProfileEditor :key="active.id" :profile="active" :disabled="locked"/></section>
    </template>
  </main>
</template>
