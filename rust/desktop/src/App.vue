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
import RuntimeSettings from './components/RuntimeSettings.vue'
import ProfileTransferComponent from './components/ProfileTransferComponent.vue'
import DiagnosticsPanelComponent from './components/DiagnosticsPanelComponent.vue'

const { settings, active, saved, error: profileError, busy: profileBusy, save, copy, remove, path, notice, reloadFromDisk, exportSettings, importSettings } = useProfiles()
const { snapshot, error: mapperError, busy: mapperBusy, available, connected, enabled, toggle, connect, stop, applyAim } = useMapper()
const locked = computed(() => !available.value || connected.value || mapperBusy.value || profileBusy.value)
const calibrationLocked = computed(() => !available.value || mapperBusy.value || profileBusy.value || !['Stopped', 'Failed', 'Disarmed'].includes(snapshot.value.phase))
</script>
<template>
  <main>
    <header class="app-header"><div class="section-head"><h1>Virtual Gamepad Translator</h1><span class="muted">Xbox · Keyboard &amp; mouse</span></div>
      <MapperStatus :snapshot="snapshot" :enabled="enabled" :connected="connected" :busy="mapperBusy || profileBusy || !settings" :available="available" :hotkey="settings?.hotkey ?? 121" :profile-name="active?.name ?? '—'" @toggle="toggle(save)" @connect="save().then(connect).catch(() => {})" @stop="stop"/>
    </header>
    <p v-if="profileError || mapperError" class="error" role="alert">{{ profileError || mapperError }}</p>
    <template v-if="settings && active">
      <ProfileControls :settings="settings" :profile="active" :saved="saved" :disabled="locked" @copy="copy" @remove="remove" @save="save().catch(() => {})"/>
      <KeyboardMap :key="active.id" :profile="active" :hotkey="settings.hotkey" :disabled="locked"/>
      <div class="detail-grid">
        <ControllerPreview :snapshot="snapshot" :profile="active"/>
        <MouseCalibration :aim="active.aim" :disabled="calibrationLocked" :connected="connected" :applied="snapshot.applied_aim" @apply="applyAim(active.aim, save)"/>
      </div>
      <RuntimeSettings :settings="settings" :disabled="locked"/>
      <ProfileTransferComponent :path="path" :notice="notice" :disabled="locked" :export-disabled="profileBusy" @export="exportSettings" @import="importSettings" @reload="reloadFromDisk"/>
      <DiagnosticsPanelComponent :diagnostics="snapshot.diagnostics" :full-deflection-ticks="snapshot.full_deflection_ticks"/>
      <AdvancedBindings :key="'advanced-'+active.id" :profile="active" :hotkey="settings.hotkey" :disabled="locked"/>
    </template>
  </main>
</template>
