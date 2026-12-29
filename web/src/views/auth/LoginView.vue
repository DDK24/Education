<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Check, Eye, EyeOff } from 'lucide-vue-next'
import loginBg from '@/assets/login_bg.png'
import logoImg from '@/assets/logo.png'
import { api } from '@/api'
import type { DemoAccounts } from '@/api/types'
import { homePathFor, login } from '@/stores/auth'
import { toast } from '@/composables/feedback'

type Portal = 'teacher' | 'student'

interface PortalCopy {
  title: string
  desc: string
  accountLabel: string
  accountPlaceholder: string
  submitText: string
}

const route = useRoute()
const router = useRouter()

const portal = ref<Portal>('teacher')
const form = reactive({ username: '', password: '' })
const rememberMe = ref(true)
const showPassword = ref(false)
const loading = ref(false)
const errorMsg = ref('')
const accounts = ref<DemoAccounts['accounts']>([])
const defaultPassword = ref('123456')

const FALLBACK_ACCOUNTS: DemoAccounts['accounts'] = [
  { username: 'admin', name: 'admin', role: 'admin', roleLabel: '教学端', group: '金融事业部 / 理财团队' },
  { username: 'test', name: 'test', role: 'student', roleLabel: '学员端', group: '金融事业部 / 理财团队' },
  { username: 'zhoutian', name: '周天', role: 'student', roleLabel: '学员端', group: '金融事业部 / 保险团队' },
  { username: 'linke', name: '林可', role: 'student', roleLabel: '学员端', group: '金融事业部 / 理财团队' },
]

const copy = computed<PortalCopy>(() =>
  portal.value === 'teacher'
    ? {
        title: '欢迎回来',
        desc: '登录后管理剧本、会话任务、合规红线与全团队的对练数据。',
        accountLabel: '管理员账号',
        accountPlaceholder: '请输入管理员账号',
        submitText: '进入教学端 →',
      }
    : {
        title: '开始今天的对练',
        desc: '登录后查看老师发布的陪练任务，随时开始对练并查看练习记录。',
        accountLabel: '学员工号 / 手机号',
        accountPlaceholder: '请输入学员工号或手机号',
        submitText: '进入学员端 →',
      }
)

/** 教学端包含 admin 与 teacher，学员端仅 student */
function belongsToPortal(role: string, target: Portal): boolean {
  return target === 'teacher' ? role === 'admin' || role === 'teacher' : role === 'student'
}

const demoAccounts = computed(() =>
  accounts.value.filter((item) => belongsToPortal(item.role, portal.value)).slice(0, 3)
)

const firstDemoAccount = computed(() =>
  accounts.value.find((item) => belongsToPortal(item.role, portal.value))
)

const currentRoleText = computed(() => (portal.value === 'teacher' ? '教学端' : '学员端'))

function fillDemo(username: string) {
  form.username = username
  form.password = defaultPassword.value
  errorMsg.value = ''
}

function fillFirstDemo() {
  const first = firstDemoAccount.value
  if (first) fillDemo(first.username)
}

function switchPortal(next: Portal) {
  if (portal.value === next) return
  portal.value = next
  errorMsg.value = ''
  fillFirstDemo()
}

function togglePassword() {
  showPassword.value = !showPassword.value
}

function handleForgot() {
  toast(`请联系管理员重置密码（演示账号统一口令 ${defaultPassword.value}）`, 'info')
}

function readRememberedAccount(): string {
  try {
    return localStorage.getItem('xd_remember_account') || ''
  } catch {
    return ''
  }
}

function writeRememberedAccount(username: string) {
  try {
    if (rememberMe.value) localStorage.setItem('xd_remember_account', username)
    else localStorage.removeItem('xd_remember_account')
  } catch {
    /* 本地存储不可用时忽略 */
  }
}

