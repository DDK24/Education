<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { Info, ScrollText } from 'lucide-vue-next'
import TrainingInfoModal from '@/components/TrainingInfoModal.vue'
import { api } from '@/api'
import type { StudentHomeData, StudentTaskItem, Task } from '@/api/types'
import { authState } from '@/stores/auth'
import { toast } from '@/composables/feedback'
import { agentBadge, modeLabel } from '@/utils/display'

const router = useRouter()
const loading = ref(true)
const data = ref<StudentHomeData | null>(null)
const tasks = ref<StudentTaskItem[]>([])
const rankTaskId = ref<number | ''>('')
const rankLoading = ref(false)

const infoOpen = ref(false)
const infoTask = ref<Task | null>(null)

const completedCount = computed(() => data.value?.completed ?? 0)
const totalCount = computed(() => data.value?.total ?? tasks.value.length)
const remainingCount = computed(() => Math.max(0, totalCount.value - completedCount.value))
const progressPercent = computed(() => {
  if (!totalCount.value) return 0
  return Math.round((completedCount.value / totalCount.value) * 100)
})

const taskList = computed(() => {
  const doneNames = new Set(data.value?.completedTaskNames || [])
  return tasks.value
    .map((t) => {
      const done = doneNames.has(t.name) || t.progress?.requirementStatus === '已通过'
      const total = t.progress?.requiredTimes ?? t.requiredTimes ?? 0
      const doneTimes = t.progress?.completedTimes ?? 0
      return { ...t, done, doneTimes, totalTimes: total }
    })
    .sort((a, b) => Number(a.done) - Number(b.done))
})

const nextTask = computed(() => taskList.value.find((t) => !t.done) || taskList.value[0] || null)

function taskBadge(t: StudentTaskItem) {
  return agentBadge(t.agentKey, t.agentCategory, t.name)
}

const ranking = computed(() => data.value?.ranking || [])

async function loadHome() {
  loading.value = true
  try {
    const [home, list] = await Promise.all([
      api.getStudentHome({ type: 'llm', taskId: rankTaskId.value || null }),
      api.studentTasks().catch(() => [] as StudentTaskItem[]),
    ])
    data.value = home
    tasks.value = list
  } catch (e: any) {
    toast(e?.message || '首页数据加载失败', 'error')
  } finally {
    loading.value = false
  }
}

async function loadRanking() {
  rankLoading.value = true
  try {
    const home = await api.getStudentHome({ type: 'llm', taskId: rankTaskId.value || null })
    if (data.value) data.value = { ...data.value, ranking: home.ranking, filterTasks: home.filterTasks, filterRoles: home.filterRoles }
    else data.value = home
  } catch (e: any) {
    toast(e?.message || '排行加载失败', 'error')
  } finally {
    rankLoading.value = false
  }
}

watch(rankTaskId, loadRanking)
onMounted(loadHome)

function openTask(t: StudentTaskItem) {
  router.push(`/student/tasks/${t.id}`)
}
function openInfo(t: StudentTaskItem) {
  infoTask.value = t as unknown as Task
  infoOpen.value = true
}
</script>

