<script setup lang="ts">
import type { Diagnostics, Timing } from '../types'
defineProps<{ diagnostics?: Diagnostics; fullDeflectionTicks: number }>()
const names: { key: keyof Pick<Diagnostics, 'input_queue' | 'motion_packet_gap' | 'active_tick_interval' | 'translation' | 'bridge_submission' | 'motion_to_report'>; label: string }[] = [
  {key:'input_queue',label:'Capture → queue consumption'},
  {key:'motion_packet_gap',label:'Motion packet gap (non-idle)'},
  {key:'active_tick_interval',label:'Active report tick interval'},
  {key:'translation',label:'Translation computation'},
  {key:'bridge_submission',label:'Changed report → SDK acknowledgement'},
  {key:'motion_to_report',label:'Motion → changed report acknowledgement'},
]
const mean = (timing: Timing) => timing.count ? (timing.total_ms / timing.count).toFixed(3) : '–'
</script>
<template>
  <details class="panel">
    <summary>Native latency diagnostics</summary>
    <template v-if="diagnostics">
      <p>Target {{ diagnostics.target_hz }} Hz · Fine timer: {{ diagnostics.fine_timer_acquired ? 'requested successfully' : 'not acquired' }}</p>
      <p>Trace: {{ diagnostics.trace_available ? 'recording' : 'unavailable' }} · Dropped records: {{ diagnostics.trace_dropped }}</p>
      <p>Motion packets: {{ diagnostics.motion_packets }} · Active ticks: {{ diagnostics.active_ticks }} · Nonzero stick ticks: {{ diagnostics.motion_ticks }}</p>
      <p>Full deflection: {{ diagnostics.motion_ticks ? (100 * fullDeflectionTicks / diagnostics.motion_ticks).toFixed(1) : '0' }}% of nonzero stick ticks</p>
      <table>
        <thead><tr><th>Stage</th><th>Mean ms</th><th>Max ms</th><th>Samples</th></tr></thead>
        <tbody><tr v-for="row in names" :key="row.key"><td>{{ row.label }}</td><td>{{ mean(diagnostics[row.key]) }}</td><td>{{ diagnostics[row.key].max_ms.toFixed(3) }}</td><td>{{ diagnostics[row.key].count }}</td></tr></tbody>
      </table>
      <p class="muted">Session aggregates, not end-to-end latency. Remote Play, game rendering and physical USB polling are not measured.</p>
    </template>
    <p v-else class="muted">Connect the mapper to collect timing.</p>
  </details>
</template>
