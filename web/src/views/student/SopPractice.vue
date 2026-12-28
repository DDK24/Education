<script setup lang="ts">
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  ArrowLeft,
  ArrowUp,
  Check,
  CheckCircle2,
  Clock,
  Info,
  Mic,
  MicOff,
  RotateCcw,
  Send,
  Sparkles,
  Trophy,
  Workflow,
  XCircle,
} from 'lucide-vue-next'
import RadarChart from '@/components/RadarChart.vue'
import { api } from '@/api'
import type { SopAnswerResult, SopSessionDetail } from '@/api/types'
import { confirmDialog, toast } from '@/composables/feedback'

const route = useRoute()
const router = useRouter()
const sessionId = computed(() => String(route.params.sessionId))

const detail = ref<SopSessionDetail | null>(null)
const loading = ref(true)
const submitting = ref(false)
const finishing = ref(false)
const input = ref('')
const lastResult = ref<SopAnswerResult | null>(null)
const errorMsg = ref('')
const recording = ref(false)
const nowTick = ref(Date.now())
const chatEl = ref<HTMLElement | null>(null)
const inputEl = ref<HTMLInputElement | null>(null)

let timer: number | undefined
let startMs = 0
let recognition: any = null
let audioCtx: AudioContext | null = null
let volTimer: number | undefined
let autoSubmitted = false
const volumeSamples = ref<number[]>([])
const volumeNow = ref(0)

function parseTime(value?: string | null): number {
  if (!value) return 0
  const t = Date.parse(value.replace(' ', 'T'))
  return Number.isNaN(t) ? 0 : t
}

const elapsed = computed(() => {
  if (!detail.value) return 0
  if (!startMs) return 0
  const end = detail.value.session.endedAt ? parseTime(detail.value.session.endedAt) || nowTick.value : nowTick.value
  return Math.max(0, Math.floor((end - startMs) / 1000))
})
function fmtClock(sec: number) {
  const s = Math.max(0, Math.floor(sec))
  const h = Math.floor(s / 3600)
  const m = Math.floor((s % 3600) / 60)
  const ss = s % 60
  const p = (n: number) => String(n).padStart(2, '0')
  return h > 0 ? `${p(h)}:${p(m)}:${p(ss)}` : `${p(m)}:${p(ss)}`
}
function fmtMs(ms: number) {
  return `${(Math.max(0, ms) / 1000).toFixed(1)}s`
}

/* 考试限时（examDurationMin > 0 时生效，到点自动交卷） */
const examDurationMin = computed(() => Number(detail.value?.sop.config?.examDurationMin || 0))
const examRemaining = computed(() => {
  if (!detail.value || detail.value.session.status !== '进行中' || !examDurationMin.value) return 0
  return Math.max(0, examDurationMin.value * 60 - elapsed.value)
})
watch(examRemaining, (v) => {
  if (examDurationMin.value > 0 && detail.value?.session.status === '进行中' && v <= 0 && !finishing.value && !autoSubmitted) {
    autoSubmitted = true
    void autoFinish()
  }
})
async function autoFinish() {
  if (!detail.value || detail.value.session.status !== '进行中' || finishing.value) return
  finishing.value = true
  stopRecognition()
  toast('考试时间已到，系统自动交卷', 'info')
  try {
    detail.value = await api.finishSopSession(sessionId.value)
  } catch (e: any) {
    toast(e.message || '自动交卷失败，请手动交卷', 'error')
  } finally {
    finishing.value = false
  }
}

/* 结果雷达与评语 */
const radarLabels = computed(() => {
  if (detail.value?.summary?.radar?.length) return detail.value.summary.radar.map((r) => r.dim)
  return stepRows.value.map((r) => r.title)
})
const radarValues = computed(() => {
  if (detail.value?.summary?.radar?.length) return detail.value.summary.radar.map((r) => r.score)
  return stepRows.value.map((r) => Math.round((r.best / Math.max(1, r.score)) * 100))
})
const resultComment = computed(() => {
  if (detail.value?.summary?.comment) return detail.value.summary.comment
  const s = detail.value?.session
  if (!s) return ''
  return s.passed
    ? `本次 SOP 考核得分 ${s.score}/${s.totalScore}，达到通关线 ${s.passScore} 分，流程要点掌握较好。`
    : `本次 SOP 考核得分 ${s.score}/${s.totalScore}，未达到通关线 ${s.passScore} 分，建议重点复习缺失要点后再次练习。`
})

/* 质检四项：语速 / 音量 / 抢插话 / 情绪（情绪规划中） */
const quality = computed(() => {
  const logs = detail.value?.logs || []
  const last = logs[logs.length - 1]
  const speed = last?.speed || 0
  const speedHint = last?.speedHint || '—'
  const avgVol = volumeSamples.value.length
    ? volumeSamples.value.reduce((a, b) => a + b, 0) / volumeSamples.value.length
    : 0
  const volumeHint = !volumeSamples.value.length ? '—' : avgVol < 12 ? '偏轻' : avgVol > 75 ? '偏响' : '适中'
  return [
    { key: 'speed', label: '语速', value: speed ? `${speed} 字/分` : '—', hint: speedHint, state: speedHint === '适中' ? 'ok' : speedHint === '—' ? 'none' : 'warn' },
    { key: 'volume', label: '音量', value: avgVol ? `${Math.round(avgVol)}` : '—', hint: volumeHint, state: volumeHint === '适中' ? 'ok' : volumeHint === '—' ? 'none' : 'warn' },
    { key: 'interrupt', label: '抢插话', value: '0 次', hint: '逐题作答', state: 'ok' },
    { key: 'emotion', label: '情绪', value: '—', hint: '规划中', state: 'none', disabled: true },
  ]
})

