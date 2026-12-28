<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import {
  BookOpen,
  ClipboardList,
  GraduationCap,
  ChevronRight,
  Flame,
  MessageSquareText,
  Trophy,
  Play,
  CheckCircle2,
} from 'lucide-vue-next'
import { api } from '@/api'
import type { StudentHomeData } from '@/api/types'
import { authState } from '@/stores/auth'
import { toast } from '@/composables/feedback'

const router = useRouter()
const loading = ref(true)
const data = ref<StudentHomeData | null>(null)

const rankType = ref<'llm' | 'sop'>('llm')
const rankTaskId = ref<number | ''>('')
const rankRoleId = ref<number | ''>('')
const rankLoading = ref(false)

const userName = computed(() => authState.user?.name || '学员')
const progressPercent = computed(() => {
  const d = data.value
  if (!d || !d.total) return 0
  return Math.round((d.completed / d.total) * 100)
})
const ringStyle = computed(() => {
  const p = progressPercent.value
  return { background: `conic-gradient(#2f6bff ${p * 3.6}deg, #e6edf9 0deg)` }
})

const commonFns = [
  { key: 'learning', label: '学习中心', desc: '课程 · 练习 · 考试', icon: GraduationCap, to: '/student/learning' },
  { key: 'reports', label: '练习记录', desc: '历史报告与得分', icon: ClipboardList, to: '/student/reports' },
  { key: 'exam', label: 'SOP 考试', desc: '标准流程限时考核', icon: BookOpen, to: '/student/learning?tab=exam' },
  { key: 'cases', label: '案例库', desc: '优秀话术与案例', icon: MessageSquareText, to: '/student/learning?tab=cases' },
]

const pendingTasks = computed(() => {
  const d = data.value
  if (!d) return []
  const done = new Set(d.completedTaskNames || [])
  return (d.tasks || []).filter((t) => !done.has(t.name))
})

const maxScore = computed(() => {
  const list = data.value?.ranking || []
  return Math.max(1, ...list.map((r) => r.score))
})

async function loadHome() {
  loading.value = true
  try {
    data.value = await api.getStudentHome({
      type: rankType.value,
      taskId: rankTaskId.value || null,
      roleId: rankType.value === 'llm' ? rankRoleId.value || null : null,
    })
  } catch (e: any) {
    toast(e?.message || '首页数据加载失败', 'error')
  } finally {
    loading.value = false
  }
}

async function loadRanking() {
  rankLoading.value = true
  try {
    data.value = await api.getStudentHome({
      type: rankType.value,
      taskId: rankTaskId.value || null,
      roleId: rankType.value === 'llm' ? rankRoleId.value || null : null,
    })
  } catch (e: any) {
    toast(e?.message || '排行加载失败', 'error')
  } finally {
    rankLoading.value = false
  }
}

watch(rankType, () => {
  rankTaskId.value = ''
  rankRoleId.value = ''
  loadRanking()
})
watch([rankTaskId, rankRoleId], () => loadRanking())

onMounted(loadHome)
</script>

