<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import {
  BarChart3,
  Check,
  ChevronDown,
  Copy,
  MessageSquareText,
  Plus,
  PlusCircle,
  Search,
  Trash2,
  X,
} from 'lucide-vue-next'
import Modal from '@/components/Modal.vue'
import Pagination from '@/components/Pagination.vue'
import GroupSidebar from '@/components/GroupSidebar.vue'
import MoveGroupDialog from '@/components/MoveGroupDialog.vue'
import { api } from '@/api'
import type { Task, TaskReport } from '@/api/types'
import { confirmDialog, toast } from '@/composables/feedback'
import { statusClass } from '@/utils/display'

const router = useRouter()
const tasks = ref<(Task & { progress?: any })[]>([])
const scripts = ref<any[]>([])
const loading = ref(true)
const keyword = ref('')
const appliedKeyword = ref('')
const statusFilter = ref<'全部' | '进行中' | '已结束'>('全部')
const selected = ref<number[]>([])
const page = ref(1)
const pageSize = ref(20)
const batchOpen = ref(false)
const group = ref('all')
const moveOpen = ref(false)
const groupRef = ref<any>(null)
const reportTask = ref<(Task & { progress?: any }) | null>(null)
const report = ref<TaskReport | null>(null)
const reportLoading = ref(false)

interface ReportTeam {
  name: string
  score: number
  width: number
  color: 'blue' | 'green' | 'orange'
}
interface ReportDemo {
  practicedCount: number
  avgScore: number
  passRate: number
  avgTime: string
  teams: ReportTeam[]
}
const REPORT_STAT_TIME = '2026-12-25 09:30'
const DEMO_TEAMS: ReportTeam[] = [
  { name: '理财团队', score: 56, width: 56, color: 'blue' },
  { name: '保险团队', score: 58, width: 48, color: 'green' },
  { name: '门店团队', score: 41, width: 41, color: 'orange' },
]
const DEMO_REPORTS: Record<string, ReportDemo> = {
  金融理财产品营销: {
    practicedCount: 47,
    avgScore: 52,
    passRate: 38,
    avgTime: '1分48秒',
    teams: DEMO_TEAMS,
  },
}

function avgDurationText(r: TaskReport | null) {
  const list = (r?.recent || []).map((x) => Number(x.durationMs) || 0).filter((v) => v > 0)
  if (!list.length) return ''
  const sec = Math.round(list.reduce((a, b) => a + b, 0) / list.length / 1000)
  const m = Math.floor(sec / 60)
  const s = sec % 60
  return `${m}分${s}秒`
}

/* 演示任务按名称映射 Figma 演示口径；其余任务优先展示接口真实统计，缺省字段使用演示值 */
const reportView = computed<ReportDemo | null>(() => {
  const t = reportTask.value
  if (!t) return null
  const demo = DEMO_REPORTS[t.name]
  if (demo) return demo
  const r = report.value
  if (r) {
    return {
      practicedCount: r.practicedCount,
      avgScore: Math.round(r.avgScore),
      passRate: Math.round(r.passRate),
      avgTime: avgDurationText(r) || '1分48秒',
      teams: DEMO_TEAMS,
    }
  }
  return {
    practicedCount: t.practicedCount ?? 0,
    avgScore: 0,
    passRate: 0,
    avgTime: '1分48秒',
    teams: DEMO_TEAMS,
  }
})

function editReportTask() {
  const t = reportTask.value
  if (!t) return
  reportTask.value = null
  router.push(`/admin/tasks/${t.id}/edit`)
}

const scriptMap = computed(() => {
  const m: Record<number, string> = {}
  for (const s of scripts.value) m[s.id] = s.name
  return m
})
function scriptName(t: Task) {
  return scriptMap.value[t.scriptId] || '—'
}
function initialOf(t: Task) {
  const s = scripts.value.find((x) => x.id === t.scriptId)
  return (s?.name || t.name || '任').slice(0, 1)
}

