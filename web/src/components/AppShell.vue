<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Bell,
  BookOpen,
  ChevronRight,
  CircleHelp,
  ClipboardList,
  Database,
  GraduationCap,
  Home,
  LogOut,
  MessageSquareText,
  RefreshCw,
  Settings,
  Sparkles,
  UserRound,
  Workflow,
} from 'lucide-vue-next'
import BrandLogo from './BrandLogo.vue'
import Modal from './Modal.vue'
import { authState, isTeacher, logout } from '@/stores/auth'
import { toast } from '@/composables/feedback'

const props = defineProps<{ variant: 'admin' | 'student' }>()
const route = useRoute()
const router = useRouter()

const flyKey = ref('')
const userMenuOpen = ref(false)
const noticeOpen = ref(false)
const helpOpen = ref(false)

interface MenuItem {
  key: string
  label: string
  icon: any
  to: string
  children?: { key: string; label: string; to: string }[]
}

const adminMenus: MenuItem[] = [
  { key: 'home', label: '教学首页', icon: Home, to: '/admin/home' },
  { key: 'kb', label: '知识库', icon: BookOpen, to: '/admin/kb/docs' },
  {
    key: 'practice',
    label: '大模型陪练',
    icon: MessageSquareText,
    to: '/admin/scripts',
    children: [
      { key: 'scripts', label: '会话创建', to: '/admin/scripts' },
      { key: 'tasks', label: '会话任务', to: '/admin/tasks' },
    ],
  },
  { key: 'sop', label: 'SOP 陪练', icon: Workflow, to: '/admin/sop' },
  { key: 'ops', label: '智能运营', icon: Sparkles, to: '/admin/ops' },
  { key: 'data', label: '数据中心', icon: Database, to: '/admin/data' },
  { key: 'config', label: '配置中心', icon: Settings, to: '/admin/config' },
]

const studentMenus: MenuItem[] = [
  { key: 'home', label: '学员首页', icon: Home, to: '/student/home' },
  { key: 'practice', label: '大模型陪练', icon: MessageSquareText, to: '/student/tasks' },
  { key: 'learning', label: '学习中心', icon: GraduationCap, to: '/student/learning' },
  { key: 'reports', label: '练习记录', icon: ClipboardList, to: '/student/reports' },
]

const menus = computed<MenuItem[]>(() => (props.variant === 'admin' ? adminMenus : studentMenus))
const user = computed(() => authState.user)
const displayName = computed(() => user.value?.name || '未登录')
const roleLabel = computed(() => (isTeacher.value ? '教学端' : '学员端'))
const groupLabel = computed(() => user.value?.group || '未分组')
const avatarChar = computed(() => {
  const u = user.value
  if (!u) return '?'
  const raw = u.username || u.name || '?'
  return raw.slice(0, 1).toLowerCase()
})

const activeKey = computed(() => {
  const p = route.path
  if (p.startsWith('/admin/rubrics')) return route.query.from === 'ops' ? 'ops' : 'practice'
  if (p.startsWith('/admin/kb')) return 'kb'
  if (p.startsWith('/admin/scripts') || p.startsWith('/admin/tasks')) return 'practice'
  if (p.startsWith('/admin/sop')) return 'sop'
  if (p.startsWith('/admin/ops')) return 'ops'
  if (p.startsWith('/admin/data')) return 'data'
  if (p.startsWith('/admin/config') || p.startsWith('/admin/compliance')) return 'config'
  if (p.startsWith('/admin/home')) return 'home'
  if (p.startsWith('/student/learning')) return 'learning'
  if (p.startsWith('/student/tasks')) return 'practice'
  if (p.startsWith('/student/reports')) return 'reports'
  if (p.startsWith('/student/home')) return 'home'
  return (route.meta?.activeMenu as string) || ''
})

function isActive(m: MenuItem): boolean {
  return activeKey.value === m.key
}

function go(to: string) {
  flyKey.value = ''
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
  noticeOpen.value = false
}

onMounted(() => document.addEventListener('click', closePopovers))
onBeforeUnmount(() => document.removeEventListener('click', closePopovers))
</script>

