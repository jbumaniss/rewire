<script setup lang="ts">
import { ref } from 'vue'
defineProps<{ path: string; notice: string; disabled: boolean; exportDisabled: boolean }>()
const emit = defineEmits<{ export: []; import: [file: File]; reload: [] }>()
const picker = ref<HTMLInputElement>()

function selected(event: Event) {
  const input = event.target as HTMLInputElement
  if (input.files?.[0]) emit('import', input.files[0])
  input.value = ''
}
</script>

<template>
  <section class="panel">
    <h2>Settings files</h2>
    <p class="muted" style="overflow-wrap: anywhere"> {{ path }} </p>
    <div class="actions">
      <button type="button" :disabled="exportDisabled" @click="emit('export')">Export JSON</button>
      <button type="button" :disabled="disabled" @click="picker?.click()">Import JSON</button>
      <button type="button" :disabled="disabled" @click="emit('reload')">Reload from disk</button>
      <input ref="picker" type="file" accept=".json,application/json" hidden @change="selected">
    </div>
    <p v-if="notice" role="status" class="muted" style="overflow-wrap: anywhere">{{ notice }}</p>
    <p class="muted">Imports replace the complete settings file after validation and backup. Disconnect before importing or reloading.</p>
  </section>
</template>
