import { ref } from 'vue'
import { api } from '@/api'
import { toast } from '@/composables/feedback'

/** 将当前 HTTP 页面地址转换为可用的 HTTPS 地址（23791 端口已支持 HTTP/HTTPS 同端口复用）。 */
export function httpsUrlForCurrentPage(): string {
  const loc = window.location
  if (loc.protocol === 'https:') return loc.href
  const host = loc.hostname || '127.0.0.1'
  const port = loc.port || '23791'
  return `https://${host}:${port}${loc.pathname}${loc.search}${loc.hash}`
}

export function isInsecureHttp(): boolean {
  return window.location.protocol === 'http:' && !window.isSecureContext
}

export interface SpeechInputOptions {
  /** 静音自动结束后回调（说话停顿约 1.4 秒） */
  onAutoText?: (text: string, audioUrl?: string) => void
  /** 实时音量（0-100），用于语音面板展示 */
  onLevel?: (level: number) => void
  /** 说话后静音多久自动结束，默认 1400ms；传 0 关闭自动结束 */
  autoSilenceMs?: number
  /** 单次录音最长时长，默认 30s */
  maxMs?: number
}

/**
 * 服务端语音转文字录音器：
 * 基于 MediaRecorder 采集麦克风 → 上传 /api/asr/transcribe → 返回文本。
 * 仍保留说话后静音自动结束，兼容手机与桌面 Chrome / Edge / Safari。
 */
