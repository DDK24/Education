<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Bell,
  BookOpen,
  CheckCircle2,
  ChevronRight,
  CircleHelp,
  Database,
  FileSearch,
  Home,
  LogOut,
  MessageSquareText,
  KeyRound,
  Search,
  Settings,
  ShieldCheck,
  Sparkles,
  UserCog,
  UserRound,
  X,
} from 'lucide-vue-next'
import BrandLogo from './BrandLogo.vue'
import Modal from './Modal.vue'
import { api } from '@/api'
import { authState, isTeacher, logout, updateAuthUser } from '@/stores/auth'
import { toast } from '@/composables/feedback'

const props = defineProps<{ variant: 'admin' | 'student' }>()
const route = useRoute()
const router = useRouter()

const userMenuOpen = ref(false)
const noticeOpen = ref(false)
const helpOpen = ref(false)
const accountOpen = ref(false)
const profileOpen = ref(false)
const savingProfile = ref(false)
const profileForm = ref({ name: '', phone: '', department: '', oldPassword: '', newPassword: '', confirmPassword: '' })
const searchOpen = ref(false)
const searchKeyword = ref('')
const pendingCount = ref(0)

interface NoticeItem {
  title: string
  time: string
  desc: string
  tone: 'orange' | 'muted'
}
const NOTICES: NoticeItem[] = [
  {
    title: '新任务已发布',
    time: '10 分钟前',
    desc: '「金融理财产品营销」已推送到理财团队，请在本周内完成 10 次练习。',
    tone: 'orange',
  },
  {
    title: '合规命中提醒',
    time: '1 小时前',
    desc: '学员 test 在电话回访中触发红线词「稳赚不赔」，已拦截并留痕。',
    tone: 'orange',
  },
  {
    title: '周榜播报',
    time: '昨天 09:00',
    desc: '上周大模型对练榜单已生成：陈小满以 71 分位列第一。',
    tone: 'muted',
  },
]
const noticeRead = ref(false)
try {
  noticeRead.value = localStorage.getItem('notice_all_read') === '1'
} catch (e) {
  /* ignore */
}
const noticeUnread = computed(() => (noticeRead.value ? 0 : 3))
const noticeSub = computed(() =>
  noticeRead.value ? '全部已读 · 任务、合规与运营提醒' : `${noticeUnread.value} 条未读 · 任务、合规与运营提醒`
)
const bellDot = computed(() => noticeUnread.value > 0 || pendingCount.value > 0)

function markAllRead() {
  if (noticeRead.value) return
  noticeRead.value = true
  try {
    localStorage.setItem('notice_all_read', '1')
  } catch (e) {
    /* ignore */
  }
  toast('已全部标为已读', 'success')
}

interface MenuItem {
  key: string
  label: string
  to: string
  match?: string[]
}
const adminMenus: MenuItem[] = [
  { key: 'home', label: '教学首页', to: '/admin/home' },
  { key: 'kb', label: '知识库', to: '/admin/kb/docs' },
  { key: 'practice', label: '大模型陪练', to: '/admin/scripts', match: ['/admin/scripts', '/admin/tasks', '/admin/rubrics'] },
  { key: 'compliance', label: '合规与审计', to: '/admin/compliance' },
  { key: 'ops', label: '智能运营', to: '/admin/ops' },
  { key: 'data', label: '数据中心', to: '/admin/data' },
  { key: 'config', label: '配置中心', to: '/admin/config' },
]
const studentMenus: MenuItem[] = [
  { key: 'home', label: '学员首页', to: '/student/home' },
  { key: 'practice', label: '大模型陪练', to: '/student/tasks', match: ['/student/tasks', '/student/practice', '/student/report'] },
  { key: 'reports', label: '练习记录', to: '/student/reports' },
]

const menus = computed<MenuItem[]>(() => (props.variant === 'admin' ? adminMenus : studentMenus))
const user = computed(() => authState.user)
const displayName = computed(() => user.value?.name || '未登录')
const roleLabel = computed(() => (props.variant === 'admin' ? '教学端' : '学员端'))
const roleSub = computed(() => {
  if (props.variant === 'admin') return isTeacher.value ? '教学管理员' : '教学端'
  return '学员'
})
const groupLabel = computed(() => user.value?.group || '未分组')
const avatarChar = computed(() => {
  const u = user.value
  if (!u) return '?'
  const raw = u.username || u.name || '?'
  return raw.slice(0, 1).toUpperCase()
})

