<script setup lang="ts">
import { nextTick, ref } from 'vue'
import { ArrowUp, X } from 'lucide-vue-next'
import { api } from '@/api'

interface ChatMsg {
  role: 'user' | 'assistant'
  content: string
}

const open = ref(false)
const input = ref('')
const sending = ref(false)
const listEl = ref<HTMLElement | null>(null)
const messages = ref<ChatMsg[]>([
  {
    role: 'assistant',
    content: '你好，我是智能陪练助手，可以帮你解答平台使用问题：怎么建剧本 / 任务、怎么开始对练、怎么看报告、怎么上传知识文档、怎么更换播报音色等。',
  },
])
const quickQuestions = ['怎么创建任务？', '怎么上传话术文档？', '怎么更换播报音色？']

async function scrollBottom() {
  await nextTick()
  if (listEl.value) listEl.value.scrollTop = listEl.value.scrollHeight
}

async function send(text?: string) {
  const content = (text ?? input.value).trim()
  if (!content || sending.value) return
  input.value = ''
  const history = messages.value.slice(-8).map((m) => ({ role: m.role, content: m.content }))
  messages.value.push({ role: 'user', content })
  await scrollBottom()
  sending.value = true
  try {
    const res = await api.assistantChat(content, history)
    messages.value.push({ role: 'assistant', content: res.reply })
  } catch (e: any) {
    messages.value.push({ role: 'assistant', content: e.message || '助手暂时不可用，请稍后再试' })
  } finally {
    sending.value = false
    await scrollBottom()
  }
}

function onKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.shiftKey) {
    e.preventDefault()
    send()
  }
}
</script>

<template>
  <div class="ai-wrap">
    <transition name="pop">
      <div v-if="open" class="ai-panel">
        <div class="ai-pop-head">
          <div class="ai-head-left">
            <span class="ai-dot"></span>
            <span>智能助手</span>
          </div>
          <button class="icon-btn" title="收起" @click="open = false"><X :size="14" /></button>
        </div>
        <div ref="listEl" class="ai-messages">
          <div v-for="(m, i) in messages" :key="i" class="ai-msg" :class="m.role">
            <div class="ai-bubble">{{ m.content }}</div>
          </div>
          <div v-if="sending" class="ai-msg assistant">
            <div class="ai-bubble ai-typing"><i></i><i></i><i></i></div>
          </div>
        </div>
        <div v-if="messages.length <= 1" class="ai-quick">
          <button v-for="q in quickQuestions" :key="q" class="ai-q" @click="send(q)">{{ q }}</button>
        </div>
        <div class="ai-input-row">
          <input
            v-model="input"
            class="ai-input"
            placeholder="输入你的问题，按 Enter 发送"
            :disabled="sending"
            @keydown="onKeydown"
          />
          <button class="ai-send" :disabled="!input.trim() || sending" title="发送" @click="send()">
            <ArrowUp :size="15" />
          </button>
        </div>
      </div>
    </transition>
    <button class="ai-ball" title="智能助手" @click="open = !open">
      <svg width="26" height="26" viewBox="0 0 28 28" fill="none">
        <rect x="4" y="5" width="20" height="17" rx="7" fill="#0F42BC" />
        <circle cx="10.5" cy="13.5" r="2" fill="#5B8BF0" />
        <circle cx="17.5" cy="13.5" r="2" fill="#5B8BF0" />
        <path d="M11 18c1.8 1.3 4.2 1.3 6 0" stroke="#5B8BF0" stroke-width="1.6" stroke-linecap="round" />
        <path d="M14 3.2v2.2" stroke="#1657E9" stroke-width="2" stroke-linecap="round" />
      </svg>
    </button>
  </div>
</template>

