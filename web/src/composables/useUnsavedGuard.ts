import { onBeforeUnmount, onMounted } from 'vue'
import { onBeforeRouteLeave } from 'vue-router'
import { confirmDialog } from '@/composables/feedback'

/**
 * 未保存离开保护：
 * - 路由离开时二次确认（需在路由组件内调用）；
 * - 浏览器刷新 / 关闭时触发原生提示；
 * - 弹窗类编辑器可单独调用 confirmLeave() 在关闭前确认。
 */
export function useUnsavedGuard(
  dirty: () => boolean,
  message = '当前有未保存的修改，离开后修改将丢失，确定离开吗？'
) {
  const onBeforeUnload = (e: BeforeUnloadEvent) => {
    if (!dirty()) return
    e.preventDefault()
    e.returnValue = ''
  }
  onMounted(() => window.addEventListener('beforeunload', onBeforeUnload))
  onBeforeUnmount(() => window.removeEventListener('beforeunload', onBeforeUnload))
  onBeforeRouteLeave(async () => {
    if (!dirty()) return true
    return await confirmDialog({ title: '离开确认', message, okText: '离开', danger: true })
  })
}

export async function confirmLeave(
  dirty: () => boolean,
  message = '当前有未保存的修改，关闭后修改将丢失，确定关闭吗？'
): Promise<boolean> {
  if (!dirty()) return true
  return await confirmDialog({ title: '关闭确认', message, okText: '放弃修改', danger: true })
}