async function loadAccounts() {
  try {
    const res = await api.demoAccounts()
    accounts.value = res.accounts?.length ? res.accounts : FALLBACK_ACCOUNTS
    defaultPassword.value = res.defaultPassword || '123456'
  } catch {
    accounts.value = FALLBACK_ACCOUNTS
  }
  const saved = readRememberedAccount()
  const matched = saved ? accounts.value.find((item) => item.username === saved) : null
  if (matched) {
    portal.value = matched.role === 'student' ? 'student' : 'teacher'
    form.username = saved
    form.password = defaultPassword.value
  } else {
    fillFirstDemo()
  }
}

async function submit() {
  if (loading.value) return
  const username = form.username.trim()
  if (!username || !form.password) {
    errorMsg.value = '请输入账号和密码'
    return
  }
  loading.value = true
  errorMsg.value = ''
  try {
    writeRememberedAccount(username)
    const user = await login(username, form.password, portal.value)
    const redirect = typeof route.query.redirect === 'string' ? route.query.redirect : ''
    const canUseRedirect =
      !!redirect && (user.role === 'student' ? redirect.startsWith('/student') : redirect.startsWith('/admin'))
    await router.replace(canUseRedirect ? redirect : homePathFor(user))
  } catch (err: any) {
    errorMsg.value = err?.message || '登录失败，请检查账号与密码'
  } finally {
    loading.value = false
  }
}

onMounted(loadAccounts)
</script>

<template>
  <div class="auth-page">
    <img class="auth-bg" :src="loginBg" alt="" />
    <div class="auth-brand">
      <img class="brand-logo" :src="logoImg" alt="小哆智能" />
      <div class="brand-line"><span class="brand-dot"></span>小哆陪练 · AI 实战陪练平台</div>
    </div>
    <h1 class="auth-slogan">把每一次对练，<br />练成真本事。</h1>
    <div class="auth-copyright">© 2026 小哆智能</div>

    <section class="auth-card">
      <div class="portal-switch" role="tablist" :aria-label="`选择${currentRoleText}`">
        <button
          type="button"
          class="portal-tab"
          :class="{ active: portal === 'teacher' }"
          role="tab"
          :aria-selected="portal === 'teacher'"
          @click="switchPortal('teacher')"
        >
          <span class="tab-dot"></span>教学端
        </button>
        <button
          type="button"
          class="portal-tab"
          :class="{ active: portal === 'student' }"
          role="tab"
          :aria-selected="portal === 'student'"
          @click="switchPortal('student')"
        >
          <span class="tab-dot"></span>学员端
        </button>
      </div>

      <h2 class="card-title">{{ copy.title }}</h2>
      <p class="card-desc">{{ copy.desc }}</p>

      <form class="login-form" @submit.prevent="submit">
        <label class="field">
          <span class="field-label">{{ copy.accountLabel }}</span>
          <input
            v-model="form.username"
            class="field-input"
            type="text"
            autocomplete="username"
            :placeholder="copy.accountPlaceholder"
            @input="errorMsg = ''"
          />
        </label>

        <label class="field">
          <span class="field-label">密码</span>
          <div class="password-box">
            <input
              v-model="form.password"
              class="field-input password-input"
              :type="showPassword ? 'text' : 'password'"
              autocomplete="current-password"
              placeholder="请输入密码"
              @input="errorMsg = ''"
            />
            <button
              type="button"
              class="eye-btn"
              :aria-label="showPassword ? '隐藏密码' : '显示密码'"
              @click="togglePassword"
            >
              <EyeOff v-if="showPassword" :size="16" />
              <Eye v-else :size="16" />
            </button>
          </div>
        </label>

        <div class="form-meta">
          <label class="remember">
            <input v-model="rememberMe" type="checkbox" />
            <span class="remember-box"><Check :size="11" :stroke-width="3" /></span>
            <span>记住我</span>
          </label>
          <button type="button" class="forgot" @click="handleForgot">忘记密码?</button>
        </div>

        <p v-if="errorMsg" class="form-error" role="alert">{{ errorMsg }}</p>

        <button class="submit-btn" type="submit" :disabled="loading">
          <span v-if="loading" class="btn-spinner"></span>
          {{ loading ? '登录中…' : copy.submitText }}
        </button>
      </form>

      <div class="demo-row">
        <span class="demo-label">演示账号</span>
        <div class="demo-pills">
          <button
            v-for="acc in demoAccounts"
            :key="acc.username"
            type="button"
            class="demo-pill"
            :class="{ active: form.username === acc.username }"
            @click="fillDemo(acc.username)"
          >
            {{ acc.name || acc.username }}
          </button>
        </div>
        <span class="demo-pwd">口令 {{ defaultPassword }}</span>
      </div>
    </section>
  </div>
