<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  ArrowUp,
  AudioLines,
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
import Modal from '@/components/Modal.vue'
import AiBall from '@/components/AiBall.vue'
import { api } from '@/api'
import type { DialogueScript, PracticeSession, RoleProfile, Task, Turn } from '@/api/types'
import { elapsedSeconds } from '@/utils/assets'
import { speakWithBrowser, stopBrowserSpeech } from '@/utils/speech'
import { toast } from '@/composables/feedback'
import { isInsecureHttp, httpsUrlForCurrentPage } from '@/composables/useSpeechInput'
import { useStreamingSpeech } from '@/composables/useStreamingSpeech'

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
const SUGGESTION_KEY = 'xd_suggestion_hidden'
const suggestionHidden = ref((() => {
  try {
    return localStorage.getItem(SUGGESTION_KEY) === '1'
  } catch {
    return false
  }
})())
function toggleSuggestion(next?: boolean) {
  suggestionHidden.value = typeof next === 'boolean' ? next : !suggestionHidden.value
  try {
    localStorage.setItem(SUGGESTION_KEY, suggestionHidden.value ? '1' : '0')
  } catch {
    /* ignore */
  }
}
const hangupLoading = ref(false)
const evaluating = ref(false)
const evalError = ref('')
const evalStage = ref(0)
const trainingOpen = ref(false)
const restOpen = ref(false)
const hangupConfirmOpen = ref(false)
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
let recBase = ''
let pendingVoiceUrl = ''
const callMode = ref(false)
let voicePlayback: HTMLAudioElement | null = null
const chatEl = ref<HTMLElement | null>(null)
const inputEl = ref<HTMLInputElement | null>(null)
const playingVoiceId = ref('')

// 语音输入：MediaRecorder 录音 → 后端方舟语音转文字
const streamSpeech = useStreamingSpeech({
  onPartial: (text) => {
    if (!recording.value && !streamSpeech.transcribing.value) return
    input.value = (recBase ? `${recBase} ` : '') + text
  },
  onSegment: (text, audioUrl) => {
    // 说完后 2 秒无语音，服务端 VAD 自动结句：直接发送当前文字 + 原始录音
    if (!recording.value || sending.value) return
    const finalText = (text || '').trim()
    if (!finalText) return
    streamSpeech.cancel()
    pendingVoiceUrl = audioUrl || ''
    input.value = (recBase ? recBase + ' ' : '') + finalText
    if (isLive.value && !isPaused.value) void send()
  },
  onError: (msg) => {
    toast(msg, 'error')
  },
})
const recording = streamSpeech.recording
const insecureHttp = isInsecureHttp()
const recognizing = streamSpeech.transcribing

function resumeCallMic() {
  if (callMode.value && recording.value && isLive.value && !isPaused.value) streamSpeech.resumeSending()
}

let tickTimer: number | undefined
let evalTimer: number | undefined
let tipTimer: number | undefined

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
  if (isLive.value) return '实时语音对练中'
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
  const idx = session.value.stageIndex || 0
  if (idx < 0 || idx >= dialogue.value.stages.length) return null
  return dialogue.value.stages[idx] || null
})
const stageNo = computed(() => {
  if (!session.value || !dialogue.value) return 0
  return Math.min(session.value.stageIndex + 1, dialogue.value.stages.length)
})
const stageTotal = computed(() => dialogue.value?.stages.length || 0)
const roleInitial = computed(() => (role.value?.name || '客').slice(0, 1))
const roleAge = computed(() => {
  const m = (role.value?.desc || '').match(/(\d{1,2}\s*岁)/)
  return m ? m[1] : ''
})
const primaryTags = computed(() => [role.value?.gender, roleAge.value, role.value?.group].filter(Boolean) as string[])
const secondaryTags = computed(() => (role.value?.tags || []).slice(0, 2))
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
  if (recognizing.value) return '正在转文字…'
  if (recording.value) return '正在聆听，请说话…'
  return isTextMode.value ? '请输入话术，按 Enter 发送' : '输入话术，按 Enter 发送（也可点击麦克风说话）'
})
const liveSuggestion = ref('')
const suggestionLoading = ref(false)
let suggestionSeq = 0
const showSuggestion = computed(() => {
  return (
    (!!liveSuggestion.value || suggestionLoading.value) &&
    isLive.value &&
    !isPaused.value &&
    !sending.value &&
    !suggestionHidden.value
  )
})

