<script setup lang="ts">
import { ref } from 'vue'
import type { Binding, Profile } from '../types'
import { controlValue, inputLabel, keyboardCode, reservedInput, targets } from '../bindings'

const props = defineProps<{ profile: Profile; disabled: boolean; hotkey: number }>()
const captureIndex = ref<number | null>(null)
function setControl(binding: Binding, event: Event) {
  const value = (event.target as HTMLSelectElement).value
  const target = targets.find(t => controlValue(t.control) === value)
  if (target) binding.control = { ...target.control }
}
function captureKey(event: KeyboardEvent, binding: Binding) {
  event.preventDefault()
  event.stopPropagation()
  const code = keyboardCode(event)
  if (code && !reservedInput({kind:'Key',code}, props.hotkey)) {
    binding.input = {kind:'Key',code}
    captureIndex.value = null
  }
}
function add() {
  props.profile.bindings.push({ input: { kind:'Key',code:32 }, control: {kind:'Button',control:'South'} })
}
</script>
<template>
  <details class="panel">
    <summary>Advanced bindings</summary>
    <fieldset :disabled="disabled">
      <div class="section-head"><h3>All bindings</h3><button @click="add">Add binding</button></div>
      <div v-for="(binding,i) in profile.bindings" :key="i" class="binding">
        <select v-model="binding.input.kind" @change="binding.input.code = binding.input.kind === 'Mouse' ? 1 : 32"><option>Key</option><option>Mouse</option></select>
        <input v-if="binding.input.kind === 'Key'" v-model.number="binding.input.code" type="number" min="8" max="254" aria-label="Windows virtual-key code">
        <select v-else v-model.number="binding.input.code"><option v-for="n in 5" :key="n" :value="n">{{ inputLabel({kind:'Mouse',code:n}) }}</option></select>
        <button v-if="binding.input.kind === 'Key'" @click="captureIndex = i" @keydown="captureIndex === i && captureKey($event,binding)" @blur="captureIndex = null">{{ captureIndex === i ? 'Press key…' : inputLabel(binding.input) }}</button>
        <span v-else>{{ inputLabel(binding.input) }}</span>
        <select :value="controlValue(binding.control)" @change="setControl(binding,$event)"><option v-for="target in targets" :key="controlValue(target.control)" :value="controlValue(target.control)">{{ target.label }}</option></select>
        <button @click="profile.bindings.splice(i,1)" aria-label="Remove binding">×</button>
      </div>
    </fieldset>
  </details>
</template>
