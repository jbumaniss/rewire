<script setup lang="ts">
import type { Button, Control, Profile, Snapshot } from '../types'
import { controlValue, inputLabel } from '../bindings'
import { labels } from '../types'
const props = defineProps<{ snapshot: Snapshot; profile: Profile }>()
const bound = (control: Control) => props.profile.bindings.filter(b => controlValue(b.control) === controlValue(control)).map(b => inputLabel(b.input)).join(' / ') || '–'
const buttonKey = (button: Button) => bound({kind:'Button',control:button})
const lit = (button: Button) => props.snapshot.buttons.includes(button)
const face: { button: Button; x: number; y: number; color: string }[] = [
  {button:'South',x:309,y:122,color:'#56c477'}, {button:'East',x:331,y:100,color:'#ee696a'},
  {button:'West',x:287,y:100,color:'#60aef1'}, {button:'North',x:309,y:78,color:'#ebcb60'},
]
const shoulders: {button: Button; x: number; label: string}[] = [
  {button:'LeftShoulder',x:64,label:'LB'}, {button:'RightShoulder',x:270,label:'RB'},
]
const dpad: {button: Button; path: string}[] = [
  {button:'DpadUp',path:'M134 128 L134 109 L156 109 L156 128 Z'},
  {button:'DpadDown',path:'M134 150 L156 150 L156 169 L134 169 Z'},
  {button:'DpadLeft',path:'M134 128 L115 128 L115 150 L134 150 Z'},
  {button:'DpadRight',path:'M156 128 L175 128 L175 150 L156 150 Z'},
]
const centerButtons = ['View','Menu','Guide','LeftStick','RightStick'] as const
const directions = ['LeftUp','LeftDown','LeftLeft','LeftRight'] as const
</script>