/* 录音音量采样（浏览器 Web Audio，仅用于质检展示） */
async function startVolumeMeter() {
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
    const AC = (window as any).AudioContext || (window as any).webkitAudioContext
    if (!AC) return
    audioCtx = new AC()
    const src = audioCtx.createMediaStreamSource(stream)
    const analyser = audioCtx.createAnalyser()
    analyser.fftSize = 256
    src.connect(analyser)
    const data = new Uint8Array(analyser.frequencyBinCount)
    ;(audioCtx as any).__stream = stream
    volTimer = window.setInterval(() => {
      analyser.getByteFrequencyData(data)
      let sum = 0
      for (let i = 0; i < data.length; i++) sum += data[i]
      const level = Math.min(100, Math.round((sum / data.length) * 2))
      volumeNow.value = level
      if (recording.value) volumeSamples.value.push(level)
    }, 200)
  } catch (e) {
    /* 无麦克风权限时静默降级 */
  }
}
function stopVolumeMeter() {
  if (volTimer) window.clearInterval(volTimer)
  volTimer = undefined
  const stream = (audioCtx as any)?.__stream
  stream?.getTracks?.().forEach((t: any) => t.stop())
  try {
    audioCtx?.close?.()
  } catch (e) {
    /* ignore */
  }
  audioCtx = null
  volumeNow.value = 0
}

const outline = computed(() => {
  if (!detail.value) return []
  const passedNodes = new Set(detail.value.logs.filter((l) => l.passed || l.forced).map((l) => l.nodeId))
  const cur = detail.value.current
  return detail.value.sop.nodes.map((n) => {
    const logs = detail.value!.logs.filter((l) => l.nodeId === n.id)
    const best = logs.reduce((m, l) => Math.max(m, l.score), 0)
    let state: 'done' | 'current' | 'pending' = 'pending'
    if (passedNodes.has(n.id)) state = 'done'
    else if (cur && cur.id === n.id) state = 'current'
    return { ...n, state, best, attempts: logs.length }
  })
})
const doneCount = computed(() => outline.value.filter((n) => n.state === 'done').length)
const totalQuestions = computed(() => outline.value.length)
const progressPct = computed(() => (totalQuestions.value ? Math.round((doneCount.value / totalQuestions.value) * 100) : 0))

const messages = computed(() => {
  const d = detail.value
  if (!d) return [] as any[]
  const list: any[] = []
  let prevNode = ''
  for (const log of d.logs) {
    if (log.nodeId !== prevNode) {
      list.push({ kind: 'ai', text: log.prompt || `客户：${log.nodeTitle}`, nodeTitle: log.nodeTitle })
      prevNode = log.nodeId
    }
    list.push({ kind: 'me', text: log.text, awarded: log.awarded, maxScore: log.maxScore, passed: log.passed, forced: log.forced, elapsedMs: log.elapsedMs || 0 })
  }
  if (d.current) {
    list.push({ kind: 'ai', text: d.current.prompt || '请按照流程作答。', nodeTitle: d.current.title, hint: d.current.hint, current: true })
  }
  return list
})

const activeResult = computed<any>(() => {
  if (lastResult.value) return lastResult.value
  const d = detail.value
  if (!d || !d.logs.length) return null
  const l = d.logs[d.logs.length - 1]
  const node = d.sop.nodes.find((n) => n.id === l.nodeId)
  return {
    nodeId: l.nodeId,
    nodeTitle: l.nodeTitle,
    score: l.score,
    awarded: l.awarded,
    maxScore: l.maxScore,
    matchedKeywords: l.matchedKeywords,
    missingKeywords: l.missingKeywords,
    similarity: l.similarity,
    passed: l.passed,
    forced: l.forced,
    feedback: l.feedback,
    suggestion: l.suggestion,
    attempts: l.attempts,
    maxAttempts: 2,
    speed: l.speed,
    speedHint: l.speedHint,
    nextNodeId: null,
    completed: false,
  }
})

const stepRows = computed(() => {
  const d = detail.value
  if (!d) return []
  return d.sop.nodes.map((n) => {
    const logs = d.logs.filter((l) => l.nodeId === n.id)
    const best = logs.reduce((m, l) => Math.max(m, l.score), 0)
    const passed = logs.some((l) => l.passed || l.forced)
    return { ...n, best, attempts: logs.length, passed, spentMs: logs.reduce((s, l) => s + (l.elapsedMs || 0), 0) }
  })
})
const circleDash = computed(() => {
  const total = detail.value?.session.totalScore || 100
  const score = detail.value?.session.score || 0
  const c = 2 * Math.PI * 52
  return `${((score / Math.max(1, total)) * c).toFixed(1)} ${c.toFixed(1)}`
})

async function scrollChat() {
  await nextTick()
  if (chatEl.value) chatEl.value.scrollTop = chatEl.value.scrollHeight
}

async function init() {
  loading.value = true
  lastResult.value = null
  errorMsg.value = ''
  input.value = ''
  detail.value = null
  autoSubmitted = false
  try {
    const res = await api.getSopSession(sessionId.value)
    detail.value = res
    startMs = parseTime(res.session.createdAt) || Date.now()
    await scrollChat()
  } catch (e: any) {
    toast(e.message || 'SOP 练习不存在或已过期', 'error')
    router.replace('/student/learning?tab=exam')
  } finally {
    loading.value = false
  }
}
onMounted(() => {
  init()
  nowTick.value = Date.now()
  timer = window.setInterval(() => (nowTick.value = Date.now()), 1000)
})
watch(sessionId, () => init())
onUnmounted(() => {
  if (timer) window.clearInterval(timer)
  stopRecognition()
  stopVolumeMeter()
})

async function submit() {
  const content = input.value.trim()
  if (!content || submitting.value || !detail.value || detail.value.session.status !== '进行中') return
  submitting.value = true
  errorMsg.value = ''
  try {
    const res = await api.answerSopSession(sessionId.value, content)
    detail.value = res
    lastResult.value = res.result
    input.value = ''
    if (res.completed) {
      toast(
        res.session.passed
          ? `恭喜，SOP 对练通过（${res.session.score} 分）`
          : `本次 SOP 对练已完成（${res.session.score} 分，通关分 ${res.session.passScore}）`,
        res.session.passed ? 'success' : 'info',
      )
    }
    await scrollChat()
  } catch (e: any) {
    const msg = e?.message || '提交失败，请重试'
    if (/合规|红线/.test(msg)) errorMsg.value = msg
    else toast(msg, 'error')
  } finally {
    submitting.value = false
  }
}
function onKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.shiftKey && !e.ctrlKey && !e.metaKey) {
    e.preventDefault()
    submit()
  }
}
async function finishEarly() {
  if (!detail.value || detail.value.session.status !== '进行中' || finishing.value) return
  const ok = await confirmDialog({
    title: '提前交卷',
    message: '确定结束本次 SOP 对练并查看成绩吗？未作答的步骤将按当前得分计算。',
    okText: '交卷',
  })
  if (!ok) return
  finishing.value = true
  stopRecognition()
  try {
    const res = await api.finishSopSession(sessionId.value)
    detail.value = res
    toast('已提交，本次 SOP 对练结束', 'success')
  } catch (e: any) {
    toast(e.message || '交卷失败', 'error')
  } finally {
    finishing.value = false
  }
}
async function restart() {
  if (!detail.value) return
  try {
    const res = await api.startSopSession(detail.value.sop.id)
    router.push(`/student/sop/practice/${res.session.id}`)
  } catch (e: any) {
    toast(e.message || '重新开始失败', 'error')
  }
}

