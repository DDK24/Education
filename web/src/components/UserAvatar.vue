<script setup lang="ts">
import { computed } from 'vue'

const props = withDefaults(
  defineProps<{ avatarKey?: string; name?: string; size?: number; round?: boolean; tone?: string }>(),
  { avatarKey: 'a01', name: '', size: 40, round: true, tone: '' }
)

const char = computed(() => {
  const raw = (props.name || '').trim()
  if (!raw) return '客'
  if (/^[a-zA-Z]/.test(raw)) return raw.slice(0, 1).toUpperCase()
  return raw.slice(0, 1)
})

const resolvedTone = computed(() => {
  if (props.tone) return props.tone
  const c = char.value
  if ('赵刘陈孙周吴郑王冯陈褚卫蒋沈韩杨'.includes(c)) {
    if (c === '刘' || c === '周' || c === '陈') return 'blue'
    if (c === '王') return 'green'
    if (c === '李' || c === '张') return 'amber'
    return 'orange'
  }
  if (c === '李' || c === '张') return 'amber'
  if (c === '王') return 'green'
  if (c === '陈' || c === '周') return 'blue'
  const key = `${props.avatarKey || ''}${props.name || ''}`
  let h = 0
  for (let i = 0; i < key.length; i += 1) h = (h * 31 + key.charCodeAt(i)) % 4
  return ['orange', 'blue', 'green', 'amber'][h]
})
</script>

<template>
  <span
    class="avatar"
    :class="[`tone-${resolvedTone}`, { ring: size >= 64 }]"
    :style="{ width: size + 'px', height: size + 'px', fontSize: Math.max(11, size * 0.44) + 'px' }"
  >
    {{ char }}
  </span>
</template>

<style scoped>
.avatar {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 50%;
  font-family: var(--font-serif);
  font-weight: 700;
  flex: none;
  user-select: none;
  line-height: 1;
}
.avatar.tone-orange { background: radial-gradient(circle at 30% 25%, #ffe8dc, #fbd6c5); color: #de5327; }
.avatar.tone-blue { background: radial-gradient(circle at 30% 25%, #e6eeff, #d2dfff); color: #1657e9; }
.avatar.tone-green { background: radial-gradient(circle at 30% 25%, #e0f5ef, #c9ecdf); color: #0e8a76; }
.avatar.tone-amber { background: radial-gradient(circle at 30% 25%, #fbf1dc, #f5e3ba); color: #b97413; }
.avatar.tone-dark { background: #16181c; color: #f4f1ea; }
.avatar.ring { border: 1px solid #efcdbb; box-shadow: 0 0 0 6px #faf1e9; }
.avatar.tone-blue.ring { border-color: #c3d3fb; box-shadow: 0 0 0 6px #f1f5ff; }
.avatar.tone-green.ring { border-color: #bfe5da; box-shadow: 0 0 0 6px #f0faf7; }
.avatar.tone-amber.ring { border-color: #eed9ae; box-shadow: 0 0 0 6px #fdf8ec; }
</style>