<template>
  <section class="panel preview-panel">
    <div class="section-head"><h2>Xbox controller</h2><span class="muted">{{ snapshot.changed_reports }} output reports</span></div>
    <svg class="controller-map" viewBox="0 0 410 234" role="img" aria-label="Xbox controller with live buttons, triggers, D-pad and analog sticks">
      <g v-for="(side,i) in ['LT','RT']" :key="side">
        <rect :x="i === 0 ? 74 : 280" y="9" width="56" height="30" rx="8" :fill="snapshot.triggers[i] > 0 ? '#60c9b3' : '#263946'" stroke="#59707e"/>
        <text :x="i === 0 ? 102 : 308" y="22" text-anchor="middle" font-size="10" :fill="snapshot.triggers[i] > 0 ? '#10201b' : '#edf1f4'">{{ side }}</text>
        <rect :x="i === 0 ? 82 : 288" y="28" width="40" height="4" rx="2" fill="#14202a"/>
        <rect :x="i === 0 ? 82 : 288" y="28" :width="40*snapshot.triggers[i]" height="4" rx="2" fill="#edf1f4"/>
        <title>{{ side }} · {{ bound({kind:i === 0 ? 'LeftTrigger' : 'RightTrigger'}) }}</title>
      </g>
      <g v-for="p in shoulders" :key="p.button">
        <rect :x="p.x" y="43" width="76" height="25" rx="7" :fill="lit(p.button) ? '#60c9b3' : '#263946'" stroke="#59707e"/>
        <text :x="p.x+38" y="59" text-anchor="middle" font-size="11" :fill="lit(p.button) ? '#10201b' : '#edf1f4'">{{ p.label }}</text>
        <title>{{ p.label }} · {{ buttonKey(p.button) }}</title>
      </g>
      <path d="M103 70 Q75 64 59 91 Q48 112 28 184 Q19 222 45 225 Q65 229 103 182 L307 182 Q345 229 365 225 Q391 222 382 184 Q362 112 351 91 Q335 64 307 70 Z" fill="#14202a" stroke="#59707e" stroke-width="2"/>
      <g v-for="(stick,i) in [snapshot.left,snapshot.right]" :key="i">
        <circle :cx="i === 0 ? 99 : 265" :cy="i === 0 ? 104 : 151" r="26" fill="#1b2b36" :stroke="lit(i === 0 ? 'LeftStick' : 'RightStick') ? '#60c9b3' : '#59707e'" stroke-width="2"/>
        <circle :cx="(i === 0 ? 99 : 265)+stick[0]*16" :cy="(i === 0 ? 104 : 151)-stick[1]*16" r="9" :fill="lit(i === 0 ? 'LeftStick' : 'RightStick') ? '#edf1f4' : '#60c9b3'"/>
        <text :x="i === 0 ? 99 : 265" :y="i === 0 ? 140 : 177" font-size="10" text-anchor="middle" fill="#aab8c3">{{ i === 0 ? 'LS' : 'RS' }}</text>
        <title>{{ i === 0 ? 'Left stick' : 'Right stick / mouse' }} · Click: {{ buttonKey(i === 0 ? 'LeftStick' : 'RightStick') }}</title>
      </g>
      <g v-for="p in face" :key="p.button">
        <circle :cx="p.x" :cy="p.y" r="11" :fill="lit(p.button) ? p.color : '#263946'" :stroke="p.color" stroke-width="1.5"/>
        <text :x="p.x" :y="p.y+4" text-anchor="middle" font-size="11" font-weight="600" :fill="lit(p.button) ? '#10201b' : p.color">{{ labels[p.button] }}</text>
        <title>{{ labels[p.button] }} · {{ buttonKey(p.button) }}</title>
      </g>
      <path d="M134 109 H156 V128 H175 V150 H156 V169 H134 V150 H115 V128 H134 Z" fill="#263946" stroke="#59707e" stroke-width="1.5"/>
      <path v-for="p in dpad" :key="p.button" :d="p.path" :fill="lit(p.button) ? '#60c9b3' : '#263946'"><title>{{ labels[p.button] }} · {{ buttonKey(p.button) }}</title></path>
      <path d="M145 116 l-4 5 h8 Z M145 162 l-4 -5 h8 Z M122 139 l5 -4 v8 Z M168 139 l-5 -4 v8 Z" fill="#aab8c3"/>
      <g>
        <circle cx="205" cy="83" r="13" :fill="lit('Guide') ? '#60c9b3' : '#263946'" stroke="#59707e"/>
        <path d="M198 77 Q205 82 212 77 M198 90 Q205 81 212 90" fill="none" :stroke="lit('Guide') ? '#10201b' : '#edf1f4'" stroke-width="2" stroke-linecap="round"/>
        <title>Xbox / Guide · {{ buttonKey('Guide') }}</title>
      </g>
      <g>
        <circle cx="176" cy="107" r="11" :fill="lit('View') ? '#60c9b3' : '#263946'" stroke="#59707e"/>
        <g :stroke="lit('View') ? '#10201b' : '#edf1f4'" fill="none" stroke-width="1.2"><rect x="171" y="101" width="8" height="6" rx=".5"/><rect x="174" y="105" width="8" height="6" rx=".5"/></g>
        <title>View · {{ buttonKey('View') }}</title>
      </g>
      <g>
        <circle cx="234" cy="107" r="11" :fill="lit('Menu') ? '#60c9b3' : '#263946'" stroke="#59707e"/>
        <path d="M229 103 H239 M229 107 H239 M229 111 H239" :stroke="lit('Menu') ? '#10201b' : '#edf1f4'" stroke-width="1.5" stroke-linecap="round"/>
        <title>Menu · {{ buttonKey('Menu') }}</title>
      </g>
      <text x="176" y="125" text-anchor="middle" fill="#aab8c3" font-size="8">View</text>
      <text x="234" y="125" text-anchor="middle" fill="#aab8c3" font-size="8">Menu</text>
    </svg>
    <div class="controller-legend">
      <span :class="{lit:snapshot.triggers[0]>0}"><b>LT</b> {{ bound({kind:'LeftTrigger'}) }}</span>
      <span :class="{lit:snapshot.triggers[1]>0}"><b>RT</b> {{ bound({kind:'RightTrigger'}) }}</span>
      <span v-for="p in shoulders" :key="p.button" :class="{lit:lit(p.button)}"><b>{{ p.label }}</b> {{ buttonKey(p.button) }}</span>
      <span v-for="p in face" :key="p.button" :class="{lit:lit(p.button)}"><b>{{ labels[p.button] }}</b> {{ buttonKey(p.button) }}</span>
      <span v-for="p in dpad" :key="p.button" :class="{lit:lit(p.button)}"><b>{{ labels[p.button] }}</b> {{ buttonKey(p.button) }}</span>
      <span v-for="button in centerButtons" :key="button" :class="{lit:lit(button)}"><b>{{ labels[button] }}</b> {{ buttonKey(button) }}</span>
      <span><b>LS ↑↓←→</b> {{ directions.map(kind => bound({kind})).join(' · ') }}</span>
    </div>
    <p class="muted"><strong :class="{ 'limit-reached': Math.hypot(...snapshot.right) >= 0.999 }">{{ Math.hypot(...snapshot.right) >= 0.999 ? 'TURN LIMIT' : 'Right stick ' + Math.round(Math.hypot(...snapshot.right)*100) + '%' }}</strong> · Full-deflection ticks: {{ snapshot.full_deflection_ticks }}</p>
    <p class="muted">Worst local input-to-report: <b>{{ snapshot.changed_reports ? snapshot.worst_input_to_report_ms.toFixed(2) + ' ms' : '–' }}</b> (excludes game and streaming latency)</p>
    <p class="muted">Captured keyboard presses: <b>{{ snapshot.keyboard_presses }}</b> · Mouse clicks: <b>{{ snapshot.mouse_presses }}</b> · Last: <b>{{ snapshot.last_press ? inputLabel(snapshot.last_press) : '–' }}</b></p>
  </section>
</template>

<style scoped>
.limit-reached { color: #e9b864; }
</style>
