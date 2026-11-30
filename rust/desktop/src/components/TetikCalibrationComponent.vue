<script setup lang="ts">
import type { TetikSettings } from '../types'
import { tetikDefaults } from '../services/TetikCalibrationService'
const props = defineProps<{ settings: TetikSettings }>()
const fields: { key: keyof TetikSettings; label: string; min: number; max: number; step: number }[] = [
  {key:'sensitivity',label:'Tetik mouse sensitivity',min:0.05,max:20,step:0.05},
  {key:'ads_multiplier',label:'Aiming multiplier',min:0.05,max:5,step:0.05},
  {key:'y_ratio',label:'Vertical ratio',min:0.1,max:5,step:0.05},
  {key:'smoothing_ms',label:'Smoothing (ms)',min:0,max:80,step:1},
  {key:'carry_ms',label:'Maximum saturation carry (ms)',min:0,max:300,step:5},
]
</script>
<template>
  <section>
    <h3>GTA VI Xbox Series X · Tetik measured calibration</h3>
    <p class="muted">Published curves, not VGT presets. Use the exact GTA VI controller settings below; changing them invalidates the measurements.</p>
    <table>
      <tbody>
        <tr><th>Look sensitivity H / V</th><td>7 / 3</td></tr>
        <tr><th>Aim sensitivity H / V</th><td>3 / 7</td></tr>
        <tr><th>Look / aim acceleration</th><td>7 / 1</td></tr>
        <tr><th>Aim response curve</th><td>Standard</td></tr>
        <tr><th>Right stick deadzone</th><td>4</td></tr>
      </tbody>
    </table>
    <p class="muted">LT selects the measured on-foot aiming table. The generic curve, deadzone, gain and motion window do not affect this mode.</p>
    <label v-for="field in fields" :key="field.key">{{ field.label }} <b>{{ props.settings[field.key].toFixed(2) }}</b><input v-model.number="props.settings[field.key]" type="range" :min="field.min" :max="field.max" :step="field.step"></label>
    <button type="button" @click="Object.assign(settings, tetikDefaults())">Restore published defaults</button>
  </section>
</template>
