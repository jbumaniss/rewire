<script setup lang="ts">
import { computed } from 'vue'
import { useMapper } from './composables/useMapper'
import { useProfiles } from './composables/useProfiles'
import MapperStatus from './components/MapperStatus.vue'
import ProfileControls from './components/ProfileControls.vue'
import KeyboardMap from './components/KeyboardMap.vue'
import ControllerPreview from './components/ControllerPreview.vue'
import MouseCalibration from './components/MouseCalibration.vue'
import AdvancedBindings from './components/AdvancedBindings.vue'

const { settings, active, saved, error: profileError, busy: profileBusy, save, copy, remove } = useProfiles()
const { snapshot, error: mapperError, busy: mapperBusy, available, connected, enabled, toggle, stop } = useMapper()
const locked = computed(() => !available.value || connected.value || mapperBusy.value || profileBusy.value)
</script>
<template>
  <main>
    <header class="app-header"><div class="section-head"><h1>Virtual Gamepad Translator</h1><span class="muted">Xbox · Keyboard &amp; mouse</span></div>
      <MapperStatus :snapshot="snapshot" :enabled="enabled" :connected="connected" :busy="mapperBusy || profileBusy || !settings" :available="available" :hotkey="settings?.hotkey ?? 121" :profile-name="active?.name ?? '—'" @toggle="toggle(save)" @stop="stop"/>
    </header>
    <p v-if="profileError || mapperError" class="error" role="alert">{{ profileError || mapperError }}</p>
    <template v-if="settings && active">
      <ProfileControls :settings="settings" :profile="active" :saved="saved" :disabled="locked" @copy="copy" @remove="remove" @save="save().catch(() => {})"/>
      <KeyboardMap :key="active.id" :profile="active" :hotkey="settings.hotkey" :disabled="locked"/>
      <div class="detail-grid">
        <ControllerPreview :snapshot="snapshot" :profile="active"/>
        <MouseCalibration :aim="active.aim" :disabled="locked"/>
      </div>
      <details class="panel"><summary>Runtime settings</summary><fieldset :disabled="locked"><label>Report frequency<select v-model.number="settings.report_hz"><option v-for="n in [125,250,500,1000]" :key="n" :value="n">{{ n }} Hz</option></select></label></fieldset></details>
      <AdvancedBindings :key="'advanced-'+active.id" :profile="active" :disabled="locked"/>
    </template>
  </main>
</template>
