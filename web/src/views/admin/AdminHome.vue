<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import {
  Activity,
  Award,
  BookOpen,
  ChevronRight,
  Clock,
  FileQuestion,
  Flame,
  FolderOpen,
  GraduationCap,
  LayoutGrid,
  Maximize2,
  Minimize2,
  Plus,
  RefreshCw,
  Settings2,
  Trophy,
  Users,
} from 'lucide-vue-next'
import Modal from '@/components/Modal.vue'
import { api } from '@/api'
import type { DashboardData } from '@/api/types'
import { toast } from '@/composables/feedback'
import { fmtDateTime, fmtPercentChange, modeLabel, statusClass } from '@/utils/display'

const router = useRouter()

type RangeKey = 'week' | 'month' | 'quarter' | 'year'
const ranges: { key: RangeKey; label: string }[] = [
  { key: 'week', label: '本周' },
  { key: 'month', label: '本月' },
  { key: 'quarter', label: '本季' },
  { key: 'year', label: '本年' },
]
const range = ref<RangeKey>('week')
const loading = ref(true)
const data = ref<DashboardData | null>(null)
const isFull = ref(false)

const metrics = computed(() => {
  const d = data.value
  if (!d) return []
  const c = d.compare || { users: null, active: null, hours: null, training: null }
  return [
    { key: 'users', label: '总用户数', value: d.totalUsers, unit: '人', sub: `本月新增 ${d.newUsers} 人`, compare: c.users, icon: Users, tone: 'blue' },
    { key: 'active', label: '活跃用户', value: d.activeUsers, unit: '人', sub: `活跃率 ${d.activeRate}%`, compare: c.active, icon: Activity, tone: 'green' },
    { key: 'hours', label: '学习总时长', value: d.totalLearningHours, unit: '小时', sub: `人均在线 ${d.avgOnlineTime} 分钟`, compare: c.hours, icon: Clock, tone: 'purple' },
    { key: 'training', label: '培训场次', value: d.trainingSessions, unit: '场', sub: `含 SOP 考试 ${d.examCount} 次`, compare: c.training, icon: GraduationCap, tone: 'orange' },
    { key: 'top', label: '最高分', value: d.topScore, unit: '分', sub: '来自已完成评价', compare: null, icon: Award, tone: 'red' },
    { key: 'practice', label: '最多练习', value: d.mostPractice, unit: '次', sub: '学员累计完成次数', compare: null, icon: Flame, tone: 'blue' },
  ]
})

const resourceLegend = computed(() => {
  const d = data.value
  if (!d) return []
  const total = Math.max(1, d.resourceTotal)
  const colors = ['#4b8bff', '#37c978', '#8b7bff', '#f5b83d', '#f58f4b']
  return d.resourceDetail.map((r, i) => ({
    ...r,
    color: colors[i % colors.length],
    percent: typeof r.value === 'number' ? Math.round((r.value / total) * 100) : 0,
  }))
})

const donutStyle = computed(() => {
  const items = resourceLegend.value.filter((r) => typeof r.value === 'number' && r.value > 0)
  const total = items.reduce((s, r) => s + (r.value as number), 0)
  if (!total) return { background: '#eef2f9' }
  let acc = 0
  const parts = items.map((r) => {
    const from = (acc / total) * 360
    acc += r.value as number
    const to = (acc / total) * 360
    return `${r.color} ${from}deg ${to}deg`
  })
  return { background: `conic-gradient(${parts.join(', ')})` }
})

const quickItems = computed(() => {
  const q = data.value?.quickCounts
  return [
    { key: 'training', label: '新增培训项目', count: q?.training, icon: GraduationCap, to: '', disabled: true, tip: '培训中心规划中，暂不可用' },
    { key: 'courseTask', label: '新增课程任务', count: q?.courseTask, icon: LayoutGrid, to: '/admin/tasks/new', disabled: false, tip: '' },
    { key: 'questionTask', label: '新增试题任务', count: q?.questionTask, icon: FileQuestion, to: '/admin/kb/question', disabled: false, tip: '' },
    { key: 'publicCourse', label: '新增公开课', count: q?.publicCourse, icon: BookOpen, to: '/admin/kb/course?create=1', disabled: false, tip: '' },
    { key: 'question', label: '新增试题', count: q?.question, icon: FileQuestion, to: '/admin/kb/question', disabled: false, tip: '' },
    { key: 'material', label: '新增素材', count: q?.material, icon: FolderOpen, to: '/admin/kb/material', disabled: false, tip: '' },
  ]
})

