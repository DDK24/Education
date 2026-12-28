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
} from 'lucide-vue-next'
import Modal from '@/components/Modal.vue'
import Pagination from '@/components/Pagination.vue'
import GroupSidebar from '@/components/GroupSidebar.vue'
import MoveGroupDialog from '@/components/MoveGroupDialog.vue'
import { api } from '@/api'
import type { Task, TaskReport } from '@/api/types'
import { confirmDialog, toast } from '@/composables/feedback'

const router = useRouter()
const tasks = ref<(Task & { progress?: any })[]>([])
const loading = ref(true)
const keyword = ref('')
const appliedKeyword = ref('')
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

const filtered = computed(() =>
  tasks.value.filter((t) => {
    const kwOk = !appliedKeyword.value || t.name.includes(appliedKeyword.value)
    const groupOk = group.value === 'all' || (t.group || '未分组') === group.value
    return kwOk && groupOk
  })
)
const paged = computed(() => {
  const start = (page.value - 1) * pageSize.value
  return filtered.value.slice(start, start + pageSize.value)
})
const allChecked = computed(() => paged.value.length > 0 && paged.value.every((t) => selected.value.includes(t.id)))
onMounted(async () => {
  try {
    const list = await api.listTasks()
    tasks.value = list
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
      <div class="page-title"><i class="title-bar"></i>会话任务</div>
      <button class="btn btn-primary" @click="router.push('/admin/tasks/new')"><Plus :size="15" /> 新建任务</button>
    </div>

    <div class="card tasks-card">
      <GroupSidebar
        ref="groupRef"
        kind="task"
        :items="tasks"
        :total="tasks.length"
        :active="group"
        @update:active="group = $event; page = 1"
        @changed="refreshList"
      />

      <div class="tasks-main">
        <div class="toolbar">
          <button class="check-item" @click="selectAll">
            <span class="cbx" :class="{ on: allChecked }"><Check v-if="allChecked" :size="11" :stroke-width="3" /></span>
            全选
          </button>
          <button class="link plain" @click="selected = []">清空已选</button>
          <span class="tb-label">任务名称</span>
          <input v-model="keyword" class="ipt tb-input" placeholder="请输入任务名称" @keyup.enter="search" />
          <button class="btn btn-primary btn-sm" @click="search">查询</button>
          <div class="batch-wrap">
            <button class="btn btn-soft batch-btn" @click="batchOpen = !batchOpen">批量操作 <ChevronDown :size="13" /></button>
            <transition name="fade">
              <div v-if="batchOpen" class="batch-menu" @mouseleave="batchOpen = false">
                <button @click="batchDelete">批量删除<span v-if="selected.length">（{{ selected.length }}）</span></button>
                <button @click="openMove">批量移动分组<span v-if="selected.length">（{{ selected.length }}）</span></button>
              </div>
            </transition>
          </div>
        </div>

        <div v-if="paged.length" class="task-grid">
          <div v-for="t in paged" :key="t.id" class="task-card">
            <div class="tc-top">
              <div class="tc-icon" :class="t.scriptId === 2672 ? 'orange' : ''">金</div>
              <div class="tc-main">
                <div class="tc-title">{{ t.name }}</div>
                <div class="tc-desc">{{ t.desc }}</div>
              </div>
              <button class="cbx-btn" @click="toggleSelect(t.id)">
                <span class="cbx" :class="{ on: selected.includes(t.id) }"><Check v-if="selected.includes(t.id)" :size="11" :stroke-width="3" /></span>
              </button>
            </div>
            <div class="tc-tags">
              <span class="tag blue">{{ modeLabel(t.mode) }}</span>
              <span class="tag green">{{ t.status }}</span>
              <span class="tc-end">{{ t.endTime }} 结束</span>
            </div>
            <div class="tc-foot">
              <span class="tc-people"><i class="ppl"></i>{{ t.practicedCount }} 人练过</span>
              <div class="tc-links">
                <button class="link" @click="openReport(t)"><BarChart3 :size="13" /> 报表分析</button>
                <span class="sep">|</span>
                <button v-if="t.status === '进行中'" class="link" @click="changeStatus(t, '已暂停')">暂停</button>
                <button v-if="t.status === '已暂停' || t.status === '未开始'" class="link" @click="changeStatus(t, '进行中')">开始</button>
                <button v-if="t.status !== '已结束'" class="link danger" @click="endTask(t)">结束</button>
                <span class="sep">|</span>
                <button class="link" @click="router.push(`/admin/tasks/${t.id}/edit`)">去编辑 →</button>
              </div>
            </div>
            <div class="tc-tools">
              <button class="icon-btn" title="复制任务" @click="copyTask(t)"><Copy :size="14" /></button>
              <button class="icon-btn danger" title="删除任务" @click="removeTask(t)"><Trash2 :size="14" /></button>
            </div>
          </div>
        </div>
        <div v-else class="empty big-empty">
          <div class="empty-ico"><MessageSquareText :size="20" /></div>
          <span>{{ loading ? '正在加载任务…' : '暂无会话任务，点击「新建任务」创建' }}</span>
        </div>

        <Pagination v-model:page="page" v-model:page-size="pageSize" :total="filtered.length" :page-sizes="[10, 20, 50]" />
      </div>
    </div>

    <MoveGroupDialog v-model="moveOpen" kind="task" :ids="selected" @moved="onMoved" />

    <Modal :model-value="!!reportTask" title="报表分析" width="660px" :padding="'6px 26px 22px'" @update:model-value="reportTask = null">
      <template v-if="reportTask">
        <div class="report-name">{{ reportTask.name }}</div>
        <div v-if="reportLoading" class="report-loading">正在统计练习数据…</div>
        <template v-else-if="report">
          <div class="report-grid">
            <div class="rp-cell"><span>练过人数</span><b>{{ report.practicedCount }} 人</b></div>
            <div class="rp-cell"><span>任务状态</span><b>{{ report.status }}</b></div>
            <div class="rp-cell"><span>平均得分</span><b>{{ report.avgScore }} 分</b></div>
            <div class="rp-cell"><span>最高 / 最低分</span><b>{{ report.maxScore }} / {{ report.minScore }} 分</b></div>
            <div class="rp-cell"><span>通关率</span><b>{{ report.passRate }}%</b></div>
            <div class="rp-cell"><span>完成练习次数</span><b>{{ report.completedTimes }} 次</b></div>
          </div>
          <div class="report-dist">
            <div class="dist-title">得分分布 <em>共 {{ report.evaluationCount }} 份报告</em></div>
            <div class="dist-bars">
              <div v-for="d in report.distribution" :key="d.label" class="dist-item">
                <div class="dist-val">{{ d.value }}</div>
                <div class="dist-bar"><i :style="{ height: barHeight(d.value) + '%' }"></i></div>
                <div class="dist-label">{{ d.label }}</div>
              </div>
            </div>
          </div>
          <div v-if="report.recent.length" class="report-recent">
            <div class="dist-title">最近练习记录</div>
            <div v-for="r in report.recent.slice(0, 5)" :key="r.sessionId" class="recent-row">
              <span class="recent-role">{{ r.roleName || '学员' }}</span>
              <span class="recent-score" :class="r.passResult">{{ r.totalScore }} 分 · {{ r.passResult === 'passed' ? '通过' : '未通过' }}</span>
              <span class="recent-req">{{ r.requirementStatus }} {{ r.completedTimes }}/{{ r.requiredTimes }}</span>
              <span class="recent-time">{{ fmtDateTime(r.createdAt) }}</span>
            </div>
          </div>
          <div class="report-tip">数据来自本任务真实练习记录与评价报告；点击「导出 Excel」可下载任务概览与练习明细。</div>
        </template>
      </template>
      <template #footer>
        <button v-if="reportTask" class="pill-btn white export-link" @click="exportReport">导出 Excel</button>
        <button class="pill-btn" @click="reportTask = null">关闭</button>
      </template>
    </Modal>
  </div>
</template>

<style scoped>
.page-head { display: flex; align-items: center; justify-content: space-between; margin: 6px 2px 14px; }
.page-title { display: flex; align-items: center; gap: 8px; font-size: 15px; font-weight: 600; color: #2c3b52; }
.title-bar { width: 3px; height: 15px; border-radius: 2px; background: var(--blue); display: inline-block; }
.tasks-card { display: flex; min-height: 600px; padding: 16px 20px 12px 0; }
.groups { width: 190px; flex: none; border-right: 1px solid #f1f4fa; padding: 0 12px 0 6px; }
.group-row { display: flex; align-items: center; justify-content: space-between; height: 40px; padding: 0 12px; border-radius: 8px; font-size: 13.5px; color: #36465d; margin-bottom: 4px; cursor: pointer; }
.group-row.active { background: #eef4ff; font-weight: 600; }
.group-row.sub { height: 36px; padding-left: 22px; color: #607089; font-size: 13px; }
.g-count { color: #98a4b8; font-size: 12px; }
.g-add { color: var(--blue); display: inline-flex; }
.group-search { margin: 4px 0 12px; }
.group-search input { width: 100%; height: 32px; border: 1px solid #e8edf6; border-radius: 6px; padding: 0 10px; font-size: 12.5px; outline: none; }
.group-search input::placeholder { color: #b6c0cf; }
.tasks-main { flex: 1; min-width: 0; padding-left: 22px; display: flex; flex-direction: column; }
.toolbar { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.check-item { display: inline-flex; align-items: center; gap: 6px; font-size: 12.5px; color: #5d6d84; }
.cbx { width: 14px; height: 14px; border-radius: 3px; border: 1px solid #cfd8e6; background: #fff; display: inline-flex; align-items: center; justify-content: center; color: #fff; flex: none; }
.cbx.on { background: var(--blue); border-color: var(--blue); }
.tb-label { font-size: 13px; color: #43536b; margin-left: 8px; }
.tb-input { width: 190px; height: 34px; }
.btn-sm { height: 34px; padding: 0 18px; border-radius: 6px; }
.batch-wrap { position: relative; margin-left: auto; }
.batch-btn { height: 34px; border-radius: 6px; font-size: 13px; padding: 0 14px; }
.batch-menu { position: absolute; right: 0; top: 40px; min-width: 140px; background: #fff; border-radius: 10px; padding: 6px; box-shadow: 0 12px 34px rgba(40, 62, 130, 0.16); border: 1px solid #eef2fa; z-index: 20; }
.batch-menu button { display: block; width: 100%; text-align: left; padding: 8px 10px; border-radius: 7px; font-size: 12.5px; color: #44546b; }
.batch-menu button:hover { background: #f3f7ff; color: var(--blue); }

.task-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-top: 16px; flex: 1; align-content: start; }
.task-card { position: relative; border-radius: 12px; border: 1px solid #eef2f9; background: linear-gradient(160deg, #fbfdff, #f5f9ff); padding: 16px 18px 12px; transition: all 0.18s; min-height: 156px; display: flex; flex-direction: column; }
.task-card:hover { box-shadow: 0 12px 30px rgba(60, 100, 190, 0.12); transform: translateY(-1px); border-color: #dbe7fb; }
.tc-top { display: flex; align-items: flex-start; gap: 10px; }
.tc-icon { width: 38px; height: 38px; border-radius: 10px; background: #eaf2ff; color: #3470ff; display: flex; align-items: center; justify-content: center; font-size: 17px; font-weight: 700; flex: none; }
.tc-icon.orange { background: #fff1e6; color: #ef8640; }
.tc-main { flex: 1; min-width: 0; }
.tc-title { font-size: 15.5px; font-weight: 700; color: #213048; }
.tc-desc { font-size: 12px; color: #8b98ac; margin-top: 4px; line-height: 1.6; display: -webkit-box; -webkit-line-clamp: 1; -webkit-box-orient: vertical; overflow: hidden; }
.cbx-btn { padding: 2px; }
.tc-tags { display: flex; align-items: center; gap: 8px; margin: 10px 0 8px; padding-left: 2px; }
.tc-end { font-size: 12px; color: #93a0b4; margin-left: 2px; }
.tc-foot { display: flex; align-items: center; justify-content: space-between; margin-top: auto; padding-top: 8px; border-top: 1px dashed #eaf0f8; }
.tc-people { display: inline-flex; align-items: center; gap: 5px; font-size: 12px; color: #7f8ca1; }
.ppl { width: 7px; height: 7px; border-radius: 50%; background: #7ea6ff; display: inline-block; }
.tc-links { display: inline-flex; align-items: center; gap: 8px; }
.tc-links .sep { color: #e2e8f2; font-size: 11px; }
.tc-tools { position: absolute; right: 12px; top: 10px; display: flex; gap: 2px; opacity: 0; transition: opacity 0.15s; background: rgba(255, 255, 255, 0.85); border-radius: 8px; padding: 1px; }
.task-card:hover .tc-tools { opacity: 1; }
.big-empty { flex: 1; }
.report-name { font-size: 14.5px; font-weight: 600; color: #26364c; margin: 4px 0 12px; }
.report-grid { display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 10px; }
.rp-cell { background: #f7f9fd; border-radius: 10px; padding: 12px 12px; display: flex; flex-direction: column; gap: 6px; }
.rp-cell span { font-size: 11.5px; color: #8b98ac; }
.rp-cell b { font-size: 17px; color: #23324a; font-weight: 700; }
.report-tip { font-size: 11.5px; color: #97a4b7; margin-top: 12px; }

.link.danger { color: #e35d2f; }
.report-loading { padding: 24px 4px; text-align: center; font-size: 13px; color: #8b98ac; }
.report-dist { margin: 14px 0 4px; }
.dist-title { display: flex; align-items: center; justify-content: space-between; font-size: 13px; font-weight: 700; color: #2c3b52; margin-bottom: 8px; }
.dist-title em { font-style: normal; font-weight: 400; font-size: 12px; color: #98a4b8; }
.dist-bars { display: flex; align-items: flex-end; gap: 12px; padding: 8px 6px 2px; background: #f9fbff; border-radius: 10px; }
.dist-item { flex: 1; display: flex; flex-direction: column; align-items: center; gap: 5px; }
.dist-val { font-size: 12px; font-weight: 700; color: #42546c; }
.dist-bar { width: 100%; max-width: 38px; height: 56px; display: flex; align-items: flex-end; justify-content: center; }
.dist-bar i { display: block; width: 100%; border-radius: 5px 5px 2px 2px; background: linear-gradient(180deg, #7fb0ff, #3d7bff); min-height: 3px; }
.dist-label { font-size: 11.5px; color: #8b98ac; }
.report-recent { margin-top: 12px; }
.recent-row {
  display: grid; grid-template-columns: 0.9fr 1.3fr 1.2fr 0.9fr; gap: 8px; align-items: center; padding: 7px 4px;
  border-bottom: 1px dashed #eef2f9; font-size: 12.5px; color: #42546c;
}
.recent-row:last-child { border-bottom: none; }
.recent-score.passed { color: #149c63; font-weight: 600; }
.recent-score.failed { color: #e35d2f; font-weight: 600; }
.recent-req, .recent-time { color: #8b98ac; font-size: 12px; }
.export-link { display: inline-flex; align-items: center; text-decoration: none; }
</style>