<template>
  <div class="app-bg shell">
    <aside class="sidebar">
      <div class="sb-brand">
        <BrandLogo :size="28" />
      </div>
      <nav class="sb-nav">
        <div
          v-for="m in menus"
          :key="m.key"
          class="nav-item"
          :class="{ active: isActive(m), 'has-fly': m.children && m.children.length }"
          :title="m.label"
          @mouseenter="flyKey = m.key"
          @mouseleave="flyKey = ''"
          @click="go(m.to)"
        >
          <component :is="m.icon" :size="17" :stroke-width="1.9" class="nav-ico" />
          <span class="nav-label">{{ m.label }}</span>
          <ChevronRight v-if="m.key !== 'home'" :size="14" class="nav-arrow" />
          <transition name="fade">
            <div v-if="m.children && m.children.length && flyKey === m.key" class="flyout" @click.stop>
              <div
                v-for="c in m.children"
                :key="c.key"
                class="fly-item"
                :class="{ active: route.path.startsWith(c.to) }"
                @click="go(c.to)"
              >
                {{ c.label }}
              </div>
            </div>
          </transition>
        </div>
        <div class="sb-foot">
          <span class="sb-foot-ico">◎</span>
          <span>{{ variant === 'admin' ? '教学端' : '学员端' }}</span>
        </div>
      </nav>
    </aside>

    <div class="shell-main">
      <header class="topbar">
        <div class="tb-left"></div>
        <div class="tb-right">
          <div class="tb-pop-wrap">
            <button class="tb-icon" title="通知" @click.stop="noticeOpen = !noticeOpen">
              <Bell :size="18" :stroke-width="1.7" />
            </button>
            <transition name="fade">
              <div v-if="noticeOpen" class="tb-pop" @click.stop>
                <div class="tb-pop-title">通知</div>
                <div class="tb-pop-empty">暂无新通知</div>
              </div>
            </transition>
          </div>
          <button v-if="variant === 'admin'" class="tb-icon" title="帮助" @click="helpOpen = true">
            <CircleHelp :size="18" :stroke-width="1.7" />
          </button>
          <div class="tb-pop-wrap">
            <button class="tb-user" :title="displayName" @click.stop="userMenuOpen = !userMenuOpen">
              <span class="tb-avatar">{{ avatarChar }}</span>
              <span class="tb-who">
                <b>{{ displayName }}</b>
                <i :class="{ teacher: isTeacher }">{{ roleLabel }}</i>
              </span>
            </button>
            <transition name="fade">
              <div v-if="userMenuOpen" class="tb-pop tb-user-pop" @click.stop>
                <div class="tb-user-info">
                  <div class="tb-user-name">{{ displayName }}</div>
                  <div class="tb-user-meta">{{ roleLabel }} · {{ groupLabel }}</div>
                </div>
                <button v-if="isTeacher" class="tb-pop-item" @click="switchView">
                  <UserRound :size="14" />
                  <span>{{ variant === 'admin' ? '进入学员端' : '进入教学端' }}</span>
                </button>
                <button class="tb-pop-item danger tb-logout" @click="onLogout">
                  <LogOut :size="14" />
                  <span>退出登录</span>
                </button>
              </div>
            </transition>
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

    <Modal v-model="helpOpen" title="使用说明" width="560px">
      <div class="help-body">
        <div class="help-item">
          <b>教学端</b>
          <p>知识库沉淀文档 / 素材 / 试题 / 公开课 / 案例；大模型陪练中配置会话剧本与任务；SOP 陪练编排标准流程与考试；数据中心查看练习与画像。</p>
        </div>
        <div class="help-item">
          <b>学员端</b>
          <p>学员首页查看待练任务；大模型陪练完成实时语音 / 文本对练并查看报告；学习中心完成课程学习、SOP 考试与案例学习。</p>
        </div>
        <div class="help-item">
          <b>数据口径</b>
          <p>任务完成率 = 通关人数 / 参与学员数；名单完成率 = 已练习角色数 / 可练习角色数；还需拨打 = 未练习角色数。</p>
        </div>
      </div>
      <template #footer>
        <button class="pill-btn" @click="helpOpen = false">关闭</button>
      </template>
    </Modal>
  </div>
</template>

