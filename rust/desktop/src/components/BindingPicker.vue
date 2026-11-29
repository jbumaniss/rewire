<script setup lang="ts">
import type { Input, Profile } from '../types'
import { controlValue, inputLabel, sameInput, targets } from '../bindings'
import type { Control } from '../types'
const props = defineProps<{ profile: Profile; input: Input; disabled: boolean }>()
defineEmits<{ close: [] }>()
function selected(control: Control) {
  return props.profile.bindings.some(b => sameInput(b.input, props.input) && controlValue(b.control) === controlValue(control))
}
function toggle(control: Control) {
  if (props.disabled) return
  const matching = (b: Profile['bindings'][number]) => sameInput(b.input, props.input) && controlValue(b.control) === controlValue(control)
  if (selected(control)) props.profile.bindings = props.profile.bindings.filter(b => !matching(b))
  else props.profile.bindings.push({ input: { ...props.input }, control: { ...control } })
}
</script>
<template>
  <section class="binding-picker">
    <div class="section-head"><h3>Bind {{ inputLabel(input) }}</h3><button @click="$emit('close')">Done</button></div>
    <p class="muted">Select one or more controller controls for this input. Click again to remove.</p>
    <div class="target-grid"><button v-for="target in targets" :key="controlValue(target.control)" :disabled="disabled" :aria-pressed="selected(target.control)" :class="{ selected: selected(target.control) }" @click="toggle(target.control)">{{ target.label }}</button></div>
    <button :disabled="disabled" @click="profile.bindings = profile.bindings.filter(b => !sameInput(b.input, input))">Clear bindings for this input</button>
  </section>
</template>