<template>
  <div class="page-pad shome">
    <!-- 深色英雄区 -->
    <section class="hero">
      <div class="hero-left">
        <div class="hero-kicker">— 小哆陪练 · 学员端</div>
        <h1 class="hero-title">把每一次开口，<br />都练成肌肉记忆。</h1>
        <p class="hero-desc">AI 客户已经就位。选一个任务，戴上耳机，像真正面对客户那样开始这次通话。</p>
        <div class="hero-actions">
          <button class="hero-btn primary" :disabled="!nextTask" @click="nextTask && router.push(`/student/tasks/${nextTask.id}`)">继续对练</button>
          <button class="hero-btn ghost" @click="router.push('/student/reports')">查看练习记录</button>
        </div>
      </div>
      <div class="hero-progress">
        <div class="hp-label">本周进度</div>
        <div class="hp-num">{{ completedCount }}<small>/ {{ totalCount }} 个任务</small></div>
        <div class="hp-bar"><i :style="{ width: progressPercent + '%' }"></i></div>
        <div class="hp-foot">已完成 {{ completedCount }} 个，还剩 {{ remainingCount }} 个待完成</div>
      </div>
    </section>

    <div class="sh-grid">
      <div class="sh-main">
        <!-- 大模型陪练 -->
        <section class="panel tasks-panel">
          <div class="panel-head">
            <div class="ph-left">
              <h2 class="panel-title">大模型陪练</h2>
              <span class="panel-sub">已完成 {{ completedCount }} / {{ totalCount }}</span>
            </div>
            <button class="link" @click="router.push('/student/tasks')">全部任务 →</button>
          </div>

          <div v-if="loading" class="sk-list">
            <div v-for="i in 2" :key="i" class="sk-row"></div>
          </div>
          <div v-else-if="taskList.length" class="task-list">
            <div v-for="t in taskList" :key="t.id" class="task-row" @click="openTask(t)">
              <div class="task-avatar" :class="taskBadge(t).tone">{{ taskBadge(t).char }}</div>
              <div class="task-main">
                <div class="task-name">{{ t.name }}</div>
                <div class="task-desc">{{ t.desc || t.background || '大模型扮演真实客户，开始一次沉浸式对练' }}</div>
                <div class="task-meta">
                  <span class="meta-chip">{{ modeLabel(t.mode) }}</span>
                  <span class="meta-text">{{ t.endTime || '不限时' }} 结束 · {{ t.practicedCount ?? 0 }} 人练过</span>
                </div>
              </div>
              <div class="task-side">
                <div class="side-top">
                  <span class="progress-chip">我的进度 {{ t.doneTimes }}/{{ t.totalTimes || 1 }}</span>
                  <span class="state-chip" :class="{ done: t.done }">{{ t.done ? '已达标' : '未开始' }}</span>
                </div>
                <div class="side-bar"><i :style="{ width: Math.min(100, (t.doneTimes / Math.max(1, t.totalTimes || 1)) * 100) + '%' }"></i></div>
                <button class="link side-go" @click.stop="openTask(t)">开始对练 →</button>
              </div>
            </div>
          </div>
          <div v-else class="empty">
            <p>暂无进行中的对练任务，请等待老师发布</p>
          </div>
        </section>
      </div>

      <aside class="sh-rail">
        <!-- 学生排行 -->
        <section class="panel rail-card">
          <div class="panel-head">
            <h2 class="panel-title">学生排行</h2>
            <select v-model="rankTaskId" class="rank-sel">
              <option value="">全部任务</option>
              <option v-for="t in data?.filterTasks || []" :key="t.id" :value="t.id">{{ t.name }}</option>
            </select>
          </div>
          <div v-if="rankLoading" class="sk-list">
            <div v-for="i in 3" :key="i" class="sk-row sm"></div>
          </div>
          <div v-else-if="ranking.length" class="rank-list">
            <div v-for="(r, idx) in ranking" :key="r.rank" class="rank-row" :class="{ first: idx === 0 }">
              <span class="rank-avatar" :class="{ dark: idx === 0 }">{{ r.avatarText || r.name.slice(0, 1) }}</span>
              <span class="rank-name">{{ r.name }}</span>
              <b class="rank-score">{{ r.score }}<small>分</small></b>
            </div>
            <div class="rank-end">没有更多了</div>
          </div>
          <div v-else class="empty" style="padding: 18px 0">暂无排行数据，完成一次练习即可上榜</div>
        </section>

        <!-- 常用功能 -->
        <section class="panel rail-card">
          <div class="panel-head">
            <h2 class="panel-title">常用功能</h2>
          </div>
          <div class="fn-list">
            <button class="fn-row" @click="router.push('/student/reports')">
              <span class="fn-ico"><ScrollText :size="14" /></span>
              <span class="fn-main"><b>练习记录</b><small>每一次对练的报告都在这里</small></span>
              <em>›</em>
            </button>
            <button class="fn-row" @click="infoTask = nextTask || null; infoOpen = true">
              <span class="fn-ico"><Info :size="14" /></span>
              <span class="fn-main"><b>培训信息</b><small>评分维度与通关规则</small></span>
              <em>›</em>
            </button>
          </div>
        </section>
      </aside>
    </div>

    <TrainingInfoModal v-model="infoOpen" :task="infoTask" :progress="(infoTask as any)?.progress" />
  </div>
</template>

<style scoped>
.shome { display: flex; flex-direction: column; gap: 20px; }

