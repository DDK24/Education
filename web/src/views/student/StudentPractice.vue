<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  ArrowUp,
  AudioLines,
  Info,
  Mic,
  MicOff,
  Pause,
  PhoneOff,
  Play,
  ShieldAlert,
  Sparkles,
  Volume2,
  X,
} from 'lucide-vue-next'
import FocusTopBar from './components/FocusTopBar.vue'
import TrainingInfoModal from '@/components/TrainingInfoModal.vue'
import UserAvatar from '@/components/UserAvatar.vue'
import AiBall from '@/components/AiBall.vue'
import { api } from '@/api'
import type { DialogueScript, PracticeSession, RoleProfile, Task, Turn } from '@/api/types'
import { elapsedSeconds } from '@/utils/assets'
import { speakWithBrowser, stopBrowserSpeech } from '@/utils/speech'
import { toast } from '@/composables/feedback'

const route = useRoute()
const router = useRouter()
const sessionId = String(route.params.sessionId)

const detail = ref<{ session: PracticeSession; task: any; script: any; role: RoleProfile; progress: any; dialogue: DialogueScript } | null>(null)
const session = ref<PracticeSession | null>(null)
const turns = ref<Turn[]>([])
const progress = ref<{ completedTimes: number; requiredTimes: number; requirementStatus: string }>({
  completedTimes: 0,
  requiredTimes: 10,
  requirementStatus: '待完成',
})
const nowTick = ref(Date.now())
const input = ref('')
const sending = ref(false)
const suggestionHidden = ref(false)
const hangupLoading = ref(false)
const evaluating = ref(false)
const evalError = ref('')
const evalStage = ref(0)
const recording = ref(false)
const recognizing = ref(false)
const trainingOpen = ref(false)
const recSaving = ref(false)
let recUploaded = false
let mediaRecorder: MediaRecorder | null = null
let recStream: MediaStream | null = null
let recChunks: BlobPart[] = []
const speechOn = ref(true)
const speakingTurnId = ref<string | null>(null)
const streamingId = ref<string | null>(null)
const complianceMsg = ref('')
let audioEl: HTMLAudioElement | null = null
let audioUrl = ''
let speakSeq = 0
let ttsWarned = false
let recManualStop = true
let recHadError = false
let recBase = ''
const chatEl = ref<HTMLElement | null>(null)
const inputEl = ref<HTMLInputElement | null>(null)

let tickTimer: number | undefined
let evalTimer: number | undefined
let tipTimer: number | undefined
let recognition: any = null

const role = computed(() => detail.value?.role || null)
const task = computed<Task | null>(() => detail.value?.task || null)
const dialogue = computed(() => detail.value?.dialogue || null)
const isLive = computed(() => session.value?.status === 'live')
const isPaused = computed(() => session.value?.status === 'paused')
const isPassed = computed(() => progress.value.requirementStatus === '已通过')
const statusText = computed(() => {
  if (evaluating.value) return '评价中'
  if (hangupLoading.value) return '结束中'
  if (isPaused.value) return '已暂停'
  if (isLive.value) return '通话中'
  return '就绪'
})
const statusTone = computed<'blue' | 'green' | 'orange' | 'gray'>(() => {
  if (evaluating.value || hangupLoading.value || isPaused.value) return 'orange'
  if (isLive.value) return 'green'
  return 'blue'
})
const elapsed = computed(() => {
  nowTick.value
  return session.value ? elapsedSeconds(session.value) : 0
})
const stage = computed(() => {
  if (!session.value || !dialogue.value) return null
  const idx = Math.min(session.value.stageIndex, dialogue.value.stages.length - 1)
  return dialogue.value.stages[idx] || null
})
const stageTitle = computed(() => {
  if (!session.value || !dialogue.value) return ''
  if (session.value.stageIndex >= dialogue.value.stages.length) return '自由对话'
  return stage.value?.title || '对话中'
})
const allowEvaluation = computed(() => detail.value?.task?.allowEvaluation !== false)
const nodeHintEnabled = computed(() => detail.value?.task?.nodeHint !== false)
const speechHintEnabled = computed(() => detail.value?.task?.speechHint !== false)
const practiceMode = computed(() => detail.value?.task?.mode || session.value?.mode || 'realtime')
const isTextMode = computed(() => practiceMode.value === 'text')
const maxDurationMin = computed(() => Number(detail.value?.task?.maxDurationMin || 0))
const remaining = computed(() => {
  if (!maxDurationMin.value) return 0
  return Math.max(0, maxDurationMin.value * 60 - elapsed.value)
})
function fmtSec(sec: number) {
  const m = Math.floor(sec / 60)
  const s = Math.max(0, sec % 60)
  const p = (n: number) => String(n).padStart(2, '0')
  return `${p(m)}:${p(s)}`
}
watch(remaining, (v) => {
  if (maxDurationMin.value > 0 && v <= 0 && (isLive.value || isPaused.value) && !evaluating.value && !hangupLoading.value) {
    toast('已达到会话时长上限，正在结束练习并生成评价', 'info')
    void hangup()
  }
})
const inputPlaceholder = computed(() => {
  if (isPaused.value) return '练习已暂停'
  if (recording.value) return '正在聆听，请说话…'
  return isTextMode.value ? '请输入话术，按 Enter 发送' : '输入话术，按 Enter 发送（也可点击麦克风说话）'
})
const showSuggestion = computed(() => {
  return (
    speechHintEnabled.value &&
    !!stage.value?.suggestion &&
    isLive.value &&
    !isPaused.value &&
    !sending.value &&
    !suggestionHidden.value &&
    (session.value?.stageIndex || 0) < (dialogue.value?.stages.length || 0)
  )
})