const activeKey = computed(() => {
  const p = route.path
  if (p.startsWith('/admin/home')) return 'home'
  if (p.startsWith('/admin/kb')) return 'kb'
  if (p.startsWith('/admin/scripts') || p.startsWith('/admin/tasks') || p.startsWith('/admin/rubrics')) return 'practice'
  if (p.startsWith('/admin/compliance')) return 'compliance'
  if (p.startsWith('/admin/ops')) return 'ops'
  if (p.startsWith('/admin/data')) return 'data'
  if (p.startsWith('/admin/config')) return 'config'
  if (p.startsWith('/student/home')) return 'home'
  if (p.startsWith('/student/tasks')) return 'practice'
  if (p.startsWith('/student/reports')) return 'reports'
  return (route.meta?.activeMenu as string) || ''
})

const pageLabel = computed(() => {
  const title = (route.meta?.title as string) || ''
  return title || menus.value.find((m) => m.key === activeKey.value)?.label || ''
})
const sectionLabel = computed(() => {
  if (props.variant === 'admin') {
    if (activeKey.value === 'practice') {
      if (route.path.startsWith('/admin/tasks')) return '大模型陪练 › 会话任务'
      if (route.path.startsWith('/admin/rubrics')) return '大模型陪练 › 剧本库'
      return '大模型陪练 › 剧本库'
    }
    return pageLabel.value
  }
  if (activeKey.value === 'practice') return '大模型陪练'
  return pageLabel.value
})

/* 全局搜索 */
const searchItems = computed(() => {
  const admin = [
    { label: '教学首页', desc: '总览看板与任务情况', to: '/admin/home', icon: Home },
    { label: '知识库', desc: '文档 / 素材 / 试题 / 公开课 / 案例', to: '/admin/kb/docs', icon: BookOpen },
    { label: '剧本库', desc: '配置大模型陪练剧本', to: '/admin/scripts', icon: MessageSquareText },
    { label: '会话任务', desc: '发布与管理陪练任务', to: '/admin/tasks', icon: Sparkles },
    { label: '合规与审计', desc: '红线词库与命中记录', to: '/admin/compliance', icon: ShieldCheck },
    { label: '智能运营', desc: '推送与运营提醒', to: '/admin/ops', icon: Sparkles },
    { label: '数据中心', desc: '对练数据与排行', to: '/admin/data', icon: Database },
    { label: '配置中心', desc: '组织成员 / 角色权限 / 评分规则', to: '/admin/config', icon: Settings },
  ]
  const student = [
    { label: '学员首页', desc: '今日陪练与能力画像', to: '/student/home', icon: Home },
    { label: '大模型陪练', desc: '选择任务开始对练', to: '/student/tasks', icon: MessageSquareText },
    { label: '练习记录', desc: '查看历史对练报告', to: '/student/reports', icon: FileSearch },
  ]
  const list = props.variant === 'admin' ? admin : student
  const kw = searchKeyword.value.trim().toLowerCase()
  if (!kw) return list
  return list.filter((i) => i.label.toLowerCase().includes(kw) || i.desc.toLowerCase().includes(kw))
})

function openSearch() {
  searchKeyword.value = ''
  searchOpen.value = true
}

function goSearch(to: string) {
  searchOpen.value = false
  if (route.path !== to) router.push(to)
}

function openAccount() {
  userMenuOpen.value = false
  accountOpen.value = true
}

function openProfile() {
  profileForm.value = {
    name: user.value?.name || '',
    phone: user.value?.phone || '',
    department: user.value?.department || '',
    oldPassword: '',
    newPassword: '',
    confirmPassword: '',
  }
  profileOpen.value = true
}