async function loadSuggestion() {
  const sid = session.value?.id
  const seq = ++suggestionSeq
  if (!sid || !isLive.value || isPaused.value || !stage.value || suggestionHidden.value) {
    liveSuggestion.value = ''
    suggestionLoading.value = false
    return
  }
  suggestionLoading.value = true
  try {
    const res = await api.getSuggestion(sid)
    if (seq !== suggestionSeq) return
    liveSuggestion.value = (res.suggestion || '').trim()
  } catch {
    if (seq === suggestionSeq) liveSuggestion.value = String(stage.value?.suggestion || '').trim()
  } finally {
    if (seq === suggestionSeq) suggestionLoading.value = false
  }
}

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
    void loadSuggestion()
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
  stopRecognition()
  stopSpeaking()
  stopVoicePlayback()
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
  if (voicePlayback || playingVoiceId.value) stopVoicePlayback()
  if (!('speechSynthesis' in window)) {
    speakingTurnId.value = null
    resumeCallMic()
    if (!ttsWarned) {
      ttsWarned = true
      toast('当前浏览器不支持语音播报，可继续使用文字查看对话', 'info')
    }
    return
  }
  void speakWithBrowser(t.text, role.value?.gender || '', {
    onEnd: () => {
      if (seq === speakSeq && speakingTurnId.value === t.id) speakingTurnId.value = null
      resumeCallMic()
    },
    onError: () => {
      if (seq === speakSeq && speakingTurnId.value === t.id) speakingTurnId.value = null
      resumeCallMic()
    },
  })
}
/** 播报一条 AI 回复：优先服务端神经网络语音（MP3），失败回落到浏览器语音 */
async function speakTurn(t: Turn) {
  if (isTextMode.value || !speechOn.value || !role.value) {
    resumeCallMic()
    return
  }
  // 全局同时只允许播放一个音频：AI 开始播报前先停掉学员原声回放
  if (voicePlayback || playingVoiceId.value) stopVoicePlayback()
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
        resumeCallMic()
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
let tmpSeq = 0
/**
 * 合并服务端返回的对话记录：以服务端持久化的 turns 为准，同时保留本地尚未被服务端回传的消息，
 * 避免因单次响应缺少最新一条消息导致已有对话（如第二条 AI 回复）被整体覆盖而“消失”。
 */
function applyServerTurns(incoming: Turn[] | undefined, tempId?: string, aiTempId?: string) {
  if (!Array.isArray(incoming)) return
  const existing = turns.value
  const seen = new Set(incoming.map((t) => t.id))
  const merged: Turn[] = [...incoming]
  for (const t of existing) {
    if (t.id === tempId || t.id === aiTempId) continue
    if (seen.has(t.id)) continue
    // 本地已有但服务端未返回的消息：若为真实已返回记录则保留，避免丢失
    if (!String(t.id).startsWith('tmp-')) {
      merged.push(t)
      seen.add(t.id)
    }
  }
  // 若服务端返回缺少本轮刚生成的 AI 回复，则保留本地流式内容
  const localAi = existing.find((t) => t.id === aiTempId)
  const incomingHasAi = incoming.some((t) => t.speaker === 'ai' && (t.id === aiTempId || (localAi?.text && t.text === localAi.text)))
  if (localAi && localAi.text && !incomingHasAi) {
    merged.push({ ...localAi })
  }
  turns.value = merged
  void scrollChat()
}

function handleSendError(e: any, tempId: string, aiTempId: string, content: string) {
  turns.value = turns.value.filter((t) => t.id !== tempId && t.id !== aiTempId)
  resumeCallMic()
  const msg = e?.message || '发送失败，请重试'
  if (/合规|红线/.test(msg)) {
    complianceMsg.value = msg
    input.value = content
  } else {
    toast(msg, 'error')
  }
}

function stopVoicePlayback() {
  if (voicePlayback) {
    try {
      voicePlayback.pause()
    } catch {
      /* ignore */
    }
    voicePlayback = null
  }
  playingVoiceId.value = ''
}

/** 播放学员语音消息对应的原始录音 */
function toggleVoiceMessage(t: Turn) {
  if (!t.audioUrl) return
  if (playingVoiceId.value === t.id) {
    stopVoicePlayback()
    return
  }
  stopVoicePlayback()
  if (speakingTurnId.value) stopSpeaking()
  // 统一使用绝对地址，避免不同路由/HTTPS 下相对路径解析失败
  let src = t.audioUrl || ''
  if (src && !/^(https?:|blob:|data:)/.test(src)) {
    src = new URL(src, window.location.origin).href
  }
  voicePlayback = new Audio()
  voicePlayback.preload = 'auto'
  voicePlayback.src = src
  playingVoiceId.value = t.id
  voicePlayback.onended = () => stopVoicePlayback()
  voicePlayback.onerror = () => {
    stopVoicePlayback()
    toast('语音播放失败，请检查网络后重试', 'error')
  }
  void voicePlayback.play().catch((e: any) => {
    // 浏览器自动播放限制时，用户点击已产生手势，一般不会触发；失败时给出提示
    if (e?.name !== 'AbortError') toast('语音播放失败，请点击重试', 'error')
    stopVoicePlayback()
  })
}

let sendLock = false

async function send(text?: string) {
  if (sendLock) return
  const content = (text ?? input.value).trim()
  if (!content || sending.value || !session.value || !isLive.value || isPaused.value) return
  // 同步加锁并立即进入发送态，避免 TTS 准备/网络等待期间重复点击造成多次发送
  sendLock = true
  sending.value = true
  input.value = ''
  complianceMsg.value = ''
  let voiceUrl = pendingVoiceUrl
  pendingVoiceUrl = ''
  callMode.value = false
  stopRecognition()
  if (speakingTurnId.value) stopSpeaking()
  let tempId = ''
  let aiTempId = ''
  try {
    // 先把消息和 AI 占位气泡渲染出来，界面立即响应；再准备语音并请求回复
    tmpSeq += 1
    tempId = 'tmp-' + Date.now() + '-' + tmpSeq
    aiTempId = 'tmp-ai-' + Date.now() + '-' + tmpSeq
    const temp: Turn = { id: tempId, speaker: 'student', text: content, at: Date.now(), audioUrl: voiceUrl || undefined }
    const aiTemp: Turn = { id: aiTempId, speaker: 'ai', text: '', at: Date.now() }
    turns.value.push(temp, aiTemp)
    streamingId.value = aiTempId
    await scrollChat()
    // 文字/话术建议发送时也生成语音版本并随消息保存，气泡旁可回放
    if (!voiceUrl) {
      try {
        const clip = await api.synthesizeSpeech(content, role.value?.gender || '')
        const uploaded = await api.uploadAudioClip(clip)
        voiceUrl = uploaded.url || ''
        const mine = turns.value.find((t) => t.id === tempId)
        if (mine && voiceUrl) mine.audioUrl = voiceUrl
      } catch {
        voiceUrl = ''
      }
    }
    try {
      const res = await api.streamTurn(session.value.id, content, (delta) => {
        const target = turns.value.find((t) => t.id === aiTempId)
        if (target) {
          target.text += delta
          void scrollChat()
        }
      }, voiceUrl || undefined)
      if (res?.session) session.value = { ...session.value, ...res.session } as PracticeSession
      applyServerTurns(res?.session?.turns, tempId, aiTempId)
      void speakTurn(res.reply)
    } catch (e: any) {
      const status = Number(e?.status || 0)
      if (!status || status >= 500) {
        // 流式不可用（网络中断 / 服务异常）时回落到同步接口，保证不丢消息
        try {
          const res = await api.sendTurn(session.value.id, content, voiceUrl || undefined)
          if (res?.session) session.value = { ...session.value, ...res.session } as PracticeSession
          applyServerTurns(res?.session?.turns, tempId, aiTempId)
          void speakTurn(res.reply)
        } catch (e2: any) {
          handleSendError(e2, tempId, aiTempId, content)
        }
      } else {
        handleSendError(e, tempId, aiTempId, content)
      }
    }
  } finally {
    sendLock = false
    sending.value = false
    streamingId.value = null
    await scrollChat()
    void loadSuggestion()
  }
}
function onInputKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.ctrlKey && !e.metaKey && !e.shiftKey) {
    e.preventDefault()
    send()
  }
}

