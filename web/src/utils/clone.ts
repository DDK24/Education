/** 深拷贝与深比较工具（生产代码禁止依赖 api/mock）。 */
export function clone<T>(value: T): T {
  if (value === null || value === undefined) return value
  return JSON.parse(JSON.stringify(value)) as T
}

export function deepEqual(a: unknown, b: unknown): boolean {
  try {
    return JSON.stringify(a) === JSON.stringify(b)
  } catch (e) {
    return a === b
  }
}