<style scoped>
.ai-wrap { position: fixed; right: 26px; bottom: 24px; z-index: 80; display: flex; flex-direction: column; align-items: flex-end; gap: 10px; }
.ai-ball {
  width: 44px;
  height: 44px;
  border-radius: 50%;
  background: #fff;
  border: none;
  display: flex;
  align-items: center;
  justify-content: center;
  box-shadow: 0 8px 22px rgba(70, 100, 190, 0.24), 0 0 0 5px rgba(255, 255, 255, 0.55);
  transition: transform 0.15s;
  cursor: pointer;
}
.ai-ball:hover { transform: translateY(-2px); }
.ai-panel {
  width: 350px;
  max-width: calc(100vw - 40px);
  background: #fff;
  border-radius: 16px;
  box-shadow: 0 20px 56px rgba(30, 50, 110, 0.24);
  display: flex;
  flex-direction: column;
  overflow: hidden;
  border: 1px solid #FAF8F3;
}
.ai-pop-head {
  display: flex; justify-content: space-between; align-items: center; padding: 12px 14px;
  background: linear-gradient(135deg, #FAF8F3, #E9EFFF); font-weight: 700; color: var(--ink); font-size: 13.5px;
}
.ai-head-left { display: flex; align-items: center; gap: 8px; }
.ai-dot { width: 8px; height: 8px; border-radius: 50%; background: #0E8A76; box-shadow: 0 0 0 3px rgba(53, 194, 122, 0.16); }
.ai-messages {
  max-height: 320px; min-height: 140px; overflow-y: auto; padding: 12px 14px; display: flex; flex-direction: column; gap: 10px;
  background: #FAF8F3;
}
.ai-msg { display: flex; }
.ai-msg.user { justify-content: flex-end; }
.ai-bubble {
  max-width: 86%; padding: 8px 11px; border-radius: 11px; font-size: 12.5px; line-height: 1.7; white-space: pre-wrap;
  word-break: break-word; background: #fff; color: #2B2F36; border: 1px solid #E9EFFF;
}
.ai-msg.user .ai-bubble { background: linear-gradient(135deg, #1657E9, #1657E9); color: #fff; border: none; }
.ai-typing { display: inline-flex; gap: 4px; align-items: center; padding: 10px 12px; }
.ai-typing i { width: 5px; height: 5px; border-radius: 50%; background: #C7D8FB; animation: ai-blink 1.2s infinite ease-in-out; }
.ai-typing i:nth-child(2) { animation-delay: 0.15s; }
.ai-typing i:nth-child(3) { animation-delay: 0.3s; }
@keyframes ai-blink { 0%, 80%, 100% { opacity: 0.25; } 40% { opacity: 1; } }
.ai-quick { display: flex; flex-wrap: wrap; gap: 6px; padding: 0 14px 8px; background: #FAF8F3; }
.ai-q {
  border: 1px solid #E9EFFF; background: #fff; color: var(--blue); font-size: 11.5px; padding: 4px 9px;
  border-radius: 999px; cursor: pointer;
}
.ai-q:hover { background: #E9EFFF; }
.ai-input-row { display: flex; align-items: center; gap: 8px; padding: 10px 12px; border-top: 1px solid #FAF8F3; }
.ai-input {
  flex: 1; height: 34px; padding: 0 10px; border-radius: 9px; border: 1px solid #EFEADF; background: #FAF8F3;
  font-size: 12.5px; color: var(--ink); outline: none;
}
.ai-input:focus { border-color: #5B8BF0; background: #fff; }
.ai-send {
  width: 34px; height: 34px; border-radius: 9px; border: none; background: linear-gradient(135deg, #1657E9, #1657E9);
  color: #fff; display: inline-flex; align-items: center; justify-content: center; cursor: pointer; flex: none;
}
.ai-send:disabled { opacity: 0.45; cursor: not-allowed; }
.pop-enter-active, .pop-leave-active { transition: all 0.18s ease; }
.pop-enter-from, .pop-leave-to { opacity: 0; transform: translateY(8px) scale(0.98); }
</style>