const statusFilter = ref<'全部' | '未开始' | '进行中' | '已暂停' | '已结束'>('全部')
const statusTabs = ['全部', '未开始', '进行中', '已暂停', '已结束'] as const
const boardTasks = computed(() => {
  const list = data.value?.tasks || []
  const filtered = statusFilter.value === '全部' ? list : list.filter((t) => t.status === statusFilter.value)
  return filtered.slice(0, 8)
})

/* 常用功能（可自定义显示项，持久化到 localStorage） */
const ALL_COMMON = [
  { key: 'profile', label: '学员画像', desc: '查看学员能力与成长', icon: Users, to: '/admin/data?tab=profile' },
  { key: 'script', label: '新建剧本', desc: '创建会话剧本与能力雷达', icon: BookOpen, to: '/admin/scripts?new=1' },
  { key: 'task', label: '新建任务', desc: '发布新的对练任务', icon: LayoutGrid, to: '/admin/tasks/new' },
  { key: 'course', label: '新建公开课', desc: '维护公开课与分类', icon: GraduationCap, to: '/admin/kb/course?create=1' },
]
const commonVisible = ref<string[]>(['profile', 'script', 'task', 'course'])
const commonModal = ref(false)
const commonDraft = ref<string[]>([])
const commonItems = computed(() => ALL_COMMON.filter((i) => commonVisible.value.includes(i.key)))

function openCommonModal() {
  commonDraft.value = [...commonVisible.value]
  commonModal.value = true
}
function toggleDraft(key: string) {
  if (commonDraft.value.includes(key)) commonDraft.value = commonDraft.value.filter((k) => k !== key)
  else commonDraft.value.push(key)
}
function saveCommon() {
  if (!commonDraft.value.length) {
    toast('至少保留一个常用功能', 'info')
    return
  }
  commonVisible.value = [...commonDraft.value]
  try {
    localStorage.setItem('admin_common_fns', JSON.stringify(commonVisible.value))
  } catch (e) {
    /* ignore */
  }
  commonModal.value = false
}

/* 排行 */
const rankType = ref<'llm' | 'sop'>('llm')
const rankTaskId = ref<number | 'all'>('all')
const rankRows = computed(() => (data.value?.ranking?.[rankType.value] || []))
const rankTaskOptions = computed(() => rankRows.value.map((r: any) => ({ id: r.taskId ?? r.sopId, name: r.taskName })))
const rankFiltered = computed(() => {
  const rows = rankRows.value
  if (rankTaskId.value === 'all') return rows
  return rows.filter((r: any) => (r.taskId ?? r.sopId) === rankTaskId.value)
})
const rankTop = computed(() => {
  const rows = rankFiltered.value
  if (!rows.length) return null
  const best = [...rows].sort((a: any, b: any) => b.topScore - a.topScore)[0]
  return { group: best.group, value: best.topScore, task: best.taskName }
})
const rankMost = computed(() => {
  const rows = rankFiltered.value
  if (!rows.length) return null
  const best = [...rows].sort((a: any, b: any) => b.mostPractice - a.mostPractice)[0]
  return { group: best.group, value: best.mostPractice, task: best.taskName }
})

watch(rankType, () => {
  rankTaskId.value = 'all'
})

async function load() {
  loading.value = true
  try {
    data.value = await api.getDashboard(range.value)
  } catch (e: any) {
    toast(e?.message || '看板数据加载失败', 'error')
  } finally {
    loading.value = false
  }
}

watch(range, load)

function goQuick(item: { disabled: boolean; to: string; tip: string }) {
  if (item.disabled) return
  router.push(item.to)
}

function onFullscreen() {
  if (!document.fullscreenElement) {
    document.documentElement.requestFullscreen?.().then(() => (isFull.value = true)).catch(() => toast('当前浏览器不支持全屏', 'info'))
  } else {
    document.exitFullscreen?.().then(() => (isFull.value = false))
  }
}

