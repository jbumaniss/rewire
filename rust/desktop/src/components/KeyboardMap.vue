<script setup lang="ts">
import { ref } from 'vue'
import type { Input, Profile } from '../types'
import { controlLabel, inputLabel, reservedInput, sameInput } from '../bindings'
import BindingPicker from './BindingPicker.vue'
defineProps<{ profile: Profile; disabled: boolean; hotkey: number }>()
const selected = ref<Input>()
type Key = { code: number; width?: number }
const row = (...codes: number[]): Key[] => codes.map(code => ({code}))
const rows: Key[][] = [
  row(27,112,113,114,115,116,117,118,119,120,121,122,123),
  [...row(192,49,50,51,52,53,54,55,56,57,48,189,187),{code:8,width:2}],
  [{code:9,width:1.5},...row(81,87,69,82,84,89,85,73,79,80,219,221),{code:220,width:1.5}],
  [{code:20,width:1.8},...row(65,83,68,70,71,72,74,75,76,186,222),{code:13,width:2.2}],
  [{code:160,width:2.3},...row(90,88,67,86,66,78,77,188,190,191),{code:161,width:2.7}],
  [{code:162,width:1.5},{code:32,width:6},{code:163,width:1.5},...row(37,38,40,39)],
]
function input(code: number): Input { return {kind:'Key',code} }
function mapped(profile: Profile, key: Input) {
  return profile.bindings.filter(b => sameInput(b.input,key)).map(b => controlLabel(b.control)).join(' · ')
}
</script>
<template>
  <section class="panel keyboard-panel">
    <div class="section-head"><h2>Keyboard &amp; mouse</h2><span class="muted">Click an input to rebind</span></div>
    <div class="keyboard">
      <div v-for="(keys,i) in rows" :key="i" class="keyboard-row">
        <button v-for="key in keys" :key="key.code" class="keycap" :style="{ flex: key.width ?? 1 }" :class="{ mapped: !!mapped(profile,input(key.code)), selected: selected && sameInput(selected,input(key.code)), reserved: key.code === hotkey }" :disabled="disabled || reservedInput(input(key.code),hotkey)" @click="selected = input(key.code)">
          <span>{{ inputLabel(input(key.code)) }}</span><b>{{ key.code === hotkey ? 'Toggle' : mapped(profile,input(key.code)) || '–' }}</b>
        </button>
      </div>
    </div>
    <div class="mouse-map"><span class="muted">Mouse movement → Right stick</span><div class="actions"><button v-for="code in 5" :key="code" :disabled="disabled" :class="{selected: selected && sameInput(selected,{kind:'Mouse',code})}" @click="selected = {kind:'Mouse',code}">{{ inputLabel({kind:'Mouse',code}) }} · {{ mapped(profile,{kind:'Mouse',code}) || '–' }}</button></div></div>
    <BindingPicker v-if="selected && !reservedInput(selected,hotkey)" :profile="profile" :input="selected" :disabled="disabled" @close="selected = undefined"/>
  </section>
</template>
