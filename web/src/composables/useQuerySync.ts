import { ref, watch, type Ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

/**
 * 把单个枚举型查询参数（如 tab）与 URL 双向同步：
 * - 刷新 / 分享 / 后退保持当前 Tab；
 * - 非法值回落到 fallback。
 */
export function useQueryRef<T extends string>(key: string, valid: readonly T[], fallback: T): Ref<T> {
  const route = useRoute()
  const router = useRouter()
  const pick = (raw: unknown): T => (valid.includes(raw as T) ? (raw as T) : fallback)
  const value = ref(pick(route.query[key])) as Ref<T>

  watch(value, (v) => {
    if (route.query[key] === v) return
    router.replace({ path: route.path, query: { ...route.query, [key]: v } })
  })

  watch(
    () => route.query[key],
    (raw) => {
      const next = pick(raw)
      if (next !== value.value) value.value = next
    }
  )

  return value
}