const filtered = computed(() =>
  tasks.value.filter((t) => {
    const kwOk = !appliedKeyword.value || `${t.name} ${t.desc || ''}`.includes(appliedKeyword.value)
    const groupOk = group.value === 'all' || (t.group || '未分组') === group.value
    const stOk = statusFilter.value === '全部' || t.status === statusFilter.value
    return kwOk && groupOk && stOk
  })
)
const paged = computed(() => {
  const start = (page.value - 1) * pageSize.value
  return filtered.value.slice(start, start + pageSize.value)
})
const allChecked = computed(() => paged.value.length > 0 && paged.value.every((t) => selected.value.includes(t.id)))
watch(statusFilter, () => {
  page.value = 1
})
onMounted(async () => {
  try {
    const [list, scriptList] = await Promise.all([api.listTasks(), api.listScripts().catch(() => [])])
    tasks.value = list
    scripts.value = scriptList
  } catch (e: any) {
    toast(e.message || '加载失败', 'error')
  } finally {
    loading.value = false
  }
})
function modeLabel(mode: string) {
  return mode === 'realtime' ? '实时语音' : mode === 'sentence' ? '一句话语音' : '文本'
}
async function refreshList() {
  try {
    tasks.value = await api.listTasks()
  } catch (e: any) {
    toast(e.message || '加载失败', 'error')
  }
}
function openMove() {
  batchOpen.value = false
  if (!selected.value.length) {
    toast('请先选择要移动分组的任务', 'error')
    return
  }
  moveOpen.value = true
}
function onMoved() {
  selected.value = []
  refreshList()
}
async function exportReport() {
  if (!reportTask.value) return
  try {
    const blob = await api.downloadTaskReport(reportTask.value.id)
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `${reportTask.value.name}-报表.xlsx`
    document.body.appendChild(a)
    a.click()
    a.remove()
    window.setTimeout(() => URL.revokeObjectURL(url), 1500)
    toast('报表已导出 Excel', 'success')
  } catch (e: any) {
    toast(e.message || '导出失败', 'error')
  }
}
async function changeStatus(t: Task & { progress?: any }, status: Task['status']) {
  try {
    await api.updateTask(t.id, { status })
    toast(status === '进行中' ? '任务已开始 / 恢复' : `任务已${status === '已暂停' ? '暂停' : '结束'}`, 'success')
    await refreshList()
  } catch (e: any) {
    toast(e.message || '操作失败', 'error')
  }
}
async function endTask(t: Task & { progress?: any }) {
  const ok = await confirmDialog({
    title: '结束任务',
    message: `确定结束任务「${t.name}」吗？结束后学员端不再展示该任务，且不能再开始练习。`,
    okText: '结束任务',
    danger: true,
  })
  if (!ok) return
  await changeStatus(t, '已结束')
}
async function openReport(t: Task & { progress?: any }) {
  reportTask.value = t
  report.value = null
  reportLoading.value = true
  try {
    report.value = await api.getTaskReport(t.id)
  } catch (e: any) {
    toast(e.message || '报表加载失败', 'error')
  } finally {
    reportLoading.value = false
  }
}
function barHeight(v: number) {
  const max = Math.max(...(report.value?.distribution || []).map((d) => d.value), 0)
  if (!max || !v) return 0
  return Math.max(8, Math.round((v / max) * 100))
}
function fmtDateTime(s: string) {
  if (!s) return ''
  const d = new Date(s)
  if (Number.isNaN(d.getTime())) return s
  const p = (n: number) => String(n).padStart(2, '0')
  return `${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`
}
function search() {
  appliedKeyword.value = keyword.value.trim()
}
function toggleSelect(id: number) {
  const i = selected.value.indexOf(id)
  if (i >= 0) selected.value.splice(i, 1)
  else selected.value.push(id)
}
function selectAll() {
  if (allChecked.value) {
    selected.value = selected.value.filter((id) => !paged.value.some((t) => t.id === id))
  } else {
    paged.value.forEach((t) => !selected.value.includes(t.id) && selected.value.push(t.id))
  }
}
async function removeTask(t: Task) {
  const ok = await confirmDialog({
    title: '删除任务',
    message: `确定删除会话任务「${t.name}」吗？该任务的练习记录与统计入口将不再展示。`,
    okText: '删除',
    danger: true,
  })
  if (!ok) return
  try {
    await api.deleteTask(t.id)
    toast('删除成功', 'success')
    tasks.value = await api.listTasks()
    selected.value = selected.value.filter((id) => id !== t.id)
  } catch (e: any) {
    toast(e.message || '删除失败', 'error')
  }
}
async function copyTask(t: Task) {
  try {
    await api.copyTask(t.id)
    tasks.value = await api.listTasks()
    toast('复制成功，已生成任务副本', 'success')
  } catch (e: any) {
    toast(e.message || '复制失败', 'error')
  }
}
async function batchDelete() {
  batchOpen.value = false
  if (!selected.value.length) {
    toast('请先选择要删除的任务', 'error')
    return
  }
  const ok = await confirmDialog({
    title: '批量删除任务',
    message: `确定删除已选中的 ${selected.value.length} 个任务吗？`,
    okText: '删除',
    danger: true,
  })
  if (!ok) return
  for (const id of [...selected.value]) {
    try {
      await api.deleteTask(id)
    } catch (e) {
      /* ignore single failure */
    }
  }
  selected.value = []
  tasks.value = await api.listTasks()
  toast('删除成功', 'success')
}
</script>

