import { reactive } from 'vue'

export interface ToastItem {
  id: number
  text: string
  type: 'info' | 'success' | 'error'
}

export const toasts = reactive<ToastItem[]>([])
let toastId = 0

export function toast(text: string, type: ToastItem['type'] = 'info', duration = 2400) {
  const id = ++toastId
  toasts.push({ id, text, type })
  window.setTimeout(() => {
    const idx = toasts.findIndex((t) => t.id === id)
    if (idx >= 0) toasts.splice(idx, 1)
  }, duration)
}

interface ConfirmOptions {
  title?: string
  message: string
  okText?: string
  cancelText?: string
  danger?: boolean
}

export const confirmState = reactive({
  open: false,
  title: '操作确认',
  message: '',
  okText: '确定',
  cancelText: '取消',
  danger: false,
  resolve: null as null | ((v: boolean) => void),
})

export function confirmDialog(opts: ConfirmOptions): Promise<boolean> {
  confirmState.open = true
  confirmState.title = opts.title || '操作确认'
  confirmState.message = opts.message
  confirmState.okText = opts.okText || '确定'
  confirmState.cancelText = opts.cancelText || '取消'
  confirmState.danger = !!opts.danger
  return new Promise((resolve) => {
    confirmState.resolve = resolve
  })
}

export function closeConfirm(result: boolean) {
  confirmState.open = false
  const r = confirmState.resolve
  confirmState.resolve = null
  if (r) r(result)
}