const evalTips = [
  '正在整理完整对话上下文…',
  '正在评估各节点话术表现…',
  '正在计算能力雷达各维度得分…',
  '正在生成综合评价与改进建议…',
]

onMounted(async () => {
  try {
    const res = await api.getSession(sessionId)
    detail.value = res as any
    session.value = res.session
    turns.value = res.session.turns
    progress.value = res.progress
    tickTimer = window.setInterval(() => (nowTick.value = Date.now()), 250)
    await nextTick()
    scrollChat()
    if (res.session.status === 'ended') {
      toast('本次练习已结束', 'info')
      router.replace('/student/tasks')
      return
    }
    if (res.session.status === 'evaluating') {
      // 页面刷新 / 超时自动挂断后仍在评价中：直接进入「分析中」状态并轮询报告
      evaluating.value = true
      evalError.value = ''
      startEvalTips()
      pollEvaluation()
      return
    }
    // 进入对练后自动播报 AI 开场白（文本模式 / 已结束会话不播报；被浏览器拦截时静默，可点气泡重播）
    const live = res.session.status === 'live' || res.session.status === 'paused'
    const opening = [...(res.session.turns || [])].reverse().find((t: Turn) => t.speaker === 'ai')
    if (live && opening && !isTextMode.value) void speakTurn(opening)
    // 对练录音（P1）：非文本模式且会话进行中时开始录音，挂断时上传供数据中心回放
    if (res.session.status === 'live' && !isTextMode.value) void startRecording()
  } catch (e: any) {
    toast(e.message || '练习会话不存在或已过期', 'error')
    router.replace('/student/tasks')
  }
})

onUnmounted(() => {
  if (tickTimer) window.clearInterval(tickTimer)
  if (evalTimer) window.clearTimeout(evalTimer)
  if (tipTimer) window.clearInterval(tipTimer)
  try {
    recognition?.stop()
  } catch (e) {
    /* ignore */
  }
  stopSpeaking()
  void stopRecordingAndUpload(false)
})

/* ---------------- 对练录音（MediaRecorder） ---------------- */
async function startRecording() {
  if (isTextMode.value || recUploaded || mediaRecorder) return
  if (typeof MediaRecorder === 'undefined' || !navigator.mediaDevices?.getUserMedia) return
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
    recStream = stream
    recChunks = []
    const mr = new MediaRecorder(stream)
    mediaRecorder = mr
    mr.ondataavailable = (ev: BlobEvent) => {
      if (ev.data && ev.data.size > 0) recChunks.push(ev.data)
    }
    mr.start(1000)
  } catch (e) {
    // 用户拒绝麦克风或无录音设备时静默降级，不阻塞对练
  }
}

async function stopRecordingAndUpload(upload = true) {
  const mr = mediaRecorder
  mediaRecorder = null
  if (!mr) return
  await new Promise<void>((resolve) => {
    let settled = false
    const finish = () => {
      if (settled) return
      settled = true
      recStream?.getTracks().forEach((t) => t.stop())
      recStream = null
      const blob = new Blob(recChunks, { type: mr.mimeType || 'audio/webm' })
      recChunks = []
      if (upload && blob.size > 1024 && !recUploaded) {
        recUploaded = true
        recSaving.value = true
        api
          .uploadRecording(sessionId, blob)
          .catch(() => {
            recUploaded = false
          })
          .finally(() => {
            recSaving.value = false
          })
      }
      resolve()
    }
    mr.onstop = finish
    try {
      if (mr.state !== 'inactive') mr.stop()
      else finish()
    } catch (e) {
      finish()
    }
  })
}

async function scrollChat() {
  await nextTick()
  if (chatEl.value) chatEl.value.scrollTop = chatEl.value.scrollHeight
}

