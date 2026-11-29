<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { api } from './api'
import type { Settings } from './types'
import ProfileEditor from './components/ProfileEditor.vue'

const settings = ref<Settings>()
const error = ref('')
const busy = ref(false)
const active = computed(() => settings.value?.profiles.find(p => p.id === settings.value?.active_profile))
const locked = computed(() => busy.value)
async function perform(action: () => Promise<void>) {
  busy.value = true
  error.value = ''
  try { await action() }
  catch (e) { error.value = String(e) }
  finally { busy.value = false }
}
async function save() {
  if (settings.value) await api.save(JSON.parse(JSON.stringify(settings.value)) as Settings)
}
function draft(): Settings {
  return JSON.parse(JSON.stringify(settings.value)) as Settings
}
function copyProfile(blank: boolean) {
  if (settings.value) void perform(async () => { settings.value = await api.copyProfile(draft(), blank) })
}
function removeProfile() {
  if (!active.value || !window.confirm('Delete profile "' + active.value.name + '"?')) return
  void perform(async () => { settings.value = await api.removeProfile(draft()) })
}
onMounted(() => perform(async () => { settings.value = await api.settings() }))
</script>

<template>
  <main>
    <header class="section-head"><div><h1>Virtual Gamepad Translator</h1><p class="muted">Universal keyboard and mouse controller mapper</p></div><strong>Profile editor</strong></header>
    <p v-if="error" class="error">{{ error }}</p>
    <template v-if="settings && active">
      <section class="panel">
        <div class="section-head"><h2>Profiles</h2><div class="actions"><button :disabled="locked" @click="perform(save)">Save profiles</button></div></div>
        <p>Save profiles here, then start the native mapper from an elevated console. The running mapper uses an immutable profile snapshot. Stop and restart to apply changes.</p>
        <fieldset :disabled="locked">
          <legend>Settings</legend>
          <div class="settings-grid"><label>Active profile<select v-model.number="settings.active_profile"><option v-for="profile in settings.profiles" :key="profile.id" :value="profile.id">{{ profile.name }}</option></select></label>
          <label>Activation key<select v-model.number="settings.hotkey"><option v-for="n in 24" :key="n" :value="111+n">F{{ n }}</option></select></label>
          <label>Report frequency (Hz)<select v-model.number="settings.report_hz"><option v-for="n in [125,250,500,1000]" :key="n" :value="n">{{ n }}</option></select></label></div>
          <div class="actions"><button @click="copyProfile(true)">New empty</button><button @click="copyProfile(false)">Duplicate</button><button :disabled="settings.profiles.length === 1" @click="removeProfile">Delete</button></div>
        </fieldset>
      </section>
      <section class="panel"><ProfileEditor :key="active.id" :profile="active" :disabled="locked"/></section>
    </template>
  </main>
</template>