async function saveProfile() {
  if (savingProfile.value) return
  if (!profileForm.value.name.trim()) {
    toast('请输入姓名', 'info')
    return
  }
  savingProfile.value = true
  try {
    const updated = await api.updateProfile({
      name: profileForm.value.name.trim(),
      phone: profileForm.value.phone.trim(),
      department: profileForm.value.department.trim(),
    })
    updateAuthUser(updated)
    toast('个人资料已保存', 'success')
  } catch (e: any) {
    toast(e?.message || '保存失败', 'error')
  } finally {
    savingProfile.value = false
  }
}

async function savePassword() {
  const f = profileForm.value
  if (!f.oldPassword || !f.newPassword) {
    toast('请填写原密码与新密码', 'info')
    return
  }
  if (f.newPassword.length < 6) {
    toast('新密码至少 6 位', 'info')
    return
  }
  if (f.newPassword !== f.confirmPassword) {
    toast('两次输入的新密码不一致', 'info')
    return
  }
  try {
    await api.changePassword({ oldPassword: f.oldPassword, newPassword: f.newPassword })
    f.oldPassword = ''
    f.newPassword = ''
    f.confirmPassword = ''
    toast('密码已修改', 'success')
  } catch (e: any) {
    toast(e?.message || '密码修改失败', 'error')
  }
}

function go(to: string) {
  userMenuOpen.value = false
  if (route.fullPath !== to) router.push(to)
}

function switchView() {
  userMenuOpen.value = false
  router.push(props.variant === 'admin' ? '/student/home' : '/admin/home')
}

function onLogout() {
  userMenuOpen.value = false
  logout()
  toast('已退出登录', 'success')
  router.replace('/login')
}

function closePopovers() {
  userMenuOpen.value = false
}

onMounted(() => {
  document.addEventListener('click', closePopovers)
  api
    .me()
    .then((u) => updateAuthUser(u))
    .catch(() => {
      /* ignore */
    })
  if (props.variant === 'student') {
    api
      .studentTasks()
      .then((list) => {
        pendingCount.value = list.filter((t) => t.progress?.requirementStatus !== '已通过').length
      })
      .catch(() => {
        /* ignore */
      })
  }
})
onBeforeUnmount(() => document.removeEventListener('click', closePopovers))
</script>