/* ---------------- 语音播报 / 打断 ---------------- */
function releaseAudio() {
  if (audioEl) {
    try {
      audioEl.pause()
    } catch (e) {
      /* ignore */
    }
    audioEl.onended = null
    audioEl.onerror = null
    audioEl = null
  }
  if (audioUrl) {
    URL.revokeObjectURL(audioUrl)
    audioUrl = ''
  }
}
function stopSpeaking() {
  speakSeq++
  releaseAudio()
  stopBrowserSpeech()
  speakingTurnId.value = null
}
function speakFallback(t: Turn, seq: number) {
  if (seq !== speakSeq) return
  if (!('speechSynthesis' in window)) {
    speakingTurnId.value = null
    if (!ttsWarned) {
      ttsWarned = true
      toast('当前浏览器不支持语音播报，可继续使用文字查看对话', 'info')
    }
    return
  }
  void speakWithBrowser(t.text, role.value?.gender || '', {
    onEnd: () => {
      if (seq === speakSeq && speakingTurnId.value === t.id) speakingTurnId.value = null
    },
    onError: () => {
      if (seq === speakSeq && speakingTurnId.value === t.id) speakingTurnId.value = null
    },
  })
}
/** 播报一条 AI 回复：优先服务端神经网络语音（MP3），失败回落到浏览器语音 */
async function speakTurn(t: Turn) {
  if (isTextMode.value || !speechOn.value || !role.value) return
  stopSpeaking()
  const seq = speakSeq
  speakingTurnId.value = t.id
  try {
    const blob = await api.synthesizeSpeech(t.text, role.value.gender || '')
    if (seq !== speakSeq || speakingTurnId.value !== t.id) return
    releaseAudio()
    audioUrl = URL.createObjectURL(blob)
    const audio = new Audio(audioUrl)
    audioEl = audio
    audio.onended = () => {
      if (speakSeq === seq) {
        speakingTurnId.value = null
        releaseAudio()
      }
    }
    audio.onerror = () => {
      if (seq !== speakSeq) return
      releaseAudio()
      speakFallback(t, seq)
    }
    await audio.play()
  } catch (e) {
    // 服务端语音不可用（网络 / 合成失败 / 离线）→ 浏览器语音兜底
    if (seq !== speakSeq || speakingTurnId.value !== t.id) return
    speakFallback(t, seq)
  }
}
async function interruptSpeech() {
  const targetId = speakingTurnId.value
  if (!targetId) return
  stopSpeaking()
  const target = turns.value.find((t) => t.id === targetId)
  if (target) target.interrupted = true
  try {
    if (session.value) await api.interruptSession(session.value.id)
  } catch (e) {
    /* ignore */
  }
  toast('已打断 AI 播报，请继续发言', 'info', 1600)
}
function onBubbleVoice(t: Turn) {
  if (speakingTurnId.value === t.id) {
    void interruptSpeech()
  } else {
    void speakTurn(t)
  }
}

/* ---------------- 发送对话（SSE 流式，失败回落同步接口） ---------------- */
function handleSendError(e: any, tempId: string, aiTempId: string, content: string) {
  turns.value = turns.value.filter((t) => t.id !== tempId && t.id !== aiTempId)
  suggestionHidden.value = false
  const msg = e?.message || '发送失败，请重试'
  if (/合规|红线/.test(msg)) {
    complianceMsg.value = msg
    input.value = content
  } else {
    toast(msg, 'error')
  }
}

async function send(text?: string) {
  const content = (text ?? input.value).trim()
  if (!content || sending.value || !session.value || !isLive.value || isPaused.value) return
  stopRecognition()
  if (speakingTurnId.value) stopSpeaking()
  const tempId = `tmp-${Date.now()}`
  const aiTempId = `tmp-ai-${Date.now()}`
  const temp: Turn = { id: tempId, speaker: 'student', text: content, at: Date.now() }
  const aiTemp: Turn = { id: aiTempId, speaker: 'ai', text: '', at: Date.now() }
  turns.value.push(temp, aiTemp)
  input.value = ''
  complianceMsg.value = ''
  sending.value = true
  streamingId.value = aiTempId
  suggestionHidden.value = true
  await scrollChat()
  try {
    const res = await api.streamTurn(session.value.id, content, (delta) => {
      const target = turns.value.find((t) => t.id === aiTempId)
      if (target) {
        target.text += delta
        void scrollChat()
      }
    })
    session.value = res.session
    turns.value = res.session.turns
    suggestionHidden.value = false
    void speakTurn(res.reply)
  } catch (e: any) {
    const status = Number(e?.status || 0)
    if (!status || status >= 500) {
      // 流式不可用（网络中断 / 服务异常）时回落到同步接口，保证不丢消息
      try {
        const res = await api.sendTurn(session.value.id, content)
        session.value = res.session
        turns.value = res.session.turns
        suggestionHidden.value = false
        void speakTurn(res.reply)
      } catch (e2: any) {
        handleSendError(e2, tempId, aiTempId, content)
      }
    } else {
      handleSendError(e, tempId, aiTempId, content)
    }
  } finally {
    sending.value = false
    streamingId.value = null
    await scrollChat()
  }
}
function onInputKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.ctrlKey && !e.metaKey && !e.shiftKey) {
    e.preventDefault()
    send()
  }
}