/* ---------------- 语音输入（浏览器识别，可选） ---------------- */
function stopRecognition() {
  try {
    recognition?.stop()
  } catch (e) {
    /* ignore */
  }
  recognition = null
  recording.value = false
  stopVolumeMeter()
}
function toggleMic() {
  if (recording.value) {
    stopRecognition()
    return
  }
  const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition
  if (!SR) {
    toast('当前浏览器不支持语音识别，请直接输入文字（推荐 Chrome / Edge）', 'info')
    inputEl.value?.focus()
    return
  }
  try {
    recognition = new SR()
    recognition.lang = 'zh-CN'
    recognition.interimResults = true
    recognition.continuous = false
    recognition.onresult = (ev: any) => {
      let text = ''
      for (let i = 0; i < ev.results.length; i++) text += ev.results[i][0].transcript
      input.value = text.trim()
    }
    recognition.onerror = (ev: any) => {
      if (ev.error === 'not-allowed') toast('请允许浏览器使用麦克风', 'error')
      else if (ev.error !== 'no-speech' && ev.error !== 'aborted') toast('语音识别失败，请改用文字输入', 'error')
    }
    recognition.onend = () => {
      recording.value = false
    }
    recognition.start()
    recording.value = true
    void startVolumeMeter()
  } catch (e) {
    stopRecognition()
    toast('语音识别启动失败，请使用文字输入', 'info')
  }
}
</script>

