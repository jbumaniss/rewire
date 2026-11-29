<script setup lang="ts">
import type { Settings, Profile } from '../types'
defineProps<{ settings: Settings; profile: Profile; disabled: boolean; saved: boolean }>()
defineEmits<{ copy: [blank: boolean]; remove: []; save: [] }>()
</script>
<template>
  <section class="panel">
    <div class="section-head"><h2>Profile</h2><span class="muted">{{ saved ? 'Saved' : 'Not saved' }}</span></div>
    <fieldset :disabled="disabled">
      <div class="profile-grid">
        <label>Active profile<select v-model.number="settings.active_profile"><option v-for="p in settings.profiles" :key="p.id" :value="p.id">{{ p.name }}</option></select></label>
        <label>Profile name<input v-model="profile.name" maxlength="100"></label>
        <label>Toggle key<select v-model.number="settings.hotkey"><option v-for="n in 24" :key="n" :value="111+n">F{{ n }}</option></select></label>
      </div>
      <div class="actions"><button @click="$emit('copy', true)">New</button><button @click="$emit('copy', false)">Duplicate</button><button :disabled="settings.profiles.length === 1" @click="$emit('remove')">Delete</button><button @click="$emit('save')">Save now</button></div>
    </fieldset>
    <p v-if="disabled" class="muted">Disconnect the mapper to edit profiles and calibration.</p>
  </section>
</template>