/* ---------------- 语音识别（浏览器 Web Speech API） ---------------- */
function stopRecognition() {
  recManualStop = true
  try {
    recognition?.stop()
  } catch (e) {
    /* ignore */
  }
  recognition = null
  recording.value = false
  recognizing.value = false
}
function startListening() {
  const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition
  if (!SR) {
    toast('当前浏览器不支持语音识别，请直接输入文字（推荐使用 Chrome / Edge）', 'info')
    inputEl.value?.focus()
    return
  }
  try {
    recognition = new SR()
    recognition.lang = 'zh-CN'
    recognition.interimResults = true
    // 实时语音：连续识别（静音后自动续听）；一句话语音：说完一句自动发送；文本模式无麦克风入口
    recognition.continuous = practiceMode.value === 'realtime'
    recognition.onstart = () => {
      recognizing.value = true
      recording.value = true
    }
    recognition.onresult = (ev: any) => {
      let text = ''
      for (let i = 0; i < ev.results.length; i++) text += ev.results[i][0].transcript
      input.value = (recBase ? `${recBase} ` : '') + text.trim()
    }
    recognition.onerror = (ev: any) => {
      if (ev.error === 'not-allowed') {
        recHadError = true
        toast('请允许浏览器使用麦克风', 'error')
      } else if (ev.error !== 'no-speech' && ev.error !== 'aborted') {
        recHadError = true
        toast('语音识别失败，请重试或使用文字输入', 'error')
      }
    }
    recognition.onend = () => {
      recognizing.value = false
      recording.value = false
      if (recManualStop || recHadError) {
        inputEl.value?.focus()
        return
      }
      if (!isLive.value || isPaused.value) return
      if (practiceMode.value === 'sentence') {
        // 一句话语音：说完一句自动发送
        if (input.value.trim()) void send()
      } else if (practiceMode.value === 'realtime') {
        // 实时语音：浏览器因静音自动结束后继续聆听
        recBase = input.value.trim()
        window.setTimeout(() => {
          if (!recManualStop && isLive.value && !isPaused.value && !sending.value) startListening()
        }, 180)
      }
    }
    recognition.start()
  } catch (e) {
    stopRecognition()
    toast('语音识别启动失败，请使用文字输入', 'info')
  }
}
function toggleMic() {
  if (recording.value || recognizing.value) {
    // 手动停止：结束本次聆听，已识别到内容则直接发送
    recManualStop = true
    try {
      recognition?.stop()
    } catch (e) {
      /* ignore */
    }
    recognition = null
    recording.value = false
    recognizing.value = false
    if (isLive.value && !isPaused.value && input.value.trim()) void send()
    return
  }
  if (!isLive.value || isPaused.value || sending.value) return
  recManualStop = false
  recHadError = false
  recBase = input.value.trim()
  startListening()
}

/* ---------------- 暂停 / 挂断 / 评价 ---------------- */
async function togglePause() {
  if (!session.value || sending.value || evaluating.value) return
  try {
    if (session.value.status === 'live') {
      stopRecognition()
      if (speakingTurnId.value) stopSpeaking()
      const s = await api.pauseSession(session.value.id)
      session.value = s
    } else if (session.value.status === 'paused') {
      const s = await api.resumeSession(session.value.id)
      session.value = s
    }
  } catch (e: any) {
    toast(e.message || '操作失败', 'error')
  }
}
function startEvalTips() {
  evalStage.value = 0
  if (tipTimer) window.clearInterval(tipTimer)
  tipTimer = window.setInterval(() => (evalStage.value = (evalStage.value + 1) % evalTips.length), 900)
}
async function pollEvaluation() {
  try {
    const res = await api.getEvaluation(sessionId)
    if (res.status === 'done') {
      if (evalTimer) window.clearTimeout(evalTimer)
      if (tipTimer) window.clearInterval(tipTimer)
      router.replace(`/student/report/${sessionId}`)
      return
    }
    evalTimer = window.setTimeout(pollEvaluation, 650)
  } catch (e: any) {
    evalError.value = e.message || '评价生成失败，请重试'
  }
}
async function hangup() {
  if (!session.value || evaluating.value || hangupLoading.value) return
  if (!isLive.value && !isPaused.value) return
  hangupLoading.value = true
  stopRecognition()
  stopSpeaking()
  void stopRecordingAndUpload(true)
  try {
    const res = await api.hangup(session.value.id)
    if (res.status === 'ended') {
      // 任务未开启评价：挂断即完成，直接返回任务列表
      if (session.value) session.value.status = 'ended'
      toast('本次练习已完成（该任务未开启评价）', 'success')
      router.replace('/student/tasks')
      return
    }
    if (session.value) session.value.status = 'evaluating'
    evaluating.value = true
    evalError.value = ''
    startEvalTips()
    pollEvaluation()
  } catch (e: any) {
    toast(e.message || '挂断失败，请重试', 'error')
  } finally {
    hangupLoading.value = false
  }
}
function retryEval() {
  evalError.value = ''
  startEvalTips()
  pollEvaluation()
}
function onBack() {
  router.push('/student/tasks')
}
</script>

