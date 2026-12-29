import { ref } from 'vue'
import { getToken } from '@/api/client'
import { toast } from '@/composables/feedback'
import { httpsUrlForCurrentPage } from '@/composables/useSpeechInput'

const TARGET_RATE = 16000

/**
 * 流式语音识别：浏览器采集 16k PCM → WebSocket 转发后端 → 火山 Seed-ASR Realtime。
 * 边说边回传 partial 文本，手动结束录音后返回最终文本与原始录音地址。
 */
export function useStreamingSpeech(options: {
  onPartial?: (text: string) => void
  onSegment?: (text: string, audioUrl: string) => void
  onError?: (message: string) => void
} = {}) {
  const recording = ref(false)
  const transcribing = ref(false)
  const partial = ref('')
  const lastAudioUrl = ref('')

  let ws: WebSocket | null = null
  let stream: MediaStream | null = null
  let audioCtx: AudioContext | null = null
  let processor: ScriptProcessorNode | null = null
  let source: MediaStreamAudioSourceNode | null = null
  let sink: GainNode | null = null
  let pendingBytes = new Uint8Array(0)
  let stopResolve: ((res: { text: string; audioUrl: string } | null) => void) | null = null
  let partialTimer: number | undefined
  let stopping = false
  let activeSession = 0
  let muted = false
  let callMode = false

  function bytesToBase64(bytes: Uint8Array): string {
    let binary = ''
    const step = 0x8000
    for (let i = 0; i < bytes.length; i += step) {
      binary += String.fromCharCode.apply(null, Array.from(bytes.subarray(i, i + step)) as unknown as number[])
    }
    return btoa(binary)
  }

  function flushAudio(force = false) {
    if (muted || !ws || ws.readyState !== WebSocket.OPEN) return
    if (!pendingBytes.length) return
    if (!force && pendingBytes.length < 2400) return
    const chunk = pendingBytes
    pendingBytes = new Uint8Array(0)
    try {
      ws.send(JSON.stringify({ type: 'audio', audio: bytesToBase64(chunk) }))
    } catch {
      /* ignore */
    }
  }

  function cleanupAudio() {
    try {
      processor?.disconnect()
      source?.disconnect()
      sink?.disconnect()
    } catch {
      /* ignore */
    }
    processor = null
    source = null
    sink = null
    if (audioCtx) {
      try {
        audioCtx.close()
      } catch {
        /* ignore */
      }
      audioCtx = null
    }
    try {
      stream?.getTracks().forEach((t) => t.stop())
    } catch {
      /* ignore */
    }
    stream = null
    pendingBytes = new Uint8Array(0)
  }

  function cleanupAll() {
    cleanupAudio()
    if (partialTimer) window.clearInterval(partialTimer)
    partialTimer = undefined
    if (ws) {
      const old = ws
      ws = null
      try {
        old.onopen = null
        old.onmessage = null
        old.onerror = null
        old.onclose = null
        old.close()
      } catch {
        /* ignore */
      }
    }
    recording.value = false
    transcribing.value = false
  }

  function openSocket(): Promise<WebSocket> {
    return new Promise((resolve, reject) => {
      const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
      const token = getToken()
      const socket = new WebSocket(`${proto}//${window.location.host}/api/asr/stream?token=${encodeURIComponent(token)}`)
      socket.binaryType = 'arraybuffer'
      ws = socket
      let opened = false
      socket.onopen = () => {
        opened = true
        resolve(socket)
      }
      socket.onerror = () => {
        if (!opened) reject(new Error('ws_error'))
      }
      socket.onclose = (ev) => {
        if (!opened) {
          reject(new Error(ev.code === 4401 ? 'auth' : 'ws_closed'))
          return
        }
        if (!stopping && stopResolve) {
          const resolveStop = stopResolve
          stopResolve = null
          resolveStop(null)
        }
      }
      socket.onmessage = (ev) => {
        let data: any
        try {
          data = JSON.parse(String(ev.data))
        } catch {
          return
        }
        if (data.type === 'partial') {
          partial.value = String(data.text || '')
          options.onPartial?.(partial.value)
        } else if (data.type === 'segment') {
          // 免提通话模式：一句话结束即可自动发送
          const segText = String(data.text || '').trim()
          const segAudioUrl = String(data.audioUrl || '')
          if (segText) {
            partial.value = ''
            options.onSegment?.(segText, segAudioUrl)
          }
        } else if (data.type === 'completed') {
          lastAudioUrl.value = String(data.audioUrl || '')
          const result = { text: String(data.text || ''), audioUrl: lastAudioUrl.value }
          partial.value = result.text
          transcribing.value = false
          const resolveStop = stopResolve
          stopResolve = null
          if (resolveStop) resolveStop(result)
          else if (result.text) options.onPartial?.(result.text)
        } else if (data.type === 'error') {
          const msg = String(data.message || '流式语音识别失败')
          if (!stopping) {
            options.onError?.(msg)
            toast(msg, 'error')
          }
        }
      }
    })
  }

  function startCapture(sourceStream: MediaStream, sessionId: number) {
    const AC = (window as any).AudioContext || (window as any).webkitAudioContext
    if (!AC) throw new Error('no_audio_context')
    audioCtx = new AC()
    stream = sourceStream
    source = audioCtx!.createMediaStreamSource(sourceStream)
    processor = audioCtx!.createScriptProcessor(2048, 1, 1)
    sink = audioCtx!.createGain()
    sink.gain.value = 0
    const inputRate = audioCtx!.sampleRate || 48000
    const ratio = inputRate / TARGET_RATE
    let phase = 0
    processor.onaudioprocess = (e: AudioProcessingEvent) => {
      if (sessionId !== activeSession || !recording.value) return
      if (muted) return
      const input = e.inputBuffer.getChannelData(0)
      const outCount = Math.max(1, Math.floor((input.length - phase) / ratio))
      const pcm16 = new Int16Array(outCount)
      for (let i = 0; i < outCount; i++) {
        const pos = phase + i * ratio
        const idx = Math.floor(pos)
        const frac = pos - idx
        const a = input[idx] ?? 0
        const b = input[idx + 1] ?? a
        const sample = a + (b - a) * frac
        const clamped = Math.max(-1, Math.min(1, sample))
        pcm16[i] = clamped < 0 ? clamped * 0x8000 : clamped * 0x7fff
      }
      phase = (phase + outCount * ratio) % ratio
      if (phase < 0) phase = 0
      const incoming = new Uint8Array(pcm16.buffer)
      const merged = new Uint8Array(pendingBytes.length + incoming.length)
      merged.set(pendingBytes, 0)
      merged.set(incoming, pendingBytes.length)
      pendingBytes = merged
      flushAudio(false)
    }
    source.connect(processor)
    processor.connect(sink)
    sink.connect(audioCtx!.destination)
  }

  async function start(asCall = false): Promise<boolean> {
    if (recording.value) return true
    if (transcribing.value) return false
    const inIframe = (() => {
      try {
        return window.self !== window.top
      } catch {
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
    if (typeof navigator.mediaDevices?.getUserMedia !== 'function' || typeof WebSocket === 'undefined') {
      if (inIframe) {
        toast('当前嵌入页面未开放麦克风权限，正在新窗口打开本页面，请在新窗口中使用语音输入', 'info', 3200)
        window.setTimeout(() => window.open(window.location.href, '_blank', 'noopener'), 400)
      } else {
        toast('当前浏览器不支持实时语音识别，请改用 Chrome / Edge / Safari 最新版', 'info', 3200)
      }
      return false
    }
    let mic: MediaStream
    try {
      mic = await navigator.mediaDevices.getUserMedia({
        audio: { channelCount: 1, echoCancellation: true, noiseSuppression: true },
      })
    } catch (e: any) {
      if (e?.name === 'NotAllowedError' || e?.name === 'SecurityError') toast('请允许浏览器使用麦克风', 'error')
      else if (e?.name === 'NotFoundError') toast('未检测到麦克风设备', 'error')
      else toast('麦克风启动失败，请检查设备与权限', 'error')
      return false
    }
    let socket: WebSocket
    try {
      socket = await openSocket()
    } catch (e: any) {
      try {
        mic.getTracks().forEach((t) => t.stop())
      } catch {
        /* ignore */
      }
      cleanupAll()
      const msg =
        e?.message === 'auth'
          ? '登录已失效，请重新登录后再使用语音输入'
          : '实时语音服务连接失败，请检查网络后重试'
      toast(msg, 'error')
      return false
    }
    activeSession += 1
    const sid = activeSession
    partial.value = ''
    lastAudioUrl.value = ''
    stopping = false
    callMode = asCall
    muted = false
    stopResolve = null
    recording.value = true
    try {
      startCapture(mic, sid)
    } catch {
      try {
        mic.getTracks().forEach((t) => t.stop())
      } catch {
        /* ignore */
      }
      cleanupAll()
      toast('当前设备无法采集音频，请改用文字输入', 'error')
      return false
    }
    // 周期性推送不足一批的尾部音频，减少延迟
    partialTimer = window.setInterval(() => {
      if (recording.value && sid === activeSession) flushAudio(true)
    }, 150)
    void socket
    return true
  }

  /** 手动结束录音：等待服务端返回最终文本与音频地址 */
  function stop(): Promise<{ text: string; audioUrl: string } | null> {
    if (!recording.value || !ws) return Promise.resolve(null)
    stopping = true
    transcribing.value = true
    flushAudio(true)
    cleanupAudio()
    recording.value = false
    return new Promise((resolve) => {
      stopResolve = resolve
      try {
        ws?.send(JSON.stringify({ type: 'stop' }))
      } catch {
        /* ignore */
      }
      window.setTimeout(() => {
        if (stopResolve) {
          const r = stopResolve
          stopResolve = null
          const fallbackText = partial.value.trim()
          r(fallbackText ? { text: fallbackText, audioUrl: lastAudioUrl.value || '' } : null)
          transcribing.value = false
        }
        cleanupAll()
      }, 6500)
    }).then((res) => {
      stopping = false
      transcribing.value = false
      const out = res as { text: string; audioUrl: string } | null
      cleanupAll()
      return out
    })
  }

  /** 开始电话式免提通话：持续收音，服务端 VAD 自动分句并回调 onSegment */
  function startCall(): Promise<boolean> {
    return start(true)
  }

  /** 结束免提通话（停止收音并关闭连接，等待中的语音句不发送） */
  function stopCall() {
    activeSession += 1
    callMode = false
    stopping = true
    recording.value = false
    transcribing.value = false
    stopResolve = null
    muted = false
    cleanupAll()
    partial.value = ''
  }

  function pauseSending() {
    muted = true
    pendingBytes = new Uint8Array(0)
  }

  function resumeSending() {
    if (callMode) muted = false
  }

  function cancel() {
    activeSession += 1
    callMode = false
    stopping = true
    recording.value = false
    transcribing.value = false
    stopResolve = null
    muted = false
    cleanupAll()
    partial.value = ''
  }

  return {
    recording,
    transcribing,
    partial,
    lastAudioUrl,
    start,
    stop,
    startCall,
    stopCall,
    pauseSending,
    resumeSending,
    cancel,
  }
}
