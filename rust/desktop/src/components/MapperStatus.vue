<script setup lang="ts">
import { computed } from 'vue'
import type { Snapshot } from '../types'
const props = defineProps<{ snapshot: Snapshot; enabled: boolean; connected: boolean; busy: boolean; available: boolean; hotkey: number; profileName: string }>()
defineEmits<{ toggle: []; connect: []; stop: [] }>()
const status = computed(() => ({
  Stopped: 'OFF', Starting: 'Starting…', Disarmed: 'Standby / OFF', Selecting: 'Select window…',
  'Armed away': 'Suspended', Active: 'ACTIVE', Stopping: 'Stopping…', Failed: 'Error',
})[props.snapshot.phase])
const hint = computed(() => ({
  Stopped: 'Connect to enable the global shortcut, or switch ON to connect and activate.',
  Starting: 'Starting virtual controller. Accept the Windows permission prompt if shown.',
  Disarmed: 'Global shortcut ready. First use: focus Remote Play and press the key. After binding, the key toggles the same window from anywhere.',
  Selecting: 'Switch to Remote Play now (or press the toggle key there). Selection expires after 20 seconds.',
  'Armed away': 'SUSPENDED · Return to the selected window to resume.',
  Active: 'Keyboard and mouse are being translated. Alt+Tab suspends capture.',
  Stopping: 'Releasing inputs and disconnecting the virtual controller.',
  Failed: 'Mapper stopped after an error. Check the details and try again.',
})[props.snapshot.phase])
</script>
<template>
  <section class="panel mapper-status" aria-label="Mapper controls">
    <div class="section-head">
      <div class="status-heading"><span class="status-dot" :data-phase="snapshot.phase"></span><strong role="status">{{ available ? status : 'Status unavailable' }}</strong></div>
      <div class="actions"><span class="muted">Toggle: <kbd>F{{ hotkey - 111 }}</kbd></span>
        <button class="toggle" role="switch" :aria-checked="enabled" :aria-label="enabled ? 'Disable mapper' : 'Enable mapper'" :disabled="busy || !available || ['Starting','Stopping'].includes(snapshot.phase)" @click="$emit('toggle')"><span>{{ enabled ? 'ON' : 'OFF' }}</span><i></i></button>
        <button v-if="!connected" :disabled="busy || !available" @click="$emit('connect')">Connect</button>
        <button v-if="connected" :disabled="busy || snapshot.phase === 'Stopping'" @click="$emit('stop')">Disconnect</button>
      </div>
    </div>
    <p class="status-hint">{{ hint }}</p>
    <div class="status-meta"><span>Profile: <b>{{ profileName }}</b></span><span>Controller: <b>{{ ['Active','Disarmed','Selecting','Armed away'].includes(snapshot.phase) ? 'Connected' : snapshot.phase === 'Stopped' ? 'Disconnected' : snapshot.phase === 'Failed' ? 'Check error' : 'Transitioning' }}</b></span></div>
    <p v-if="snapshot.target_window" class="status-hint">Target: <strong>{{ snapshot.target_window }}</strong></p>
    <p v-if="snapshot.error" class="error">{{ snapshot.error }}</p>
  </section>
</template>