<template>
  <div class="focus-page app-bg">
    <FocusTopBar
      mode="call"
      :title="detail?.task.name || '实时语音对练'"
      :elapsed="elapsed"
      :hangup-disabled="hangupLoading || evaluating"
      :status-text="statusText"
      :status-tone="statusTone"
      @back="onBack"
      @hangup="hangup"
      @training="trainingOpen = true"
    />

    <div v-if="detail && role && session" class="pr-grid">
      <!-- 客户画像 -->
      <section class="card role-panel">
        <div class="avatar-wrap">
          <UserAvatar :avatar-key="role.avatar" :size="148" />
        </div>
        <h2 class="role-name">{{ role.name }}</h2>
        <div class="role-gender">性别：{{ role.gender }}</div>
        <div class="role-divider"></div>
        <div class="desc-label">客户描述</div>
        <p class="desc-text">{{ role.desc || '暂无客户描述' }}</p>
      </section>

      <!-- 对话区 -->
      <section class="card chat-card">
        <div v-if="nodeHintEnabled" class="stage-bar">
          <Volume2 :size="15" />
          <span>{{ stageTitle }}</span>
        </div>
        <div v-if="isPaused" class="paused-bar">练习已暂停，点击底部「继续」恢复对话</div>

        <div ref="chatEl" class="chat-body">
          <template v-for="t in turns" :key="t.id">
            <div v-if="t.speaker === 'ai'" class="msg ai">
              <UserAvatar :avatar-key="role.avatar" :size="34" />
              <div class="bubble ai-bubble" :class="{ speaking: speakingTurnId === t.id }">
                <button
                  v-if="!isTextMode && t.text"
                  class="voice-btn"
                  :class="{ on: speakingTurnId === t.id }"
                  :title="speakingTurnId === t.id ? '点击打断 AI 播报' : '播放语音'"
                  @click="onBubbleVoice(t)"
                >
                  <Volume2 :size="14" />
                </button>
                <span v-if="t.text" class="msg-text">{{ t.text }}</span>
                <span v-else class="typing-dots"><i></i><i></i><i></i></span>
                <span v-if="t.interrupted" class="interrupted-tag">已打断</span>
              </div>
            </div>
            <div v-else class="msg me">
              <div class="bubble me-bubble">
                <span class="msg-text">{{ t.text }}</span>
                <AudioLines :size="15" class="me-wave" />
              </div>
              <span class="me-avatar">我</span>
            </div>
          </template>

          <!-- 话术建议 -->
          <div v-if="showSuggestion && stage" class="suggest-wrap">
            <div class="suggest-card">
              <div class="sg-head">
                <span class="sg-tag"><Sparkles :size="11" /> 您可以说</span>
                <button class="sg-send" @click="send(stage.suggestion)">点击发送</button>
                <button class="sg-close" title="收起建议" @click="suggestionHidden = true"><X :size="13" /></button>
              </div>
              <p class="sg-text" @click="send(stage.suggestion)">{{ stage.suggestion }}</p>
            </div>
          </div>

          <div v-if="sending && !streamingId" class="msg ai">
            <UserAvatar :avatar-key="role.avatar" :size="34" />
            <div class="bubble ai-bubble typing">
              <span class="typing-dots"><i></i><i></i><i></i></span>
            </div>
          </div>
        </div>

        <div v-if="complianceMsg" class="compliance-bar">
          <ShieldAlert :size="14" />
          <span>{{ complianceMsg }}</span>
        </div>

        <!-- 输入区（文字兜底 / 语音识别） -->
        <div class="talk-bar">
          <button v-if="!isTextMode" class="mic-btn" :class="{ rec: recording }" :title="recording ? '停止录音' : '语音输入'" @click="toggleMic">
            <MicOff v-if="recording" :size="15" />
            <Mic v-else :size="15" />
          </button>
          <input
            ref="inputEl"
            v-model="input"
            class="talk-input"
            :disabled="isPaused || !isLive || sending"
            :placeholder="inputPlaceholder"
            @input="complianceMsg = ''"
            @keydown="onInputKeydown"
          />
          <button class="talk-send" :disabled="!input.trim() || sending || isPaused || !isLive" title="发送" @click="send()">
            <ArrowUp :size="16" :stroke-width="2.4" />
          </button>
        </div>

        <div class="wave-wrap">
          <svg viewBox="0 0 640 16" preserveAspectRatio="none" width="100%" height="16">
            <defs>
              <linearGradient id="wv1" x1="0" x2="1">
                <stop offset="0" stop-color="#8aa0ff" />
                <stop offset="0.5" stop-color="#8f7cf5" />
                <stop offset="1" stop-color="#7fc4ff" />
              </linearGradient>
            </defs>
            <path
              d="M0 8 C 30 2, 60 14, 95 8 S 160 2, 195 8 S 260 14, 295 8 S 360 2, 395 8 S 460 14, 495 8 S 560 2, 595 8 S 625 11, 640 8"
              fill="none" stroke="url(#wv1)" stroke-width="1.6" stroke-linecap="round" opacity="0.85"
            />
            <path
              d="M0 10 C 40 6, 70 12, 110 9 S 180 5, 220 9 S 290 12, 330 9 S 400 5, 440 9 S 510 13, 550 9 S 610 5, 640 9"
              fill="none" stroke="#b9c8ff" stroke-width="1.1" stroke-linecap="round" opacity="0.55"
            />
          </svg>
        </div>

        <div class="call-controls">
          <button class="ctrl-btn" :disabled="hangupLoading || evaluating" @click="hangup"><PhoneOff :size="15" /> 挂断</button>
          <button class="ctrl-btn" @click="togglePause">
            <component :is="isPaused ? Play : Pause" :size="15" /> {{ isPaused ? '继续' : '暂停' }}
          </button>
        </div>
      </section>

      <!-- 要求 -->
      <aside class="card req-panel">
        <div class="req-head">
          <div class="req-title">
            <b>要求</b>
            <span class="tag" :class="isPassed ? 'green' : 'blue'">{{ isPassed ? '已通过' : '待完成' }}</span>
          </div>
          <button class="link plain" @click="trainingOpen = true"><Info :size="13" /> 培训信息</button>
        </div>
        <div class="req-box">
          <div class="req-num"><b class="num">{{ progress.completedTimes }}</b> / {{ progress.requiredTimes }} 次</div>
          <div class="req-sub">练习次数</div>
        </div>
        <div class="req-tip">挂断后将由大模型自动完成评价，并累计本次练习次数</div>
        <div v-if="maxDurationMin > 0" class="limit-box" :class="{ warn: remaining <= 60 }">
          <span class="limit-label">会话时长上限</span>
          <b class="limit-val">{{ maxDurationMin }} 分钟 · 剩余 {{ fmtSec(remaining) }}</b>
        </div>
      </aside>
    </div>

    <div v-else class="pr-loading"><span class="spinner" /> 正在接入语音对练…</div>

    <AiBall />

    <TrainingInfoModal
      v-model="trainingOpen"
      :task="task"
      :progress="progress"
      :roles="role ? [role] : []"
    />

    <!-- 评价分析中遮罩 -->
    <transition name="fade">
      <div v-if="evaluating" class="eval-mask">
        <div class="eval-card">
          <div class="eval-ring"><span class="spinner big"></span></div>
          <h2>大模型正在对这次练习进行分析和评价</h2>
          <p class="eval-tip">{{ evalError || evalTips[evalStage % evalTips.length] }}</p>
          <button v-if="evalError" class="pill-btn eval-retry" @click="retryEval">重新生成</button>
          <div class="eval-foot">正在生成对话总评、话术评价与能力雷达，请稍候…</div>
        </div>
      </div>
    </transition>
  </div>
