<script setup lang="ts">
import { AudioLines, BookOpen, ChevronLeft, Coffee, Phone, PhoneOff } from 'lucide-vue-next'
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
const emit = defineEmits<{ (e: 'back'): void; (e: 'start'): void; (e: 'hangup'): void; (e: 'training'): void }>()
</script>

<template>
  <header class="ftb">
    <div class="ftb-left">
      <button class="ftb-back" title="返回" @click="emit('back')"><ChevronLeft :size="18" :stroke-width="2.2" /></button>
      <span class="ftb-title">{{ title }}</span>
      <span v-if="statusText" class="ftb-status" :class="statusTone"><i></i>{{ statusText }}</span>
    </div>
    <div class="ftb-right">
      <template v-if="mode === 'call'">
        <div class="ftb-timer"><AudioLines :size="16" /> <span class="num">{{ formatDuration(elapsed) }}</span></div>
        <button class="ftb-pill hangup" :disabled="hangupDisabled" @click="emit('hangup')">
          <PhoneOff :size="14" /> 挂断
        </button>
      </template>
      <button v-else class="ftb-pill start" :disabled="starting" @click="emit('start')">
        <span v-if="starting" class="spinner" style="width: 12px; height: 12px; border-top-color: #fff; border-color: rgba(255, 255, 255, 0.4)" />
        <Phone v-else :size="14" /> 开始
      </button>
      <button class="ftb-pill white disabled" disabled title="休息功能规划中，暂不可用">
        <Coffee :size="14" /> 休息
      </button>
      <button class="ftb-pill white" @click="emit('training')"><BookOpen :size="14" /> 培训</button>
    </div>
  </header>
</template>

<style scoped>
.ftb { height: 60px; display: flex; align-items: center; justify-content: space-between; padding: 10px 22px 0 20px; flex: none; }
.ftb-left { display: flex; align-items: center; gap: 10px; min-width: 0; }
.ftb-back {
  width: 30px; height: 30px; border-radius: 50%; background: rgba(255, 255, 255, 0.85);
  border: 1px solid #e4ecfa; color: #4b7bf5; display: inline-flex; align-items: center; justify-content: center;
  box-shadow: 0 3px 8px rgba(70, 100, 170, 0.08); flex: none; transition: all 0.15s;
}
.ftb-back:hover { background: #fff; color: var(--blue); transform: translateX(-1px); }
.ftb-title { font-size: 16.5px; font-weight: 700; color: #1e2a3b; letter-spacing: 0.2px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ftb-status {
  display: inline-flex; align-items: center; gap: 5px; height: 22px; padding: 0 9px; border-radius: 999px;
  font-size: 11.5px; font-weight: 600; white-space: nowrap; flex: none;
}
.ftb-status i { width: 6px; height: 6px; border-radius: 50%; background: currentColor; }
.ftb-status.blue { background: #eaf1ff; color: #2f6bff; }
.ftb-status.green { background: #e8f8ef; color: #159a5c; }
.ftb-status.orange { background: #fff4e6; color: #d98a24; }
.ftb-status.gray { background: #f1f4f9; color: #7d8aa0; }
.ftb-right { display: flex; align-items: center; gap: 10px; flex: none; }
.ftb-timer { display: inline-flex; align-items: center; gap: 6px; color: var(--blue); font-size: 15.5px; font-weight: 700; margin-right: 8px; letter-spacing: 0.4px; }
.ftb-pill { height: 36px; padding: 0 17px; border-radius: 999px; display: inline-flex; align-items: center; gap: 6px; font-size: 13.5px; font-weight: 500; white-space: nowrap; transition: all 0.15s; border: none; cursor: pointer; }
.ftb-pill:hover { transform: translateY(-1px); }
.ftb-pill.start { background: var(--pill-grad); color: #fff; font-weight: 600; box-shadow: 0 6px 16px rgba(64, 120, 255, 0.3); }
.ftb-pill.hangup { background: linear-gradient(135deg, #ff7a70, #f0564c); color: #fff; font-weight: 600; box-shadow: 0 6px 16px rgba(240, 86, 76, 0.28); }
.ftb-pill.hangup[disabled] { opacity: 0.65; cursor: not-allowed; }
.ftb-pill.white { background: #fff; color: #4c5d75; box-shadow: 0 3px 10px rgba(70, 96, 160, 0.08); border: 1px solid rgba(255, 255, 255, 0.9); }
.ftb-pill.white:hover { color: var(--blue); }
.ftb-pill.white.disabled { opacity: 0.5; cursor: not-allowed; }
.ftb-pill.white.disabled:hover { transform: none; color: #4c5d75; }
</style>
