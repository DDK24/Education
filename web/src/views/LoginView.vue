<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ArrowRight, ClipboardList, Lock, MessageSquareText, ShieldCheck, Sparkles, UserRound } from 'lucide-vue-next'
import BrandLogo from '@/components/BrandLogo.vue'
import { api } from '@/api'
import { homePathFor, login } from '@/stores/auth'
import type { DemoAccounts } from '@/api/types'

const route = useRoute()
const router = useRouter()

const form = reactive({ username: '', password: '' })
const loading = ref(false)
const errorMsg = ref('')
const accounts = ref<DemoAccounts['accounts']>([])
const defaultPassword = ref('123456')

const fallbackAccounts: DemoAccounts['accounts'] = [
  { username: 'admin', name: 'admin [admin]', role: 'teacher', roleLabel: '教学端', group: '未分组' },
  { username: 'test', name: 'test [test]', role: 'student', roleLabel: '学员端', group: '培训' },
  { username: 'zhangxm', name: '张小明 [zhangxm]', role: 'student', roleLabel: '学员端', group: '培训' },
  { username: 'lifang', name: '李芳 [lifang]', role: 'student', roleLabel: '学员端', group: '未分组' },
]

const features = [
  { icon: MessageSquareText, title: '实时语音对练', desc: '大模型扮演客户，自然音色实时播报' },
  { icon: ClipboardList, title: '智能评价报告', desc: '话术评价、对话总评与五维能力雷达' },
  { icon: ShieldCheck, title: '合规红线校验', desc: '话术红线词拦截与全流程审计留痕' },
]

onMounted(async () => {
  try {
    const res = await api.demoAccounts()
    accounts.value = res.accounts
    defaultPassword.value = res.defaultPassword || '123456'
  } catch (e) {
    accounts.value = fallbackAccounts
  }
})

function fillAccount(a: DemoAccounts['accounts'][number]) {
  form.username = a.username
  form.password = defaultPassword.value
  errorMsg.value = ''
}

async function submit() {
  if (loading.value) return
  if (!form.username.trim() || !form.password) {
    errorMsg.value = '请输入账号和密码'
    return
  }
  loading.value = true
  errorMsg.value = ''
  try {
    const user = await login(form.username, form.password)
    const redirect = typeof route.query.redirect === 'string' ? route.query.redirect : ''
    const target = redirect && (user.role === 'student' ? redirect.startsWith('/student') : true) ? redirect : homePathFor(user)
    await router.replace(target)
  } catch (e: any) {
    errorMsg.value = e?.message || '登录失败，请检查账号与密码'
  } finally {
    loading.value = false
  }
}
</script>