</template>

<style scoped>
.focus-page { min-height: 100vh; display: flex; flex-direction: column; }
.pr-grid {
  flex: 1; display: grid; grid-template-columns: 356px minmax(0, 1fr) 296px; gap: 16px;
  padding: 4px 22px 20px; min-height: 0;
}
.role-panel, .chat-card, .req-panel { height: calc(100vh - 88px); min-height: 640px; }
.role-panel { padding: 34px 26px 26px; display: flex; flex-direction: column; align-items: center; }
.avatar-wrap {
  width: 166px; height: 166px; border-radius: 50%; display: flex; align-items: center; justify-content: center;
  background: conic-gradient(from 200deg, #d9e6ff, #eef3ff, #e4dcff, #d9e6ff); padding: 5px;
  box-shadow: 0 12px 30px rgba(86, 120, 210, 0.16);
}
.avatar-wrap :deep(.avatar) { border: 3px solid #fff; }
.role-name { margin-top: 18px; font-size: 26px; font-weight: 700; color: #1d2a3d; letter-spacing: 0.5px; }
.role-gender { margin-top: 10px; font-size: 14px; color: #6c7b91; }
.role-divider { width: 100%; height: 1px; background: #edf1f8; margin: 22px 0 18px; }
.desc-label { width: 100%; font-size: 13px; color: #8c99ad; margin-bottom: 10px; }
.desc-text { width: 100%; font-size: 14.5px; line-height: 1.85; color: #3d4d65; }

/* 对话卡 */
.chat-card { display: flex; flex-direction: column; overflow: hidden; padding: 0; }
.stage-bar {
  margin: 14px 16px 0; height: 40px; flex: none; border-radius: 8px; color: #fff; font-size: 14.5px; font-weight: 600;
  display: flex; align-items: center; gap: 8px; padding: 0 14px;
  background: linear-gradient(95deg, #6f8bff 0%, #8a7cf5 55%, #a383f6 100%);
  box-shadow: 0 6px 16px rgba(124, 116, 240, 0.24);
}
.paused-bar { margin: 8px 16px 0; background: #fff6e6; color: #c68a24; border-radius: 7px; font-size: 12.5px; padding: 6px 10px; text-align: center; flex: none; }
.chat-body { flex: 1; overflow-y: auto; padding: 16px 22px 8px; }
.msg { display: flex; align-items: flex-start; gap: 8px; margin-bottom: 14px; }
.msg.me { justify-content: flex-end; align-items: center; }
.bubble { border-radius: 12px; padding: 9px 12px; font-size: 13.5px; line-height: 1.72; max-width: 86%; word-break: break-word; }
.ai-bubble {
  display: flex; align-items: flex-start; gap: 8px; background: #f4f7fc; border: 1px solid #eef2fa;
  color: #2c3b52; box-shadow: 0 2px 6px rgba(70, 96, 160, 0.04);
}
.ai-bubble.speaking { border-color: #bdd3ff; background: #f2f7ff; box-shadow: 0 0 0 3px rgba(47, 107, 255, 0.08); }
.ai-bubble.interrupted { opacity: 0.85; }
.voice-btn {
  width: 22px; height: 22px; border-radius: 50%; flex: none; display: inline-flex; align-items: center; justify-content: center;
  color: #4b7ff0; background: transparent; margin-top: 1px; transition: all 0.15s;
}
.voice-btn:hover { background: #e3edff; }
.voice-btn.on { background: #2f6bff; color: #fff; animation: pulse 1.2s infinite; }
.msg-text { white-space: pre-wrap; }
.interrupted-tag { flex: none; font-size: 10.5px; color: #9aa6b8; background: #eef2f8; border-radius: 4px; padding: 1px 5px; margin-left: 2px; }
.me-bubble {
  display: flex; align-items: center; gap: 8px; color: #2e4268;
  background: linear-gradient(120deg, #edf2ff, #e7eeff); border: 1px solid #e4ecff;
}
.me-wave { color: #3f79f0; flex: none; }
.me-avatar {
  width: 34px; height: 34px; border-radius: 50%; background: linear-gradient(140deg, #5b96ff, #2f6bff); color: #fff;
  font-size: 14px; font-weight: 600; display: inline-flex; align-items: center; justify-content: center; flex: none;
  box-shadow: 0 4px 10px rgba(47, 107, 255, 0.24);
}
.ai-bubble.typing { padding: 12px 14px; }

.suggest-wrap { margin: 2px 0 12px 42px; }
.suggest-card {
  max-width: 540px; border-radius: 12px; padding: 10px 13px 12px;
  background: linear-gradient(120deg, #eef1ff 0%, #f4f0ff 100%); border: 1px solid #e5dffb;
  box-shadow: 0 6px 18px rgba(110, 100, 220, 0.08);
}
.sg-head { display: flex; align-items: center; margin-bottom: 4px; }
.sg-tag { display: inline-flex; align-items: center; gap: 4px; font-size: 12px; font-weight: 700; color: #6a5cd8; }
.sg-send { margin-left: auto; font-size: 11.5px; color: #7c70d8; padding: 2px 6px; border-radius: 5px; }
.sg-send:hover { background: #e4dfff; color: #5748c9; }
.sg-close { margin-left: 4px; width: 20px; height: 20px; border-radius: 50%; color: #9b93c9; display: inline-flex; align-items: center; justify-content: center; }
.sg-close:hover { background: #e6e1fa; color: #6558bb; }
.sg-text { font-size: 13px; line-height: 1.75; color: #6158bd; cursor: pointer; }
.sg-text:hover { color: #4d42b3; }

.compliance-bar {
  margin: 8px 16px 0; flex: none; display: flex; align-items: flex-start; gap: 7px; padding: 8px 12px;
  background: #fff2ef; border: 1px solid #ffd9d1; border-radius: 9px; color: #c84532; font-size: 12.5px; line-height: 1.6;
}
.compliance-bar svg { flex: none; margin-top: 1px; }
.talk-bar {
  margin: 6px 16px 0; flex: none; display: flex; align-items: center; gap: 8px; padding: 5px 8px 5px 6px;
  background: #f7f9fd; border: 1px solid #edf1f9; border-radius: 999px;
}
.talk-bar:focus-within { border-color: var(--blue-line); background: #fff; }
.mic-btn {
  width: 32px; height: 32px; border-radius: 50%; background: #eaf1ff; color: #2f6bff; display: inline-flex; align-items: center; justify-content: center; flex: none;
}
.mic-btn.rec { background: #ffe9e9; color: #f25555; animation: pulse 1.1s infinite; }
.talk-input { flex: 1; border: none; outline: none; background: transparent; font-size: 13px; height: 30px; min-width: 0; color: #2c3d55; }
.talk-input::placeholder { color: #a9b5c6; font-size: 12.5px; }
.talk-input:disabled { color: #a9b5c6; }
.talk-send {
  width: 32px; height: 32px; border-radius: 50%; background: var(--pill-grad); color: #fff; display: inline-flex; align-items: center; justify-content: center; flex: none;
  box-shadow: 0 4px 12px rgba(47, 107, 255, 0.28);
}
.talk-send[disabled] { opacity: 0.35; box-shadow: none; cursor: not-allowed; }
.wave-wrap { padding: 4px 18px 0; height: 18px; flex: none; }
.call-controls { flex: none; display: flex; justify-content: center; gap: 14px; padding: 8px 0 14px; }
.ctrl-btn {
  height: 40px; min-width: 136px; padding: 0 22px; border-radius: 999px; background: #fff; border: 1px solid #e7eef8;
  color: #3b4d65; font-size: 14px; font-weight: 500; display: inline-flex; align-items: center; justify-content: center; gap: 6px;
  box-shadow: 0 4px 12px rgba(70, 96, 160, 0.08); transition: all 0.15s;
}
.ctrl-btn:hover { color: var(--blue); border-color: var(--blue-line); }
.ctrl-btn[disabled] { opacity: 0.6; }

/* 要求 */
.req-panel { padding: 18px 18px 20px; }
.req-head { display: flex; align-items: center; justify-content: space-between; }
.req-title { display: flex; align-items: center; gap: 8px; }
.req-title b { font-size: 16px; font-weight: 700; color: #1f2c3f; }
.req-head .link { font-size: 12px; }
.req-box {
  margin-top: 14px; border-radius: 10px; background: linear-gradient(180deg, #f8f9fd, #f4f6fb);
  border: 1px solid #f0f3f9; padding: 20px 16px; text-align: center;
}
.req-num { font-size: 16px; color: #5e6e86; }
.req-num b { font-size: 25px; font-weight: 700; color: #26364d; }
.req-sub { margin-top: 6px; font-size: 12px; color: #909db0; }
.req-tip { margin-top: 14px; font-size: 12px; color: #9aa7ba; line-height: 1.65; padding: 0 2px; }
.limit-box {
  margin-top: 14px; padding: 11px 13px; border-radius: 10px; background: #f5f9ff; border: 1px solid #e4eefc;
  display: flex; flex-direction: column; gap: 4px;
}
.limit-box.warn { background: #fff6f4; border-color: #ffdcd4; }
.limit-label { font-size: 11.5px; color: #8797ae; }
.limit-val { font-size: 13px; font-weight: 700; color: #3570f0; }
.limit-box.warn .limit-val { color: #d8533c; }
.pr-loading { flex: 1; display: flex; align-items: center; justify-content: center; gap: 8px; color: #7c8aa0; font-size: 13px; }

/* 评价遮罩 */
.eval-mask {
  position: fixed; inset: 0; z-index: 1200; display: flex; align-items: center; justify-content: center;
  background: rgba(243, 246, 255, 0.93); backdrop-filter: blur(6px);
}
.eval-card { text-align: center; padding: 30px 40px; max-width: 560px; }
.eval-ring {
  width: 78px; height: 78px; border-radius: 50%; margin: 0 auto; background: #fff; display: flex; align-items: center; justify-content: center;
  box-shadow: 0 14px 40px rgba(70, 110, 220, 0.18);
}
.eval-card .spinner.big { width: 40px; height: 40px; border-width: 3.5px; border-color: rgba(47, 107, 255, 0.18); border-top-color: var(--blue); }
.eval-card h2 { margin-top: 22px; font-size: 19px; font-weight: 700; color: #1f2d44; }
.eval-tip { margin-top: 10px; font-size: 13.5px; color: #5a79d6; min-height: 22px; }
.eval-retry { margin-top: 12px; height: 34px; min-width: 110px; font-size: 13px; }
.eval-foot { margin-top: 18px; font-size: 12px; color: #98a4b8; }

@keyframes pulse { 0%, 100% { box-shadow: 0 0 0 0 rgba(242, 85, 85, 0.35); } 50% { box-shadow: 0 0 0 5px rgba(242, 85, 85, 0); } }
</style>
