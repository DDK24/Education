<script setup lang="ts">
import logoImg from '@/assets/logo.png'

withDefaults(defineProps<{ size?: number; light?: boolean; collapsed?: boolean }>(), {
  size: 32,
  light: false,
  collapsed: false,
})
</script>

<template>
  <div class="brand" :class="{ light, collapsed }">
    <img class="brand-img" :src="logoImg" alt="小哆智能" :style="{ height: size + 'px' }" />
  </div>
</template>

<style scoped>
.brand {
  display: inline-flex;
  align-items: center;
  user-select: none;
}
.brand-img {
  width: auto;
  display: block;
  object-fit: contain;
}
</style>