<style scoped>
.shell { display: flex; min-height: 100vh; min-width: 0; }
.sidebar {
  width: 238px; flex: none; padding: 14px 10px 20px; position: sticky; top: 0; height: 100vh;
  display: flex; flex-direction: column;
  background: linear-gradient(180deg, rgba(246, 250, 255, 0.86) 0%, rgba(235, 242, 255, 0.72) 55%, rgba(240, 240, 253, 0.78) 100%);
  border-right: 1px solid rgba(255, 255, 255, 0.65); z-index: 40; transition: width 0.18s ease, padding 0.18s ease;
}
.sb-brand { height: 46px; display: flex; align-items: center; padding: 0 10px 0 8px; margin-bottom: 8px; overflow: hidden; white-space: nowrap; }
.sb-nav { flex: 1; display: flex; flex-direction: column; gap: 4px; overflow: visible; }
.nav-item {
  position: relative; display: flex; align-items: center; gap: 9px; height: 42px; padding: 0 12px; border-radius: 10px;
  color: #33455f; font-size: 14.5px; cursor: pointer; transition: background 0.15s, color 0.15s; user-select: none;
}
.nav-item:hover { background: rgba(255, 255, 255, 0.72); color: var(--blue); }
.nav-item.active { background: linear-gradient(95deg, #4b8bff 0%, #2f6bff 100%); color: #fff; font-weight: 600; box-shadow: 0 7px 16px rgba(47, 107, 255, 0.26); }
.nav-ico { flex: none; opacity: 0.9; }
.nav-label { flex: 1; white-space: nowrap; }
.nav-arrow { opacity: 0.55; flex: none; }
.nav-item.active .nav-arrow { opacity: 0.95; }
.flyout {
  position: absolute; left: calc(100% + 6px); top: -2px; min-width: 118px; background: #fff; border-radius: 12px; padding: 7px;
  box-shadow: 0 14px 40px rgba(40, 62, 130, 0.16); border: 1px solid #eef2fa; z-index: 60;
}
.fly-item { padding: 8px 14px; border-radius: 8px; font-size: 13.5px; color: #46546c; font-weight: 500; white-space: nowrap; }
.fly-item:hover { background: #f3f7ff; color: var(--blue); }
.fly-item.active { background: #e9f1ff; color: var(--blue); font-weight: 600; }
.sb-foot {
  margin-top: auto; display: flex; align-items: center; gap: 5px; padding: 10px 10px 0; color: #93a1b8; font-size: 11.5px;
  opacity: 0.9; cursor: default; white-space: nowrap; overflow: hidden;
}
.sb-foot-ico { font-size: 12px; color: #5b8cff; }

.shell-main { flex: 1; min-width: 0; display: flex; flex-direction: column; }
.topbar { height: 52px; flex: none; display: flex; align-items: center; justify-content: space-between; padding: 2px 28px 0 18px; }
.tb-right { display: flex; align-items: center; gap: 8px; margin-left: auto; position: relative; }
.tb-icon {
  width: 30px; height: 30px; border-radius: 8px; display: inline-flex; align-items: center; justify-content: center;
  color: #43536b; transition: all 0.15s; background: transparent; border: none; cursor: pointer;
}
.tb-icon:hover { background: rgba(255, 255, 255, 0.7); color: var(--blue); }
.tb-user {
  display: inline-flex; align-items: center; gap: 8px; padding: 3px 8px 3px 4px; border-radius: 999px; border: none;
  background: transparent; cursor: pointer; transition: background 0.15s;
}
.tb-user:hover { background: rgba(255, 255, 255, 0.72); }
.tb-avatar {
  width: 30px; height: 30px; border-radius: 50%; background: linear-gradient(140deg, #4f95ff, #2f6bff); color: #fff;
  font-size: 13px; font-weight: 700; display: inline-flex; align-items: center; justify-content: center;
  box-shadow: 0 4px 10px rgba(47, 107, 255, 0.28); text-transform: lowercase; flex: none;
}
.tb-who { display: inline-flex; align-items: center; gap: 6px; max-width: 200px; }
.tb-who b { font-size: 12.5px; font-weight: 600; color: #3b4c64; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.tb-who i { font-style: normal; font-size: 10.5px; padding: 1px 6px; border-radius: 999px; background: #e8f0ff; color: #2f6bff; white-space: nowrap; }
.tb-who i.teacher { background: #e8f8ef; color: #159a5c; }
.tb-pop-wrap { position: relative; }
.tb-pop {
  position: absolute; right: 0; top: 40px; min-width: 200px; background: #fff; border-radius: 12px; padding: 8px;
  box-shadow: 0 14px 40px rgba(40, 62, 130, 0.16); border: 1px solid #eef2fa; z-index: 90;
}
.tb-pop-title { font-size: 12.5px; font-weight: 700; color: #2b3b53; padding: 6px 8px 4px; }
.tb-pop-empty { padding: 18px 10px; text-align: center; font-size: 12px; color: #98a4b8; }
.tb-user-pop { min-width: 210px; }
.tb-user-info { padding: 6px 8px 10px; border-bottom: 1px solid #f0f3f9; margin-bottom: 4px; }
.tb-user-name { font-size: 13.5px; font-weight: 700; color: #1f2d44; }
.tb-user-meta { margin-top: 3px; font-size: 11.5px; color: #8b99ad; }
.tb-pop-item {
  display: flex; align-items: center; gap: 8px; width: 100%; padding: 9px 10px; border-radius: 8px; border: none;
  background: transparent; font-size: 12.5px; color: #46566e; cursor: pointer; text-align: left;
}
.tb-pop-item:hover { background: #f3f7ff; color: var(--blue); }
.tb-pop-item.danger { color: #d0523d; }
.tb-pop-item.danger:hover { background: #fff1ee; color: #d0523d; }
.help-body { display: flex; flex-direction: column; gap: 12px; }
.help-item b { font-size: 13px; color: #1f2d44; }
.help-item p { margin-top: 4px; font-size: 12.5px; color: #5b6b83; line-height: 1.75; }

.shell-content { flex: 1; min-width: 0; }

@media (max-width: 1180px) {
  .sidebar { width: 64px; padding: 14px 6px 20px; }
  .sb-brand { padding: 0 4px; }
  .nav-label, .nav-arrow, .sb-foot span:last-child { display: none; }
  .nav-item { justify-content: center; padding: 0; }
  .nav-badge { position: absolute; right: 4px; top: 4px; }
}
@media (max-width: 900px) {
  .tb-who { display: none; }
}
</style>
