<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{ score: number; max?: number; size?: number; stroke?: number; color?: string; track?: string }>(),
  { max: 100, size: 112, stroke: 7, color: '#C0392B', track: '#FDECEA' }
)
const r = computed(() => (props.size - props.stroke) / 2)
const c = computed(() => 2 * Math.PI * r.value)
const ratio = computed(() => Math.min(1, Math.max(0, props.score / props.max)))
const dash = computed(() => `${(c.value * ratio.value).toFixed(2)} ${c.value.toFixed(2)}`)
</script>

<template>
  <div class="gauge" :style="{ width: size + 'px', height: size + 'px' }">
    <svg :width="size" :height="size" :viewBox="`0 0 ${size} ${size}`">
      <circle :cx="size / 2" :cy="size / 2" :r="r" fill="none" :stroke="track" :stroke-width="stroke" />
      <circle
        :cx="size / 2"
        :cy="size / 2"
        :r="r"
        fill="none"
        :stroke="color"
        :stroke-width="stroke"
        stroke-linecap="round"
        :stroke-dasharray="dash"
        :transform="`rotate(-90 ${size / 2} ${size / 2})`"
        class="gauge-arc"
      />
    </svg>
    <div class="gauge-center">
      <div class="gauge-num">{{ score }}</div>
      <div class="gauge-sub">得分</div>
    </div>
  </div>
</template>

<style scoped>
.gauge { position: relative; display: inline-flex; align-items: center; justify-content: center; flex: none; }
.gauge-arc { transition: stroke-dasharray 0.8s ease; }
.gauge-center { position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; line-height: 1.1; }
.gauge-num { font-size: 30px; font-weight: 800; color: #0F42BC; letter-spacing: -0.5px; }
.gauge-sub { font-size: 11px; color: #77736A; margin-top: 4px; }
</style>