.hero {
  display: flex;
  align-items: stretch;
  justify-content: space-between;
  gap: 40px;
  background: #16181c;
  border-radius: 22px;
  padding: 36px 40px 38px;
  color: #f4f1ea;
}
.hero-left { min-width: 0; }
.hero-kicker { font-size: 11.5px; font-weight: 700; color: #de5327; letter-spacing: 0.3px; }
.hero-title {
  margin-top: 18px;
  font-family: var(--font-serif);
  font-size: 36px;
  font-weight: 400;
  line-height: 1.26;
  color: #f4f1ea;
  letter-spacing: 0.5px;
}
.hero-desc { margin-top: 18px; max-width: 400px; font-size: 13px; line-height: 1.65; color: #a9acb3; }
.hero-actions { margin-top: 20px; display: flex; align-items: center; gap: 10px; }
.hero-btn {
  height: 38px;
  padding: 0 22px;
  border-radius: 10px;
  font-size: 13.5px;
  font-weight: 700;
  transition: all 0.16s;
}
.hero-btn.primary { background: #1657e9; color: #fff; }
.hero-btn.primary:hover { background: #1149c9; }
.hero-btn.primary:disabled { opacity: 0.5; cursor: not-allowed; }
.hero-btn.ghost { background: #191c22; border: 1px solid #8b8f97; color: #d9d6cd; }
.hero-btn.ghost:hover { border-color: #d9d6cd; color: #fff; }

.hero-progress {
  width: 388px;
  flex: none;
  background: #1d2026;
  border: 1px solid #2b2f37;
  border-radius: 16px;
  padding: 24px 24px 20px;
  display: flex;
  flex-direction: column;
}
.hp-label { font-size: 12px; color: #8b8f97; }
.hp-num {
  margin-top: 14px;
  display: flex;
  align-items: baseline;
  gap: 8px;
  font-family: var(--font-serif);
  font-size: 42px;
  line-height: 1.15;
  color: #f4f1ea;
}
.hp-num small { font-family: var(--font); font-size: 12.5px; color: #8b8f97; }
.hp-bar { margin-top: 22px; height: 6px; border-radius: 3px; background: #2b2f37; overflow: hidden; }
.hp-bar i { display: block; height: 100%; border-radius: 3px; background: #de5327; transition: width 0.3s; }
.hp-foot { margin-top: 28px; font-size: 11.5px; color: #8b8f97; }

.sh-grid { display: grid; grid-template-columns: minmax(0, 1fr) 376px; gap: 16px; align-items: start; }
.sh-main { min-width: 0; }
.sh-rail { display: flex; flex-direction: column; gap: 16px; }
.panel { background: #fffdf9; border: 1px solid #e1dbcb; border-radius: 16px; padding: 20px 24px; }
.panel-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 14px; }
.ph-left { display: flex; align-items: baseline; gap: 10px; }
.panel-title { font-size: 15px; font-weight: 700; color: #16181c; }
.panel-sub { font-size: 12px; color: #77736a; }
.tasks-panel { padding: 22px 24px 16px; }
.tasks-panel .panel-head { padding-bottom: 14px; border-bottom: 1px solid #eae5d9; margin-bottom: 6px; }
.task-list { display: flex; flex-direction: column; }
.task-row {
  display: flex;
  align-items: flex-start;
  gap: 16px;
  padding: 18px 16px;
  margin: 6px -4px 0;
  border: 1px solid transparent;
  border-radius: 12px;
  cursor: pointer;
  transition: all 0.15s;
}
.task-row:hover { background: #f9f7f2; border-color: #e1dbcb; }
.task-avatar {
  width: 48px;
  height: 48px;
  border-radius: 12px;
  background: #e9efff;
  color: #0f42bc;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-serif);
  font-size: 21px;
  font-weight: 700;
  flex: none;
}
.task-avatar.green { background: #e1f2ed; color: #0e8a76; }
.task-avatar.orange { background: #faefd9; color: #b97413; }
.task-avatar.purple { background: #efeafe; color: #6b4fd8; }
.task-avatar.red { background: #fdecea; color: #c0392b; }
.task-main { flex: 1; min-width: 0; padding-top: 1px; }
.task-name { font-size: 15.5px; font-weight: 700; color: #16181c; line-height: 1.5; }
.task-desc {
  margin-top: 5px;
  font-size: 11.5px;
  line-height: 1.6;
  color: #77736a;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  max-width: 460px;
}
.task-meta { margin-top: 10px; display: flex; align-items: center; gap: 12px; }
.meta-chip { padding: 3px 10px; border-radius: 11px; background: #eae5d9; color: #3d4149; font-size: 11px; font-weight: 700; }
.meta-text { font-size: 11.5px; color: #9b978d; }
.task-side { width: 152px; flex: none; display: flex; flex-direction: column; align-items: flex-end; gap: 10px; }
.side-top { display: flex; align-items: center; gap: 6px; }
.progress-chip { padding: 3px 9px; border-radius: 11px; background: #eae5d9; color: #3d4149; font-size: 11px; font-weight: 700; white-space: nowrap; }
.state-chip { padding: 3px 9px; border-radius: 11px; background: #eae5d9; color: #77736a; font-size: 11px; font-weight: 700; white-space: nowrap; }
.state-chip.done { background: #e1f2ed; color: #0e8a76; }
.side-bar { width: 120px; height: 5px; border-radius: 3px; background: #eae5d9; overflow: hidden; }
.side-bar i { display: block; height: 100%; border-radius: 3px; background: #0e8a76; }
.side-go { margin-top: 2px; font-size: 12.5px; }

.sk-list { display: flex; flex-direction: column; gap: 10px; }
.sk-row { height: 104px; border-radius: 12px; background: linear-gradient(90deg, #efeae0 25%, #faf8f3 37%, #efeae0 63%); background-size: 400% 100%; animation: sk 1.2s ease infinite; }
.sk-row.sm { height: 40px; }
@keyframes sk { 0% { background-position: 100% 0; } 100% { background-position: 0 0; } }

.rail-card { padding: 20px 22px; }
.rank-sel {
  border: none;
  background: transparent;
  font-size: 11.5px;
  color: #9b978d;
  outline: none;
  cursor: pointer;
  max-width: 130px;
  text-align: right;
}
.rank-list { display: flex; flex-direction: column; gap: 2px; }
.rank-row { display: flex; align-items: center; gap: 10px; height: 38px; padding: 0 12px 0 12px; border-radius: 10px; }
.rank-row.first { background: #f9f7f2; }
.rank-avatar {
  width: 26px;
  height: 26px;
  border-radius: 50%;
  background: #eae5d9;
  color: #2b2f36;
  font-size: 11px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: none;
}
.rank-avatar.dark { background: #16181c; color: #f4f1ea; }
.rank-name { flex: 1; font-size: 12.5px; font-weight: 700; color: #16181c; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.rank-score { font-family: var(--font-serif); font-size: 17px; font-weight: 700; color: #16181c; flex: none; }
.rank-score small { font-family: var(--font); font-size: 10.5px; font-weight: 500; color: #9b978d; margin-left: 2px; }
.rank-end { padding: 10px 0 2px; text-align: center; font-size: 11px; color: #9b978d; }

.fn-list { display: flex; flex-direction: column; gap: 4px; }
.fn-row { display: flex; align-items: center; gap: 10px; width: 100%; height: 44px; padding: 0 8px; border-radius: 10px; text-align: left; }
.fn-row:hover { background: #f9f7f2; }
.fn-ico {
  width: 28px;
  height: 28px;
  border-radius: 8px;
  background: #e9efff;
  color: #0f42bc;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: none;
}
.fn-main { flex: 1; display: flex; flex-direction: column; line-height: 1.35; min-width: 0; }
.fn-main b { font-size: 12.5px; font-weight: 700; color: #16181c; }
.fn-main small { font-size: 11px; color: #9b978d; }
.fn-row em { font-style: normal; font-size: 14px; color: #9b978d; }

@media (max-width: 1200px) {
  .sh-grid { grid-template-columns: 1fr; }
  .sh-rail { display: grid; grid-template-columns: 1fr 1fr; align-items: start; }
}
@media (max-width: 860px) {
  .hero { flex-direction: column; padding: 28px 24px; }
  .hero-progress { width: 100%; }
  .hero-title { font-size: 30px; }
  .sh-rail { grid-template-columns: 1fr; }
  .task-row { flex-wrap: wrap; }
  .task-side { width: 100%; align-items: flex-start; }
}
</style>