</template>

<style scoped>
.auth-page {
  position: relative;
  min-height: 100vh;
  overflow: hidden;
  background: linear-gradient(90deg, #0d1322 0%, #161b2b 48%, #f4f1ea 48%, #f4f1ea 100%);
  font-family: 'Noto Sans SC', 'PingFang SC', 'Microsoft YaHei', sans-serif;
  color: #16181c;
}

.auth-bg {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
  object-position: left center;
  pointer-events: none;
}

.auth-brand {
  position: absolute;
  left: 48px;
  top: 36px;
  z-index: 2;
}

.brand-logo {
  display: block;
  width: 148px;
  height: auto;
}

.brand-line {
  margin-top: 10px;
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: rgba(255, 255, 255, 0.78);
  letter-spacing: 0.4px;
}

.brand-dot {
  width: 5px;
  height: 5px;
  border-radius: 50%;
  background: #de5327;
}

.auth-slogan {
  position: absolute;
  left: 52px;
  top: 128px;
  z-index: 2;
  margin: 0;
  font-family: 'Noto Serif SC', 'Songti SC', serif;
  font-size: 40px;
  line-height: 1.35;
  font-weight: 700;
  letter-spacing: 1px;
  color: #ffffff;
}

.auth-copyright {
  position: absolute;
  left: 52px;
  bottom: 20px;
  z-index: 2;
  font-size: 10px;
  color: rgba(255, 255, 255, 0.42);
}

.auth-card {
  position: absolute;
  z-index: 3;
  top: 50%;
  right: 8.8%;
  transform: translateY(-50%);
  width: 420px;
  max-width: calc(100vw - 32px);
  padding: 28px 36px 22px;
  background: #fffdf9;
  border: 1px solid rgba(225, 219, 203, 0.9);
  border-radius: 22px;
  box-shadow: 0 28px 70px rgba(24, 36, 68, 0.12);
}

.portal-switch {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 4px;
  padding: 4px;
  background: #f2efe7;
  border-radius: 11px;
}

.portal-tab {
  height: 34px;
  border: none;
  border-radius: 8px;
  background: transparent;
  color: #77736a;
  font-size: 12.5px;
  font-weight: 500;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
  cursor: pointer;
  transition: all 0.16s ease;
}

.tab-dot {
  width: 4px;
  height: 4px;
  border-radius: 50%;
  background: #c6c0b2;
}

.portal-tab.active {
  background: #16181c;
  color: #ffffff;
  font-weight: 600;
}

.portal-tab.active .tab-dot {
  background: #ffffff;
}

.card-title {
  margin: 22px 0 0;
  font-size: 24px;
  font-weight: 700;
  color: #16181c;
}

.card-desc {
  margin: 8px 0 0;
  font-size: 12px;
  line-height: 1.7;
  color: #8b877d;
}

.login-form {
  margin-top: 22px;
}

.field {
  display: block;
  margin-bottom: 14px;
}

.field-label {
  display: block;
  margin-bottom: 7px;
  font-size: 12px;
  font-weight: 600;
  color: #3c3a35;
}

.field-input {
  display: block;
  width: 100%;
  height: 42px;
  padding: 0 12px;
  border: 1px solid #e1dbcb;
  border-radius: 9px;
  background: #fffefa;
  color: #16181c;
  font-size: 13px;
  outline: none;
  transition: border-color 0.16s, box-shadow 0.16s;
  box-sizing: border-box;
}

.field-input::placeholder {
  color: #b5b0a4;
}

.field-input:focus {
  border-color: #1657e9;
  box-shadow: 0 0 0 3px rgba(22, 87, 233, 0.1);
}

.password-box {
  position: relative;
}

.password-input {
  padding-right: 40px;
}

.eye-btn {
  position: absolute;
  right: 6px;
  top: 50%;
  transform: translateY(-50%);
  width: 30px;
  height: 30px;
  border: none;
  border-radius: 7px;
  background: transparent;
  color: #9b978d;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
}

.eye-btn:hover {
  color: #16181c;
  background: #f6f3ec;
}

.form-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-top: 2px;
}

