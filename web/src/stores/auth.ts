import { computed, reactive } from 'vue'
import { api } from '@/api'
import { clearToken, getToken, setToken } from '@/api/client'
import type { AuthUser } from '@/api/types'

const USER_KEY = 'edu_auth_user'
const TOKEN_KEY = 'edu_auth_token'

function readUser(): AuthUser | null {
  try {
    const raw = localStorage.getItem(USER_KEY)
    return raw ? (JSON.parse(raw) as AuthUser) : null
  } catch (e) {
    return null
  }
}

export const authState = reactive({
  token: getToken(),
  user: readUser() as AuthUser | null,
})

export const isTeacher = computed(
  () => !!authState.user && ['teacher', 'admin'].includes(authState.user.role)
)

export function isLoggedIn(): boolean {
  return !!authState.token && !!authState.user
}

function persist(user: AuthUser, token: string) {
  authState.user = user
  authState.token = token
  try {
    localStorage.setItem(USER_KEY, JSON.stringify(user))
    if (!getToken()) setToken(token)
  } catch (e) {
    /* ignore */
  }
}

/** 登录：默认走真实接口；显式 mock 模式时接受任意演示账号（离线演示用）。 */
export async function login(username: string, password: string): Promise<AuthUser> {
  const mode = (import.meta.env.VITE_API_MODE as string) || 'http'
  if (mode === 'mock') {
    const role: AuthUser['role'] = username === 'admin' ? 'teacher' : 'student'
    const user: AuthUser = {
      id: username === 'admin' ? 3 : 4,
      name: `${username} [${username}]`,
      username,
      role,
      type: '学员',
      group: '未分组',
    }
    setToken('mock-token')
    persist(user, 'mock-token')
    return user
  }
  const res = await api.login(username.trim(), password)
  setToken(res.token)
  persist(res.user, res.token)
  return res.user
}

export function logout() {
  clearToken()
  authState.token = ''
  authState.user = null
  try {
    localStorage.removeItem(USER_KEY)
    localStorage.removeItem(TOKEN_KEY)
  } catch (e) {
    /* ignore */
  }
}

export function homePathFor(user: AuthUser | null = authState.user): string {
  if (user && ['teacher', 'admin'].includes(user.role)) return '/admin/home'
  return '/student/home'
}