<template>
  <div class="page-pad shome">
    <!-- 欢迎与进度 -->
    <section class="hero">
      <div class="hero-left">
        <div class="hero-hi">Hi，{{ userName }} 👋</div>
        <h1 class="hero-title">今天也要好好练习哦</h1>
        <p class="hero-sub">完成每日对练任务，稳步提升你的沟通与业务能力</p>
        <div class="hero-actions">
          <button class="pill-btn white" @click="router.push('/student/tasks')">
            <Play :size="14" /> 开始对练
          </button>
          <button class="pill-btn ghost" @click="router.push('/student/learning')">
            <GraduationCap :size="14" /> 进入学习中心
          </button>
        </div>
      </div>
      <div class="hero-progress">
        <div class="ring" :style="ringStyle">
          <div class="ring-hole">
            <b>{{ progressPercent }}%</b>
            <span>对练进度</span>
          </div>
        </div>
        <div class="hero-progress-info">
          <div class="hp-title">对练完成进度</div>
          <div class="hp-num">{{ data?.completed ?? 0 }} / {{ data?.total ?? 0 }} 个任务</div>
          <div class="hp-hint">完成全部进行中任务即可达成目标</div>
        </div>
      </div>
    </section>

    <!-- 常用功能 -->
    <section class="card panel">
      <div class="panel-head">
        <h3 class="card-title">常用功能</h3>
      </div>
      <div class="fn-grid">
        <button v-for="f in commonFns" :key="f.key" class="fn-item" @click="router.push(f.to)">
          <span class="fn-ico"><component :is="f.icon" :size="19" /></span>
          <span class="fn-text">
            <b>{{ f.label }}</b>
            <small>{{ f.desc }}</small>
          </span>
          <ChevronRight :size="15" class="fn-arrow" />
        </button>
      </div>
    </section>

    <div class="two-col">
      <!-- 待练任务 -->
      <section class="card panel">
        <div class="panel-head">
          <h3 class="card-title">待完成任务</h3>
          <button class="link" @click="router.push('/student/tasks')">全部任务 <ChevronRight :size="13" /></button>
        </div>
        <div v-if="loading" class="sk-list">
          <div v-for="i in 3" :key="i" class="sk-row"></div>
        </div>
        <div v-else-if="pendingTasks.length" class="task-list">
          <button v-for="t in pendingTasks.slice(0, 5)" :key="t.id" class="task-row" @click="router.push(`/student/tasks/${t.id}`)">
            <span class="task-ico"><MessageSquareText :size="17" /></span>
            <span class="task-main">
              <b>{{ t.name }}</b>
              <small>待完成 · 点击进入练习准备</small>
            </span>
            <span class="task-go"><Play :size="14" /></span>
          </button>
        </div>
        <div v-else class="empty">
          <div class="empty-ico"><CheckCircle2 :size="22" /></div>
          <p>{{ (data?.tasks || []).length ? '所有进行中任务都已完成，真棒！' : '暂无待完成任务' }}</p>
        </div>
      </section>

      <!-- 学习排行 -->
      <section class="card panel">
        <div class="panel-head">
          <h3 class="card-title"><Trophy :size="16" class="title-ico" /> 学习排行</h3>
          <div class="rank-tabs">
            <button :class="{ active: rankType === 'llm' }" @click="rankType = 'llm'">大模型对练</button>
            <button :class="{ active: rankType === 'sop' }" @click="rankType = 'sop'">SOP 考试</button>
          </div>
        </div>
        <div class="rank-filters">
          <select v-model="rankTaskId" class="sel">
            <option value="">全部{{ rankType === 'llm' ? '任务' : 'SOP' }}</option>
            <option v-for="t in data?.filterTasks || []" :key="t.id" :value="t.id">{{ t.name }}</option>
          </select>
          <select v-if="rankType === 'llm'" v-model="rankRoleId" class="sel">
            <option value="">全部角色</option>
            <option v-for="r in data?.filterRoles || []" :key="r.id" :value="r.id">{{ r.name }}</option>
          </select>
        </div>
        <div v-if="rankLoading" class="sk-list">
          <div v-for="i in 4" :key="i" class="sk-row"></div>
        </div>
        <div v-else-if="(data?.ranking || []).length" class="rank-list">
          <div v-for="r in data?.ranking || []" :key="r.rank" class="rank-row" :class="{ top3: r.rank <= 3 }">
            <span class="rank-no" :class="'no' + r.rank">{{ r.rank }}</span>
            <span class="rank-avatar">{{ r.avatarText }}</span>
            <span class="rank-name">{{ r.name }}</span>
            <span class="rank-bar"><i :style="{ width: Math.max(8, Math.round((r.score / maxScore) * 100)) + '%' }"></i></span>
            <b class="rank-score">{{ r.score }}<small>分</small></b>
          </div>
        </div>
        <div v-else class="empty">
          <div class="empty-ico"><Flame :size="22" /></div>
          <p>暂无排行数据，完成一次练习即可上榜</p>
        </div>
      </section>
    </div>
  </div>
</template>

