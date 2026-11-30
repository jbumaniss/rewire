<script setup lang="ts">
import { computed } from 'vue'
import type { Aim } from '../types'
import { curvePath, curvePreset, responsePresets } from '../services/ResponseCurveService'

const props = defineProps<{ aim: Aim }>()
const emit = defineEmits<{ change: [patch: Partial<Aim>] }>()
const path = computed(() => curvePath(props.aim))
const percent = (value: number) => Math.round(value * 100) + '%'

function setPoint(index: number, event: Event) {
  const points: [number, number, number] = [...(props.aim.response_points ?? [0.25, 0.5, 0.75])]
  const value = Number((event.target as HTMLInputElement).value)
  points[index] = Math.max(index === 0 ? 0 : points[index - 1], Math.min(index === 2 ? 1 : points[index + 1], value))
  emit('change', { response_points: points })
}

function setPrecision(event: Event) {
  const precision = Number((event.target as HTMLInputElement).value)
  emit('change', { precision_gain: precision, fast_turn_gain: Math.max(precision, props.aim.fast_turn_gain) })
}

function setFastTurn(event: Event) {
  const fast = Number((event.target as HTMLInputElement).value)
  emit('change', { fast_turn_gain: fast, precision_gain: Math.min(fast, props.aim.precision_gain) })
}
</script>

<template>
  <section class="response-curve">
    <h3>Mouse response curve</h3>
    <div class="actions">
      <button v-for="name in Object.keys(responsePresets) as (keyof typeof responsePresets)[]" :key="name" type="button" @click="emit('change', curvePreset(name))">{{ name }}</button>
      <button type="button" @click="emit('change', { response_points: null, precision_gain: 1, fast_turn_gain: 1 })">Legacy</button>
    </div>
    <svg viewBox="0 0 340 190" class="response-curve-graph" role="img" aria-label="Response curve from normalized velocity after gain to stick output before deadzone">
      <g v-for="i in 5" :key="i" stroke="currentColor" opacity=".18">
        <path :d="`M30 ${160-(i-1)*35} H310 M${30+(i-1)*70} 20 V160`"/>
      </g>
      <path d="M30 160 L310 20" stroke="currentColor" opacity=".4" stroke-dasharray="4 4" fill="none"/>
      <path :d="path" stroke="#60c9b3" stroke-width="3" fill="none"/>
      <g v-if="aim.response_points">
        <circle v-for="(y,i) in aim.response_points" :key="i" :cx="100+i*70" :cy="160-y*140" r="5" fill="#60c9b3"/>
      </g>
      <text x="30" y="14" fill="currentColor" font-size="10">Stick output</text>
      <text x="170" y="184" text-anchor="middle" fill="currentColor" font-size="10">Velocity after gain</text>
    </svg>
    <p class="muted">Curve points map 25%, 50% and 75% of normalized velocity after gain. Endpoints stay at zero and full output.</p>
    <template v-if="aim.response_points">
      <label v-for="(point,i) in aim.response_points" :key="i">
        {{ (i+1)*25 }}% velocity <b>{{ percent(point) }}</b>
        <input type="range" :min="i === 0 ? 0 : aim.response_points[i-1]" :max="i === 2 ? 1 : aim.response_points[i+1]" step="0.05" :value="point" @input="setPoint(i, $event)">
      </label>
    </template>
    <label>Precision gain <b>{{ aim.precision_gain.toFixed(2) }}×</b><input type="range" min="0.25" max="4" step="0.05" :value="aim.precision_gain" @input="setPrecision"></label>
    <label>Fast-turn gain <b>{{ aim.fast_turn_gain.toFixed(2) }}×</b><input type="range" min="0.25" max="4" step="0.05" :value="aim.fast_turn_gain" @input="setFastTurn"></label>
    <p class="muted">Fast-turn gain ramps up smoothly with movement speed. Full stick deflection remains the maximum.</p>
  </section>
</template>

<style scoped>
.response-curve-graph { display: block; width: 100%; max-width: 440px; margin: 8px auto; }
</style>
