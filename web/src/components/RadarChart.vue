<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{
    labels: string[]
    values: number[]
    size?: number
    max?: number
    rings?: number
    showValues?: boolean
    compact?: boolean
  }>(),
  { size: 230, max: 100, rings: 4, showValues: false, compact: false }
)

const pad = computed(() => (props.compact ? 34 : 46))
const cx = computed(() => props.size / 2)
const cy = computed(() => props.size / 2)
const radius = computed(() => props.size / 2 - pad.value)
const n = computed(() => Math.max(3, props.labels.length || 5))

function pointAt(i: number, r: number) {
  const angle = -Math.PI / 2 + (i * 2 * Math.PI) / n.value
  return { x: cx.value + r * Math.cos(angle), y: cy.value + r * Math.sin(angle) }
}
function polygon(r: number) {
  const pts: string[] = []
  for (let i = 0; i < n.value; i++) {
    const p = pointAt(i, r)
    pts.push(`${p.x.toFixed(1)},${p.y.toFixed(1)}`)
  }
  return pts.join(' ')
}
const ringPolys = computed(() => {
  const arr: { pts: string; r: number }[] = []
  for (let k = 1; k <= props.rings; k++) {
    const r = (radius.value * k) / props.rings
    arr.push({ pts: polygon(r), r })
  }
  return arr
})
const valuePoly = computed(() => {
  const pts: string[] = []
  for (let i = 0; i < n.value; i++) {
    const raw = Number(props.values?.[i] ?? 0)
    const ratio = Math.min(1, Math.max(0, raw / props.max))
    const p = pointAt(i, radius.value * ratio)
    pts.push(`${p.x.toFixed(1)},${p.y.toFixed(1)}`)
  }
  return pts.join(' ')
})
const hasValue = computed(() => (props.values || []).some((v) => Number(v) > 0))
const labelPoints = computed(() => {
  return props.labels.map((text, i) => {
    const angle = -Math.PI / 2 + (i * 2 * Math.PI) / n.value
    const r = radius.value + (props.compact ? 16 : 20)
    const x = cx.value + r * Math.cos(angle)
    const y = cy.value + r * Math.sin(angle)
    const anchor = Math.abs(Math.cos(angle)) < 0.25 ? 'middle' : Math.cos(angle) > 0 ? 'start' : 'end'
    return { text, x, y, anchor, value: props.values?.[i] ?? 0 }
  })
})
const valuePoints = computed(() => {
  return props.labels.map((_, i) => {
    const raw = Number(props.values?.[i] ?? 0)
    const ratio = Math.min(1, Math.max(0, raw / props.max))
    return { ...pointAt(i, radius.value * ratio), value: raw }
  })
})
</script>

<template>
  <svg :width="size" :height="size" :viewBox="`0 0 ${size} ${size}`" class="radar-svg">
    <defs>
      <radialGradient id="radarFill" cx="50%" cy="50%" r="55%">
        <stop offset="0%" stop-color="#5B8BF0" stop-opacity="0.9" />
        <stop offset="62%" stop-color="#1657E9" stop-opacity="0.55" />
        <stop offset="100%" stop-color="#1657E9" stop-opacity="0.32" />
      </radialGradient>
      <linearGradient id="radarStroke" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stop-color="#1657E9" />
        <stop offset="1" stop-color="#1657E9" />
      </linearGradient>
    </defs>
    <polygon
      v-for="(r, idx) in ringPolys"
      :key="idx"
      :points="r.pts"
      :fill="idx === ringPolys.length - 1 ? 'url(#radarFill)' : 'rgba(255,255,255,0.28)'"
      :stroke="idx === ringPolys.length - 1 ? 'rgba(94,140,255,0.55)' : '#ffffff'"
      :stroke-width="idx === ringPolys.length - 1 ? 1.4 : 1.2"
      :stroke-opacity="idx === ringPolys.length - 1 ? 0.85 : 0.55"
    />
    <line
      v-for="(l, i) in labels"
      :key="'axis' + i"
      :x1="cx"
      :y1="cy"
      :x2="pointAt(i, radius).x"
      :y2="pointAt(i, radius).y"
      stroke="#ffffff"
      stroke-width="1.2"
      stroke-opacity="0.7"
    />
    <circle :cx="cx" :cy="cy" r="3" fill="#fff" stroke="#1657E9" stroke-width="2" />
    <polygon
      v-if="hasValue"
      :points="valuePoly"
      fill="rgba(22, 87, 233,0.42)"
      stroke="url(#radarStroke)"
      stroke-width="2"
      stroke-linejoin="round"
    />
    <template v-if="hasValue">
      <circle v-for="(p, i) in valuePoints" :key="'dot' + i" :cx="p.x" :cy="p.y" r="2.6" fill="#1657E9" stroke="#fff" stroke-width="1.2" />
    </template>
    <text
      v-for="(lp, i) in labelPoints"
      :key="'lb' + i"
      :x="lp.x"
      :y="lp.y"
      :text-anchor="lp.anchor"
      dominant-baseline="middle"
      class="radar-label"
      :class="{ strong: showValues }"
    >
      {{ lp.text }}<tspan v-if="showValues" class="radar-val"> {{ lp.value }}分</tspan>
    </text>
  </svg>
</template>

<style scoped>
.radar-svg { display: block; overflow: visible; }
.radar-label {
  font-size: 12px;
  fill: #77736A;
  font-family: inherit;
}
.radar-label.strong { font-weight: 600; fill: #2B2F36; }
.radar-val { fill: #1657E9; font-weight: 700; }
</style>