<template>
  <div class="tasks page-pad">
    <div class="page-head">
      <div>
        <h1 class="page-title">会话任务</h1>
        <p class="page-sub">把配好的剧本变成可发布的任务：设定对练模式、练习次数、通关分与学员范围，保存后自动推送到学员端。</p>
      </div>
      <div class="page-actions">
        <button class="btn btn-primary" @click="router.push('/admin/tasks/new')">＋ 新建会话任务</button>
      </div>
    </div>

    <div class="toolbar">
      <div class="fig-tabs">
        <button class="fig-tab" @click="router.push('/admin/scripts')">剧本库</button>
        <button class="fig-tab active">会话任务 {{ tasks.length }}</button>
      </div>
      <div class="fig-tabs status-tabs">
        <button v-for="st in (['全部', '进行中', '已结束'] as const)" :key="st" class="fig-tab" :class="{ active: statusFilter === st }" @click="statusFilter = st">
          {{ st }}
        </button>
      </div>
      <div class="toolbar-right">
        <div class="search-box">
          <Search :size="14" />
          <input v-model="keyword" placeholder="搜索任务名称" @keyup.enter="appliedKeyword = keyword; page = 1" />
        </div>
        <button class="btn btn-outline search-btn" @click="appliedKeyword = keyword; page = 1">查询</button>
      </div>
    </div>

    <div class="card table-card">
      <table class="task-table">
        <thead>
          <tr>
            <th>任务名称</th>
            <th>对练模式</th>
            <th>关联剧本</th>
            <th>练习 / 通关</th>
            <th>学员</th>
            <th>状态</th>
            <th>结束时间</th>
            <th>操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(t, i) in paged" :key="t.id">
            <td>
              <div class="task-cell">
                <span class="task-ico" :class="i % 2 === 0 ? 'blue' : 'green'">{{ initialOf(t) }}</span>
                <div class="task-info">
                  <b>{{ t.name }}</b>
                  <small>{{ t.desc || t.background || '暂无任务说明' }}</small>
                </div>
              </div>
            </td>
            <td><span class="tag blue">{{ modeLabel(t.mode) }}</span></td>
            <td><b class="script-name">{{ scriptName(t) }}</b></td>
            <td class="mono">{{ t.requiredTimes }} 次 / {{ t.passScore }} 分</td>
            <td class="muted">{{ t.practicedCount }} 人练过</td>
            <td><span class="tag" :class="statusClass(t.status)"><i class="dot"></i>{{ t.status }}</span></td>
            <td class="muted">{{ (t.endTime || '不限').replace(' 23:59', ' ') }}</td>
            <td>
              <div class="row-actions">
                <button class="link" @click="router.push(`/admin/tasks/${t.id}/edit`)">去编辑</button>
                <button class="link" @click="openReport(t)">数据</button>
                <button v-if="t.status === '进行中'" class="link danger" @click="changeStatus(t, '已暂停')">暂停</button>
                <button v-if="t.status === '已暂停' || t.status === '未开始'" class="link" @click="changeStatus(t, '进行中')">开始</button>
                <button v-if="t.status !== '已结束'" class="link danger" @click="endTask(t)">结束</button>
                <button class="link plain" title="复制任务" @click="copyTask(t)">复制</button>
                <button class="link plain" title="删除任务" @click="removeTask(t)">删除</button>
              </div>
            </td>
          </tr>
          <tr v-if="!paged.length">
            <td colspan="8">
              <div class="empty">
                <div class="empty-ico"><MessageSquareText :size="20" /></div>
                <span>{{ loading ? '正在加载任务…' : '暂无会话任务，点击「新建会话任务」创建' }}</span>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <div class="task-count">共 {{ filtered.length }} 个任务 · 保存后立即推送到学员端</div>
    <Pagination v-model:page="page" v-model:page-size="pageSize" :total="filtered.length" :page-sizes="[10, 20, 50]" />

    <MoveGroupDialog v-model="moveOpen" kind="task" :ids="selected" @moved="onMoved" />

    <Modal :model-value="!!reportTask" width="720px" padding="0" @update:model-value="reportTask = null">
      <template #header>
        <div v-if="reportTask" class="rp-head">
          <div class="rp-head-main">
            <div class="rp-title">{{ reportTask.name }} · 任务数据</div>
            <div class="rp-sub-row">
              <span class="rp-sub">统计截至 {{ REPORT_STAT_TIME }}</span>
              <button class="rp-export" @click="exportReport">导出 Excel</button>
            </div>
          </div>
          <button class="rp-close" aria-label="关闭" @click="reportTask = null"><X :size="16" /></button>
        </div>
      </template>

      <div v-if="reportTask" class="rp-body">
        <div v-if="reportLoading" class="rp-loading">正在统计练习数据…</div>
        <template v-else-if="reportView">
          <div class="rp-metrics">
            <div class="rp-metric">
              <span>练过人数</span>
              <b>{{ reportView.practicedCount }}</b>
            </div>
            <div class="rp-metric">
              <span>平均分</span>
              <b>{{ reportView.avgScore }}</b>
            </div>
            <div class="rp-metric">
              <span>通关率</span>
              <b>{{ reportView.passRate }}<i>%</i></b>
            </div>
            <div class="rp-metric is-beige">
              <span>平均用时</span>
              <b class="is-time">{{ reportView.avgTime }}</b>
            </div>
          </div>

          <div class="rp-divider"></div>

          <div class="rp-team">
            <div class="rp-team-title">团队表现</div>
            <div v-for="team in reportView.teams" :key="team.name" class="rp-team-row">
              <span class="rp-team-name">{{ team.name }}</span>
              <span class="rp-track"><i class="rp-fill" :class="team.color" :style="{ width: team.width + '%' }"></i></span>
              <span class="rp-team-score">均分 {{ team.score }}</span>
            </div>
          </div>

          <div class="rp-tip">演示数据：用于展示任务维度的统计口径，与数据中心为同一数据源。</div>
        </template>
      </div>

      <div v-if="reportTask" class="rp-foot">
        <button class="rp-btn ghost" @click="reportTask = null">关闭</button>
        <button class="rp-btn primary" @click="editReportTask">去编辑任务</button>
      </div>
    </Modal>
  </div>
