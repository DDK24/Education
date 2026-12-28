<script setup lang="ts">
withDefaults(defineProps<{ size?: number; light?: boolean; collapsed?: boolean }>(), {
  size: 30,
  light: false,
  collapsed: false,
})
</script>

<template>
  <div class="brand" :class="{ light, collapsed }">
    <svg class="brand-mark" :width="size" :height="size" viewBox="0 0 32 32" fill="none">
      <defs>
        <linearGradient id="brandGrad" x1="4" y1="4" x2="28" y2="28" gradientUnits="userSpaceOnUse">
          <stop stop-color="#6d8bff" />
          <stop offset="0.55" stop-color="#5b6bff" />
          <stop offset="1" stop-color="#9a6bff" />
        </linearGradient>
        <linearGradient id="brandGrad2" x1="10" y1="6" x2="28" y2="24" gradientUnits="userSpaceOnUse">
          <stop stop-color="#45c7ff" />
          <stop offset="1" stop-color="#5b74ff" />
        </linearGradient>
      </defs>
      <path
        d="M7.2 9.6c2.6-3.4 8.4-4.7 12.4-2.2 3.1 1.9 3.6 5.5 1.4 8.1-2.4 2.8-7.5 2.7-10.6 5.1"
        stroke="url(#brandGrad)"
        stroke-width="4"
        stroke-linecap="round"
      />
      <path
        d="M11.4 24.6c3.5 1.2 7.7.4 10.2-2.1 2.3-2.3 2-5.6-.4-7.3"
        stroke="url(#brandGrad2)"
        stroke-width="3.6"
        stroke-linecap="round"
      />
      <circle cx="24.2" cy="8.2" r="2.4" fill="#39c4ff" />
      <path d="M5.4 15.2 3 17.8l2.6 2.4" stroke="#7b8cff" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round" />
    </svg>
    <span v-if="!collapsed" class="brand-text">智能陪练</span>
  </div>
</template>

<style scoped>
.brand {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  user-select: none;
}
.brand-mark {
  flex: none;
  filter: drop-shadow(0 3px 6px rgba(86, 108, 255, 0.25));
}
.brand-text {
  font-size: 20px;
  font-weight: 800;
  font-style: italic;
  letter-spacing: 0.6px;
  color: #16223b;
  text-shadow: 0 1px 0 rgba(255, 255, 255, 0.6);
  transform: skewX(-4deg);
  white-space: nowrap;
}
</style>
