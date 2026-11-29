<script setup lang="ts">
import type { Settings } from '../types'
defineProps<{ settings: Settings; disabled: boolean }>()
</script>
<template>
  <details class="panel">
    <summary>Runtime settings</summary>
    <fieldset :disabled="disabled">
      <label>Report frequency<select v-model.number="settings.report_hz"><option v-for="n in [125,250,500,1000]" :key="n" :value="n">{{ n }} Hz</option></select></label>
    </fieldset>
  </details>
</template>
