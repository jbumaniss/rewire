<script setup lang="ts">
import { buttons, labels } from '../types'
import type { Snapshot } from '../types'
defineProps<{ snapshot: Snapshot }>()
</script>

<template>
  <section class="panel">
    <h3>Controller output</h3>
    <div class="sticks">
      <div v-for="(stick, i) in [snapshot.left, snapshot.right]" :key="i">
        <div class="stick"><span :style="{ left: (50 + stick[0] * 40) + '%', top: (50 - stick[1] * 40) + '%' }"></span></div>
        <small>{{ i === 0 ? 'Left stick' : 'Right stick' }}</small>
      </div>
    </div>
    <div class="buttons"><span v-for="button in buttons" :key="button" :class="{ lit: snapshot.buttons.includes(button) }">{{ labels[button] }}</span></div>
    <label>LT <progress :value="snapshot.triggers[0]" max="1"></progress></label>
    <label>RT <progress :value="snapshot.triggers[1]" max="1"></progress></label>
    <p class="muted">Changed reports: {{ snapshot.changed_reports }} · Events: {{ snapshot.input_events }} · Max sampled local delay: {{ snapshot.worst_input_to_report_ms.toFixed(2) }} ms</p>
  </section>
</template>