<style scoped>
.shome { display: flex; flex-direction: column; gap: 16px; }
.hero {
  display: flex; align-items: center; justify-content: space-between; gap: 24px; padding: 24px 28px; border-radius: 18px;
  background: linear-gradient(120deg, #4b8bff 0%, #2f6bff 55%, #6b5cff 100%); color: #fff;
  box-shadow: 0 14px 34px rgba(47, 107, 255, 0.24); position: relative; overflow: hidden;
}
.hero::after { content: ''; position: absolute; right: -40px; top: -60px; width: 220px; height: 220px; border-radius: 50%; background: rgba(255, 255, 255, 0.09); }
.hero-hi { font-size: 13px; opacity: 0.9; }
.hero-title { margin: 6px 0 0; font-size: 24px; font-weight: 800; letter-spacing: 0.5px; }
.hero-sub { margin: 6px 0 0; font-size: 13px; opacity: 0.86; }
.hero-actions { margin-top: 16px; display: flex; gap: 10px; }
.hero-actions .pill-btn { display: inline-flex; align-items: center; gap: 6px; }
.pill-btn.ghost { background: rgba(255, 255, 255, 0.16); color: #fff; box-shadow: none; border: 1px solid rgba(255, 255, 255, 0.35); }
.pill-btn.ghost:hover { background: rgba(255, 255, 255, 0.24); }
.hero-progress { display: flex; align-items: center; gap: 16px; position: relative; z-index: 1; }
.ring { width: 104px; height: 104px; border-radius: 50%; display: flex; align-items: center; justify-content: center; background: conic-gradient(#fff 0deg, rgba(255,255,255,0.25) 0deg); }
.ring-hole { width: 80px; height: 80px; border-radius: 50%; background: #3f7bfa; display: flex; flex-direction: column; align-items: center; justify-content: center; }
.ring-hole b { font-size: 21px; line-height: 1.1; }
.ring-hole span { font-size: 10.5px; opacity: 0.85; }
.hp-title { font-size: 12px; opacity: 0.85; }
.hp-num { margin-top: 4px; font-size: 19px; font-weight: 800; }
.hp-hint { margin-top: 4px; font-size: 11.5px; opacity: 0.78; }

.panel { padding: 15px 16px; }
.panel-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-bottom: 12px; }
.card-title { margin: 0; font-size: 14.5px; font-weight: 700; color: #1f2d44; display: inline-flex; align-items: center; gap: 6px; }
.title-ico { color: #e2a423; }
.link { display: inline-flex; align-items: center; gap: 2px; border: none; background: transparent; color: #3b74f5; font-size: 12.5px; cursor: pointer; padding: 0; }

.fn-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; }
.fn-item { display: flex; align-items: center; gap: 10px; padding: 13px; border: 1px solid #eef2fa; border-radius: 12px; background: #fafcff; cursor: pointer; text-align: left; transition: all 0.15s; }
.fn-item:hover { border-color: #cfe0ff; background: #fff; box-shadow: 0 8px 20px rgba(60, 100, 200, 0.08); transform: translateY(-1px); }
.fn-ico { width: 38px; height: 38px; border-radius: 11px; background: #edf3ff; color: #3b74f5; display: inline-flex; align-items: center; justify-content: center; flex: none; }
.fn-text { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.fn-text b { font-size: 13.5px; color: #2b3b53; }
.fn-text small { font-size: 11px; color: #98a4b8; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.fn-arrow { color: #b4c0d4; flex: none; }

.two-col { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
.task-list { display: flex; flex-direction: column; gap: 8px; }
.task-row { display: flex; align-items: center; gap: 11px; padding: 11px 12px; border: 1px solid #eef2fa; border-radius: 11px; background: #fafcff; cursor: pointer; text-align: left; transition: all 0.15s; }
.task-row:hover { border-color: #cfe0ff; background: #fff; }
.task-ico { width: 34px; height: 34px; border-radius: 10px; background: #edf3ff; color: #3b74f5; display: inline-flex; align-items: center; justify-content: center; flex: none; }
.task-main { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.task-main b { font-size: 13px; color: #2b3b53; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.task-main small { font-size: 11px; color: #98a4b8; }
.task-go { width: 28px; height: 28px; border-radius: 50%; background: #2f6bff; color: #fff; display: inline-flex; align-items: center; justify-content: center; flex: none; }

.rank-tabs { display: flex; gap: 3px; background: #f4f7fc; padding: 3px; border-radius: 8px; }
.rank-tabs button { border: none; background: transparent; padding: 4px 10px; border-radius: 6px; font-size: 12px; color: #5b6b83; cursor: pointer; }
.rank-tabs button.active { background: #fff; color: #2f6bff; font-weight: 600; box-shadow: 0 2px 6px rgba(47, 107, 255, 0.1); }
.rank-filters { display: flex; gap: 8px; margin-bottom: 10px; }
.rank-filters .sel { height: 32px; font-size: 12.5px; }
.rank-list { display: flex; flex-direction: column; gap: 6px; }
.rank-row { display: flex; align-items: center; gap: 9px; padding: 7px 9px; border-radius: 9px; font-size: 12.5px; color: #46566e; }
.rank-row.top3 { background: #f8faff; }
.rank-no { width: 20px; height: 20px; border-radius: 6px; background: #f1f4f9; color: #8b99ad; font-size: 11px; font-weight: 700; display: inline-flex; align-items: center; justify-content: center; flex: none; }
.rank-no.no1 { background: #fff3d6; color: #d99a1f; }
.rank-no.no2 { background: #eef1f7; color: #6b7c93; }
.rank-no.no3 { background: #fdf0e5; color: #c47a2c; }
.rank-avatar { width: 26px; height: 26px; border-radius: 50%; background: linear-gradient(140deg, #6aa0ff, #2f6bff); color: #fff; font-size: 11.5px; font-weight: 700; display: inline-flex; align-items: center; justify-content: center; flex: none; }
.rank-name { width: 64px; flex: none; color: #2b3b53; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.rank-bar { flex: 1; height: 7px; border-radius: 999px; background: #eef2f9; overflow: hidden; }
.rank-bar i { display: block; height: 100%; border-radius: 999px; background: linear-gradient(90deg, #7fb0ff, #2f6bff); }
.rank-score { width: 46px; text-align: right; color: #2f6bff; font-size: 13.5px; }
.rank-score small { font-size: 10.5px; font-weight: 500; color: #98a4b8; margin-left: 1px; }

.sk-list { display: flex; flex-direction: column; gap: 8px; }
.sk-row { height: 48px; border-radius: 10px; background: linear-gradient(90deg, #eef2f8 25%, #f7f9fc 37%, #eef2f8 63%); background-size: 400% 100%; animation: sk 1.2s ease infinite; }
@keyframes sk { 0% { background-position: 100% 0; } 100% { background-position: 0 0; } }

@media (max-width: 1080px) {
  .two-col { grid-template-columns: 1fr; }
  .fn-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 760px) {
  .hero { flex-direction: column; align-items: flex-start; }
}
</style>