<template>
  <div class="login-page">
    <div class="login-card">
      <section class="lg-promo">
        <div class="lg-brand">
          <BrandLogo :size="34" collapsed />
          <div>
            <div class="lg-name">智能陪练</div>
            <div class="lg-sub">AI 销售对练与能力评估平台</div>
          </div>
        </div>
        <h1 class="lg-headline">让每一次对练<br />都更接近真实客户</h1>
        <div class="lg-features">
          <div v-for="f in features" :key="f.title" class="lg-feat">
            <span class="lg-feat-ico"><component :is="f.icon" :size="18" /></span>
            <div>
              <b>{{ f.title }}</b>
              <p>{{ f.desc }}</p>
            </div>
          </div>
        </div>
        <div class="lg-foot">教学端 · 剧本配置 / 任务下发 / 报表与合规审计　|　学员端 · 练习 / 报告 / 练习记录</div>
      </section>

      <section class="lg-form">
        <div class="lg-form-head">
          <h2>登录系统</h2>
          <p>使用演示账号登录，教学端与学员端自动分流</p>
        </div>

        <form class="lg-fields" @submit.prevent="submit">
          <label class="lg-field">
            <span>账号</span>
            <div class="lg-input">
              <UserRound :size="16" />
              <input v-model="form.username" autocomplete="username" placeholder="请输入账号，如 admin" />
            </div>
          </label>
          <label class="lg-field">
            <span>密码</span>
            <div class="lg-input">
              <Lock :size="16" />
              <input v-model="form.password" type="password" autocomplete="current-password" placeholder="请输入密码" />
            </div>
          </label>
          <div v-if="errorMsg" class="lg-error">{{ errorMsg }}</div>
          <button class="lg-submit" type="submit" :disabled="loading">
            <span v-if="loading" class="spinner" style="border-color: rgba(255, 255, 255, 0.4); border-top-color: #fff" />
            {{ loading ? '正在登录…' : '登录' }}
            <ArrowRight v-if="!loading" :size="16" />
          </button>
        </form>

        <div class="lg-demo">
          <div class="lg-demo-title">
            <Sparkles :size="14" /> 演示账号（点击填入，统一口令 {{ defaultPassword }}）
          </div>
          <div class="lg-accounts">
            <button
              v-for="a in accounts"
              :key="a.username"
              type="button"
              class="lg-account"
              :class="{ active: form.username === a.username, teacher: a.role === 'teacher' || a.role === 'admin' }"
              @click="fillAccount(a)"
            >
              <span class="lg-acc-name">{{ a.username }}</span>
              <span class="lg-acc-role">{{ a.roleLabel }}</span>
              <span class="lg-acc-group">{{ a.group }}</span>
            </button>
          </div>
          <p class="lg-demo-tip">admin 可进入教学端与学员端；test / zhangxm / lifang 为学员账号（不同分组，用于验证学员范围隔离）。</p>
        </div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.login-page {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 28px;
  background:
    radial-gradient(900px 500px at 12% 12%, rgba(125, 166, 255, 0.28), transparent 60%),
    radial-gradient(800px 500px at 90% 88%, rgba(180, 154, 255, 0.26), transparent 60%),
    linear-gradient(135deg, #eef4ff 0%, #f6f8ff 48%, #f1f0ff 100%);
}
.login-card {
  width: min(1080px, 100%);
  display: grid;
  grid-template-columns: 1.05fr 1fr;
  background: #fff;
  border-radius: 24px;
  overflow: hidden;
  box-shadow: 0 30px 80px rgba(50, 78, 150, 0.18);
  border: 1px solid rgba(255, 255, 255, 0.7);
}
.lg-promo {
  position: relative;
  padding: 42px 42px 32px;
  color: #fff;
  background:
    radial-gradient(420px 300px at 85% 10%, rgba(255, 255, 255, 0.22), transparent 70%),
    linear-gradient(155deg, #4f8bff 0%, #3a6df5 52%, #6a5cf0 100%);
  display: flex;
  flex-direction: column;
}
.lg-brand { display: flex; align-items: center; gap: 12px; }
.lg-brand :deep(.brand-text) { color: #fff; text-shadow: none; }
.lg-name { font-size: 19px; font-weight: 800; letter-spacing: 1px; }
.lg-sub { margin-top: 2px; font-size: 12px; opacity: 0.82; }
.lg-headline { margin: 46px 0 30px; font-size: 33px; line-height: 1.35; font-weight: 800; letter-spacing: 0.5px; }
.lg-features { display: flex; flex-direction: column; gap: 16px; }
.lg-feat { display: flex; gap: 12px; align-items: flex-start; }
.lg-feat-ico {
  width: 38px; height: 38px; border-radius: 11px; flex: none; display: inline-flex; align-items: center; justify-content: center;
  background: rgba(255, 255, 255, 0.18);
}
.lg-feat b { font-size: 14.5px; }
.lg-feat p { margin-top: 3px; font-size: 12.5px; opacity: 0.78; }
.lg-foot { margin-top: auto; padding-top: 34px; font-size: 11.5px; line-height: 1.8; opacity: 0.72; }

.lg-form { padding: 44px 44px 34px; display: flex; flex-direction: column; }
.lg-form-head h2 { font-size: 24px; font-weight: 800; color: #1f2d44; }
.lg-form-head p { margin-top: 8px; font-size: 13px; color: #8b98ad; }
.lg-fields { margin-top: 28px; display: flex; flex-direction: column; gap: 16px; }
.lg-field > span { display: block; font-size: 12.5px; color: #4e5e76; margin-bottom: 7px; font-weight: 600; }
.lg-input {
  height: 46px; border-radius: 12px; border: 1px solid #e3e9f4; background: #f8faff;
  display: flex; align-items: center; gap: 9px; padding: 0 14px; color: #8b9ab2; transition: all 0.15s;
}
.lg-input:focus-within { border-color: var(--blue); background: #fff; box-shadow: 0 0 0 3px rgba(47, 107, 255, 0.1); }
.lg-input input { flex: 1; border: none; outline: none; background: transparent; font-size: 14px; color: #24344c; min-width: 0; }
.lg-error {
  font-size: 12.5px; color: #e0533a; background: #fff3f0; border: 1px solid #ffe0d8; border-radius: 9px; padding: 8px 12px;
}
.lg-submit {
  height: 46px; border-radius: 12px; border: none; color: #fff; font-size: 15px; font-weight: 700;
  background: linear-gradient(95deg, #5b96ff, #2f6bff); box-shadow: 0 10px 24px rgba(47, 107, 255, 0.3);
  display: inline-flex; align-items: center; justify-content: center; gap: 7px; margin-top: 4px; transition: all 0.15s;
}
.lg-submit:hover { filter: brightness(1.04); transform: translateY(-1px); }
.lg-submit[disabled] { opacity: 0.75; cursor: not-allowed; transform: none; }

.lg-demo { margin-top: 28px; padding-top: 20px; border-top: 1px dashed #e8edf6; }
.lg-demo-title { display: flex; align-items: center; gap: 5px; font-size: 12.5px; color: #6a7a92; font-weight: 600; }
.lg-accounts { display: grid; grid-template-columns: 1fr 1fr; gap: 9px; margin-top: 12px; }
.lg-account {
  display: flex; align-items: center; gap: 6px; height: 38px; padding: 0 11px; border-radius: 10px;
  background: #f6f9ff; border: 1px solid #e9effa; font-size: 12.5px; color: #40526b; transition: all 0.14s; text-align: left;
}
.lg-account:hover { border-color: #bcd4ff; background: #fff; color: var(--blue); }
.lg-account.active { border-color: var(--blue); background: #eef4ff; color: var(--blue); font-weight: 700; }
.lg-acc-name { font-weight: 700; }
.lg-acc-role { font-size: 10.5px; padding: 1px 6px; border-radius: 4px; background: #e8f0ff; color: #3a70f0; }
.lg-account.teacher .lg-acc-role { background: #efe9ff; color: #6a4fe0; }
.lg-acc-group { margin-left: auto; font-size: 10.5px; color: #9aa7ba; }
.lg-demo-tip { margin-top: 10px; font-size: 11.5px; line-height: 1.7; color: #9aa7ba; }

@media (max-width: 900px) {
  .login-card { grid-template-columns: 1fr; }
  .lg-promo { padding: 28px 26px 22px; }
  .lg-headline { margin: 22px 0 18px; font-size: 25px; }
  .lg-features { display: none; }
  .lg-foot { padding-top: 16px; }
  .lg-form { padding: 26px 26px 24px; }
}
</style>
