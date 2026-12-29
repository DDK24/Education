<script setup lang="ts">
import { AudioLines, BookOpen, ChevronLeft, Coffee, Phone, PhoneOff, Trophy } from 'lucide-vue-next'
import { formatDuration } from '@/utils/assets'

withDefaults(
  defineProps<{
    title: string
    mode?: 'normal' | 'call'
    elapsed?: number
    starting?: boolean
    hangupDisabled?: boolean
    statusText?: string
    statusTone?: 'blue' | 'green' | 'orange' | 'gray'
  }>(),
  { mode: 'normal', elapsed: 0, starting: false, hangupDisabled: false, statusText: '', statusTone: 'blue' }
)
const emit = defineEmits<{
  (e: 'back'): void
  (e: 'start'): void
  (e: 'hangup'): void
  (e: 'training'): void
  (e: 'score'): void
  (e: 'rest'): void
}>()
</script>

<template>
  <header class="ftb" :class="mode">
    <div class="ftb-left">
      <button class="ftb-back" title="返回" @click="emit('back')"><ChevronLeft :size="19" :stroke-width="1.9" /></button>
      <span class="ftb-title">{{ title }}</span>
      <span v-if="statusText" class="ftb-status" :class="statusTone">{{ statusText }}</span>
    </div>
    <div class="ftb-right">
      <template v-if="mode === 'call'">
        <div class="ftb-timer"><span class="num">{{ formatDuration(elapsed) }}</span></div>
        <button class="ftb-pill hangup" :disabled="hangupDisabled" @click="emit('hangup')">挂断</button>
      </template>
      <button v-else class="ftb-pill start" :disabled="starting" @click="emit('start')">
        <span v-if="starting" class="spinner" style="width: 12px; height: 12px; border-top-color: #fff; border-color: rgba(255, 255, 255, 0.4)" />
        <template v-else>开始</template>
      </button>
      <button class="ftb-pill ghost" @click="emit('rest')">休息</button>
      <button class="ftb-pill ghost" @click="emit('training')">培训</button>
      <button class="ftb-pill ghost" @click="emit('score')">成绩</button>
    </div>
  </header>
</template>

<style scoped>
.ftb {
  height: 58px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 10px 22px 0 16px;
  flex: none;
}
.ftb-left { display: flex; align-items: center; gap: 10px; min-width: 0; }
.ftb-back {
  width: 34px;
  height: 34px;
  border-radius: 9px;
  color: #77736a;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: none;
  transition: background 0.15s, color 0.15s;
}
.ftb-back:hover { background: #eae5d9; color: #16181c; }
.ftb-title { font-size: 14px; font-weight: 700; color: #16181c; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ftb-status { font-size: 12px; color: #77736a; white-space: nowrap; flex: none; }
.ftb-right { display: flex; align-items: center; gap: 8px; flex: none; }
.ftb-timer {
  display: inline-flex;
  align-items: center;
  height: 30px;
  padding: 0 12px;
  border-radius: 8px;
  background: #1b1d22;
  border: 1px solid #2b2f37;
  color: #d9d6cd;
  font-size: 13px;
  font-weight: 600;
  letter-spacing: 0.5px;
  margin-right: 4px;
}
.ftb-pill {
  height: 36px;
  min-width: 64px;
  padding: 0 16px;
  border-radius: 10px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  font-size: 12.5px;
  font-weight: 700;
  white-space: nowrap;
  transition: all 0.15s;
  border: 1px solid #d3ccba;
  background: #fffdf9;
  color: #2b2f36;
}
.ftb-pill:hover { border-color: #1657e9; color: #1657e9; }
.ftb-pill.start { background: #fffdf9; border-color: #d3ccba; color: #2b2f36; }
.ftb-pill.start:hover { border-color: #1657e9; color: #1657e9; }
.ftb-pill.start[disabled] { opacity: 0.6; cursor: not-allowed; }
.ftb-pill[disabled] { opacity: 0.5; cursor: not-allowed; }
.ftb-pill[disabled]:hover { border-color: #d3ccba; color: #2b2f36; }
.ftb-pill.hangup { background: #de5327; border-color: #de5327; color: #fff; }
.ftb-pill.hangup:hover { background: #c7441c; color: #fff; }
.ftb-pill.hangup[disabled] { opacity: 0.65; cursor: not-allowed; }

/* 深色对练模式 */
.ftb.call .ftb-title { color: #f4f1ea; }
.ftb.call .ftb-back { color: #a9acb3; }
.ftb.call .ftb-back:hover { background: #1d2026; color: #fff; }
.ftb.call .ftb-status { color: #de5327; }
.ftb.call .ftb-pill.ghost { background: #1b1d22; border-color: #2b2f37; color: #d9d6cd; }
.ftb.call .ftb-pill.ghost:hover { border-color: #8b8f97; color: #fff; }
.ftb.call .ftb-pill.ghost[disabled]:hover { border-color: #2b2f37; color: #d9d6cd; }
.ftb.call .ftb-pill.ghost[disabled] { opacity: 0.45; }
</style>