onMounted(() => {
  try {
    const saved = JSON.parse(localStorage.getItem('admin_common_fns') || 'null')
    if (Array.isArray(saved) && saved.length) commonVisible.value = saved.filter((k) => ALL_COMMON.some((i) => i.key === k))
  } catch (e) {
    /* ignore */
  }
  load()
})
</script>

<template>
  <div class="page-pad home">
    <div class="page-head">
      <div>
        <h1 class="page-title">教学首页</h1>
        <p class="page-sub">教学数据总览 · 指标均由真实练习与评价数据实时计算</p>
      </div>
      <div class="head-right">
        <div class="seg-tabs">
          <button v-for="r in ranges" :key="r.key" class="seg" :class="{ active: range === r.key }" @click="range = r.key">
            {{ r.label }}
          </button>
        </div>
        <button class="btn btn-ghost icon-only" title="刷新" :disabled="loading" @click="load">
          <RefreshCw :size="16" :class="{ spin: loading }" />
        </button>
        <button class="btn btn-ghost icon-only" :title="isFull ? '退出全屏' : '全屏'" @click="onFullscreen">
          <Minimize2 v-if="isFull" :size="16" />
          <Maximize2 v-else :size="16" />
        </button>
      </div>
    </div>

    <!-- 指标卡 -->
    <div class="metric-grid">
      <template v-if="loading && !data">
        <div v-for="i in 6" :key="i" class="card metric-card sk-card">
          <div class="sk sk-line" style="width: 40%"></div>
          <div class="sk sk-num"></div>
          <div class="sk sk-line" style="width: 60%"></div>
        </div>
      </template>
      <template v-else>
        <div v-for="m in metrics" :key="m.key" class="card metric-card">
          <div class="metric-top">
            <span class="metric-label">{{ m.label }}</span>
            <span class="metric-ico" :class="m.tone"><component :is="m.icon" :size="16" /></span>
          </div>
          <div class="metric-value">{{ m.value }}<small>{{ m.unit }}</small></div>
          <div class="metric-foot">
            <span class="metric-sub">{{ m.sub }}</span>
            <span v-if="m.compare !== null" class="metric-cmp" :class="{ up: (m.compare || 0) > 0, down: (m.compare || 0) < 0 }">
              较上期 {{ fmtPercentChange(m.compare) }}
            </span>
          </div>
        </div>
      </template>
    </div>

    <!-- 资源概览 + 任务概览 -->
    <div class="two-col">
      <div class="card panel">
        <div class="panel-head">
          <h3 class="card-title">资源概览</h3>
          <span class="panel-hint">知识库真实资源统计</span>
        </div>
        <div v-if="data" class="resource-body">
          <div class="donut-wrap">
            <div class="donut" :style="donutStyle">
              <div class="donut-hole">
                <b>{{ data.resourceTotal }}</b>
                <span>资源总数</span>
              </div>
            </div>
          </div>
          <div class="resource-legend">
            <div v-for="r in resourceLegend" :key="r.key" class="legend-row">
              <span class="legend-dot" :style="{ background: r.color }"></span>
              <span class="legend-label">{{ r.label }}</span>
              <span class="legend-bar"><i :style="{ width: r.percent + '%', background: r.color }"></i></span>
              <b class="legend-val">{{ r.value }}</b>
            </div>
          </div>
        </div>
        <div v-else class="sk-block"></div>
      </div>

      <div class="card panel">
        <div class="panel-head">
          <h3 class="card-title">任务概览</h3>
          <button class="link" @click="router.push('/admin/tasks')">查看全部 <ChevronRight :size="13" /></button>
        </div>
        <div v-if="data" class="overview-body">
          <div class="ov-type-list">
            <div v-for="row in data.taskOverviewByType || []" :key="row.key" class="ov-type">
              <div class="ov-type-head">
                <span class="ov-type-name">{{ row.label }}</span>
                <b>{{ row.count }}</b>
              </div>
              <div class="ov-bar">
                <i :style="{ width: (data.taskTotal ? Math.min(100, (row.count / Math.max(1, data.taskTotal)) * 100) : 0) + '%' }"></i>
              </div>
              <div v-if="row.byStatus" class="ov-status-mini">
                <span v-for="(v, k) in row.byStatus" :key="k">{{ k }} {{ v }}</span>
              </div>
              <div v-else class="ov-status-mini">
                <span>已启用 {{ row.enabled ?? 0 }} 个</span>
              </div>
            </div>
          </div>
          <div class="ov-status-list">
            <div v-for="s in data.taskOverview" :key="s.status" class="ov-status-row">
              <span class="legend-dot" :style="{ background: s.color }"></span>
              <span class="legend-label">{{ s.status.replace(/\(\d+\)$/, '') }}</span>
              <b class="legend-val">{{ s.value }}</b>
            </div>
          </div>
        </div>
        <div v-else class="sk-block"></div>
      </div>
    </div>

    <!-- 快捷入口 -->
    <div class="quick-grid">
      <button
        v-for="q in quickItems"
        :key="q.key"
        class="card quick-card"
        :class="{ disabled: q.disabled }"
        :disabled="q.disabled"
        :title="q.tip"
        @click="goQuick(q)"
      >
        <span class="quick-ico"><component :is="q.icon" :size="18" /></span>
        <span class="quick-main">
          <span class="quick-label">{{ q.label }}</span>
          <span class="quick-count">{{ q.count === null || q.count === undefined ? '规划中' : `${q.count} 项` }}</span>
        </span>
        <Plus v-if="!q.disabled" :size="15" class="quick-plus" />
      </button>
    </div>

    <!-- 任务看板 -->
    <div class="card panel board">
      <div class="panel-head">
        <div class="board-head-left">
          <h3 class="card-title">任务看板</h3>
          <div class="board-tabs">
            <button
              v-for="s in statusTabs"
              :key="s"
              class="board-tab"
              :class="{ active: statusFilter === s }"
              @click="statusFilter = s"
            >
              {{ s }}
            </button>
          </div>
        </div>
        <button class="link" @click="router.push('/admin/tasks')">更多 <ChevronRight :size="13" /></button>
      </div>
      <div class="table-wrap">
        <table class="table">
          <thead>
            <tr>
              <th>任务名称</th>
              <th>类型</th>
              <th>分组</th>
              <th>状态</th>
              <th>对练模式</th>
              <th>练习要求</th>
              <th>更新时间</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="t in boardTasks" :key="t.id">
              <td><b class="task-name">{{ t.name }}</b></td>
              <td>大模型对练</td>
              <td>{{ t.group || '未分组' }}</td>
              <td><span class="tag" :class="statusClass(t.status)">{{ t.status }}</span></td>
              <td>{{ modeLabel(t.mode) }}</td>
              <td>{{ t.progress?.completedTimes || 0 }} / {{ t.requiredTimes }} 次</td>
              <td class="muted">{{ fmtDateTime(t.updatedAt) }}</td>
              <td>
                <button class="link" @click="router.push(`/admin/tasks/${t.id}/edit`)">编辑</button>
              </td>
            </tr>
            <tr v-if="!boardTasks.length">
              <td colspan="8">
                <div class="empty">
                  <div class="empty-ico"><LayoutGrid :size="22" /></div>
                  <p>{{ statusFilter === '全部' ? '暂无任务，去创建第一个对练任务吧' : `暂无「${statusFilter}」状态的任务` }}</p>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- 常用功能 + 排行 -->
    <div class="two-col">
      <div class="card panel">
        <div class="panel-head">
          <h3 class="card-title">常用功能</h3>
          <button class="icon-btn" title="自定义常用功能" @click="openCommonModal"><Settings2 :size="15" /></button>
        </div>
        <div class="common-grid">
          <button v-for="c in commonItems" :key="c.key" class="common-item" @click="router.push(c.to)">
            <span class="common-ico"><component :is="c.icon" :size="18" /></span>
            <span class="common-text">
              <b>{{ c.label }}</b>
              <small>{{ c.desc }}</small>
            </span>
            <ChevronRight :size="14" class="common-arrow" />
          </button>
        </div>
      </div>

      <div class="card panel">
        <div class="panel-head">
          <h3 class="card-title">机构 &amp; 部门排行</h3>
          <div class="rank-tools">
            <div class="rank-tabs">
              <button :class="{ active: rankType === 'llm' }" @click="rankType = 'llm'">大模型对练</button>
              <button :class="{ active: rankType === 'sop' }" @click="rankType = 'sop'">SOP 陪练</button>
            </div>
            <select v-model="rankTaskId" class="sel rank-sel">
              <option value="all">全部任务</option>
              <option v-for="o in rankTaskOptions" :key="o.id" :value="o.id">{{ o.name }}</option>
            </select>
          </div>
        </div>
        <div v-if="rankTop && rankMost" class="rank-body">
          <div class="rank-card">
            <span class="rank-ico gold"><Trophy :size="18" /></span>
            <div>
              <div class="rank-cap">最高得分</div>
              <div class="rank-group">{{ rankTop.group }}</div>
              <div class="rank-val">{{ rankTop.value }} <small>分</small></div>
              <div class="rank-from">{{ rankTop.task }}</div>
            </div>
          </div>
          <div class="rank-card">
            <span class="rank-ico blue"><Flame :size="18" /></span>
            <div>
              <div class="rank-cap">最多练习</div>
              <div class="rank-group">{{ rankMost.group }}</div>
              <div class="rank-val">{{ rankMost.value }} <small>次</small></div>
              <div class="rank-from">{{ rankMost.task }}</div>
            </div>
          </div>
        </div>
        <div v-else class="empty rank-empty">
          <div class="empty-ico"><Trophy :size="22" /></div>
          <p>暂无{{ rankType === 'llm' ? '大模型对练' : 'SOP 陪练' }}练习数据，完成练习后自动生成排行</p>
        </div>
      </div>
    </div>

    <Modal v-model="commonModal" title="自定义常用功能" width="420px">
      <div class="common-pick">
        <label v-for="c in ALL_COMMON" :key="c.key" class="common-pick-item">
          <input type="checkbox" :checked="commonDraft.includes(c.key)" @change="toggleDraft(c.key)" />
          <span><b>{{ c.label }}</b><small>{{ c.desc }}</small></span>
        </label>
      </div>
      <template #footer>
        <button class="btn btn-outline" @click="commonModal = false">取消</button>
        <button class="btn btn-primary" @click="saveCommon">保存</button>
      </template>
    </Modal>
  </div>