<template>
  <div class="shell">
    <aside class="sidebar">
      <div class="sb-brand">
        <BrandLogo :size="38" />
      </div>
      <div class="sb-tagline"><i></i>小哆陪练 · AI 实战陪练平台</div>
      <div class="sb-role">{{ roleLabel }}</div>
      <div class="sb-line"></div>

      <nav class="sb-nav">
        <button
          v-for="m in menus"
          :key="m.key"
          class="nav-item"
          :class="{ active: activeKey === m.key }"
          @click="go(m.to)"
        >
          <span class="nav-dot"></span>
          <span class="nav-label">{{ m.label }}</span>
          <span v-if="variant === 'student' && m.key === 'practice' && pendingCount > 0" class="nav-badge">{{ pendingCount }}</span>
        </button>
      </nav>

      <div class="sb-user" :title="displayName">
        <span class="sb-avatar">{{ avatarChar }}</span>
        <span class="sb-who">
          <b>{{ displayName }}</b>
          <i>{{ roleSub }}</i>
        </span>
      </div>
    </aside>

    <div class="shell-main">
      <header class="topbar">
        <div class="tb-crumb">
          <span>小哆陪练</span>
          <em>›</em>
          <span>{{ roleLabel }}</span>
          <em>›</em>
          <span class="cur">{{ sectionLabel }}</span>
        </div>
        <div class="tb-right">
          <button class="tb-search" @click.stop="openSearch">
            <Search :size="14" :stroke-width="1.8" />
            <span>搜索页面与功能</span>
          </button>
          <button class="tb-icon" title="通知" @click.stop="noticeOpen = true">
            <Bell :size="18" :stroke-width="1.7" />
            <i v-if="bellDot" class="tb-dot"></i>
          </button>
          <button class="tb-icon" title="帮助" @click="helpOpen = true">
            <CircleHelp :size="19" :stroke-width="1.7" />
          </button>
          <div class="tb-pop-wrap">
            <button class="tb-user" :title="displayName" @click.stop="openAccount">
              <span class="tb-avatar">{{ avatarChar }}</span>
              <span class="tb-who">
                <b>{{ displayName }}</b>
                <i>{{ roleSub }}</i>
              </span>
            </button>

          </div>
        </div>
      </header>
      <main class="shell-content">
        <router-view v-slot="{ Component }">
          <transition name="fade" mode="out-in">
            <component :is="Component" :key="route.path" />
          </transition>
        </router-view>
      </main>
    </div>

    <!-- 通知中心（M8） -->
    <Modal v-model="noticeOpen" width="560px" padding="0">
      <template #header>
        <div class="nt-head">
          <div>
            <div class="nt-title">通知中心</div>
            <div class="nt-sub">{{ noticeSub }}</div>
          </div>
          <button class="nt-close" aria-label="关闭" @click="noticeOpen = false"><X :size="16" /></button>
        </div>
      </template>
      <div class="nt-body">
        <div v-for="n in NOTICES" :key="n.title" class="nt-item">
          <span class="nt-dot" :class="{ 'is-read': noticeRead || n.tone === 'muted' }"></span>
          <div class="nt-main">
            <div class="nt-top">
              <b>{{ n.title }}</b>
              <span class="nt-time">{{ n.time }}</span>
            </div>
            <p class="nt-desc">{{ n.desc }}</p>
          </div>
        </div>
      </div>
      <div class="nt-foot">
        <button class="nt-btn ghost" :disabled="noticeRead" @click="markAllRead">全部标为已读</button>
        <button class="nt-btn primary" @click="noticeOpen = false">关闭</button>
      </div>
    </Modal>

    <!-- 账号（M10） -->
    <Modal v-model="accountOpen" title="账号" :padding="'4px 26px 22px'">
      <div class="acc-sub">{{ displayName }} · {{ roleSub }}</div>
      <div class="acc-user">
        <span class="acc-avatar">{{ avatarChar }}</span>
        <div class="acc-user-main">
          <b>{{ displayName }}</b>
          <small>{{ (user?.department || groupLabel).replace(/ \/ /g, ' · ') }}</small>
        </div>
      </div>
      <div class="acc-list">
        <button class="acc-row" @click="openProfile">
          <span class="acc-row-ico"><UserCog :size="17" /></span>
          <span class="acc-row-main"><b>个人资料</b><small>修改昵称、头像与联系方式</small></span>
          <ChevronRight :size="15" class="acc-arrow" />
        </button>
        <button class="acc-row" @click="accountOpen = false; helpOpen = true">
          <span class="acc-row-ico"><CircleHelp :size="17" /></span>
          <span class="acc-row-main"><b>帮助与快捷键</b><small>操作指引与常见问题</small></span>
          <ChevronRight :size="15" class="acc-arrow" />
        </button>
        <button class="acc-row danger" @click="accountOpen = false; onLogout()">
          <span class="acc-row-ico"><LogOut :size="17" /></span>
          <span class="acc-row-main"><b>退出登录</b><small>退出账号并回到登录页</small></span>
          <ChevronRight :size="15" class="acc-arrow" />
        </button>
      </div>
      <template #footer>
        <button class="pill-btn" @click="accountOpen = false">关闭</button>
      </template>
    </Modal>

    <!-- 个人资料 -->
    <Modal v-model="profileOpen" title="个人资料" width="520px" :padding="'4px 26px 22px'">
      <div class="pf-form">
        <div class="pf-avatar-row">
          <span class="acc-avatar lg">{{ avatarChar }}</span>
          <div>
            <b>{{ user?.username || displayName }}</b>
            <small>{{ roleLabel }} · {{ user?.role === 'student' ? '学员' : '教学管理员' }}</small>
          </div>
        </div>
        <label class="pf-field">
          <span>姓名</span>
          <input v-model="profileForm.name" class="ipt" placeholder="请输入姓名" />
        </label>
        <label class="pf-field">
          <span>手机号</span>
          <input v-model="profileForm.phone" class="ipt" placeholder="请输入手机号" />
        </label>
        <label class="pf-field">
          <span>部门</span>
          <input v-model="profileForm.department" class="ipt" placeholder="如：金融事业部 / 理财团队" />
        </label>
        <div class="pf-section">修改密码（选填）</div>
        <label class="pf-field">
          <span>原密码</span>
          <input v-model="profileForm.oldPassword" type="password" class="ipt" placeholder="请输入原密码" />
        </label>
        <div class="pf-two">
          <label class="pf-field">
            <span>新密码</span>
            <input v-model="profileForm.newPassword" type="password" class="ipt" placeholder="至少 6 位" />
          </label>
          <label class="pf-field">
            <span>确认新密码</span>
            <input v-model="profileForm.confirmPassword" type="password" class="ipt" placeholder="再次输入" />
          </label>
        </div>
      </div>
      <template #footer>
        <button class="pill-btn white" @click="profileOpen = false">取消</button>
        <button v-if="profileForm.oldPassword || profileForm.newPassword" class="pill-btn" @click="savePassword">修改密码</button>
        <button class="pill-btn" :disabled="savingProfile" @click="saveProfile">{{ savingProfile ? '保存中…' : '保存资料' }}</button>
      </template>
    </Modal>

    <!-- 帮助与快捷键 -->
    <Modal v-model="helpOpen" title="帮助与快捷键" width="580px">
      <div class="help-body">
        <div class="help-item">
          <b>教学端</b>
          <p>知识库沉淀文档 / 素材 / 试题 / 公开课 / 案例；大模型陪练中配置剧本与任务；数据中心查看练习与画像。</p>
        </div>
        <div class="help-item">
          <b>学员端</b>
          <p>学员首页查看待练任务；大模型陪练完成实时语音 / 文本对练并查看报告；练习记录回顾历史表现。</p>
        </div>
        <div class="help-item">
          <b>快捷键</b>
          <p><kbd>/</kbd> 全局搜索　<kbd>Esc</kbd> 关闭弹层　<kbd>Enter</kbd> 发送对话</p>
        </div>
        <div class="help-item">
          <b>数据口径</b>
          <p>任务完成率 = 通关人数 / 参与学员数；名单完成率 = 已练习角色数 / 可练习角色数；还需拨打 = 未练习角色数。</p>
        </div>
      </div>
      <template #footer>
        <button class="pill-btn" @click="helpOpen = false">知道了</button>
      </template>
    </Modal>

    <!-- 全局搜索 -->
    <Modal v-model="searchOpen" title="搜索页面与功能" width="520px" :padding="'10px 18px 18px'">
      <div class="gs-box">
        <Search :size="16" />
        <input v-model="searchKeyword" placeholder="输入页面名称，如：剧本库、练习记录" autofocus />
      </div>
      <div class="gs-list">
        <button v-for="item in searchItems" :key="item.to" class="gs-item" @click="goSearch(item.to)">
          <span class="gs-ico"><component :is="item.icon" :size="16" /></span>
          <span class="gs-main">
            <b>{{ item.label }}</b>
            <small>{{ item.desc }}</small>
          </span>
          <CheckCircle2 :size="15" class="gs-go" />
        </button>
        <div v-if="!searchItems.length" class="empty" style="padding: 24px 0">没有找到相关页面或功能</div>
      </div>
    </Modal>
  </div>