/* ---------------- 语音输入（录音上传后端识别，支持静音自动结束） ---------------- */
function stopRecognition() {
  callMode.value = false
  streamSpeech.cancel()
}
async function toggleMic() {
  if (recording.value) {
    // 手动结束录音：等最终文字 + 原始录音返回后发送
    const res = await streamSpeech.stop()
    if (!res || !res.text.trim()) {
      toast('没有识别到语音内容，请靠近麦克风重试', 'info')
      input.value = recBase
      return
    }
    pendingVoiceUrl = res.audioUrl || ''
    input.value = (recBase ? recBase + ' ' : '') + res.text.trim()
    if (isLive.value && !isPaused.value && input.value.trim()) void send()
    return
  }
  if (!isLive.value || isPaused.value || sending.value || recognizing.value) return
  recBase = input.value.trim()
  callMode.value = false
  await streamSpeech.start()
}

/* ---------------- 暂停 / 挂断 / 评价 ---------------- */
async function openRest() {
  restOpen.value = true
  if (isLive.value && !sending.value && !evaluating.value) {
    try {
      stopRecognition()
      if (speakingTurnId.value) stopSpeaking()
      session.value = await api.pauseSession(session.value!.id)
    } catch (e) {
      /* ignore */
    }
  }
}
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
  <div class="focus-page dark-practice">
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
      @score="router.push('/student/reports')"
      @rest="openRest"
    />

    <div v-if="detail && role && session" class="pr-grid">
      <!-- 客户画像 -->
      <section class="role-panel">
        <div class="avatar-init">{{ roleInitial }}</div>
        <h2 class="role-name">{{ role.name }}</h2>
        <div class="role-tags">
          <span v-for="tg in primaryTags" :key="tg" class="rtag">{{ tg }}</span>
        </div>
        <div v-if="secondaryTags.length" class="role-tags secondary">
          <span v-for="tg in secondaryTags" :key="tg" class="rtag outline">{{ tg }}</span>
        </div>
        <div class="role-divider"></div>
        <div class="desc-label">客户描述</div>
        <p class="desc-text">{{ role.desc || '暂无客户描述' }}</p>
        <div class="role-note">
          <i>i</i>
          <span>对练中，AI 会以{{ role.name }}的身份主动与你通话，全程按真人节奏回应。</span>
        </div>
      </section>

      <!-- 对话区 -->
      <section class="chat-card">
        <div v-if="nodeHintEnabled" class="stage-bar">
          <i class="stage-dot"></i>
          <span class="stage-title">{{ stageTitle }}</span>
          <span v-if="stageTotal" class="stage-chip">节点 {{ stageNo }}/{{ stageTotal }}</span>
          <div v-if="stageTotal" class="stage-progress">
            <i v-for="n in stageTotal" :key="n" :class="{ on: n <= stageNo }"></i>
          </div>
        </div>
        <div v-if="isPaused" class="paused-bar">练习已暂停，点击底部「继续」恢复对话</div>

        <div ref="chatEl" class="chat-body">
          <template v-for="t in turns" :key="t.id">
            <div v-if="t.speaker === 'ai'" class="msg ai">
              <div class="msg-label">AI 客户</div>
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
              <div class="msg-label">学员</div>
              <div class="bubble me-bubble">
                <span class="msg-text">{{ t.text }}</span>
                <button
                  v-if="t.audioUrl"
                  class="voice-btn me-voice"
                  :class="{ on: playingVoiceId === t.id }"
                  :title="playingVoiceId === t.id ? '停止播放' : '播放我发送的语音'"
                  @click="toggleVoiceMessage(t)"
                >
                  <Volume2 :size="13" />
                </button>
                <AudioLines v-else :size="14" class="me-wave" />
              </div>
            </div>
          </template>

          <!-- 话术建议 -->
          <div v-if="showSuggestion && stage" class="suggest-wrap">
            <div class="suggest-card">
              <div class="sg-head">
                <span class="sg-tag"><Sparkles :size="11" /> 您可以说</span>
                <button class="sg-send" :disabled="sending || !liveSuggestion" @click="send(liveSuggestion)">点击发送 · Enter</button>
                <button class="sg-close" title="收起建议" @click="toggleSuggestion(true)"><X :size="13" /></button>
              </div>
              <p v-if="liveSuggestion" class="sg-text" :class="{ disabled: sending }" @click="!sending && send(liveSuggestion)">{{ liveSuggestion }}</p>
              <p v-else class="sg-text sg-loading">正在结合当前对话生成参考话术…</p>
            </div>
          </div>

          <div v-if="sending && !streamingId" class="msg ai">
            <div class="msg-label">AI 客户</div>
            <div class="bubble ai-bubble typing">
              <span class="typing-dots"><i></i><i></i><i></i></span>
            </div>
          </div>
        </div>

        <div v-if="insecureHttp && !isTextMode" class="https-bar">
          <span>当前为 HTTP 访问，浏览器会限制麦克风；点击麦克风将自动切换到 HTTPS 页面启用语音输入。</span>
          <a :href="httpsUrlForCurrentPage()">立即切换 HTTPS</a>
        </div>

        <div v-if="complianceMsg" class="compliance-bar">
          <ShieldAlert :size="14" />
          <span>{{ complianceMsg }}</span>
        </div>

        <!-- 输入区（文字兜底 / 语音识别） -->
        <div class="talk-bar">
          <button v-if="!isTextMode" class="mic-btn" :class="{ rec: recording }" :title="recording ? '点击立即结束并发送' : '点击开始语音输入（说完停顿 2 秒会自动发送）'" @click="toggleMic">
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
          <button class="talk-send" :class="{ busy: sending }" :disabled="!input.trim() || sending || isPaused || !isLive" :title="sending ? '正在发送…' : '发送'" @click="send()">
            <ArrowUp :size="16" :stroke-width="2.4" />
          </button>
        </div>

        <div class="talk-meta">
          <span v-if="recording" class="rec-tip">正在实时转写，说完后 2 秒无语音自动发送（也可再点麦克风提前发送）</span>
          <span v-else-if="sending">正在发送，请稍候（请勿重复点击）…</span>
          <span v-else>Enter 发送 · 对话会按节点推进</span>
          <button v-if="stage" class="talk-hint-toggle" @click="toggleSuggestion()">
            {{ suggestionHidden ? '话术提示已关闭 · 展开' : '话术提示已开启 · 先收起' }}
          </button>
        </div>

        <div class="wave-wrap">
          <svg viewBox="0 0 640 16" preserveAspectRatio="none" width="100%" height="16">
            <defs>
              <linearGradient id="wv1" x1="0" x2="1">
                <stop offset="0" stop-color="#5B8BF0" />
                <stop offset="0.5" stop-color="#5B8BF0" />
                <stop offset="1" stop-color="#5B8BF0" />
              </linearGradient>
            </defs>
            <path
              d="M0 8 C 30 2, 60 14, 95 8 S 160 2, 195 8 S 260 14, 295 8 S 360 2, 395 8 S 460 14, 495 8 S 560 2, 595 8 S 625 11, 640 8"
              fill="none" stroke="url(#wv1)" stroke-width="1.6" stroke-linecap="round" opacity="0.85"
            />
            <path
              d="M0 10 C 40 6, 70 12, 110 9 S 180 5, 220 9 S 290 12, 330 9 S 400 5, 440 9 S 510 13, 550 9 S 610 5, 640 9"
              fill="none" stroke="#5B8BF0" stroke-width="1.1" stroke-linecap="round" opacity="0.55"
            />
          </svg>
        </div>

        <div class="call-controls">
          <button class="ctrl-btn" :disabled="hangupLoading || evaluating" @click="hangupConfirmOpen = true"><PhoneOff :size="15" /> 挂断</button>
          <button class="ctrl-btn" @click="togglePause">
            <component :is="isPaused ? Play : Pause" :size="15" /> {{ isPaused ? '继续' : '暂停' }}
          </button>
        </div>
      </section>

      <!-- 要求 -->
      <aside class="req-panel">
        <div class="req-head">
          <h2>要求</h2>
          <span class="req-state" :class="{ ok: isPassed }">{{ isPassed ? '已通过' : '待完成' }}</span>
        </div>
        <div class="req-box">
          <div class="req-num"><b>{{ progress.completedTimes }}</b><span>/ {{ progress.requiredTimes }} 次</span></div>
          <div class="req-sub">练习次数</div>
        </div>
        <div class="req-tip">挂断后将由大模型自动完成评价，并累计本次练习次数。</div>
        <div class="req-line"></div>
        <div v-if="maxDurationMin > 0" class="limit-box" :class="{ warn: remaining <= 60 }">
          <span class="limit-label">会话时长上限 {{ maxDurationMin }} 分钟 · 剩余</span>
          <b class="limit-val">{{ fmtSec(remaining) }}</b>
        </div>
        <button class="req-train" @click="trainingOpen = true">查看培训信息</button>
        <div class="req-foot">当前 AI 客户：{{ role.name }}{{ roleAge ? ` · ${roleAge}` : '' }}</div>
      </aside>
    </div>

    <div v-else class="pr-loading"><span class="spinner" /> 正在接入语音对练…</div>

    <AiBall />

    <!-- M14 休息一下 -->
    <Modal v-model="restOpen" title="休息一下" width="400px" :padding="'10px 26px 22px'">
      <div class="rest-body">
        <span class="rest-ico">休</span>
        <h3>喝口水，回来接着练。</h3>
        <p>准备页不会消耗练习次数，随时可以开始。</p>
      </div>
      <template #footer>
        <div class="rest-btns">
          <button class="pill-btn rest-full" @click="restOpen = false; if (isPaused) togglePause()">继续对练</button>
          <button class="pill-btn white rest-full" @click="restOpen = false; hangup()">结束本次并评分</button>
        </div>
      </template>
    </Modal>

    <!-- M15 确认挂断 -->
    <Modal v-model="hangupConfirmOpen" title="确认挂断" width="420px" :padding="'4px 26px 22px'">
      <p class="pr-modal-text">挂断后本次对话将结束，系统会自动评分并生成评价报告{{ allowEvaluation ? '' : '（当前任务未开启评价）' }}，是否确认挂断？</p>
      <template #footer>
        <button class="pill-btn white" @click="hangupConfirmOpen = false">继续对练</button>
        <button class="pill-btn danger-btn" @click="hangupConfirmOpen = false; hangup()">确认挂断</button>
      </template>
    </Modal>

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
.focus-page { min-height: 100vh; display: flex; flex-direction: column; background: #0f1115; }
.pr-grid {
  flex: 1;
  display: grid;
  grid-template-columns: 288px minmax(0, 1fr) 304px;
  gap: 18px;
  padding: 20px 24px 24px;
  min-height: 0;
}
.role-panel, .chat-card, .req-panel {
  height: calc(100vh - 100px);
  min-height: 640px;
  background: #171a20;
  border: 1px solid #2a2e37;
  border-radius: 16px;
}

/* 左：客户画像 */
.role-panel { padding: 28px 24px 20px; display: flex; flex-direction: column; align-items: center; }
.avatar-init {
  width: 86px;
  height: 86px;
  border-radius: 50%;
  background: #241a16;
  border: 2px solid #a34a2c;
  color: #e2582b;
  font-family: var(--font-serif);
  font-size: 40px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: none;
  box-shadow: 0 0 0 4px #171a20, 0 0 0 5px #3a2620;
}
.role-name { margin-top: 18px; font-size: 24px; font-weight: 700; color: #f4f1ea; }
.role-tags { margin-top: 14px; display: flex; flex-wrap: wrap; justify-content: center; gap: 6px; }
.rtag {
  height: 24px;
  padding: 0 10px;
  border-radius: 12px;
  background: #1f232b;
  color: #d9d6cd;
  font-size: 11.5px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
}
.rtag.outline { background: transparent; border: 1px solid #3a3e46; color: #a9acb3; font-weight: 500; }
.role-tags.secondary { margin-top: 6px; }
.role-divider { width: 100%; height: 1px; background: #2a2e37; margin: 24px 0 18px; }
.desc-label { width: 100%; font-size: 12px; color: #8b8f97; margin-bottom: 8px; }
.desc-text { width: 100%; font-size: 12.5px; line-height: 1.85; color: #d9d6cd; }
.role-note { margin-top: auto; padding-top: 16px; display: flex; gap: 8px; font-size: 11px; line-height: 1.7; color: #8b8f97; }
.role-note i {
  width: 15px;
  height: 15px;
  border-radius: 50%;
  border: 1px solid #4a4f59;
  font-style: normal;
  font-size: 9px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: none;
  margin-top: 2px;
}

/* 中：对话 */
.chat-card { display: flex; flex-direction: column; overflow: hidden; padding: 0; }
.stage-bar {
  height: 50px;
  flex: none;
  padding: 0 20px;
  background: #1d2129;
  border-bottom: 1px solid #2a2e37;
  display: flex;
  align-items: center;
  gap: 10px;
}
.stage-dot { width: 7px; height: 7px; border-radius: 50%; background: #de5327; flex: none; }
.stage-title { font-size: 13.5px; font-weight: 700; color: #f4f1ea; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.stage-chip { height: 24px; padding: 0 10px; border-radius: 12px; background: #1657e9; color: #fff; font-size: 11px; font-weight: 700; display: inline-flex; align-items: center; flex: none; }
.stage-progress { margin-left: auto; display: flex; align-items: center; gap: 6px; flex: none; }
.stage-progress i { width: 18px; height: 4px; border-radius: 2px; background: #343842; display: block; }
.stage-progress i.on { background: #1657e9; }
.paused-bar { margin: 10px 20px 0; background: #3a2a12; color: #f0b79f; border-radius: 8px; font-size: 12.5px; padding: 7px 12px; text-align: center; flex: none; }
.chat-body { flex: 1; overflow-y: auto; padding: 20px 24px 10px; }
.msg { display: flex; flex-direction: column; align-items: flex-start; gap: 6px; margin-bottom: 16px; }
.msg.me { align-items: flex-end; }
.msg-label { font-size: 11.5px; color: #8b8f97; padding: 0 4px; }
.bubble { border-radius: 14px; padding: 12px 16px; font-size: 13px; line-height: 1.65; max-width: 74%; word-break: break-word; }
.ai-bubble {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  background: #1f232b;
  border: 1px solid #1f232b;
  color: #d9d6cd;
  border-top-left-radius: 6px;
}
.ai-bubble.speaking { border-color: #3f5fae; box-shadow: 0 0 0 3px rgba(22, 87, 233, 0.15); }
.ai-bubble.interrupted { opacity: 0.82; }
.voice-btn {
  width: 22px;
  height: 22px;
  border-radius: 50%;
  flex: none;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: #7fa6f5;
  background: transparent;
  margin-top: 1px;
  transition: all 0.15s;
}
.voice-btn:hover { background: #2a3040; }
.voice-btn.on { background: #1657e9; color: #fff; animation: pulse 1.2s infinite; }
.msg-text { white-space: pre-wrap; }
.interrupted-tag { flex: none; font-size: 10.5px; color: #8b8f97; background: #2a2e37; border-radius: 4px; padding: 1px 5px; margin-left: 2px; }
.me-bubble {
  display: flex;
  align-items: center;
  gap: 8px;
  color: #fff;
  background: #1657e9;
  border: 1px solid #1657e9;
  border-top-right-radius: 6px;
}
.me-wave { color: #cfe0ff; flex: none; }
.ai-bubble.typing { padding: 12px 16px; }
.typing-dots i { background: #7e8592; }

.suggest-wrap { margin: 4px 0 14px; }
.suggest-card {
  max-width: 100%;
  border-radius: 14px;
  padding: 12px 16px 14px;
  background: #1d2129;
  border: 1px solid #2e333d;
}
.sg-head { display: flex; align-items: center; gap: 8px; margin-bottom: 6px; }
.sg-tag { display: inline-flex; align-items: center; gap: 4px; font-size: 12px; font-weight: 700; color: #f0b79f; }
.sg-send { margin-left: auto; font-size: 11.5px; color: #7fa6f5; padding: 2px 6px; border-radius: 5px; }
.sg-send:hover { background: #262c3a; }
.sg-close { width: 20px; height: 20px; border-radius: 50%; color: #7fa6f5; display: inline-flex; align-items: center; justify-content: center; }
.sg-close:hover { background: #262c3a; }
.sg-text { font-size: 12.5px; line-height: 1.7; color: #d9d6cd; cursor: pointer; }
.sg-text:hover { color: #fff; }

.compliance-bar {
  margin: 8px 20px 0;
  flex: none;
  display: flex;
  align-items: flex-start;
  gap: 7px;
  padding: 8px 12px;
  background: #3a1d1a;
  border: 1px solid #5a2a24;
  border-radius: 9px;
  color: #f3a79f;
  font-size: 12.5px;
  line-height: 1.6;
}
.compliance-bar svg { flex: none; margin-top: 1px; }
.talk-bar {
  margin: 8px 20px 0;
  flex: none;
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 5px 6px 5px 8px;
  background: #1b1f26;
  border: 1px solid #2e333d;
  border-radius: 22px;
}
.talk-bar:focus-within { border-color: #3f5fae; }
.mic-btn {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  background: #232833;
  color: #9fb6ef;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: none;
}
.mic-btn:hover { background: #2b3140; color: #cfe0ff; }
.mic-btn.rec { background: #3a1d1a; color: #f3a79f; animation: pulse 1.1s infinite; }
.talk-input { flex: 1; border: none; outline: none; background: transparent; font-size: 12.5px; height: 32px; min-width: 0; color: #f4f1ea; }
.talk-input::placeholder { color: #7e8592; font-size: 12.5px; }
.talk-input:disabled { color: #7e8592; }
.talk-send {
  width: 32px;
  height: 32px;
  border-radius: 10px;
  background: #1657e9;
  color: #fff;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: none;
}
.talk-send[disabled] { opacity: 0.35; cursor: not-allowed; }
.wave-wrap { display: none; }
.talk-meta { flex: none; display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 8px 26px 0; font-size: 11px; color: #7e8592; }
.talk-hint-toggle { font-size: 11px; color: #7fa6f5; background: transparent; padding: 0; }
.talk-hint-toggle:hover { color: #cfe0ff; }
.call-controls { flex: none; display: flex; justify-content: center; gap: 12px; padding: 10px 0 16px; }
.ctrl-btn {
  height: 36px;
  min-width: 112px;
  padding: 0 20px;
  border-radius: 10px;
  background: #191c22;
  border: 1px solid #3a3e46;
  color: #d9d6cd;
  font-size: 12.5px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  transition: all 0.15s;
}
.ctrl-btn:first-child { background: #fffdf9; border-color: #fffdf9; color: #c0392b; }
.ctrl-btn:first-child:hover { background: #f1ece1; }
.ctrl-btn:hover { border-color: #8b8f97; color: #fff; }
.ctrl-btn:first-child:hover { color: #c0392b; }
.ctrl-btn[disabled] { opacity: 0.55; cursor: not-allowed; }

/* 右：要求 */
.req-panel { padding: 22px 20px 18px; display: flex; flex-direction: column; }
.req-head { display: flex; align-items: center; justify-content: space-between; }
.req-head h2 { font-size: 14px; font-weight: 700; color: #f4f1ea; }
.req-state { padding: 3px 10px; border-radius: 11px; background: #3a2a12; color: #f0b79f; font-size: 11px; font-weight: 700; }
.req-state.ok { background: #123b34; color: #4fc3ae; }
.req-box { margin-top: 16px; background: #1f232b; border-radius: 12px; padding: 20px 16px 14px; text-align: center; }
.req-num { display: flex; align-items: baseline; justify-content: center; gap: 5px; }
.req-num b { font-family: var(--font-serif); font-size: 34px; font-weight: 400; line-height: 1.1; color: #f4f1ea; }
.req-num span { font-size: 12px; color: #8b8f97; }
.req-sub { margin-top: 4px; font-size: 11.5px; color: #8b8f97; }
.req-tip { margin-top: 14px; font-size: 11.5px; line-height: 1.7; color: #8b8f97; }
.req-line { height: 1px; background: #2a2e37; margin: 14px 0; }
.limit-box { padding: 12px 14px; border-radius: 12px; background: #16233f; display: flex; flex-direction: column; gap: 6px; }
.limit-box.warn { background: #3a1d1a; }
.limit-label { font-size: 12px; color: #a9c2ff; }
.limit-val { font-family: var(--font-serif); font-size: 17px; font-weight: 700; color: #dce6ff; letter-spacing: 0.5px; }
.limit-box.warn .limit-label { color: #f3a79f; }
.limit-box.warn .limit-val { color: #ffd7d1; }
.req-train {
  margin-top: auto;
  height: 36px;
  border-radius: 10px;
  background: #191c22;
  border: 1px solid #3a3e46;
  color: #d9d6cd;
  font-size: 12.5px;
  font-weight: 700;
}
.req-train:hover { border-color: #8b8f97; color: #fff; }
.req-foot { margin-top: 14px; font-size: 11.5px; color: #8b8f97; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.pr-loading { flex: 1; display: flex; align-items: center; justify-content: center; gap: 8px; color: #8b8f97; font-size: 13px; }

/* 评价遮罩 */
.eval-mask {
  position: fixed;
  inset: 0;
  z-index: 1200;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(15, 17, 21, 0.94);
  backdrop-filter: blur(6px);
}
.eval-card { text-align: center; padding: 30px 40px; max-width: 560px; }
.eval-ring {
  width: 78px;
  height: 78px;
  border-radius: 50%;
  margin: 0 auto;
  background: #1b1f26;
  border: 1px solid #2e333d;
  display: flex;
  align-items: center;
  justify-content: center;
}
.eval-card .spinner.big { width: 40px; height: 40px; border-width: 3.5px; border-color: rgba(22, 87, 233, 0.25); border-top-color: #5b8bf0; }
.eval-card h2 { margin-top: 22px; font-size: 19px; font-weight: 700; color: #f4f1ea; }
.eval-tip { margin-top: 10px; font-size: 13.5px; color: #7fa6f5; min-height: 22px; }
.eval-retry { margin-top: 12px; height: 34px; min-width: 110px; font-size: 13px; }
.eval-foot { margin-top: 18px; font-size: 12px; color: #8b8f97; }

@keyframes pulse { 0%, 100% { box-shadow: 0 0 0 0 rgba(222, 83, 39, 0.35); } 50% { box-shadow: 0 0 0 5px rgba(222, 83, 39, 0); } }

@media (max-width: 1180px) {
  .pr-grid { grid-template-columns: 1fr; height: auto; }
  .role-panel, .chat-card, .req-panel { height: auto; min-height: auto; }
  .chat-card { min-height: 560px; }
  .role-note { margin-top: 18px; }
  .req-train { margin-top: 18px; }
}

.pr-modal-text { font-size: 13px; line-height: 1.8; color: #77736a; }
.pill-btn.danger-btn { background: #c0392b; }
.pill-btn.danger-btn:hover { background: #a93226; }

.rest-body { display: flex; flex-direction: column; align-items: center; text-align: center; padding: 4px 0 6px; }
.rest-ico { width: 44px; height: 44px; border-radius: 50%; background: #efeae0; color: #2b2f36; font-family: var(--font-serif); font-size: 20px; font-weight: 700; display: inline-flex; align-items: center; justify-content: center; }
.rest-body h3 { margin-top: 14px; font-size: 15px; font-weight: 700; color: #16181c; }
.rest-body p { margin-top: 8px; font-size: 11.5px; color: #9b978d; }
.rest-btns { width: 100%; display: flex; flex-direction: column; gap: 8px; }
.rest-full { width: 100%; height: 40px; }

.https-bar { flex: none; margin: 8px 20px 0; padding: 7px 12px; border-radius: 9px; background: #16233f; color: #a9c2ff; font-size: 11.5px; display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.https-bar a { color: #dce6ff; font-weight: 700; white-space: nowrap; text-decoration: underline; }

.me-voice { color: rgba(255, 255, 255, 0.9); margin-left: 2px; }
.me-bubble .me-voice:hover { background: rgba(255, 255, 255, 0.18); }

.rec-tip { color: #de5327; font-weight: 600; }
.talk-send.busy svg { animation: send-spin 0.9s linear infinite; }
@keyframes send-spin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }
.sg-text.disabled { opacity: 0.55; pointer-events: none; }
.sg-send:disabled { opacity: 0.55; cursor: not-allowed; }
</style>