</template>

<style scoped>
.home { display: flex; flex-direction: column; gap: 16px; }
.page-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; }
.page-title { font-size: 21px; font-weight: 800; color: #1b2a44; margin: 0; }
.page-sub { margin: 5px 0 0; font-size: 12.5px; color: #8b99ad; }
.head-right { display: flex; align-items: center; gap: 8px; }
.icon-only { width: 34px; height: 34px; padding: 0; justify-content: center; }
.spin { animation: spin 0.9s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }

.metric-grid { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 12px; }
.metric-card { padding: 14px 15px; display: flex; flex-direction: column; gap: 8px; min-height: 112px; }
.metric-top { display: flex; align-items: center; justify-content: space-between; }
.metric-label { font-size: 12.5px; color: #7a899f; font-weight: 600; }
.metric-ico { width: 30px; height: 30px; border-radius: 9px; display: inline-flex; align-items: center; justify-content: center; }
.metric-ico.blue { background: #edf3ff; color: #3b74f5; }
.metric-ico.green { background: #e9f9f0; color: #1f9d61; }
.metric-ico.purple { background: #f2efff; color: #7c63f0; }
.metric-ico.orange { background: #fff4e6; color: #d98a24; }
.metric-ico.red { background: #fff0ee; color: #e0573f; }
.metric-value { font-size: 27px; font-weight: 800; color: #1b2a44; line-height: 1.1; }
.metric-value small { font-size: 12px; font-weight: 500; color: #8b99ad; margin-left: 4px; }
.metric-foot { display: flex; align-items: center; justify-content: space-between; gap: 6px; }
.metric-sub { font-size: 11.5px; color: #98a4b8; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.metric-cmp { font-size: 11px; padding: 1px 6px; border-radius: 999px; background: #f1f4f9; color: #8b99ad; white-space: nowrap; }
.metric-cmp.up { background: #e9f9f0; color: #1f9d61; }
.metric-cmp.down { background: #fff0ee; color: #e0573f; }

.sk-card { gap: 12px; }
.sk { border-radius: 6px; background: linear-gradient(90deg, #eef2f8 25%, #f7f9fc 37%, #eef2f8 63%); background-size: 400% 100%; animation: sk 1.2s ease infinite; }
.sk-line { height: 11px; }
.sk-num { height: 26px; width: 55%; }
.sk-block { height: 150px; border-radius: 10px; background: linear-gradient(90deg, #eef2f8 25%, #f7f9fc 37%, #eef2f8 63%); background-size: 400% 100%; animation: sk 1.2s ease infinite; }
@keyframes sk { 0% { background-position: 100% 0; } 100% { background-position: 0 0; } }

.two-col { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
.panel { padding: 15px 16px; }
.panel-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-bottom: 12px; }
.panel-hint { font-size: 11.5px; color: #98a4b8; }
.card-title { margin: 0; font-size: 14.5px; font-weight: 700; color: #1f2d44; }
.link { display: inline-flex; align-items: center; gap: 2px; border: none; background: transparent; color: #3b74f5; font-size: 12.5px; cursor: pointer; padding: 0; }
.link:hover { color: #2458d6; }

.resource-body { display: flex; align-items: center; gap: 22px; }
.donut-wrap { flex: none; }
.donut { width: 132px; height: 132px; border-radius: 50%; display: flex; align-items: center; justify-content: center; }
.donut-hole { width: 92px; height: 92px; border-radius: 50%; background: #fff; display: flex; flex-direction: column; align-items: center; justify-content: center; box-shadow: inset 0 0 0 1px #f0f3f9; }
.donut-hole b { font-size: 22px; color: #1b2a44; line-height: 1.1; }
.donut-hole span { font-size: 11px; color: #8b99ad; }
.resource-legend { flex: 1; display: flex; flex-direction: column; gap: 9px; min-width: 0; }
.legend-row { display: flex; align-items: center; gap: 8px; font-size: 12.5px; color: #4a5a72; }
.legend-dot { width: 8px; height: 8px; border-radius: 50%; flex: none; }
.legend-label { width: 86px; flex: none; white-space: nowrap; }
.legend-bar { flex: 1; height: 6px; border-radius: 999px; background: #f1f4f9; overflow: hidden; }
.legend-bar i { display: block; height: 100%; border-radius: 999px; }
.legend-val { width: 34px; text-align: right; color: #1f2d44; font-size: 13px; }

.overview-body { display: flex; gap: 18px; align-items: stretch; }
.ov-type-list { flex: 1; display: flex; flex-direction: column; gap: 12px; min-width: 0; }
.ov-type { background: #fafcff; border: 1px solid #eef2fa; border-radius: 10px; padding: 10px 12px; }
.ov-type-head { display: flex; align-items: center; justify-content: space-between; font-size: 13px; color: #33455f; }
.ov-type-head b { font-size: 17px; color: #1b2a44; }
.ov-bar { margin-top: 7px; height: 7px; border-radius: 999px; background: #eef2f9; overflow: hidden; }
.ov-bar i { display: block; height: 100%; border-radius: 999px; background: linear-gradient(90deg, #6aa0ff, #2f6bff); }
.ov-status-mini { margin-top: 7px; display: flex; flex-wrap: wrap; gap: 6px; font-size: 11px; color: #8b99ad; }
.ov-status-list { width: 132px; flex: none; display: flex; flex-direction: column; gap: 9px; justify-content: center; border-left: 1px dashed #edf1f8; padding-left: 16px; }
.ov-status-row { display: flex; align-items: center; gap: 7px; font-size: 12.5px; color: #4a5a72; }
.ov-status-row .legend-val { margin-left: auto; }

.quick-grid { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 10px; }
.quick-card { display: flex; align-items: center; gap: 10px; padding: 12px 13px; border: 1px solid #eef2fa; cursor: pointer; text-align: left; transition: all 0.15s; background: #fff; }
.quick-card:hover { border-color: #cfe0ff; box-shadow: 0 8px 22px rgba(60, 100, 200, 0.1); transform: translateY(-1px); }
.quick-card.disabled { cursor: not-allowed; opacity: 0.55; }
.quick-card.disabled:hover { transform: none; box-shadow: none; border-color: #eef2fa; }
.quick-ico { width: 34px; height: 34px; border-radius: 10px; background: #edf3ff; color: #3b74f5; display: inline-flex; align-items: center; justify-content: center; flex: none; }
.quick-main { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.quick-label { font-size: 12.5px; font-weight: 600; color: #2b3b53; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.quick-count { font-size: 11px; color: #8b99ad; }
.quick-plus { color: #9db4e6; flex: none; }

.board-head-left { display: flex; align-items: center; gap: 14px; flex-wrap: wrap; }
.board-tabs { display: flex; gap: 4px; background: #f4f7fc; padding: 3px; border-radius: 9px; }
.board-tab { border: none; background: transparent; padding: 5px 11px; border-radius: 7px; font-size: 12px; color: #5b6b83; cursor: pointer; }
.board-tab.active { background: #fff; color: #2f6bff; font-weight: 600; box-shadow: 0 2px 8px rgba(47, 107, 255, 0.1); }
.table-wrap { overflow-x: auto; }
.table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
.table th { text-align: left; padding: 9px 10px; color: #8b99ad; font-weight: 600; background: #fafcff; white-space: nowrap; }
.table td { padding: 10px; border-top: 1px solid #f1f4f9; color: #46566e; vertical-align: middle; }
.task-name { color: #1f2d44; font-weight: 600; }
.muted { color: #98a4b8; white-space: nowrap; }

.common-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
.common-item { display: flex; align-items: center; gap: 10px; padding: 12px; border: 1px solid #eef2fa; border-radius: 11px; background: #fafcff; cursor: pointer; text-align: left; transition: all 0.15s; }
.common-item:hover { border-color: #cfe0ff; background: #fff; }
.common-ico { width: 34px; height: 34px; border-radius: 10px; background: #edf3ff; color: #3b74f5; display: inline-flex; align-items: center; justify-content: center; flex: none; }
.common-text { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.common-text b { font-size: 13px; color: #2b3b53; }
.common-text small { font-size: 11px; color: #98a4b8; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.common-arrow { color: #b4c0d4; flex: none; }

.rank-tools { display: flex; align-items: center; gap: 8px; }
.rank-tabs { display: flex; gap: 3px; background: #f4f7fc; padding: 3px; border-radius: 8px; }
.rank-tabs button { border: none; background: transparent; padding: 4px 9px; border-radius: 6px; font-size: 11.5px; color: #5b6b83; cursor: pointer; }
.rank-tabs button.active { background: #fff; color: #2f6bff; font-weight: 600; }
.rank-sel { width: 118px; height: 28px; font-size: 12px; }
.rank-body { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.rank-card { display: flex; gap: 12px; padding: 14px; border-radius: 12px; background: linear-gradient(135deg, #f7faff, #f4f2ff); border: 1px solid #eaeffc; }
.rank-ico { width: 38px; height: 38px; border-radius: 11px; display: inline-flex; align-items: center; justify-content: center; flex: none; }
.rank-ico.gold { background: #fff5df; color: #d99a1f; }
.rank-ico.blue { background: #e9f1ff; color: #3b74f5; }
.rank-cap { font-size: 11.5px; color: #8b99ad; }
.rank-group { margin-top: 3px; font-size: 14px; font-weight: 700; color: #1f2d44; }
.rank-val { margin-top: 4px; font-size: 24px; font-weight: 800; color: #2f6bff; line-height: 1.1; }
.rank-val small { font-size: 11.5px; font-weight: 500; color: #8b99ad; }
.rank-from { margin-top: 4px; font-size: 11px; color: #98a4b8; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.rank-empty { padding: 22px 10px; }
.common-pick { display: flex; flex-direction: column; gap: 8px; }
.common-pick-item { display: flex; align-items: flex-start; gap: 10px; padding: 10px 12px; border: 1px solid #eef2fa; border-radius: 10px; cursor: pointer; }
.common-pick-item input { margin-top: 3px; }
.common-pick-item span { display: flex; flex-direction: column; gap: 2px; }
.common-pick-item b { font-size: 13px; color: #2b3b53; }
.common-pick-item small { font-size: 11.5px; color: #98a4b8; }

@media (max-width: 1400px) {
  .metric-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); }
  .quick-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); }
}
@media (max-width: 1080px) {
  .two-col { grid-template-columns: 1fr; }
}
@media (max-width: 760px) {
  .metric-grid, .quick-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .common-grid, .rank-body { grid-template-columns: 1fr; }
}
</style>