<template>
  <div class="sop-practice app-bg">
    <div v-if="loading" class="sp-loading"><span class="spinner" /> 正在加载 SOP 对练…</div>

    <template v-else-if="detail">
      <!-- ================= 已完成：结果页 ================= -->
      <div v-if="detail.session.status === '已完成'" class="done-page">
        <div class="done-head">
          <button class="done-back" @click="router.push('/student/learning?tab=exam')"><ArrowLeft :size="16" /> 返回考试列表</button>
          <div class="done-title"><Workflow :size="17" /> {{ detail.sop.name }} · 练习结果</div>
          <span class="done-spacer"></span>
        </div>

        <div class="done-card">
          <div class="done-top">
            <div class="score-ring">
              <svg width="140" height="140" viewBox="0 0 140 140">
                <circle cx="70" cy="70" r="52" fill="none" stroke="#e9f0fb" stroke-width="11" />
                <circle
                  cx="70" cy="70" r="52" fill="none"
                  :stroke="detail.session.passed ? '#22b573' : '#f0a23a'"
                  stroke-width="11" stroke-linecap="round"
                  :stroke-dasharray="circleDash"
                  transform="rotate(-90 70 70)"
                />
              </svg>
              <div class="ring-center">
                <b>{{ detail.session.score }}</b>
                <span>/ {{ detail.session.totalScore }} 分</span>
              </div>
            </div>
            <div class="done-info">
              <div class="done-status" :class="{ fail: !detail.session.passed }">
                <component :is="detail.session.passed ? CheckCircle2 : XCircle" :size="17" />
                {{ detail.session.passed ? '恭喜，已通过本次 SOP 对练' : '未达到通关分，继续加油' }}
              </div>
              <div class="done-meta">
                <span>满分 <b>{{ detail.session.totalScore }}</b></span>
                <span>通关分 <b>{{ detail.session.passScore }}</b></span>
                <span>作答 <b>{{ detail.logs.length }}</b> 次</span>
                <span>用时 <b>{{ fmtClock(elapsed) }}</b></span>
              </div>
              <p class="done-desc">{{ detail.sop.description || '按流程提示逐题作答，系统根据关键要点命中比例与标准话术相似度实时评分。' }}</p>
              <div class="done-actions">
                <button class="pill-btn" @click="restart"><RotateCcw :size="15" /> 再来一次</button>
                <button class="pill-btn white" @click="router.push('/student/learning?tab=exam')">返回列表</button>
              </div>
            </div>
          </div>

          <div class="done-analysis">
            <div class="da-card">
              <div class="da-title">能力雷达</div>
              <RadarChart v-if="radarLabels.length" :labels="radarLabels" :values="radarValues" :size="260" :show-values="false" />
              <div v-else class="da-empty">暂无雷达数据</div>
            </div>
            <div class="da-card">
              <div class="da-title">考核评语</div>
              <p class="da-comment">{{ resultComment }}</p>
              <div class="da-quality">
                <span v-for="q in quality" :key="q.key" class="da-q" :class="q.state">
                  {{ q.label }}：{{ q.hint }}
                </span>
              </div>
            </div>
          </div>

          <div class="done-steps">
            <div class="done-steps-title"><Trophy :size="15" /> 分步作答明细</div>
            <table class="done-table">
              <thead>
                <tr><th>步骤</th><th>流程节点</th><th>得分</th><th>作答次数</th><th>得分率</th><th>结果</th></tr>
              </thead>
              <tbody>
                <tr v-for="r in stepRows" :key="r.id">
                  <td>{{ r.index }}</td>
                  <td class="strong">{{ r.title }}</td>
                  <td><b>{{ r.best }}</b> / {{ r.score }}</td>
                  <td>{{ r.attempts }} 次</td>
                  <td>{{ Math.round((r.best / Math.max(1, r.score)) * 100) }}%</td>
                  <td>
                    <span class="st-tag" :class="r.passed ? 'ok' : r.attempts ? 'fail' : 'none'">
                      {{ r.passed ? '已完成' : r.attempts ? '未通过' : '未作答' }}
                    </span>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>

      <!-- ================= 进行中：三栏答题 ================= -->
      <div v-else class="pr-wrap">
        <!-- 左：流程提示与得分 -->
        <aside class="pr-left">
          <div class="card score-card">
            <div class="sc-label">SOP 总分</div>
            <div class="sc-score">{{ detail.session.score }}<i>/ {{ detail.session.totalScore }}</i></div>
            <div class="sc-meta">通关分 {{ detail.session.passScore }} 分 · 当前第 {{ detail.current?.index || doneCount }} / {{ totalQuestions }} 步</div>
            <div class="sc-bar"><i :style="{ width: progressPct + '%' }"></i></div>
            <div class="sc-progress">已完成 {{ doneCount }} / {{ totalQuestions }} 步（{{ progressPct }}%）</div>
          </div>

          <div class="card outline-card">
            <div class="oc-title">流程提示 <span>{{ doneCount }}/{{ totalQuestions }}</span></div>
            <div v-for="n in outline" :key="n.id" class="oc-item" :class="n.state">
              <span class="oc-idx">
                <Check v-if="n.state === 'done'" :size="11" :stroke-width="3" />
                <template v-else>{{ n.index }}</template>
              </span>
              <div class="oc-main">
                <div class="oc-name">{{ n.title }}</div>
                <div class="oc-sub">
                  <template v-if="n.state === 'done'">得分 {{ n.best }} / {{ n.score }} · {{ n.attempts }} 次作答</template>
                  <template v-else-if="n.state === 'current'">当前步骤 · 满分 {{ n.score }}</template>
                  <template v-else>未开始 · {{ n.score }} 分</template>
                </div>
              </div>
              <span v-if="n.state === 'current'" class="oc-cur">当前</span>
            </div>
          </div>

          <div v-if="detail.sop.description" class="outline-tip">
            <Info :size="13" /> {{ detail.sop.description }}
          </div>
        </aside>

        <!-- 中：对话作答 -->
        <section class="card chat-card">
          <div class="chat-head">
            <button class="chat-back" @click="router.push('/student/learning?tab=exam')"><ArrowLeft :size="15" /> 返回</button>
            <div class="chat-title">
              <Workflow :size="15" /> {{ detail.sop.name }}
              <span class="chat-cur-step" v-if="detail.current">{{ detail.current.title }}</span>
            </div>
            <div class="chat-right">
              <span v-if="examDurationMin > 0" class="chat-exam" :class="{ warn: examRemaining <= 60 }">
                <Clock :size="13" /> 限时剩余 {{ fmtClock(examRemaining) }}
              </span>
              <span class="chat-timer"><Clock :size="13" /> 用时 {{ fmtClock(elapsed) }}</span>
              <button class="chat-finish" :disabled="finishing" @click="finishEarly">提前交卷</button>
            </div>
          </div>
          <div v-if="detail.sop.config?.intro" class="chat-intro">{{ detail.sop.config.intro }}</div>

          <div ref="chatEl" class="chat-body">
            <template v-for="(m, i) in messages" :key="i">
              <div v-if="m.kind === 'ai'" class="chat-msg ai">
                <span class="ai-avatar">客</span>
                <div class="ai-bubble" :class="{ current: m.current }">
                  <div class="ai-node">{{ m.nodeTitle }}<span v-if="m.current" class="ai-cur-tag">当前步骤</span></div>
                  <div class="msg-text">{{ m.text }}</div>
                  <div v-if="m.hint" class="ai-hint"><Info :size="12" /> 提示：{{ m.hint }}</div>
                </div>
              </div>
              <div v-else class="chat-msg me">
                <div class="me-bubble">
                  <div class="msg-text">{{ m.text }}</div>
                  <div class="me-meta">
                    <span :class="{ ok: m.passed, bad: !m.passed }">{{ m.passed ? '要点命中' : m.forced ? '已达尝试上限' : '要点不足' }}</span>
                    <span class="me-dur" title="本题作答用时">{{ fmtMs(m.elapsedMs || 0) }}</span>
                    <b>+{{ m.awarded }} / {{ m.maxScore }} 分</b>
                  </div>
                </div>
              </div>
            </template>
            <div v-if="!detail.logs.length && !submitting" class="chat-empty">
              <div class="ce-ico"><Workflow :size="22" /></div>
              <div class="ce-title">{{ detail.current ? `当前步骤：${detail.current.title}` : '准备开始作答' }}</div>
              <p>{{ detail.current?.prompt || '请按照流程提示逐题作答，系统会实时评分。' }}</p>
              <ul>
                <li>按流程要点作答，命中关键要点即可得分</li>
                <li>右下角实时查看要点命中、话术纠错</li>
                <li>可用左下角麦克风语音输入，或直接输入文字</li>
              </ul>
            </div>
            <div v-if="submitting" class="chat-msg ai">
              <span class="ai-avatar">客</span>
              <div class="ai-bubble typing"><span class="typing-dots"><i></i><i></i><i></i></span> 正在评分…</div>
            </div>
          </div>

          <div v-if="errorMsg" class="sop-compliance"><XCircle :size="14" /> {{ errorMsg }}</div>
          <div class="voice-panel">
            <button class="big-mic" :class="{ rec: recording }" :disabled="submitting || !detail.current" @click="toggleMic">
              <MicOff v-if="recording" :size="26" />
              <Mic v-else :size="26" />
            </button>
            <div class="vp-text">
              <b>{{ recording ? '正在聆听，点击结束' : '点击按钮语音作答' }}</b>
              <span>{{ recording ? '请清晰说出你的回答，结束后可编辑再提交' : '语音优先，也可以在下方输入文字兜底' }}</span>
            </div>
            <div v-if="recording" class="vp-meter"><i :style="{ width: volumeNow + '%' }"></i></div>
          </div>
          <div class="chat-input-bar">
            <input
              ref="inputEl"
              v-model="input"
              class="chat-input"
              :disabled="submitting || !detail.current"
              :placeholder="recording ? '正在聆听，请说话…' : detail.current ? '输入你的回答，按 Enter 提交（Ctrl+Enter 也可）' : '本步骤已完成'"
              @input="errorMsg = ''"
              @keydown="onKeydown"
            />
            <button class="send-btn" :disabled="!input.trim() || submitting || !detail.current" @click="submit">
              <Send :size="15" />
            </button>
          </div>
          <div class="chat-foot-tip">关键要点命中 ≥ 50% 通过本步骤；多次作答取最高得分；右侧实时显示要点命中与话术纠错。</div>
        </section>

        <!-- 右：实时自查与解析 -->
        <aside class="pr-right">
          <div class="card insight-card">
            <div class="ic-title"><Sparkles :size="15" /> 实时自查与解析</div>
            <div v-if="!activeResult" class="ic-empty">
              <div class="ic-empty-ico"><Sparkles :size="20" /></div>
              提交回答后，这里会实时显示：
              <ul>
                <li>关键字命中与缺失要点</li>
                <li>与标准话术的相似度</li>
                <li>得分变化与话术纠错建议</li>
              </ul>
            </div>
            <template v-else>
              <div class="ic-head">
                <span class="ic-pass" :class="{ fail: !activeResult.passed }">
                  <CheckCircle2 v-if="activeResult.passed" :size="13" />
                  <XCircle v-else :size="13" />
                  {{ activeResult.passed ? '要点命中' : activeResult.forced ? '已达最大尝试' : '要点不足' }}
                </span>
                <span class="ic-gain">+{{ activeResult.awarded }} / {{ activeResult.maxScore }} 分</span>
              </div>
              <div class="ic-node">{{ activeResult.nodeTitle }}</div>

              <div class="ic-block">
                <div class="ic-label">关键字命中</div>
                <div class="ic-chips">
                  <span v-for="k in activeResult.matchedKeywords" :key="k" class="chip hit">{{ k }} ✓</span>
                  <span v-for="k in activeResult.missingKeywords" :key="k" class="chip miss">{{ k }} ✗</span>
                  <span v-if="!activeResult.matchedKeywords.length && !activeResult.missingKeywords.length" class="chip none">本题未设置关键词</span>
                </div>
              </div>

              <div class="ic-metrics">
                <div><b>{{ activeResult.similarity }}%</b><span>话术相似度</span></div>
                <div><b>{{ activeResult.speed }}</b><span>字 / 分钟</span></div>
                <div><b :class="'sp-' + (activeResult.speedHint === '适中' ? 'ok' : 'warn')">{{ activeResult.speedHint }}</b><span>作答语速</span></div>
              </div>

              <div class="ic-block">
                <div class="ic-label">评分反馈</div>
                <div class="ic-feedback">{{ activeResult.feedback }}</div>
              </div>
              <div v-if="activeResult.suggestion" class="ic-block">
                <div class="ic-label">话术纠错</div>
                <div class="ic-suggest">{{ activeResult.suggestion }}</div>
              </div>
              <div class="ic-attempt">
                第 {{ activeResult.attempts }} 次作答{{ activeResult.attempts >= activeResult.maxAttempts ? '（已达最大尝试次数）' : '' }}
                <template v-if="lastResult?.nextNodeId"> · 下一步：{{ detail.sop.nodes.find((n) => n.id === lastResult?.nextNodeId)?.title }}</template>
              </div>
            </template>
          </div>

          <div class="card quality-card">
            <div class="rc-title">质检四项</div>
            <div class="q-list">
              <div v-for="q in quality" :key="q.key" class="q-item" :class="[q.state, { disabled: q.disabled }]">
                <span class="q-label">{{ q.label }}</span>
                <b class="q-val">{{ q.value }}</b>
                <span class="q-hint">{{ q.hint }}</span>
              </div>
            </div>
            <div class="q-tip">语速 / 音量 / 抢插话由前端实时计算；情绪识别规划中，暂不展示结果。</div>
          </div>

          <div class="card rule-card">
            <div class="rc-title">评分规则</div>
            <ul>
              <li>每个流程节点配置关键要点，命中比例决定得分（命中 ≥ 50% 通过）。</li>
              <li>同一节点可多次作答，取最高一次计入总分。</li>
              <li>超出最多尝试次数会自动进入下一步，得分按实际命中计算。</li>
              <li>话术相似度用于纠错提示，不直接计分。</li>
              <li>达到通关分即通过本次 SOP 考核；考试记录可在学习中心「考试」查看。</li>
            </ul>
          </div>
        </aside>
      </div>
    </template>
  </div>