</template>

<style scoped>
.shell { display: flex; min-height: 100vh; min-width: 0; background: #f4f1ea; }

/* ---------- 深色侧边栏 ---------- */
.sidebar {
  width: 236px;
  flex: none;
  position: sticky;
  top: 0;
  height: 100vh;
  background: #16181c;
  padding: 22px 14px 30px;
  display: flex;
  flex-direction: column;
  z-index: 40;
}
.sb-brand { padding-left: 10px; height: 38px; display: flex; align-items: center; }
.sb-tagline {
  margin-top: 12px;
  padding-left: 11px;
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 10px;
  line-height: 1.4;
  color: #8b8f97;
  white-space: nowrap;
}
.sb-tagline i { width: 5px; height: 5px; border-radius: 50%; background: #de5327; flex: none; }
.sb-role { margin-top: 26px; padding-left: 10px; font-size: 11px; color: #7e828a; }
.sb-line { margin: 12px 10px 12px; height: 1px; background: #2a2d34; }
.sb-nav { flex: 1; display: flex; flex-direction: column; gap: 4px; }
.nav-item {
  position: relative;
  display: flex;
  align-items: center;
  gap: 8px;
  height: 38px;
  padding: 0 16px;
  border-radius: 10px;
  color: #a2a5ac;
  font-size: 14px;
  text-align: left;
  transition: background 0.15s, color 0.15s;
}
.nav-item:hover { background: #1e2128; color: #e7e4dc; }
.nav-dot { width: 6px; height: 6px; border-radius: 50%; background: #5a5f68; flex: none; transition: background 0.15s; }
.nav-label { flex: 1; white-space: nowrap; }
.nav-item.active { background: #252932; color: #fff; font-weight: 700; }
.nav-item.active::before {
  content: '';
  position: absolute;
  left: -14px;
  top: 9px;
  width: 3px;
  height: 20px;
  border-radius: 2px;
  background: #de5327;
}
.nav-item.active .nav-dot { background: #f4f1ea; }
.nav-badge {
  min-width: 18px;
  height: 18px;
  padding: 0 5px;
  border-radius: 999px;
  background: #de5327;
  color: #fff;
  font-size: 10.5px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: none;
}
.sb-user { display: flex; align-items: center; gap: 10px; padding: 8px 10px 0; }
.sb-avatar {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  background: #2a2e37;
  color: #f4f1ea;
  font-size: 14px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: none;
}
.sb-who { display: flex; flex-direction: column; min-width: 0; line-height: 1.35; }
.sb-who b { font-size: 13px; font-weight: 700; color: #fff; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.sb-who i { font-style: normal; font-size: 11px; color: #7e828a; }

/* ---------- 主体 ---------- */
.shell-main { flex: 1; min-width: 0; display: flex; flex-direction: column; }
.topbar {
  height: 62px;
  flex: none;
  padding: 0 32px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  border-bottom: 1px solid #e1dbcb;
  background: #f4f1ea;
  position: sticky;
  top: 0;
  z-index: 30;
}
.tb-crumb {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  color: #77736a;
  min-width: 0;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.tb-crumb em { font-style: normal; color: #a8a294; }
.tb-crumb .cur { color: #2b2f36; }
.tb-right { display: flex; align-items: center; gap: 12px; flex: none; }
.tb-search {
  height: 36px;
  padding: 0 14px 0 12px;
  border-radius: 10px;
  background: #fffdf9;
  border: 1px solid #e1dbcb;
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  color: #77736a;
  transition: border-color 0.15s;
}
.tb-search:hover { border-color: #1657e9; color: #1657e9; }
.tb-icon {
  position: relative;
  width: 36px;
  height: 36px;
  border-radius: 10px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: #2b2f36;
  transition: background 0.15s;
}
.tb-icon:hover { background: #eae5d9; }
.tb-dot {
  position: absolute;
  right: 7px;
  top: 6px;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: #de5327;
}
.tb-pop-wrap { position: relative; }
.tb-user {
  height: 40px;
  padding: 0 8px 0 4px;
  border-radius: 999px;
  display: inline-flex;
  align-items: center;
  gap: 9px;
  transition: background 0.15s;
}
.tb-user:hover { background: #eae5d9; }
.tb-avatar {
  width: 34px;
  height: 34px;
  border-radius: 50%;
  background: #16181c;
  color: #f4f1ea;
  font-size: 15px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: none;
}
.tb-who { display: flex; flex-direction: column; align-items: flex-start; line-height: 1.3; }
.tb-who b { font-size: 13px; font-weight: 700; color: #16181c; }
.tb-who i { font-style: normal; font-size: 11px; color: #77736a; }

.tb-pop {
  position: absolute;
  right: 0;
  top: calc(100% + 8px);
  min-width: 200px;
  background: #fffdf9;
  border: 1px solid #e1dbcb;
  border-radius: 14px;
  box-shadow: 0 16px 40px rgba(23, 23, 28, 0.14);
  padding: 10px;
  z-index: 60;
}
.tb-pop-title { font-size: 13px; font-weight: 700; color: #16181c; padding: 4px 8px 8px; }
.tb-pop-empty { font-size: 12.5px; color: #9b978d; padding: 10px 8px 12px; }
.tb-user-pop { min-width: 220px; }
.tb-user-info { padding: 6px 8px 10px; border-bottom: 1px solid #eae5d9; margin-bottom: 6px; }
.tb-user-name { font-size: 13.5px; font-weight: 700; color: #16181c; }
.tb-user-meta { font-size: 11.5px; color: #77736a; margin-top: 2px; }
.tb-pop-item {
  width: 100%;
  height: 34px;
  padding: 0 8px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  color: #2b2f36;
  text-align: left;
}
.tb-pop-item:hover { background: #f4f1ea; }
.tb-pop-item.danger { color: #c0392b; }
.tb-pop-item.danger:hover { background: #fdecea; }

.shell-content { flex: 1; min-width: 0; padding: 30px 32px 40px; }

/* 弹层内容 */
.help-body { display: flex; flex-direction: column; gap: 14px; }
.help-item b { display: block; font-size: 13.5px; color: #16181c; margin-bottom: 4px; }
.help-item p { font-size: 13px; color: #77736a; line-height: 1.7; }
.help-item kbd {
  display: inline-block;
  padding: 1px 7px;
  border: 1px solid #d3ccba;
  border-bottom-width: 2px;
  border-radius: 6px;
  background: #f9f7f2;
  font-family: inherit;
  font-size: 12px;
  color: #2b2f36;
  margin: 0 3px;
}
.gs-box {
  display: flex;
  align-items: center;
  gap: 9px;
  height: 42px;
  padding: 0 12px;
  border: 1px solid #d3ccba;
  border-radius: 10px;
  background: #f9f7f2;
  color: #77736a;
  margin-bottom: 10px;
}
.gs-box input { flex: 1; border: none; outline: none; background: transparent; font-size: 13.5px; color: #16181c; }
.gs-list { display: flex; flex-direction: column; gap: 4px; max-height: 340px; overflow-y: auto; }
.gs-item {
  display: flex;
  align-items: center;
  gap: 11px;
  padding: 9px 10px;
  border-radius: 10px;
  text-align: left;
  transition: background 0.15s;
}
.gs-item:hover { background: #f4f1ea; }
.gs-ico {
  width: 32px;
  height: 32px;
  border-radius: 9px;
  background: #e9efff;
  color: #0f42bc;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: none;
}
.gs-main { flex: 1; display: flex; flex-direction: column; min-width: 0; }
.gs-main b { font-size: 13.5px; color: #16181c; }
.gs-main small { font-size: 11.5px; color: #9b978d; }
.gs-go { color: #c7d8fb; }

/* ---------- 响应式 ---------- */
@media (max-width: 1100px) {
  .sidebar { width: 196px; }
  .shell-content { padding: 24px 22px 32px; }
  .topbar { padding: 0 22px; }
}
@media (max-width: 900px) {
  .sidebar { width: 68px; padding: 18px 8px 22px; align-items: center; }
  .sb-brand { padding: 0; }
  .sb-brand :deep(.brand-img) { height: 28px !important; }
  .sb-tagline, .sb-role, .sb-line, .sb-who { display: none; }
  .sb-nav { width: 100%; margin-top: 18px; align-items: center; }
  .nav-item { width: 48px; padding: 0; justify-content: center; }
  .nav-label { display: none; }
  .nav-item.active::before { left: -8px; }
  .nav-badge { position: absolute; right: 2px; top: 2px; min-width: 14px; height: 14px; font-size: 9px; }
  .sb-user { padding: 6px 0 0; }
  .tb-search span { display: none; }
  .tb-search { padding: 0 10px; }
  .shell-content { padding: 20px 16px 28px; }
  .topbar { padding: 0 16px; }
}
@media (max-width: 640px) {
  .tb-who { display: none; }
  .tb-crumb span:not(.cur) { display: none; }
  .tb-crumb em { display: none; }
}

/* 账号弹层 */
.acc-sub { font-size: 12px; color: #77736a; margin: -2px 0 14px; }
.acc-user { display: flex; align-items: center; gap: 12px; margin-bottom: 14px; }
.acc-avatar {
  width: 44px; height: 44px; border-radius: 50%; background: #16181c; color: #f4f1ea;
  font-size: 18px; font-weight: 700; display: inline-flex; align-items: center; justify-content: center; flex: none;
}
.acc-avatar.lg { width: 52px; height: 52px; font-size: 21px; }
.acc-user-main { display: flex; flex-direction: column; gap: 2px; }
.acc-user-main b { font-size: 15px; font-weight: 700; color: #16181c; }
.acc-user-main small { font-size: 12px; color: #77736a; }
.acc-list { display: flex; flex-direction: column; gap: 2px; }
.acc-row {
  display: flex; align-items: center; gap: 12px; width: 100%; padding: 10px 10px; border-radius: 10px; text-align: left;
  transition: background 0.15s;
}
.acc-row:hover { background: #f9f7f2; }
.acc-row-ico { width: 30px; height: 30px; display: inline-flex; align-items: center; justify-content: center; color: #2b2f36; flex: none; }
.acc-row-main { flex: 1; display: flex; flex-direction: column; gap: 1px; min-width: 0; }
.acc-row-main b { font-size: 13.5px; font-weight: 700; color: #16181c; }
.acc-row-main small { font-size: 11.5px; color: #9b978d; }
.acc-arrow { color: #b8b1a2; flex: none; }
.acc-row.danger .acc-row-ico, .acc-row.danger .acc-row-main b { color: #c0392b; }
.pf-form { display: flex; flex-direction: column; gap: 12px; }
.pf-avatar-row { display: flex; align-items: center; gap: 12px; margin-bottom: 4px; }
.pf-avatar-row b { display: block; font-size: 14px; color: #16181c; }
.pf-avatar-row small { font-size: 12px; color: #77736a; }
.pf-field { display: flex; flex-direction: column; gap: 5px; flex: 1; }
.pf-field > span { font-size: 12px; font-weight: 600; color: #2b2f36; }
.pf-two { display: flex; gap: 10px; }
.pf-section { padding-top: 8px; border-top: 1px solid #eae5d9; font-size: 12.5px; font-weight: 700; color: #16181c; }

/* 通知中心（M8） */
.nt-head {
  display: flex; align-items: flex-start; justify-content: space-between; gap: 16px;
  padding: 24px 28px 0;
}
.nt-title { font-size: 17px; font-weight: 700; color: var(--ink); line-height: 1.35; }
.nt-sub { margin-top: 4px; font-size: 12px; color: #77736a; line-height: 1.55; }
.nt-close {
  width: 28px; height: 28px; border-radius: 50%; background: #efeae0; color: #77736a;
  display: inline-flex; align-items: center; justify-content: center; flex: none;
  transition: background 0.15s, color 0.15s;
}
.nt-close:hover { background: #e6e0d2; color: var(--ink); }
.nt-body { padding: 22px 28px 44px; display: flex; flex-direction: column; gap: 12px; }
.nt-item {
  display: flex; align-items: flex-start; gap: 11px; min-height: 84px; padding: 16px 18px;
  background: #f9f7f2; border: 1px solid #e1dbcb; border-radius: 12px;
}
.nt-dot { width: 8px; height: 8px; border-radius: 50%; background: #de5327; flex: none; margin-top: 6px; }
.nt-dot.is-read { background: #d3ccba; }
.nt-main { flex: 1; min-width: 0; }
.nt-top { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.nt-top b { font-size: 13.5px; font-weight: 700; color: #16181c; line-height: 20px; }
.nt-time { font-size: 11.5px; color: #9b978d; white-space: nowrap; }
.nt-desc { margin-top: 4px; font-size: 12px; color: #77736a; line-height: 1.65; }
.nt-foot {
  margin: 0 28px; padding: 13px 0 14px; border-top: 1px solid #eae5d9;
  display: flex; align-items: center; justify-content: flex-end; gap: 10px;
}
.nt-btn {
  height: 38px; padding: 0 16px; border-radius: 10px; font-size: 13.5px; font-weight: 700;
  display: inline-flex; align-items: center; justify-content: center; border: 1px solid transparent;
  transition: all 0.16s ease;
}
.nt-btn.primary { background: var(--blue); color: #fff; }
.nt-btn.primary:hover { background: #1149c9; }
.nt-btn.ghost { background: var(--surface); color: var(--ink-2); border-color: #d3ccba; }
.nt-btn.ghost:hover { color: var(--blue); border-color: var(--blue); }
.nt-btn[disabled] { opacity: 0.5; cursor: not-allowed; }
</style>
