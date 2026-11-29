<script setup lang="ts">
import type { Button, Control, Profile, Snapshot } from '../types'
import { controlValue, inputLabel } from '../bindings'
import { labels } from '../types'
const props = defineProps<{ snapshot: Snapshot; profile: Profile }>()
const bound = (control: Control) => props.profile.bindings.filter(b => controlValue(b.control) === controlValue(control)).map(b => inputLabel(b.input)).join(' / ') || '–'
const buttonKey = (b: Button) => bound({kind:'Button',control:b})
const positions: { button: Button; x: number; y: number }[] = [
  {button:'South',x:285,y:103},{button:'East',x:309,y:79},{button:'West',x:261,y:79},{button:'North',x:285,y:55},
  {button:'DpadUp',x:139,y:91},{button:'DpadDown',x:139,y:133},{button:'DpadLeft',x:118,y:112},{button:'DpadRight',x:160,y:112},
  {button:'View',x:167,y:55},{button:'Menu',x:213,y:55},{button:'Guide',x:190,y:29},
  {button:'LeftShoulder',x:95,y:17},{button:'RightShoulder',x:285,y:17},
]
const faceColors: Partial<Record<Button,string>> = { South:'#56c477',East:'#ee696a',West:'#60aef1',North:'#ebcb60' }
</script>
<template>
  <section class="panel preview-panel">
    <div class="section-head"><h2>Xbox controller</h2><span class="muted">Live output · {{ snapshot.changed_reports }} reports</span></div>
    <div class="trigger-row"><label>LT · {{ bound({kind:'LeftTrigger'}) }}<progress :value="snapshot.triggers[0]" max="1"/></label><label>RT · {{ bound({kind:'RightTrigger'}) }}<progress :value="snapshot.triggers[1]" max="1"/></label></div>
    <svg class="controller-map" viewBox="0 0 380 185" role="img" aria-label="Virtual Xbox controller output">
      <path d="M95 30 Q58 21 43 57 L20 138 Q11 177 39 179 Q56 182 97 143 L283 143 Q324 182 341 179 Q369 177 360 138 L337 57 Q322 21 285 30 Z" fill="#14202a" stroke="#59707e" stroke-width="2"/>
      <g v-for="p in positions" :key="p.button">
        <circle :cx="p.x" :cy="p.y" :r="p.button === 'Guide' ? 12 : 10" :fill="snapshot.buttons.includes(p.button) ? (faceColors[p.button] || '#60c9b3') : '#263946'" :stroke="faceColors[p.button] || '#59707e'"/>
        <text :x="p.x" :y="p.y+3" text-anchor="middle" font-size="9" :fill="snapshot.buttons.includes(p.button) ? '#10201b' : '#edf1f4'">{{ labels[p.button].replace('D-pad ','').replace('Guide','X').replace('View','V').replace('Menu','M') }}</text>
        <title>{{ labels[p.button] }} · {{ buttonKey(p.button) }}</title>
      </g>
      <g v-for="(stick,i) in [snapshot.left,snapshot.right]" :key="i">
        <circle :cx="i === 0 ? 91 : 239" :cy="i === 0 ? 76 : 119" r="26" fill="#1b2b36" :stroke="snapshot.buttons.includes(i === 0 ? 'LeftStick' : 'RightStick') ? '#60c9b3' : '#59707e'" stroke-width="2"/>
        <circle :cx="(i === 0 ? 91 : 239) + stick[0]*17" :cy="(i === 0 ? 76 : 119) - stick[1]*17" r="8" fill="#60c9b3"/>
      </g>
      <text x="91" y="113" text-anchor="middle" fill="#aab8c3" font-size="10">LS</text><text x="239" y="155" text-anchor="middle" fill="#aab8c3" font-size="10">Mouse / RS</text>
    </svg>
    <div class="controller-legend">
      <span v-for="p in positions" :key="p.button" :class="{ lit: snapshot.buttons.includes(p.button) }"><b>{{ labels[p.button] }}</b> {{ buttonKey(p.button) }}</span>
      <span><b>LS click</b> {{ buttonKey('LeftStick') }}</span><span><b>RS click</b> {{ buttonKey('RightStick') }}</span>
      <span><b>LS ↑↓←→</b> {{ ['LeftUp','LeftDown','LeftLeft','LeftRight'].map(k => bound({kind:k as 'LeftUp'|'LeftDown'|'LeftLeft'|'LeftRight'})).join(' · ') }}</span>
    </div>
  </section>
</template>