.remember {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 11.5px;
  color: #77736a;
  cursor: pointer;
  user-select: none;
}

.remember input {
  position: absolute;
  opacity: 0;
  pointer-events: none;
}

.remember-box {
  width: 15px;
  height: 15px;
  border-radius: 4px;
  border: 1px solid #cdc6b6;
  background: #fffdf9;
  color: #fff;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  transition: all 0.15s;
}

.remember input:not(:checked) + .remember-box {
  color: transparent;
}

.remember input:checked + .remember-box {
  background: #1657e9;
  border-color: #1657e9;
}

.forgot {
  border: none;
  background: transparent;
  padding: 0;
  font-size: 11.5px;
  color: #1657e9;
  cursor: pointer;
}

.form-error {
  margin: 10px 0 0;
  padding: 7px 10px;
  border-radius: 7px;
  background: #fdecea;
  color: #c0392b;
  font-size: 11.5px;
  line-height: 1.5;
}

.submit-btn {
  margin-top: 16px;
  width: 100%;
  height: 42px;
  border: none;
  border-radius: 10px;
  background: #1657e9;
  color: #ffffff;
  font-size: 13.5px;
  font-weight: 600;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  transition: background 0.16s, transform 0.12s;
}

.submit-btn:hover:not(:disabled) {
  background: #0f42bc;
}

.submit-btn:active:not(:disabled) {
  transform: translateY(1px);
}

.submit-btn:disabled {
  opacity: 0.72;
  cursor: default;
}

.btn-spinner {
  width: 13px;
  height: 13px;
  border: 2px solid rgba(255, 255, 255, 0.4);
  border-top-color: #ffffff;
  border-radius: 50%;
  animation: spin 0.7s linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

.demo-row {
  margin-top: 16px;
  padding-top: 14px;
  border-top: 1px solid #ece7db;
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.demo-label {
  font-size: 11px;
  color: #9b978d;
  flex: none;
}

.demo-pills {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  flex-wrap: wrap;
}

.demo-pill {
  height: 22px;
  padding: 0 8px;
  border: 1px solid #e1dbcb;
  border-radius: 6px;
  background: #faf8f3;
  color: #5c5850;
  font-size: 10.5px;
  cursor: pointer;
  transition: all 0.15s;
}

.demo-pill:hover,
.demo-pill.active {
  border-color: #1657e9;
  background: #eef3ff;
  color: #1657e9;
}

.demo-pwd {
  margin-left: auto;
  font-size: 10.5px;
  color: #9b978d;
  flex: none;
}

@media (max-width: 900px) {
  .auth-page {
    background: #f4f1ea;
  }

  .auth-bg {
    display: none;
  }

  .auth-brand,
  .auth-slogan,
  .auth-copyright {
    display: none;
  }

  .auth-card {
    position: relative;
    top: auto;
    right: auto;
    transform: none;
    margin: 60px auto;
  }
}
</style>