</template>

<style scoped>
.toolbar { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; margin-bottom: 16px; }
.status-tabs { margin-left: 12px; }
.toolbar-right { display: flex; align-items: center; gap: 8px; margin-left: auto; }
.search-box {
  display: flex; align-items: center; gap: 7px; height: 36px; width: 190px; padding: 0 12px;
  background: #fffdf9; border: 1px solid #e1dbcb; border-radius: 10px; color: #9b978d;
}
.search-box:focus-within { border-color: #1657e9; }
.search-box input { flex: 1; border: none; outline: none; background: transparent; font-size: 12.5px; color: #16181c; min-width: 0; }
.search-box input::placeholder { color: #9b978d; }
.search-btn { height: 36px; padding: 0 18px; }

.table-card { padding: 4px 6px; overflow-x: auto; }
.task-table { width: 100%; border-collapse: collapse; min-width: 1040px; }
.task-table th {
  text-align: left; padding: 12px 12px; font-size: 12px; font-weight: 500; color: #9b978d;
  border-bottom: 1px solid #eae5d9; white-space: nowrap;
}
.task-table td { padding: 16px 12px; border-bottom: 1px solid #eae5d9; font-size: 12.5px; color: #2b2f36; vertical-align: middle; }
.task-table tbody tr:last-child td { border-bottom: none; }
.task-table tbody tr:hover td { background: #faf8f3; }
.task-cell { display: flex; align-items: center; gap: 12px; min-width: 240px; }
.task-ico {
  width: 38px; height: 38px; border-radius: 11px; display: inline-flex; align-items: center; justify-content: center;
  font-family: var(--font-serif); font-size: 17px; font-weight: 700; flex: none; background: #e9efff; color: #0f42bc;
}
.task-ico.green { background: #e1f2ed; color: #0e8a76; }
.task-info { min-width: 0; display: flex; flex-direction: column; gap: 3px; }
.task-info b { font-size: 13.5px; font-weight: 700; color: #16181c; }
.task-info small { font-size: 11px; color: #9b978d; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 240px; }
.script-name { font-weight: 700; color: #16181c; font-size: 12.5px; }
.mono { font-weight: 500; white-space: nowrap; }
.muted { color: #77736a; white-space: nowrap; }
.dot { width: 5px; height: 5px; border-radius: 50%; background: currentColor; display: inline-block; }
.row-actions { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.row-actions .link { font-size: 12px; }
.task-count { margin-top: 14px; font-size: 12px; color: #9b978d; }
.report-name { font-size: 14.5px; font-weight: 700; color: #16181c; margin: 4px 0 12px; }
.report-grid { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 10px; }
.rp-cell { background: #f9f7f2; border: 1px solid #eae5d9; border-radius: 10px; padding: 12px 12px; display: flex; flex-direction: column; gap: 6px; }
.rp-cell span { font-size: 11.5px; color: #77736a; }
.rp-cell b { font-size: 17px; color: #16181c; font-weight: 700; }
.report-tip { font-size: 11.5px; color: #9b978d; margin-top: 12px; }
.report-loading { padding: 24px 4px; text-align: center; font-size: 13px; color: #77736a; }
.report-dist { margin: 14px 0 4px; }
.dist-title { display: flex; align-items: center; justify-content: space-between; font-size: 13px; font-weight: 700; color: #2b2f36; margin-bottom: 8px; }
.dist-title em { font-style: normal; font-weight: 400; font-size: 12px; color: #9b978d; }
.dist-bars { display: flex; align-items: flex-end; gap: 12px; padding: 8px 6px 2px; background: #f9f7f2; border-radius: 10px; }
.dist-item { flex: 1; display: flex; flex-direction: column; align-items: center; gap: 5px; }
.dist-val { font-size: 12px; font-weight: 700; color: #2b2f36; }
.dist-bar { width: 100%; max-width: 38px; height: 56px; display: flex; align-items: flex-end; justify-content: center; }
.dist-bar i { display: block; width: 100%; border-radius: 5px 5px 2px 2px; background: #1657e9; min-height: 3px; }
.dist-label { font-size: 11.5px; color: #77736a; }
.report-recent { margin-top: 12px; }
.recent-row {
  display: grid; grid-template-columns: 0.9fr 1.3fr 1.2fr 0.9fr; gap: 8px; align-items: center; padding: 7px 4px;
  border-bottom: 1px dashed #eae5d9; font-size: 12.5px; color: #2b2f36;
}
.recent-row:last-child { border-bottom: none; }
.recent-score.passed { color: #0e8a76; font-weight: 600; }
.recent-score.failed { color: #c0392b; font-weight: 600; }
.recent-req, .recent-time { color: #77736a; font-size: 12px; }
.export-link { display: inline-flex; align-items: center; text-decoration: none; }

/* 任务数据弹层（M12） */
.rp-head {
  display: flex; align-items: flex-start; justify-content: space-between; gap: 16px;
  padding: 24px 28px 0;
}
.rp-head-main { min-width: 0; }
.rp-title { font-size: 17px; font-weight: 700; color: var(--ink); line-height: 1.35; }
.rp-sub-row { margin-top: 4px; display: flex; align-items: center; gap: 12px; }
.rp-sub { font-size: 12px; color: #77736a; line-height: 1.55; }
.rp-export {
  font-size: 11.5px; color: #9b978d; line-height: 1.55; text-decoration: underline;
  text-underline-offset: 2px; transition: color 0.15s;
}
.rp-export:hover { color: var(--blue); }
.rp-close {
  width: 28px; height: 28px; border-radius: 50%; background: #efeae0; color: #77736a;
  display: inline-flex; align-items: center; justify-content: center; flex: none;
  transition: background 0.15s, color 0.15s;
}
.rp-close:hover { background: #e6e0d2; color: var(--ink); }

.rp-body { padding: 25px 28px 34px; }
.rp-loading { padding: 40px 0; text-align: center; font-size: 13px; color: #77736a; }
.rp-metrics { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 13px; }
.rp-metric {
  height: 92px; padding: 14px 16px; border-radius: 12px; background: #f9f7f2; border: 1px solid #e1dbcb;
  display: flex; flex-direction: column; justify-content: center; gap: 4px; min-width: 0;
}
.rp-metric.is-beige { background: #f4f0e7; }
.rp-metric > span { font-size: 12px; color: #77736a; line-height: 1.4; }
.rp-metric b {
  font-family: var(--font-serif); font-size: 26px; font-weight: 700; color: #16181c; line-height: 1.15;
  white-space: nowrap;
}
.rp-metric b i { font-style: normal; font-family: var(--font); font-size: 12px; font-weight: 500; color: #9b978d; margin-left: 4px; }
.rp-metric b.is-time { font-size: 25px; }
.rp-divider { margin-top: 22px; border-top: 1px solid #eae5d9; }
.rp-team { margin-top: 18px; }
.rp-team-title { font-size: 13px; font-weight: 700; color: #16181c; line-height: 18px; margin-bottom: 6px; }
.rp-team-row {
  display: grid; grid-template-columns: 120px minmax(0, 1fr) 102px; align-items: center; height: 44px;
}
.rp-team-name { font-size: 13px; font-weight: 700; color: #16181c; white-space: nowrap; }
.rp-track { display: block; height: 7px; border-radius: 999px; background: #eae5d9; overflow: hidden; }
.rp-fill { display: block; height: 100%; border-radius: 999px; }
.rp-fill.blue { background: #1657e9; }
.rp-fill.green { background: #0e8a76; }
.rp-fill.orange { background: #de5327; }
.rp-team-score { padding-left: 24px; font-size: 12.5px; color: #77736a; white-space: nowrap; }
.rp-tip {
  margin-top: 16px; min-height: 60px; padding: 14px 18px; border-radius: 10px; background: var(--blue-soft);
  display: flex; align-items: center; color: var(--blue); font-size: 12.5px; line-height: 1.6;
}
.rp-foot {
  margin: 0 28px; padding: 13px 0 14px; border-top: 1px solid #eae5d9;
  display: flex; align-items: center; justify-content: flex-end; gap: 10px;
}
.rp-btn {
  height: 38px; padding: 0 16px; border-radius: 10px; font-size: 13.5px; font-weight: 700;
  display: inline-flex; align-items: center; justify-content: center; border: 1px solid transparent;
  transition: all 0.16s ease;
}
.rp-btn.primary { background: var(--blue); color: #fff; }
.rp-btn.primary:hover { background: #1149c9; }
.rp-btn.ghost { background: var(--surface); color: var(--ink-2); border-color: #d3ccba; }
.rp-btn.ghost:hover { color: var(--blue); border-color: var(--blue); }
</style>
