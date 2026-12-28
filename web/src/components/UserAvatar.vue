<script setup lang="ts">
import { computed } from 'vue'
import { avatarUrl } from '@/utils/assets'

const props = withDefaults(defineProps<{ avatarKey?: string; name?: string; size?: number; round?: boolean }>(), {
  avatarKey: 'a01',
  name: '',
  size: 40,
  round: true,
})
const src = computed(() => avatarUrl(props.avatarKey))
</script>

<template>
  <span
    class="avatar"
    :style="{ width: size + 'px', height: size + 'px', borderRadius: round ? '50%' : '10px', fontSize: Math.max(11, size * 0.36) + 'px' }"
  >
    <img v-if="src" :src="src" :alt="name" draggable="false" />
    <span v-else>{{ (name || '?').slice(0, 1) }}</span>
  </span>
</template>

<style scoped>
.avatar {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
  background: linear-gradient(160deg, #e8efff, #dfe6ff);
  color: #4a67a8;
  font-weight: 600;
  flex: none;
}
.avatar img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  object-position: center 18%;
}
</style>
