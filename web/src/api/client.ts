import { mockRequest } from './mock/handlers'

// 默认调用真实后端：请求同源 /api（单进程由 FastAPI 托管页面时直接命中；开发模式由 Vite 代理到 8000）
// 仅当显式设置 VITE_API_MODE=mock 时才使用浏览器内 Mock 数据（离线演示用）
const MODE = (import.meta.env.VITE_API_MODE as string) || 'http'
const BASE = (import.meta.env.VITE_API_BASE as string) || ''
const TOKEN_KEY = 'edu_auth_token'

export class ApiError extends Error {
  status: number
  constructor(message: string, status = 400) {
    super(message)
    this.status = status
  }
}

let unauthorizedHandler: (() => void) | null = null
export function setUnauthorizedHandler(fn: () => void) {
  unauthorizedHandler = fn
}

export function getToken(): string {
  try {
    return localStorage.getItem(TOKEN_KEY) || ''
  } catch (e) {
    return ''
  }
}
export function setToken(token: string) {
  try {
    localStorage.setItem(TOKEN_KEY, token)
  } catch (e) {
    /* ignore */
  }
}
export function clearToken() {
  try {
    localStorage.removeItem(TOKEN_KEY)
  } catch (e) {
    /* ignore */
  }
}

function authHeaders(extra?: Record<string, string>): Record<string, string> {
  const headers: Record<string, string> = { ...(extra || {}) }
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`
  return headers
}

async function readError(res: Response, fallback: string): Promise<string> {
  try {
    const data = await res.json()
    return data.message || data.detail || fallback
  } catch (e) {
    return fallback
  }
}

function notifyUnauthorized(path: string, status: number) {
  if (status !== 401) return
  if (path.startsWith('/api/auth/login') || path.startsWith('/api/auth/demo-accounts')) return
  clearToken()
  try {
    localStorage.removeItem('edu_auth_user')
  } catch (e) {
    /* ignore */
  }
  if (unauthorizedHandler) unauthorizedHandler()
}

/**
 * 统一请求入口：默认调用真实后端（同源 /api），自动携带登录 token。
 * - 单进程模式：后端（FastAPI）同时托管页面与接口，前端与接口同源；
 * - 开发模式：Vite 将 /api 代理到 127.0.0.1:8000；
 * - 离线演示：设置 VITE_API_MODE=mock 切回浏览器内 Mock（localStorage）。
 */
export async function request<T = any>(method: string, path: string, body?: any): Promise<T> {
  if (MODE === 'http') {
    const isForm = typeof FormData !== 'undefined' && body instanceof FormData
    const res = await fetch(`${BASE}${path}`, {
      method,
      headers: authHeaders(body && !isForm ? { 'Content-Type': 'application/json' } : undefined),
      body: body ? (isForm ? body : JSON.stringify(body)) : undefined,
    })
    if (!res.ok) {
      const msg = await readError(res, `请求失败（${res.status}）`)
      notifyUnauthorized(path, res.status)
      throw new ApiError(msg, res.status)
    }
    return (await res.json()) as T
  }
  return mockRequest<T>(method, path, body)
}

/**
 * 二进制请求（如语音合成音频）：成功返回 Blob；失败抛出 ApiError（解析 message）。
 * 仅 http 模式可用。
 */
export async function requestBlob(path: string, body?: any): Promise<Blob> {
  if (MODE !== 'http') {
    throw new ApiError('离线演示模式未启用服务端语音合成', 400)
  }
  const res = await fetch(`${BASE}${path}`, {
    method: 'POST',
    headers: authHeaders({ 'Content-Type': 'application/json' }),
    body: JSON.stringify(body ?? {}),
  })
  if (!res.ok) {
    const msg = await readError(res, `语音合成失败（${res.status}）`)
    notifyUnauthorized(path, res.status)
    throw new ApiError(msg, res.status)
  }
  return await res.blob()
}

/** GET 下载文件（带登录凭证，返回 Blob）。 */
export async function downloadBlob(path: string): Promise<Blob> {
  if (MODE !== 'http') {
    throw new ApiError('离线演示模式不支持下载', 400)
  }
  const res = await fetch(`${BASE}${path}`, { headers: authHeaders() })
  if (!res.ok) {
    const msg = await readError(res, `下载失败（${res.status}）`)
    notifyUnauthorized(path, res.status)
    throw new ApiError(msg, res.status)
  }
  return await res.blob()
}

/** 上传文件（multipart/form-data）。仅 http 模式可用。 */
export async function uploadFile<T = any>(path: string, form: FormData): Promise<T> {
  if (MODE !== 'http') {
    throw new ApiError('离线演示模式不支持上传', 400)
  }
  const res = await fetch(`${BASE}${path}`, { method: 'POST', headers: authHeaders(), body: form })
  if (!res.ok) {
    const msg = await readError(res, `上传失败（${res.status}）`)
    notifyUnauthorized(path, res.status)
    throw new ApiError(msg, res.status)
  }
  return (await res.json()) as T
}

export interface StreamTurnResult {
  session: any
  reply: any
}

/**
 * SSE 流式发言：逐段回调 onDelta(text)，完成后返回 { session, reply }。
 * 仅 http 模式支持；离线 mock 模式回落普通请求并一次性回调。
 */
export async function streamTurn(
  sessionId: string,
  text: string,
  onDelta: (delta: string) => void,
  audioUrl?: string,
): Promise<StreamTurnResult> {
  if (MODE !== 'http') {
    const res = await mockRequest<StreamTurnResult>('POST', `/api/sessions/${sessionId}/turns`, { text, audioUrl: audioUrl || '' })
    if (res?.reply?.text) onDelta(res.reply.text)
    return res
  }
  const path = `/api/sessions/${sessionId}/turns/stream`
  const res = await fetch(`${BASE}${path}`, {
    method: 'POST',
    headers: authHeaders({ 'Content-Type': 'application/json', Accept: 'text/event-stream' }),
    body: JSON.stringify({ text, audioUrl: audioUrl || '' }),
  })
  if (!res.ok || !res.body) {
    const msg = await readError(res, `发送失败（${res.status}）`)
    notifyUnauthorized(path, res.status)
    throw new ApiError(msg, res.status)
  }

  const reader = res.body.getReader()
  const decoder = new TextDecoder('utf-8')
  let buffer = ''
  let done: StreamTurnResult | null = null
  let streamError = ''

  const handleBlock = (block: string) => {
    let event = 'message'
    let payload = ''
    for (const line of block.split('\n')) {
      if (line.startsWith('event:')) event = line.slice(6).trim()
      else if (line.startsWith('data:')) payload += line.slice(5).trim()
    }
    if (!payload) return
    let data: any = null
    try {
      data = JSON.parse(payload)
    } catch (e) {
      return
    }
    if (event === 'delta') {
      if (data?.text) onDelta(String(data.text))
    } else if (event === 'done') {
      done = data as StreamTurnResult
    } else if (event === 'error') {
      streamError = data?.message || '回复生成失败'
    }
  }

  while (true) {
    const { value, done: readerDone } = await reader.read()
    if (readerDone) break
    buffer += decoder.decode(value, { stream: true })
    let idx = buffer.indexOf('\n\n')
    while (idx >= 0) {
      const block = buffer.slice(0, idx)
      buffer = buffer.slice(idx + 2)
      if (block.trim()) handleBlock(block)
      idx = buffer.indexOf('\n\n')
    }
  }
  buffer += decoder.decode()
  if (buffer.trim()) handleBlock(buffer)

  if (streamError) throw new ApiError(streamError, 400)
  if (!done) throw new ApiError('回复生成中断，请重试', 500)
  return done
}