</template>

<style scoped>
.sop-practice { min-height: 100vh; width: 100%; padding: 14px 22px 22px; }
.done-analysis { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; margin-bottom: 14px; }
.da-card { background: #fff; border: 1px solid #edf1f8; border-radius: 13px; padding: 14px 16px; display: flex; flex-direction: column; align-items: center; gap: 8px; }
.da-title { align-self: flex-start; font-size: 13.5px; font-weight: 700; color: #1f2d44; }
.da-empty { padding: 30px 0; font-size: 12.5px; color: #a3aebe; }
.da-comment { margin: 0; align-self: flex-start; font-size: 13px; color: #46566e; line-height: 1.85; }
.da-quality { display: flex; flex-wrap: wrap; gap: 6px; align-self: flex-start; margin-top: 4px; }
.da-q { font-size: 11.5px; border-radius: 999px; padding: 3px 9px; background: #f1f4f9; color: #7b8aa0; }
.da-q.ok { background: #e9f9f0; color: #159a5c; }
.da-q.warn { background: #fff4e6; color: #d98a24; }
.chat-exam { display: inline-flex; align-items: center; gap: 4px; font-size: 12.5px; font-weight: 700; color: #2f6bff; background: #eaf2ff; border-radius: 999px; padding: 3px 10px; }
.chat-exam.warn { color: #d0523d; background: #fff1ee; animation: pulse 1s ease infinite; }
@keyframes pulse { 50% { opacity: 0.65; } }
.me-dur { font-size: 11px; color: #98a4b8; }
.voice-panel { display: flex; align-items: center; gap: 14px; margin: 0 14px 8px; padding: 10px 14px; background: linear-gradient(100deg, #f4f8ff, #f6f4ff); border: 1px solid #e9effc; border-radius: 13px; position: relative; }
.big-mic { width: 62px; height: 62px; border-radius: 50%; border: none; background: linear-gradient(140deg, #5b93ff, #2f6bff); color: #fff; display: inline-flex; align-items: center; justify-content: center; cursor: pointer; flex: none; box-shadow: 0 8px 20px rgba(47, 107, 255, 0.3); transition: all 0.16s; }
.big-mic:hover { transform: scale(1.04); }
.big-mic:disabled { opacity: 0.5; cursor: not-allowed; transform: none; }
.big-mic.rec { background: linear-gradient(140deg, #ff7a70, #f0564c); box-shadow: 0 8px 20px rgba(240, 86, 76, 0.34); animation: pulse 1.2s ease infinite; }
.vp-text { display: flex; flex-direction: column; gap: 3px; min-width: 0; }
.vp-text b { font-size: 13.5px; color: #26364e; }
.vp-text span { font-size: 11.5px; color: #8b99ad; }
.vp-meter { position: absolute; right: 14px; bottom: 12px; width: 110px; height: 5px; border-radius: 999px; background: #e6edf9; overflow: hidden; }
.vp-meter i { display: block; height: 100%; border-radius: 999px; background: linear-gradient(90deg, #6aa0ff, #2f6bff); transition: width 0.18s; }
.quality-card { padding: 13px 15px; }
.q-list { display: grid; grid-template-columns: 1fr 1fr; gap: 7px; margin-top: 8px; }
.q-item { display: flex; flex-direction: column; gap: 2px; background: #fafcff; border: 1px solid #eef2fa; border-radius: 9px; padding: 7px 9px; }
.q-item.disabled { opacity: 0.6; }
.q-label { font-size: 11px; color: #8b99ad; }
.q-val { font-size: 13px; color: #2b3b53; }
.q-hint { font-size: 11px; color: #8b99ad; }
.q-item.ok .q-hint { color: #159a5c; }
.q-item.warn .q-hint { color: #d98a24; }
.q-tip { margin-top: 8px; font-size: 11px; color: #98a4b8; line-height: 1.6; }
@media (max-width: 1000px) { .done-analysis { grid-template-columns: 1fr; } }
.sp-loading { min-height: 70vh; display: flex; align-items: center; justify-content: center; gap: 8px; font-size: 13px; color: #7c8aa0; }

/* ======== 结果页 ======== */
.done-page { width: 100%; max-width: 1280px; margin: 0 auto; }
.done-head { display: flex; align-items: center; gap: 12px; margin-bottom: 14px; }
.done-back { display: inline-flex; align-items: center; gap: 5px; height: 34px; padding: 0 12px; border-radius: 9px; background: #fff; border: 1px solid #e2e9f5; color: #46566e; font-size: 12.5px; cursor: pointer; }
.done-back:hover { color: var(--blue); border-color: var(--blue-line); }
.done-title { display: flex; align-items: center; gap: 6px; font-size: 17px; font-weight: 700; color: #1f2d44; }
.done-spacer { flex: 1; }
.done-card { background: #fff; border: 1px solid #edf1f8; border-radius: 16px; padding: 26px 28px; box-shadow: 0 10px 30px rgba(60, 90, 160, 0.07); }
.done-top { display: flex; align-items: center; gap: 28px; flex-wrap: wrap; }
.score-ring { position: relative; width: 140px; height: 140px; flex: none; }
.ring-center { position: absolute; inset: 0; display: flex; flex-direction: column; align-items: center; justify-content: center; }
.ring-center b { font-size: 36px; font-weight: 800; color: #1f2d44; line-height: 1; }
.ring-center span { margin-top: 5px; font-size: 12px; color: #8b99ad; }
.done-info { flex: 1; min-width: 260px; }
.done-status { display: inline-flex; align-items: center; gap: 6px; font-size: 18px; font-weight: 800; color: #159a5c; }
.done-status.fail { color: #d98a1f; }
.done-meta { display: flex; gap: 8px; flex-wrap: wrap; margin-top: 12px; }
.done-meta span { font-size: 12.5px; color: #7b8aa0; background: #f6f9ff; border: 1px solid #eaf0fb; border-radius: 8px; padding: 4px 10px; }
.done-meta b { color: #2f58c8; }
.done-desc { margin-top: 12px; font-size: 12.5px; color: #6b7c93; line-height: 1.75; }
.done-actions { display: flex; gap: 10px; margin-top: 14px; }
.done-actions .pill-btn { height: 38px; padding: 0 18px; font-size: 13px; display: inline-flex; align-items: center; gap: 5px; }
.done-steps { margin-top: 24px; }
.done-steps-title { display: flex; align-items: center; gap: 6px; font-size: 14px; font-weight: 700; color: #22324a; margin-bottom: 10px; }
.done-table { width: 100%; border-collapse: collapse; }
.done-table th { text-align: left; background: #f7faff; font-size: 12px; font-weight: 600; color: #7d8da4; padding: 9px 12px; border-bottom: 1px solid #edf2fa; white-space: nowrap; }
.done-table td { padding: 10px 12px; font-size: 12.5px; color: #3b4b63; border-bottom: 1px solid #f3f6fb; }
.done-table tr:last-child td { border-bottom: none; }
.done-table .strong { font-weight: 700; color: #1f2d44; }
.st-tag { display: inline-block; font-size: 11px; padding: 2px 8px; border-radius: 999px; }
.st-tag.ok { background: #e8f8ef; color: #159a5c; }
.st-tag.fail { background: #fff1ee; color: #d0523d; }
.st-tag.none { background: #f1f4fa; color: #8493a9; }

/* ======== 进行中三栏 ======== */
.pr-wrap { display: grid; grid-template-columns: minmax(280px, 320px) minmax(0, 1fr) minmax(300px, 360px); gap: 16px; align-items: start; width: 100%; max-width: 2200px; margin: 0 auto; }
.pr-left, .pr-right { display: flex; flex-direction: column; gap: 12px; position: sticky; top: 14px; max-height: calc(100vh - 28px); overflow-y: auto; padding-bottom: 2px; }
.pr-left .card, .pr-right .card { padding: 14px 15px; }
.score-card { background: linear-gradient(150deg, #f4f8ff, #fff); }
.sc-label { font-size: 11.5px; color: #8b99ad; }
.sc-score { margin-top: 4px; font-size: 38px; font-weight: 800; color: #1f2d44; line-height: 1.1; }
.sc-score i { font-style: normal; font-size: 13px; font-weight: 400; color: #93a0b4; margin-left: 4px; }
.sc-meta { margin-top: 5px; font-size: 11.5px; color: #7b8aa0; }
.sc-bar { height: 7px; border-radius: 4px; background: #e6eefb; overflow: hidden; margin-top: 10px; }
.sc-bar i { display: block; height: 100%; border-radius: 4px; background: linear-gradient(90deg, #6aa0ff, #2f6bff); transition: width 0.3s; }
.sc-progress { margin-top: 6px; font-size: 11.5px; color: #5c7091; }

.oc-title { display: flex; align-items: center; justify-content: space-between; font-size: 13px; font-weight: 700; color: #22324a; margin-bottom: 8px; }
.oc-title span { font-size: 11px; font-weight: 600; color: #2f6bff; background: #ebf2ff; border-radius: 999px; padding: 1px 8px; }
.oc-item { display: flex; align-items: center; gap: 8px; padding: 8px 6px; border-radius: 9px; }
.oc-item.current { background: #f2f7ff; }
.oc-idx { width: 20px; height: 20px; border-radius: 50%; border: 1.5px solid #cfdaea; color: #98a4b8; font-size: 10.5px; font-weight: 700; display: inline-flex; align-items: center; justify-content: center; flex: none; background: #fff; }
.oc-item.done .oc-idx { background: #22b573; border-color: #22b573; color: #fff; }
.oc-item.current .oc-idx { border-color: #2f6bff; color: #2f6bff; }
.oc-main { flex: 1; min-width: 0; }
.oc-name { font-size: 12.5px; color: #3b4b63; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.oc-item.current .oc-name { color: #2f6bff; font-weight: 700; }
.oc-item.done .oc-name { color: #5f7a6d; }
.oc-sub { margin-top: 2px; font-size: 10.5px; color: #9aa7ba; }
.oc-cur { font-size: 10px; color: #2f6bff; background: #e4eeff; border-radius: 4px; padding: 1px 5px; flex: none; }
.outline-tip { display: flex; gap: 6px; font-size: 11.5px; color: #8b99ad; line-height: 1.65; padding: 0 4px; }

.chat-card { display: flex; flex-direction: column; min-height: calc(100vh - 36px); max-height: calc(100vh - 36px); padding: 0 !important; overflow: hidden; }
.chat-empty { margin: 14px auto 6px; max-width: 520px; text-align: center; padding: 20px 24px; border-radius: 14px; background: #f7faff; border: 1px dashed #d9e5f8; }
.ce-ico { width: 46px; height: 46px; margin: 0 auto 10px; border-radius: 14px; background: #e9f1ff; color: #2f6bff; display: flex; align-items: center; justify-content: center; }
.ce-title { font-size: 14px; font-weight: 700; color: #22324a; }
.chat-empty p { margin-top: 6px; font-size: 13px; line-height: 1.7; color: #4f6079; }
.chat-empty ul { margin-top: 10px; display: inline-flex; flex-direction: column; gap: 4px; text-align: left; font-size: 12px; color: #7b8aa0; }
.chat-empty li::before { content: '·'; margin-right: 6px; color: #2f6bff; font-weight: 700; }
.chat-head { flex: none; display: flex; align-items: center; gap: 10px; padding: 12px 16px 10px; border-bottom: 1px solid #f0f3f9; }
.chat-back { display: inline-flex; align-items: center; gap: 4px; height: 30px; padding: 0 9px; border-radius: 8px; border: 1px solid #e6ecf6; background: #fff; color: #5c6d85; font-size: 12px; cursor: pointer; flex: none; }
.chat-back:hover { color: var(--blue); border-color: var(--blue-line); }
.chat-title { flex: 1; min-width: 0; display: flex; align-items: center; gap: 5px; font-size: 14px; font-weight: 700; color: #1f2d44; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.chat-cur-step { font-size: 11px; font-weight: 600; color: #2f6bff; background: #ebf2ff; border-radius: 5px; padding: 2px 7px; margin-left: 5px; }
.chat-right { display: flex; align-items: center; gap: 10px; flex: none; }
.chat-timer { display: inline-flex; align-items: center; gap: 4px; font-size: 12px; color: #7b8aa0; white-space: nowrap; }
.chat-finish { height: 30px; padding: 0 11px; border-radius: 8px; border: 1px solid #ffd9d0; background: #fff6f4; color: #d0523d; font-size: 12px; cursor: pointer; }
.chat-finish:hover { background: #ffefeb; }
.chat-finish:disabled { opacity: 0.6; }
.chat-intro { flex: none; margin: 8px 16px 0; font-size: 12px; color: #6d7f99; background: #f6f9ff; border-radius: 8px; padding: 7px 10px; line-height: 1.6; }
.chat-body { flex: 1; overflow-y: auto; padding: 14px 18px 8px; display: flex; flex-direction: column; gap: 11px; }
.chat-msg { display: flex; align-items: flex-start; gap: 7px; max-width: 88%; }
.chat-msg.me { align-self: flex-end; justify-content: flex-end; }
.chat-msg.ai { align-self: flex-start; }
.ai-avatar { width: 30px; height: 30px; border-radius: 50%; background: linear-gradient(140deg, #c9dcff, #9fbcff); color: #2f58c8; font-size: 12px; font-weight: 700; display: inline-flex; align-items: center; justify-content: center; flex: none; }
.ai-bubble { background: #f4f7fd; border: 1px solid #ebf0fa; border-radius: 12px; padding: 8px 11px; font-size: 13px; line-height: 1.7; color: #2c3b52; }
.ai-node { font-size: 11px; font-weight: 700; color: #3b70f0; margin-bottom: 3px; }
.ai-hint { margin-top: 5px; display: flex; align-items: center; gap: 4px; font-size: 11px; color: #b07a1c; background: #fff8ec; border-radius: 6px; padding: 3px 7px; }
.msg-text { white-space: pre-wrap; word-break: break-word; }
.me-bubble { background: linear-gradient(120deg, #3f7dff, #5b95ff); color: #fff; border-radius: 12px 12px 4px 12px; padding: 8px 11px; font-size: 13px; line-height: 1.7; max-width: 100%; box-shadow: 0 6px 14px rgba(47, 107, 255, 0.2); }
.me-meta { display: flex; justify-content: flex-end; gap: 8px; margin-top: 4px; font-size: 10.5px; opacity: 0.92; }
.me-meta .ok { color: #d6ffe8; }
.me-meta .bad { color: #ffe4c4; }
.me-meta b { font-weight: 700; }
.ai-bubble.typing { display: flex; align-items: center; gap: 6px; color: #6b7c93; font-size: 12px; }
.ai-bubble.current { border-color: #cfe0ff; background: #f2f7ff; box-shadow: 0 0 0 3px rgba(47, 107, 255, 0.06); }
.ai-cur-tag { margin-left: 6px; font-size: 10px; font-weight: 500; color: #6b8fe0; background: #e8f1ff; border-radius: 4px; padding: 0 4px; }
.sop-compliance { flex: none; margin: 0 16px 6px; display: flex; align-items: center; gap: 6px; font-size: 12px; color: #c84532; background: #fff2ef; border: 1px solid #ffd9d1; border-radius: 8px; padding: 7px 10px; }
.chat-input-bar { flex: none; display: flex; align-items: center; gap: 8px; margin: 6px 16px 0; padding: 5px 8px 5px 6px; background: #f7f9fd; border: 1px solid #edf1f9; border-radius: 999px; }
.chat-input-bar:focus-within { border-color: var(--blue-line); background: #fff; }
.mic-btn { width: 32px; height: 32px; border-radius: 50%; background: #eaf1ff; color: #2f6bff; display: inline-flex; align-items: center; justify-content: center; flex: none; border: none; cursor: pointer; }
.mic-btn.rec { background: #ffe9e9; color: #f25555; animation: pulse 1.1s infinite; }
.chat-input { flex: 1; border: none; outline: none; background: transparent; font-size: 13px; height: 30px; min-width: 0; color: #2c3d55; }
.chat-input::placeholder { color: #a9b5c6; font-size: 12px; }
.send-btn { width: 32px; height: 32px; border-radius: 50%; background: var(--pill-grad); color: #fff; display: inline-flex; align-items: center; justify-content: center; flex: none; border: none; cursor: pointer; box-shadow: 0 4px 12px rgba(47, 107, 255, 0.28); }
.send-btn:disabled { opacity: 0.35; box-shadow: none; cursor: not-allowed; }
.chat-foot-tip { flex: none; padding: 7px 16px 11px; font-size: 11px; color: #9aa7ba; text-align: center; }

.ic-title { display: flex; align-items: center; gap: 6px; font-size: 13.5px; font-weight: 700; color: #22324a; margin-bottom: 10px; }
.ic-empty { font-size: 12px; color: #8b99ad; line-height: 1.75; text-align: center; padding: 10px 4px 6px; }
.ic-empty-ico { width: 44px; height: 44px; border-radius: 13px; background: #f1f6ff; color: #6b8fe0; display: flex; align-items: center; justify-content: center; margin: 0 auto 8px; }
.ic-empty ul { text-align: left; margin: 8px 0 0; padding-left: 18px; }
.ic-empty li { margin-bottom: 3px; }
.ic-head { display: flex; align-items: center; gap: 8px; }
.ic-pass { display: inline-flex; align-items: center; gap: 3px; font-size: 11.5px; font-weight: 700; padding: 2px 8px; border-radius: 999px; background: #e8f8ef; color: #159a5c; }
.ic-pass.fail { background: #fff3e3; color: #c9821c; }
.ic-gain { margin-left: auto; font-size: 15px; font-weight: 800; color: #2f58c8; }
.ic-node { margin-top: 6px; font-size: 11.5px; color: #8b99ad; }
.ic-block { margin-top: 10px; }
.ic-label { font-size: 11px; color: #93a0b4; margin-bottom: 5px; }
.ic-chips { display: flex; flex-wrap: wrap; gap: 4px; }
.chip { font-size: 11px; border-radius: 5px; padding: 2px 7px; }
.chip.hit { color: #159a5c; background: #eaf9f1; }
.chip.miss { color: #d0523d; background: #fff1ee; }
.chip.none { color: #93a0b4; background: #f4f7fb; }
.ic-metrics { display: grid; grid-template-columns: repeat(3, 1fr); gap: 6px; margin-top: 10px; background: #f8faff; border: 1px solid #eef3fb; border-radius: 9px; padding: 8px 4px; }
.ic-metrics > div { text-align: center; }
.ic-metrics b { display: block; font-size: 15px; font-weight: 800; color: #2f58c8; }
.ic-metrics b.sp-ok { color: #159a5c; }
.ic-metrics b.sp-warn { color: #c9821c; }
.ic-metrics span { font-size: 10px; color: #93a0b4; }
.ic-feedback { font-size: 12px; color: #40516a; line-height: 1.65; background: #f8faff; border-radius: 8px; padding: 7px 9px; }
.ic-suggest { font-size: 12px; color: #8a5a12; line-height: 1.65; background: #fff8ec; border-radius: 8px; padding: 7px 9px; }
.ic-attempt { margin-top: 9px; font-size: 11px; color: #9aa7ba; line-height: 1.6; }
.rule-card ul { margin: 0; padding-left: 16px; display: flex; flex-direction: column; gap: 4px; }
.rule-card li { font-size: 11.5px; color: #7b8aa0; line-height: 1.65; }
.rc-title { font-size: 12.5px; font-weight: 700; color: #34455d; margin-bottom: 7px; }

@keyframes pulse { 0%, 100% { box-shadow: 0 0 0 0 rgba(242, 85, 85, 0.35); } 50% { box-shadow: 0 0 0 5px rgba(242, 85, 85, 0); } }
@media (max-width: 1280px) {
  .pr-wrap { grid-template-columns: minmax(230px, 270px) minmax(0, 1fr); }
  .pr-right { grid-column: 1 / -1; position: static; flex-direction: row; max-height: none; overflow: visible; }
  .pr-right .card { flex: 1; }
}
@media (max-width: 960px) {
  .sop-practice { padding: 10px 12px 18px; }
  .pr-wrap { grid-template-columns: 1fr; }
  .pr-left, .pr-right { position: static; max-height: none; overflow: visible; }
  .pr-right { flex-direction: column; }
  .chat-card { min-height: 70vh; max-height: none; }
  .done-top { gap: 16px; }
}
</style>
