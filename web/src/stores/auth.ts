import { computed, reactive } from 'vue'
import { api } from '@/api'
import { clearToken, getToken, setToken } from '@/api/client'
import type { AuthUser } from '@/api/types'

const USER_KEY = 'edu_auth_user'
const TOKEN_KEY = 'edu_auth_token'

function readUser(): AuthUser | null {
  try {
    const raw = localStorage.getItem(USER_KEY)
    if (!raw) return null
    const u = JSON.parse(raw) as AuthUser
    if (u?.name && u.name.includes(' [') && u.name.endsWith(']')) u.name = u.name.split(' [')[0].trim()
    return u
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
export async function login(username: string, password: string, portal?: 'teacher' | 'student'): Promise<AuthUser> {
  const mode = (import.meta.env.VITE_API_MODE as string) || 'http'
  if (mode === 'mock') {
    const role: AuthUser['role'] = username === 'admin' ? 'teacher' : 'student'
    if (portal === 'teacher' && role !== 'teacher') throw new Error('该账号是学员账号，请切换到「学员端」登录')
    if (portal === 'student' && role === 'teacher') throw new Error('该账号是教学端账号，请切换到「教学端」登录')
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
  const res = await api.login(username.trim(), password, portal)
  setToken(res.token)
  persist(res.user, res.token)
  return res.user
}

export function updateAuthUser(patch: Partial<AuthUser>) {
  if (!authState.user) return
  authState.user = { ...authState.user, ...patch }
  try {
    localStorage.setItem(USER_KEY, JSON.stringify(authState.user))
  } catch (e) {
    /* ignore */
  }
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