export function useSpeechInput(options: SpeechInputOptions = {}) {
  const recording = ref(false)
  const transcribing = ref(false)
  /** 最近一次识别返回的原始录音地址 */
  const lastAudioUrl = ref('')

  let stream: MediaStream | null = null
  let recorder: MediaRecorder | null = null
  let chunks: BlobPart[] = []
  let audioCtx: AudioContext | null = null
  let analyser: AnalyserNode | null = null
  let vadTimer: number | undefined
  let maxTimer: number | undefined
  let session = 0
  let spoken = false
  let silenceSince = 0

  function clearMeters() {
    if (vadTimer) window.clearInterval(vadTimer)
    if (maxTimer) window.clearTimeout(maxTimer)
    vadTimer = undefined
    maxTimer = undefined
    analyser = null
    try {
      audioCtx?.close?.()
    } catch (e) {
      /* ignore */
    }
    audioCtx = null
    options.onLevel?.(0)
  }

  function releaseStream() {
    try {
      stream?.getTracks().forEach((t) => t.stop())
    } catch (e) {
      /* ignore */
    }
    stream = null
  }

  function setupVad() {
    const AC = (window as any).AudioContext || (window as any).webkitAudioContext
    if (!AC || !stream) return
    try {
      audioCtx = new AC()
      const source = audioCtx.createMediaStreamSource(stream)
      analyser = audioCtx.createAnalyser()
      analyser.fftSize = 512
      source.connect(analyser)
      const buf = new Float32Array(analyser.fftSize)
      // 静音判定延长到 2.4 秒：给说话停顿、换气留出余量，避免半句话被切断
      const silenceMs = options.autoSilenceMs ?? 2400
      let noiseFloor = 0.012
      let speechStartedAt = 0
      let lastVoiceAt = 0
      vadTimer = window.setInterval(() => {
        if (!analyser || !recording.value) return
        analyser.getFloatTimeDomainData(buf)
        let sum = 0
        for (let i = 0; i < buf.length; i++) sum += buf[i] * buf[i]
        const rms = Math.sqrt(sum / buf.length)
        options.onLevel?.(Math.min(100, Math.round(rms * 500)))
        if (silenceMs <= 0) return
        const now = Date.now()
        // 自适应环境噪音：持续轻微波动只更新底噪，不当作有效说话
        const threshold = Math.max(0.02, noiseFloor * 2.6)
        if (rms > threshold) {
          spoken = true
          speechStartedAt = speechStartedAt || now
          lastVoiceAt = now
          silenceSince = 0
        } else {
          if (rms < 0.04) noiseFloor = noiseFloor * 0.92 + rms * 0.08
          if (spoken) {
            const quietFrom = lastVoiceAt || speechStartedAt || now
            if (!silenceSince) silenceSince = now
            const speechLongEnough = now - speechStartedAt >= 500
            const quietLongEnough = now - quietFrom >= silenceMs && now - silenceSince >= silenceMs
            if (speechLongEnough && quietLongEnough) void finish(true)
          }
        }
      }, 100)
    } catch (e) {
      /* 音量检测不可用时仅手动结束 */
    }
  }

  async function start(): Promise<boolean> {
    if (recording.value) return true
    if (transcribing.value) return false
    const inIframe = (() => {
      try {
        return window.self !== window.top
      } catch (e) {
        return true
      }
    })()
    if (!window.isSecureContext) {
      toast('语音输入需要安全连接，正在切换到 HTTPS；若提示证书风险请点「高级 → 继续前往」', 'info', 3600)
      window.setTimeout(() => {
        const url = httpsUrlForCurrentPage()
        if (inIframe) window.open(url, '_blank', 'noopener')
        else window.location.href = url
      }, 500)
      return false
    }
    if (typeof navigator.mediaDevices?.getUserMedia !== 'function' || typeof MediaRecorder === 'undefined') {
      if (inIframe) {
        toast('当前嵌入页面未开放麦克风权限，正在新窗口打开本页面，请在新窗口中使用语音输入', 'info', 3600)
        window.setTimeout(() => window.open(window.location.href, '_blank', 'noopener'), 500)
      } else {
        toast('当前浏览器不支持麦克风录音，请改用 Chrome / Edge / Safari 最新版，或使用文字输入', 'info', 3600)
      }
      return false
    }
    try {
      stream = await navigator.mediaDevices.getUserMedia({ audio: true })
    } catch (e: any) {
      if (e?.name === 'NotAllowedError' || e?.name === 'SecurityError') toast('请允许浏览器使用麦克风', 'error')
      else if (e?.name === 'NotFoundError') toast('未检测到麦克风设备', 'error')
      else toast('麦克风启动失败，请检查设备与权限', 'error')
      return false
    }
    const mime = MediaRecorder.isTypeSupported?.('audio/webm;codecs=opus')
      ? 'audio/webm;codecs=opus'
      : MediaRecorder.isTypeSupported?.('audio/mp4')
        ? 'audio/mp4'
        : ''
    try {
      recorder = mime ? new MediaRecorder(stream, { mimeType: mime }) : new MediaRecorder(stream)
    } catch (e) {
      releaseStream()
      toast('当前浏览器不支持录音，请改用文字输入', 'error')
      return false
    }
    chunks = []
    recorder.ondataavailable = (ev: BlobEvent) => {
      if (ev.data && ev.data.size > 0) chunks.push(ev.data)
    }
    recorder.start(250)
    session += 1
    const mySession = session
    recording.value = true
    spoken = false
    silenceSince = 0
    lastAudioUrl.value = ''
    setupVad()
    const maxMs = options.maxMs ?? 45000
    if (maxMs > 0) {
      maxTimer = window.setTimeout(() => {
        if (recording.value && mySession === session) void finish(true)
      }, maxMs)
    }
    return true
  }

  async function finish(auto: boolean): Promise<string | null> {
    if (!recording.value) return null
    const mySession = session
    recording.value = false
    clearMeters()
    const mr = recorder
    recorder = null
    let blob: Blob | null = null
    if (mr) {
      blob = await new Promise<Blob>((resolve) => {
        let settled = false
        const done = () => {
          if (settled) return
          settled = true
          releaseStream()
          resolve(new Blob(chunks, { type: mr.mimeType || 'audio/webm' }))
        }
        mr.onstop = done
        try {
          if (mr.state !== 'inactive') mr.stop()
          else done()
        } catch (e) {
          done()
        }
      })
    } else {
      releaseStream()
    }
    chunks = []
    if (!blob || blob.size < 512) {
      if (auto) toast('没有录到有效语音，请重试', 'info')
      return null
    }
    if (mySession !== session) return null
    transcribing.value = true
    try {
      const res = await api.transcribeSpeech(blob)
      const text = (res.text || '').trim()
      if (mySession !== session) return null
      if (!text) {
        toast('没有识别到语音内容，请靠近麦克风重试', 'info')
        return null
      }
      lastAudioUrl.value = res.audioUrl || ''
      if (auto) options.onAutoText?.(text, res.audioUrl || '')
      return text
    } catch (e: any) {
      if (mySession === session) toast(e?.message || '语音识别失败，请重试或使用文字输入', 'error')
      return null
    } finally {
      if (mySession === session) transcribing.value = false
    }
  }

  /** 手动结束录音并上传识别，返回文本（不触发 onAutoText） */
  function stop(): Promise<string | null> {
    if (!recording.value) return Promise.resolve(null)
    return finish(false)
  }

  /** 取消录音（不识别、不上传） */
  function cancel() {
    session += 1
    clearMeters()
    recording.value = false
    transcribing.value = false
    const mr = recorder
    recorder = null
    chunks = []
    if (mr) {
      mr.onstop = null
      try {
        if (mr.state !== 'inactive') mr.stop()
      } catch (e) {
        /* ignore */
      }
    }
    releaseStream()
  }

  return { recording, transcribing, lastAudioUrl, start, stop, cancel }
}
