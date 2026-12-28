/**
 * 浏览器语音播报兜底（Web Speech API）。
 * 服务端 TTS（edge-tts 神经网络音色）不可用时启用：优先挑选年轻、自然的中文音色，
 * 并按角色性别匹配：女声偏好 晓伊 / 晓晓 / Google 普通话 / 瑶瑶；男声偏好 云希 / 云扬 / 康康。
 */

const FEMALE_HINTS = [
  'Natural', 'Online', 'Xiaoyi', '晓伊', 'Xiaoxiao', '晓晓', 'Xiaomo', '晓墨', 'Xiaohan', '晓涵',
  'Google 普通话', 'Yaoyao', '瑶瑶', 'Tingting', '婷婷', 'Huihui', '慧慧',
]
const MALE_HINTS = [
  'Natural', 'Online', 'Yunxi', '云希', 'Yunyang', '云扬', 'Yunxia', '云夏', 'Yunye', '云野',
  'Kangkang', '康康',
]

function chineseVoices(): SpeechSynthesisVoice[] {
  if (typeof window === 'undefined' || !('speechSynthesis' in window)) return []
  const all = window.speechSynthesis.getVoices() || []
  return all.filter((v) => /^zh/i.test(v.lang) || /Chinese|中文|普通话|國語|国语/i.test(`${v.name} ${v.lang}`))
}

export function pickNaturalVoice(gender?: string): { voice: SpeechSynthesisVoice | null; score: number } {
  const voices = chineseVoices()
  if (!voices.length) return { voice: null, score: -1 }
  const hints = (gender || '').includes('男') ? MALE_HINTS : FEMALE_HINTS
  let best: SpeechSynthesisVoice | null = null
  let bestScore = -1
  for (const v of voices) {
    let score = 0
    hints.forEach((h, i) => {
      if (v.name.includes(h)) score = Math.max(score, 100 - i)
    })
    if (/natural|neural/i.test(v.name)) score += 25
    if (!v.localService) score += 8
    if (/^zh[-_]CN/i.test(v.lang)) score += 4
    if (score > bestScore) {
      bestScore = score
      best = v
    }
  }
  return { voice: best, score: bestScore }
}

function waitForVoices(timeoutMs = 700): Promise<void> {
  return new Promise((resolve) => {
    if (!('speechSynthesis' in window)) return resolve()
    if (window.speechSynthesis.getVoices().length) return resolve()
    let done = false
    const finish = () => {
      if (done) return
      done = true
      window.speechSynthesis.onvoiceschanged = null
      resolve()
    }
    window.speechSynthesis.onvoiceschanged = finish
    window.setTimeout(finish, timeoutMs)
  })
}

export interface BrowserSpeakHandlers {
  onEnd?: () => void
  onError?: () => void
}

/** 用浏览器语音播报；返回是否已发起播报。 */
export async function speakWithBrowser(
  text: string,
  gender: string | undefined,
  handlers: BrowserSpeakHandlers = {},
): Promise<boolean> {
  if (typeof window === 'undefined' || !('speechSynthesis' in window)) {
    handlers.onError?.()
    return false
  }
  try {
    await waitForVoices()
    window.speechSynthesis.cancel()
    const u = new SpeechSynthesisUtterance(text)
    u.lang = 'zh-CN'
    const { voice } = pickNaturalVoice(gender)
    if (voice) u.voice = voice
    const isMale = (gender || '').includes('男')
    u.rate = 1.06
    u.pitch = isMale ? 1.02 : 1.12
    u.volume = 1
    u.onend = () => handlers.onEnd?.()
    u.onerror = () => handlers.onError?.()
    // Chrome 在 cancel 后立即 speak 偶发不生效，稍等一拍
    window.setTimeout(() => {
      try {
        window.speechSynthesis.speak(u)
      } catch (e) {
        handlers.onError?.()
      }
    }, 30)
    return true
  } catch (e) {
    handlers.onError?.()
    return false
  }
}

export function stopBrowserSpeech(): void {
  try {
    window.speechSynthesis?.cancel()
  } catch (e) {
    /* ignore */
  }
}
