<script setup lang="ts">
import { ref } from 'vue'
import { buttons, labels } from '../types'
import type { Aim, Binding, Button, Control, Profile } from '../types'

const props = defineProps<{ profile: Profile; disabled: boolean }>()
const captureIndex = ref<number | null>(null)
const axisControls = ['LeftUp', 'LeftDown', 'LeftLeft', 'LeftRight', 'LeftTrigger', 'RightTrigger'] as const
const targetOptions = [
  ...buttons.map(b => ({ value: 'Button:' + b, label: labels[b] })),
  ...axisControls.map(c => ({ value: c, label: c.replace(/([a-z])([A-Z])/g, '$1 $2') })),
]
const aimFields: { key: Exclude<keyof Aim, 'invert_y'>; label: string; step: number }[] = [
  { key: 'horizontal', label: 'Horizontal sensitivity', step: 0.1 },
  { key: 'vertical', label: 'Vertical sensitivity', step: 0.1 },
  { key: 'full_scale_cps', label: 'Full-scale counts/sec', step: 100 },
  { key: 'deadzone', label: 'Deadzone compensation (0–0.9)', step: 0.01 },
  { key: 'curve', label: 'Response curve', step: 0.05 },
  { key: 'smoothing_ms', label: 'Smoothing (ms)', step: 0.5 },
  { key: 'window_ms', label: 'Mouse sample window / idle release (ms)', step: 1 },
]
function setControl(binding: Binding, event: Event) {
  const value = (event.target as HTMLSelectElement).value
  binding.control = value.startsWith('Button:')
    ? { kind: 'Button', control: value.slice(7) as Button }
    : { kind: value } as Control
}
function controlValue(binding: Binding) {
  return binding.control.kind === 'Button' ? 'Button:' + binding.control.control : binding.control.kind
}
function captureKey(event: KeyboardEvent, binding: Binding) {
  event.preventDefault()
  event.stopPropagation()
  const special: Record<string, number> = { Space: 32, Enter: 13, Escape: 27, Tab: 9, Backspace: 8, ArrowLeft: 37, ArrowUp: 38, ArrowRight: 39, ArrowDown: 40, ShiftLeft: 160, ShiftRight: 161, ControlLeft: 162, ControlRight: 163 }
  let code = special[event.code]
  if (/^[a-z0-9]$/i.test(event.key)) code = event.key.toUpperCase().charCodeAt(0)
  if (/^F([1-9]|1[0-9]|2[0-4])$/.test(event.key)) code = 111 + Number(event.key.slice(1))
  if (code) { binding.input = { kind: 'Key', code }; captureIndex.value = null }
}
function keyLabel(binding: Binding) {
  const { kind, code } = binding.input
  if (kind === 'Mouse') return ['','Left click','Right click','Middle click','Side 1','Side 2'][code] ?? 'Mouse'
  if ((code >= 65 && code <= 90) || (code >= 48 && code <= 57)) return String.fromCharCode(code)
  if (code >= 112 && code <= 135) return 'F' + (code - 111)
  return ({ 32:'Space', 27:'Esc', 9:'Tab', 160:'L Shift', 161:'R Shift', 162:'L Ctrl', 163:'R Ctrl', 37:'Left', 38:'Up', 39:'Right', 40:'Down' } as Record<number,string>)[code] ?? 'VK ' + code
}
function add() {
  props.profile.bindings.push({ input: { kind: 'Key', code: 32 }, control: { kind: 'Button', control: 'South' } })
}
</script>

<template>
  <fieldset :disabled="disabled">
    <legend>Profile</legend>
    <label>Name <input v-model="profile.name" maxlength="100"></label>
    <h3>Mouse translation</h3>
    <div class="settings-grid">
      <label v-for="field in aimFields" :key="field.key">{{ field.label }}<input v-model.number="profile.aim[field.key]" type="number" :step="field.step"></label>
      <label class="check"><input v-model="profile.aim.invert_y" type="checkbox"> Invert vertical axis</label>
    </div>
    <p class="muted">Calibration is game-dependent. These are controller settings, not automatic game recognition.</p>
    <div class="section-head"><h3>Bindings</h3><button @click="add">Add binding</button></div>
    <div v-for="(binding, i) in profile.bindings" :key="i" class="binding">
      <select v-model="binding.input.kind" @change="binding.input.code = binding.input.kind === 'Mouse' ? 1 : 32"><option>Key</option><option>Mouse</option></select>
      <input v-if="binding.input.kind === 'Key'" v-model.number="binding.input.code" type="number" min="1" max="254" aria-label="Windows virtual-key code">
      <select v-else v-model.number="binding.input.code"><option v-for="n in 5" :key="n" :value="n">{{ ['Left','Right','Middle','Side 1','Side 2'][n-1] }}</option></select>
      <button v-if="binding.input.kind === 'Key'" @click="captureIndex = i" @keydown="captureIndex === i && captureKey($event, binding)" @blur="captureIndex = null">{{ captureIndex === i ? 'Press key…' : keyLabel(binding) }}</button>
      <span v-else>{{ keyLabel(binding) }}</span>
      <select :value="controlValue(binding)" @change="setControl(binding, $event)"><option v-for="target in targetOptions" :key="target.value" :value="target.value">{{ target.label }}</option></select>
      <button @click="profile.bindings.splice(i, 1)" aria-label="Remove binding">×</button>
    </div>
  </fieldset>
</template>
