const modules = import.meta.glob('../assets/avatars/*.jpg', { eager: true, import: 'default' }) as Record<
  string,
  string
>

export function avatarUrl(key: string | undefined): string {
  const k = key || 'a01'
  // 自定义上传 / 网络图片：直接返回地址
  if (/^(\/|https?:\/\/|data:)/.test(k)) return k
  return modules[`../assets/avatars/${k}.jpg`] || modules['../assets/avatars/a01.jpg'] || ''
}

export function formatDuration(sec: number): string {
  const s = Math.max(0, Math.floor(sec))
  const h = Math.floor(s / 3600)
  const m = Math.floor((s % 3600) / 60)
  const ss = s % 60
  const p = (n: number) => String(n).padStart(2, '0')
  return `${p(h)}:${p(m)}:${p(ss)}`
}

export function elapsedSeconds(session: {
  status: string
  startedAt: number
  elapsedBeforePause: number
  pausedAt?: number
  endedAt?: number
}): number {
  let ms = session.elapsedBeforePause || 0
  if (session.status === 'live') ms += Date.now() - session.startedAt
  return Math.max(0, Math.floor(ms / 1000))
}
