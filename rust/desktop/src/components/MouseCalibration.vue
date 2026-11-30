<script setup lang="ts">
import { computed } from 'vue'
import type { Aim } from '../types'
import ResponseCurveComponent from './ResponseCurveComponent.vue'
import TetikCalibrationComponent from './TetikCalibrationComponent.vue'
import { tetikDefaults } from '../services/TetikCalibrationService'
import { countsForSpeed, lowLatencyCalibration, mouseSpeed, responsiveCalibration, sameCalibration } from '../services/MouseCalibrationService'
const props = defineProps<{ aim: Aim; disabled: boolean; connected: boolean; applied: Aim | null }>()
const emit = defineEmits<{ apply: [] }>()
const applied = computed(() => sameCalibration(props.aim, props.applied))
const numeric = (value: number) => typeof value === 'number' && Number.isFinite(value) ? value.toFixed(2) : '—'
const speed = computed({
  get: () => mouseSpeed(props.aim),
  set: value => { props.aim.full_scale_cps = countsForSpeed(value) },
})
const fields: { key: Exclude<keyof Aim,'invert_y' | 'response_points' | 'tetik'>; label: string; min: number; max: number; step: number }[] = [
  {key:'horizontal',label:'Horizontal multiplier',min:0.05,max:100,step:0.05},
  {key:'vertical',label:'Vertical multiplier',min:0.05,max:100,step:0.05},
  {key:'full_scale_cps',label:'Full-scale counts/sec',min:100,max:100000,step:1},
  {key:'deadzone',label:'Deadzone compensation',min:0,max:0.9,step:0.05},
  {key:'smoothing_ms',label:'Smoothing (ms)',min:0,max:100,step:0.5},
  {key:'window_ms',label:'Sample window / idle release (ms)',min:2,max:60,step:1},
]
</script>
<template>
  <section class="panel calibration-panel">
    <h2>Mouse sensitivity</h2>
    <fieldset :disabled="disabled">
      <label>Translation model
        <select :value="aim.tetik ? 'tetik' : 'generic'" @change="aim.tetik = ($event.target as HTMLSelectElement).value === 'tetik' ? tetikDefaults() : null">
          <option value="generic">Generic VGT</option>
          <option value="tetik">GTA VI Xbox · Tetik measured</option>
        </select>
      </label>
      <TetikCalibrationComponent v-if="aim.tetik" :settings="aim.tetik"/>
      <template v-else>
      <div class="actions">
        <button type="button" @click="Object.assign(aim, responsiveCalibration(aim))">Apply responsive preset</button>
        <button type="button" @click="Object.assign(aim, lowLatencyCalibration(aim))">Reduce latency only</button>
      </div>
      <label>Mouse speed <b>{{ numeric(speed) }}×</b><input v-model.number="speed" type="range" min="0.5" max="120" step="0.5"></label>
      <label>LT-held sensitivity <b>{{ numeric(aim.left_trigger_gain) }}×</b><input v-model.number="aim.left_trigger_gain" type="range" min="0.25" max="4" step="0.05"></label>
      <p class="muted">1.00× keeps the same translation sensitivity when LT is held. Increase to compensate for a game's slower aiming camera.</p>
      <label>Small-movement compensation <b>{{ numeric(aim.deadzone) }}</b><input v-model.number="aim.deadzone" type="range" min="0" max="0.9" step="0.05"></label>
      <label v-if="!aim.response_points">Legacy response curve <b>{{ numeric(aim.curve) }}</b><input v-model.number="aim.curve" type="range" min="0.2" max="5" step="0.05"></label>
      <ResponseCurveComponent :aim="aim" @change="Object.assign(aim, $event)"/>
      <label>Smoothing <b>{{ numeric(aim.smoothing_ms) }} ms</b><input v-model.number="aim.smoothing_ms" type="range" min="0" max="100" step="0.5"></label>
      <label>Motion window <b>{{ numeric(aim.window_ms) }} ms</b><input v-model.number="aim.window_ms" type="range" min="2" max="60" step="1"></label>
      <p class="muted">A shorter window reduces motion tail but can cause pulsing with low-polling mice. Try 10 ms first; smoothing can be zero.</p>
      <details><summary>Advanced calibration</summary><div class="settings-grid">
        <label v-for="field in fields" :key="field.key">{{ field.label }}<input v-model.number="aim[field.key]" type="number" :min="field.min" :max="field.max" :step="field.step"></label>
      </div></details>
      </template>
      <label class="check"><input v-model="aim.invert_y" type="checkbox"> Invert vertical axis</label>
    </fieldset>
    <div v-if="connected" class="actions">
      <button type="button" class="primary" :disabled="disabled || applied" @click="emit('apply')">Apply without reconnect</button>
      <span class="muted">{{ applied ? 'Applied to running mapper' : 'Not yet applied to running mapper' }}</span>
    </div>
    <p class="muted">The game still determines maximum turning speed. Toggle OFF to adjust calibration; apply without disconnecting. Other profile changes require reconnection.</p>
  </section>
</template>
