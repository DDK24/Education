<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import {
  Award,
  BarChart3,
  ClipboardList,
  Crown,
  Download,
  FileBarChart,
  RefreshCw,
  Search,
  TrendingUp,
  Users,
  Video,
} from 'lucide-vue-next'
import Modal from '@/components/Modal.vue'
import RadarChart from '@/components/RadarChart.vue'
import { api } from '@/api'
import type { AnalyticsOverview, StudentProfile } from '@/api/types'
import { toast } from '@/composables/feedback'
import { useQueryRef } from '@/composables/useQuerySync'

type TabKey = 'stats' | 'tasks' | 'pk' | 'records' | 'profile' | 'talent'
const TABS: { key: TabKey; label: string; icon: any }[] = [
  { key: 'stats', label: '数据统计', icon: BarChart3 },
  { key: 'tasks', label: '任务分析', icon: FileBarChart },
  { key: 'pk', label: '练习 PK', icon: Crown },
  { key: 'records', label: '对练录音', icon: Video },
  { key: 'profile', label: '学员画像', icon: TrendingUp },
  { key: 'talent', label: '企业人才库', icon: Award },
]

const tab = useQueryRef<TabKey>('tab', ['stats', 'tasks', 'pk', 'records', 'profile', 'talent'], 'stats')
const subTab = ref<'task' | 'script' | 'student'>('task')
const loading = ref(true)
const overview = ref<AnalyticsOverview | null>(null)

const filters = reactive({ dateFrom: '', dateTo: '', keyword: '', status: '' })
const applied = reactive({ dateFrom: '', dateTo: '', keyword: '', status: '' })

async function load(manual = false) {
  loading.value = true
  try {
    overview.value = await api.getAnalyticsOverview()
    if (manual) toast('数据中心已刷新', 'success')
  } catch (e: any) {
    toast(e.message || '加载数据中心失败', 'error')
  } finally {
    loading.value = false
  }
}
onMounted(() => load())

function applyFilters() {
  Object.assign(applied, filters)
}
function resetFilters() {
  filters.dateFrom = ''
  filters.dateTo = ''
  filters.keyword = ''
  filters.status = ''
  Object.assign(applied, filters)
}
function inDateRange(value: string) {
  const d = (value || '').slice(0, 10)
  if (applied.dateFrom && d < applied.dateFrom) return false
  if (applied.dateTo && d > applied.dateTo) return false
  return true
}

const tasks = computed(() => overview.value?.tasks || [])
const scripts = computed(() => overview.value?.scripts || [])
const students = computed(() => overview.value?.students || [])
const groups = computed(() => overview.value?.groups || [])
const records = computed(() => overview.value?.records || [])
const sopStats = computed(() => overview.value?.sop || null)

const filteredTasks = computed(() =>
  tasks.value.filter((t: any) => {
    const kw = applied.keyword.trim()
    return (
      inDateRange(t.createdAt) &&
      (!kw || t.taskName.includes(kw) || (t.studentNames || []).join(',').includes(kw)) &&
      (!applied.status || t.status === applied.status)
    )
  })
)
const filteredScripts = computed(() =>
  scripts.value.filter((s: any) => {
    const kw = applied.keyword.trim()
    return inDateRange(s.updatedAt) && (!kw || s.name.includes(kw) || s.group.includes(kw))
  })
)
const filteredStudents = computed(() =>
  students.value.filter((s: any) => {
    const kw = applied.keyword.trim()
    return (
      (!applied.dateFrom && !applied.dateTo ? true : inDateRange(s.lastAt || s.lastPracticeAt || overview.value?.generatedAt || '')) &&
      (!kw || s.name.includes(kw) || s.group.includes(kw) || s.username.includes(kw))
    )
  })
)

/* 任务分析汇总 */
const taskSummary = computed(() => {
  const list = tasks.value
  const totalPractice = list.reduce((sum: number, t: any) => sum + (t.practiceCount || 0), 0)
  const scored = list.filter((t: any) => t.practiceCount > 0)
  const avg = scored.length ? Math.round((scored.reduce((s: number, t: any) => s + t.avgScore, 0) / scored.length) * 10) / 10 : 0
  const evalTotal = scored.reduce((s: number, t: any) => s + (t.practiceCount || 0), 0)
  const pass = scored.length ? Math.round((scored.reduce((s: number, t: any) => s + (t.passRate || 0), 0) / scored.length) * 10) / 10 : 0
  return { taskCount: list.length, totalPractice, avg, evalTotal, pass }
})

/* 学员画像 */
const profileKw = ref('')
const profileOrg = ref('')
const profileGroup = ref('')
const profileDim = ref('all')
const selectedUserId = ref<number | null>(null)
const profile = ref<StudentProfile | null>(null)
const profileLoading = ref(false)
const profilePage = ref(1)
const PROFILE_PAGE_SIZE = 8
const orgOf = (s: any) => String(s.group || '未分组').split('/')[0]
const profileOrgs = computed(() => Array.from(new Set(students.value.map((s: any) => orgOf(s)))))
const profileGroups = computed(() => {
  const base = profileOrg.value ? students.value.filter((s: any) => orgOf(s) === profileOrg.value) : students.value
  return Array.from(new Set(base.map((s: any) => String(s.group || '未分组'))))
})
const profileListAll = computed(() =>
  students.value.filter((s: any) => {
    if (profileOrg.value && orgOf(s) !== profileOrg.value) return false
    if (profileGroup.value && String(s.group || '未分组') !== profileGroup.value) return false
    const kw = profileKw.value.trim()
    return !kw || s.name.includes(kw) || String(s.group || '').includes(kw) || String(s.username || '').includes(kw)
  })
)
const profileList = computed(() => profileListAll.value.slice((profilePage.value - 1) * PROFILE_PAGE_SIZE, profilePage.value * PROFILE_PAGE_SIZE))
const profileTotalPages = computed(() => Math.max(1, Math.ceil(profileListAll.value.length / PROFILE_PAGE_SIZE)))
watch([profileKw, profileOrg, profileGroup], () => (profilePage.value = 1))
watch(profileOrg, () => (profileGroup.value = ''))
watch(profileTotalPages, (n) => {
  if (profilePage.value > n) profilePage.value = n
})
async function selectStudent(userId: number) {
  selectedUserId.value = userId
  profileLoading.value = true
  profile.value = null
  try {
    profile.value = await api.getStudentProfile(userId)
  } catch (e: any) {
    toast(e.message || '加载学员画像失败', 'error')
  } finally {
    profileLoading.value = false
  }
}
watch(tab, (t) => {
  if (t === 'profile' && !profile.value && !profileLoading.value) {
    const first = students.value.find((s: any) => s.evaluationCount > 0) || students.value[0]
    if (first) selectStudent(first.userId)
  }
})
const radarLabels = computed(() => (profile.value?.radar || []).map((r) => r.dim))
const radarValues = computed(() => (profile.value?.radar || []).map((r) => r.score))

const PROFILE_COLORS = ['#2f6bff', '#22b573', '#f0a23a', '#8b6cf6', '#e0573f', '#2bb3c0']
const profileTrendDims = computed(() => profile.value?.trendDims || [])
const trendSeries = computed(() => {
  const list = profile.value?.trend || []
  if (!list.length) return []
  const dims = profileTrendDims.value
  const chosen = profileDim.value === 'all' ? dims.slice(0, 3) : [profileDim.value]
  const series: { name: string; color: string; values: (number | null)[] }[] = [
    { name: '综合得分', color: PROFILE_COLORS[0], values: list.map((p) => p.score) },
  ]
  chosen.forEach((d, i) => {
    if (!dims.includes(d)) return
    series.push({
      name: d,
      color: PROFILE_COLORS[(i + 1) % PROFILE_COLORS.length],
      values: list.map((p) => (p.dims && p.dims[d] !== undefined ? p.dims[d] : null)),
    })
  })
  return series
})
const trendChart = computed(() => {
  const list = profile.value?.trend || []
  const raw = trendSeries.value
  if (!list.length || !raw.length) return null
  const W = 560
  const H = 200
  const padL = 36
  const padR = 16
  const padT = 18
  const padB = 30
  const innerW = W - padL - padR
  const innerH = H - padT - padB
  const x = (i: number) => (list.length === 1 ? padL + innerW / 2 : padL + (i * innerW) / (list.length - 1))
  const y = (v: number) => padT + innerH * (1 - Math.max(0, Math.min(100, v)) / 100)
  const series = raw.map((s) => {
    const segments: string[] = []
    let cur: string[] = []
    const dots: { x: number; y: number; score: number; date: string }[] = []
    s.values.forEach((v, i) => {
      if (v === null || v === undefined) {
        if (cur.length) {
          segments.push(cur.join(' '))
          cur = []
        }
        return
      }
      const xv = x(i)
      const yv = y(v)
      cur.push(`${xv.toFixed(1)},${yv.toFixed(1)}`)
      dots.push({ x: xv, y: yv, score: v, date: list[i].date })
    })
    if (cur.length) segments.push(cur.join(' '))
    return { ...s, segments, dots }
  })
  return {
    W,
    H,
    padL,
    padR,
    padT,
    padB,
    series,
    grid: [0, 25, 50, 75, 100].map((v) => ({ v, y: y(v) })),
  }
})

/* 分页：对练录音 / 企业人才库 */
const recordPage = ref(1)
const RECORD_PAGE_SIZE = 8
const pagedRecords = computed(() => records.value.slice((recordPage.value - 1) * RECORD_PAGE_SIZE, recordPage.value * RECORD_PAGE_SIZE))
const recordTotalPages = computed(() => Math.max(1, Math.ceil(records.value.length / RECORD_PAGE_SIZE)))
const talentPage = ref(1)
const TALENT_PAGE_SIZE = 10
const pagedStudents = computed(() => students.value.slice((talentPage.value - 1) * TALENT_PAGE_SIZE, talentPage.value * TALENT_PAGE_SIZE))
const talentTotalPages = computed(() => Math.max(1, Math.ceil(students.value.length / TALENT_PAGE_SIZE)))
watch(records, () => (recordPage.value = 1))
watch(students, () => (talentPage.value = 1))

/* 对练回看 */
const recordOpen = ref(false)
const recordDetail = ref<any | null>(null)
const recordLoading = ref(false)
const recordMeta = ref<any | null>(null)
async function openRecord(r: any) {
  recordMeta.value = r
  recordDetail.value = null
  recordOpen.value = true
  recordLoading.value = true
  try {
    recordDetail.value = await api.getSession(r.sessionId)
  } catch (e: any) {
    toast(e.message || '加载对练记录失败', 'error')
    recordOpen.value = false
  } finally {
    recordLoading.value = false
  }
}
function evalOfRecord(): any {
  return recordDetail.value?.session?.evaluation || null
}

/* 人才库导出 */
function exportTalentCsv() {
  const header = ['排名', '学员', '账号', '分组', '练习次数', '平均分', '最高分', '通关率', '完成任务数', '人才等级']
  const lines = students.value.map((s: any, i: number) => [
    i + 1,
    s.name,
    s.username,
    s.group,
    s.practiceCount,
    s.avgScore,
    s.maxScore,
    `${s.passRate}%`,
    s.completedTasks,
    s.level,
  ])
  const csv = [header, ...lines].map((row) => row.map((x: any) => `"${String(x ?? '').replace(/"/g, '""')}"`).join(',')).join('\n')
  const blob = new Blob(['\ufeff' + csv], { type: 'text/csv;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = '企业人才库.csv'
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1200)
  toast('人才库已导出 CSV', 'success')
}

function fmtTime(s: string) {
  return (s || '').replace('T', ' ').slice(0, 16)
}
function fmtDuration(ms: number) {
  const sec = Math.max(0, Math.round((ms || 0) / 1000))
  const m = Math.floor(sec / 60)
  const s = sec % 60
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
}
function levelClass(lv: string) {
  if (lv === '优秀') return 'excellent'
  if (lv === '良好') return 'good'
  if (lv === '达标') return 'ok'
  if (lv === '待提升') return 'weak'
  return 'none'
}
function statusClass(st: string) {
  return st === '已发布' || st === '进行中' ? 'green' : st === '已下架' || st === '已结束' ? 'gray' : st === '已暂停' ? 'orange' : 'blue'
}
</script>

<template>
  <div class="dc page-pad">
    <div class="dc-head">
      <div>
        <div class="dc-title"><i class="title-bar"></i>数据中心</div>
        <div class="dc-sub">任务 / 剧本 / 学员多维统计、分组 PK、对练记录回看、学员能力画像与企业人才库（数据来自真实练习与评价记录）</div>
      </div>
      <div class="dc-head-right">
        <span v-if="overview" class="dc-time">统计时间：{{ overview.generatedAt }}</span>
        <button class="btn btn-soft dc-refresh" :disabled="loading" @click="load(true)"><RefreshCw :size="14" /> 刷新</button>
      </div>
    </div>

    <div v-if="loading && !overview" class="dc-state">正在汇总数据中心指标…</div>
    <div v-else-if="overview" class="dc-layout">
      <aside class="dc-nav">
        <button v-for="t in TABS" :key="t.key" class="dc-nav-item" :class="{ active: tab === t.key }" @click="tab = t.key">
          <component :is="t.icon" :size="16" /> <span>{{ t.label }}</span>
          <i v-if="t.key === 'records'" class="dc-badge">{{ records.length }}</i>
          <i v-else-if="t.key === 'talent'" class="dc-badge">{{ students.length }}</i>
        </button>
        <div class="dc-nav-tip">
          <ClipboardList :size="13" />
          <span>对练录音支持浏览器端录制回放；未开启录音的会话显示「—」，服务端质检与脱敏规划中。</span>
        </div>
      </aside>

      <section class="dc-body">
        <!-- ================= 数据统计 ================= -->
        <template v-if="tab === 'stats'">
          <div class="dc-subtabs">
            <button class="dc-subtab" :class="{ active: subTab === 'task' }" @click="subTab = 'task'">任务统计</button>
            <button class="dc-subtab" :class="{ active: subTab === 'script' }" @click="subTab = 'script'">剧本统计</button>
            <button class="dc-subtab" :class="{ active: subTab === 'student' }" @click="subTab = 'student'">学员统计</button>
            <span class="dc-note">仅统计陪练任务与学员的真实练习数据</span>
          </div>

          <div class="dc-filter">
            <div class="dc-field">
              <span>日期范围</span>
              <input v-model="filters.dateFrom" type="date" class="dc-ipt date" />
              <em>至</em>
              <input v-model="filters.dateTo" type="date" class="dc-ipt date" />
            </div>
            <div class="dc-field">
              <span>{{ subTab === 'task' ? '任务名称' : subTab === 'script' ? '剧本名称' : '学员 / 分组' }}</span>
              <input v-model="filters.keyword" class="dc-ipt" placeholder="请输入关键词" @keyup.enter="applyFilters" />
            </div>
            <div v-if="subTab === 'task'" class="dc-field">
              <span>任务状态</span>
              <select v-model="filters.status" class="dc-ipt sel">
                <option value="">全部状态</option>
                <option>进行中</option>
                <option>已暂停</option>
                <option>已结束</option>
              </select>
            </div>
            <button class="btn btn-primary dc-btn" @click="applyFilters"><Search :size="13" /> 查询</button>
            <button class="btn btn-soft dc-btn" @click="resetFilters">重置</button>
          </div>

          <!-- 任务统计 -->
          <div v-if="subTab === 'task'" class="dc-table-wrap">
            <table class="dc-table">
              <thead>
                <tr>
                  <th>任务ID</th>
                  <th>任务名称</th>
                  <th>任务时间</th>
                  <th>练习频率</th>
                  <th>剧本名称</th>
                  <th>学员人数</th>
                  <th>学员名称</th>
                  <th>练习提示</th>
                  <th>对练类型</th>
                  <th>任务状态</th>
                  <th>学习人数</th>
                  <th>通关人数</th>
                  <th>完成率</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="t in filteredTasks" :key="t.taskId">
                  <td>{{ t.taskId }}</td>
                  <td class="strong">{{ t.taskName }}</td>
                  <td class="muted">{{ fmtTime(t.createdAt) }}</td>
                  <td>总 {{ t.practiceCount }} 次</td>
                  <td>{{ (t.scriptNames || []).join('、') }}</td>
                  <td>{{ t.studentCount }}</td>
                  <td class="muted ellipsis" :title="(t.studentNames || []).join('、')">{{ (t.studentNames || []).join('、') || '—' }}</td>
                  <td>{{ t.hints }}</td>
                  <td>{{ t.modeLabel }}</td>
                  <td><span class="dc-tag" :class="statusClass(t.status)">{{ t.status }}</span></td>
                  <td>{{ t.learners }}</td>
                  <td>{{ t.passUsers }}</td>
                  <td><b class="dc-rate">{{ t.completionRate }}%</b></td>
                </tr>
                <tr v-if="!filteredTasks.length"><td colspan="13" class="dc-empty-cell">没有符合条件的任务统计数据</td></tr>
              </tbody>
            </table>
          </div>

          <!-- 剧本统计 -->
          <div v-else-if="subTab === 'script'" class="dc-table-wrap">
            <table class="dc-table">
              <thead>
                <tr>
                  <th>剧本ID</th><th>剧本名称</th><th>分组</th><th>节点数</th><th>能力维度</th><th>关联任务</th>
                  <th>练习次数</th><th>评价份数</th><th>平均分</th><th>通关率</th><th>更新时间</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="s in filteredScripts" :key="s.scriptId">
                  <td>{{ s.scriptId }}</td>
                  <td class="strong">{{ s.name }}</td>
                  <td>{{ s.group }}</td>
                  <td>{{ s.nodeCount }}</td>
                  <td>{{ s.dimCount }}</td>
                  <td>{{ s.taskCount }}</td>
                  <td>{{ s.sessionCount }}</td>
                  <td>{{ s.evaluationCount }}</td>
                  <td><b>{{ s.avgScore }}</b></td>
                  <td>{{ s.passRate }}%</td>
                  <td class="muted">{{ fmtTime(s.updatedAt) }}</td>
                </tr>
                <tr v-if="!filteredScripts.length"><td colspan="11" class="dc-empty-cell">没有符合条件的剧本统计数据</td></tr>
              </tbody>
            </table>
          </div>

          <!-- 学员统计 -->
          <div v-else class="dc-table-wrap">
            <table class="dc-table">
              <thead>
                <tr>
                  <th>学员</th><th>账号</th><th>分组 / 机构</th><th>练习次数</th><th>评价份数</th><th>平均分</th><th>最高分</th>
                  <th>通关率</th><th>练习任务数</th><th>人才等级</th><th>最近练习</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="s in filteredStudents" :key="s.userId">
                  <td class="strong">{{ s.name }}</td>
                  <td class="muted">{{ s.username }}</td>
                  <td>{{ s.group }}</td>
                  <td>{{ s.practiceCount }}</td>
                  <td>{{ s.evaluationCount }}</td>
                  <td><b>{{ s.avgScore }}</b></td>
                  <td>{{ s.maxScore }}</td>
                  <td>{{ s.passRate }}%</td>
                  <td>{{ s.completedTasks }}</td>
                  <td><span class="dc-level" :class="levelClass(s.level)">{{ s.level }}</span></td>
                  <td class="muted">{{ s.lastAt ? fmtTime(s.lastAt) : '—' }}</td>
                </tr>
                <tr v-if="!filteredStudents.length"><td colspan="11" class="dc-empty-cell">没有符合条件的学员统计数据</td></tr>
              </tbody>
            </table>
          </div>
        </template>

        <!-- ================= 任务分析 ================= -->
        <template v-else-if="tab === 'tasks'">
          <div class="dc-cards">
            <div class="dc-stat"><span class="ds-ico blue"><ClipboardList :size="18" /></span><div><b>{{ taskSummary.taskCount }}</b><em>任务总数</em></div></div>
            <div class="dc-stat"><span class="ds-ico violet"><BarChart3 :size="18" /></span><div><b>{{ taskSummary.totalPractice }}</b><em>累计练习次数</em></div></div>
            <div class="dc-stat"><span class="ds-ico green"><TrendingUp :size="18" /></span><div><b>{{ taskSummary.avg }}</b><em>任务平均分</em></div></div>
            <div class="dc-stat"><span class="ds-ico orange"><Award :size="18" /></span><div><b>{{ taskSummary.pass }}%</b><em>整体通关率</em></div></div>
          </div>
          <div class="dc-table-wrap">
            <table class="dc-table">
              <thead>
                <tr><th>任务名称</th><th>状态</th><th>对练模式</th><th>练习次数</th><th>参与学员</th><th>平均分</th><th>最高分</th><th>通关率</th><th>达标进度</th></tr>
              </thead>
              <tbody>
                <tr v-for="t in tasks" :key="t.taskId">
                  <td class="strong">{{ t.taskName }}</td>
                  <td><span class="dc-tag" :class="statusClass(t.status)">{{ t.status }}</span></td>
                  <td>{{ t.modeLabel }}</td>
                  <td>{{ t.practiceCount }}</td>
                  <td>{{ t.studentCount }}</td>
                  <td><b>{{ t.avgScore }}</b></td>
                  <td>{{ t.maxScore }}</td>
                  <td>{{ t.passRate }}%</td>
                  <td>
                    <div class="dc-progress">
                      <div class="dp-bar"><i :style="{ width: Math.min(100, Math.round((t.completedTimes / Math.max(1, t.requiredTimes)) * 100)) + '%' }"></i></div>
                      <span>{{ t.completedTimes }}/{{ t.requiredTimes }} 次 · {{ t.requirementStatus }}</span>
                    </div>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>

          <div v-if="sopStats" class="dc-sop">
            <div class="dc-card-title">SOP 陪练统计</div>
            <div class="dc-cards small">
              <div class="dc-stat"><div><b>{{ sopStats.scriptCount }}</b><em>SOP 剧本（启用 {{ sopStats.enabledCount }}）</em></div></div>
              <div class="dc-stat"><div><b>{{ sopStats.sessionCount }}</b><em>对练 / 考试次数</em></div></div>
              <div class="dc-stat"><div><b>{{ sopStats.avgScore }}</b><em>平均得分</em></div></div>
              <div class="dc-stat"><div><b>{{ sopStats.passRate }}%</b><em>通关率</em></div></div>
            </div>
            <div v-if="sopStats.recent.length" class="dc-table-wrap">
              <table class="dc-table">
                <thead><tr><th>SOP 剧本</th><th>学员</th><th>状态</th><th>得分</th><th>结果</th><th>开始时间</th><th>结束时间</th></tr></thead>
                <tbody>
                  <tr v-for="r in sopStats.recent.slice(0, 8)" :key="r.id">
                    <td class="strong">{{ r.sopName }}</td>
                    <td>{{ r.studentName }}</td>
                    <td>{{ r.status }}</td>
                    <td><b>{{ r.score }}</b> / {{ r.totalScore }}</td>
                    <td><span class="dc-tag" :class="r.passed ? 'green' : 'gray'">{{ r.passed ? '通过' : r.status === '已完成' ? '未通过' : '进行中' }}</span></td>
                    <td class="muted">{{ fmtTime(r.createdAt) }}</td>
                    <td class="muted">{{ r.endedAt ? fmtTime(r.endedAt) : '—' }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </template>

        <!-- ================= 练习 PK ================= -->
        <template v-else-if="tab === 'pk'">
          <div class="pk-grid">
            <div class="pk-card">
              <div class="dc-card-title"><Crown :size="16" /> 分组 PK 榜</div>
              <div v-if="!groups.length" class="dc-empty-cell">暂无分组练习数据</div>
              <div v-for="(g, i) in groups" :key="g.group" class="pk-row">
                <span class="pk-rank" :class="'r' + (i + 1)">{{ i + 1 }}</span>
                <div class="pk-main">
                  <div class="pk-name">{{ g.group }} <i>{{ g.studentCount }} 名学员</i></div>
                  <div class="pk-bar"><i :style="{ width: Math.min(100, g.avgScore) + '%' }"></i></div>
                </div>
                <div class="pk-score"><b>{{ g.avgScore }}</b><span>平均分</span></div>
                <div class="pk-extra">{{ g.practiceCount }} 次练习</div>
                <span class="dc-level" :class="levelClass(g.level)">{{ g.level }}</span>
              </div>
            </div>
            <div class="pk-card">
              <div class="dc-card-title"><Users :size="16" /> 学员练习排行</div>
              <div v-if="!students.length" class="dc-empty-cell">暂无学员练习数据</div>
              <div v-for="(s, i) in students.slice(0, 10)" :key="s.userId" class="pk-row">
                <span class="pk-rank" :class="'r' + (i + 1)">{{ i + 1 }}</span>
                <div class="pk-main">
                  <div class="pk-name">{{ s.name }} <i>{{ s.group }}</i></div>
                  <div class="pk-bar"><i :style="{ width: Math.min(100, s.avgScore) + '%' }"></i></div>
                </div>
                <div class="pk-score"><b>{{ s.avgScore }}</b><span>平均分</span></div>
                <div class="pk-extra">{{ s.practiceCount }} 次</div>
                <span class="dc-level" :class="levelClass(s.level)">{{ s.level }}</span>
              </div>
            </div>
          </div>
        </template>

        <!-- ================= 对练记录 ================= -->
        <template v-else-if="tab === 'records'">
          <div class="dc-hint">
            <Video :size="14" /> 以下为学员与 AI 客户的对练记录：可播放对练录音（浏览器端录制）并回看逐轮对话与评价结果；未开启录音的会话显示「—」。
          </div>
          <div class="dc-table-wrap">
            <table class="dc-table">
              <thead>
                <tr><th>练习时间</th><th>学员</th><th>任务</th><th>客户角色</th><th>对练模式</th><th>得分</th><th>结果</th><th>用时</th><th>对练录音</th><th>操作</th></tr>
              </thead>
              <tbody>
                <tr v-for="r in pagedRecords" :key="r.sessionId">
                  <td class="muted">{{ fmtTime(r.createdAt) }}</td>
                  <td class="strong">{{ r.studentName }}</td>
                  <td>{{ r.taskName }}</td>
                  <td>{{ r.roleName || '—' }}</td>
                  <td>{{ r.modeLabel }}</td>
                  <td><b v-if="r.hasEvaluation">{{ r.score }}</b><span v-else class="muted">未评价</span></td>
                  <td>
                    <span v-if="r.hasEvaluation" class="dc-tag" :class="r.passResult === 'passed' ? 'green' : 'red'">{{ r.passResult === 'passed' ? '通过' : '未通过' }}</span>
                    <span v-else class="dc-tag gray">{{ r.status }}</span>
                  </td>
                  <td>{{ fmtDuration(r.durationMs) }}</td>
                  <td>
                    <audio v-if="r.recordingUrl" :src="r.recordingUrl" controls preload="none" class="rec-audio"></audio>
                    <span v-else class="muted" title="该会话未开启或未上传录音">—</span>
                  </td>
                  <td><button class="dc-link" @click="openRecord(r)">回看解析</button></td>
                </tr>
                <tr v-if="!records.length"><td colspan="10" class="dc-empty-cell">暂无对练记录；学员完成一次对练并生成报告后会出现在这里</td></tr>
              </tbody>
            </table>
          </div>
          <div v-if="records.length > RECORD_PAGE_SIZE" class="dc-pager">
            <span class="pg-total">共 {{ records.length }} 条 · 第 {{ recordPage }} / {{ recordTotalPages }} 页</span>
            <button class="pg-num" :class="{ disabled: recordPage <= 1 }" @click="recordPage > 1 && recordPage--">‹</button>
            <button v-for="n in recordTotalPages" :key="n" class="pg-num" :class="{ active: recordPage === n }" @click="recordPage = n">{{ n }}</button>
            <button class="pg-num" :class="{ disabled: recordPage >= recordTotalPages }" @click="recordPage < recordTotalPages && recordPage++">›</button>
          </div>
        </template>

        <!-- ================= 学员画像 ================= -->
        <template v-else-if="tab === 'profile'">
          <div class="pf-layout">
            <div class="pf-list">
              <div class="pf-search">
                <Search :size="14" />
                <input v-model="profileKw" placeholder="搜索学员 / 账号 / 分组" />
              </div>
              <div class="pf-filters">
                <select v-model="profileOrg" class="pf-sel">
                  <option value="">全部机构</option>
                  <option v-for="o in profileOrgs" :key="o" :value="o">{{ o }}</option>
                </select>
                <select v-model="profileGroup" class="pf-sel">
                  <option value="">全部分组</option>
                  <option v-for="g in profileGroups" :key="g" :value="g">{{ g }}</option>
                </select>
              </div>
              <button
                v-for="s in profileList"
                :key="s.userId"
                class="pf-student"
                :class="{ active: selectedUserId === s.userId }"
                @click="selectStudent(s.userId)"
              >
                <span class="pf-avatar">{{ s.name.slice(0, 1) }}</span>
                <span class="pf-main"><b>{{ s.name }}</b><i>{{ s.group }} · {{ s.practiceCount }} 次练习</i></span>
                <span class="dc-level" :class="levelClass(s.level)">{{ s.level }}</span>
              </button>
              <div v-if="!profileListAll.length" class="dc-empty-cell">没有匹配的学员</div>
              <div v-if="profileListAll.length > PROFILE_PAGE_SIZE" class="dc-pager pf-pager">
                <span class="pg-total">{{ profilePage }} / {{ profileTotalPages }}</span>
                <button class="pg-num" :class="{ disabled: profilePage <= 1 }" @click="profilePage > 1 && profilePage--">‹</button>
                <button class="pg-num" :class="{ disabled: profilePage >= profileTotalPages }" @click="profilePage < profileTotalPages && profilePage++">›</button>
              </div>
            </div>

            <div class="pf-detail">
              <div v-if="profileLoading" class="dc-state">正在生成学员画像…</div>
              <template v-else-if="profile">
                <div class="pf-head">
                  <div>
                    <div class="pf-name">{{ profile.student.name }}</div>
                    <div class="pf-meta">{{ profile.student.group }} · 账号 {{ profile.student.username || '—' }}</div>
                  </div>
                  <span class="dc-level big" :class="levelClass(profile.summary.level)">{{ profile.summary.level }}</span>
                </div>
                <div class="pf-stats">
                  <div><b>{{ profile.summary.practiceCount }}</b><span>练习次数</span></div>
                  <div><b>{{ profile.summary.avgScore }}</b><span>平均分</span></div>
                  <div><b>{{ profile.summary.maxScore }}</b><span>最高分</span></div>
                  <div><b>{{ profile.summary.passRate }}%</b><span>通关率</span></div>
                  <div><b>{{ profile.summary.completedTasks }}</b><span>练习任务数</span></div>
                </div>

                <div v-if="profile.radar.length" class="pf-charts">
                  <div class="pf-chart-card">
                    <div class="dc-card-title">能力维度画像</div>
                    <RadarChart :labels="radarLabels" :values="radarValues" :size="248" :show-values="true" />
                    <div class="pf-dims">
                      <span class="dim-tag strong">优势：{{ profile.strongDims.join('、') || '—' }}</span>
                      <span class="dim-tag weak">待提升：{{ profile.weakDims.join('、') || '—' }}</span>
                    </div>
                  </div>
                  <div class="pf-chart-card">
                    <div class="dc-card-title trend-title-row">
                      <span>学员成长趋势</span>
                      <select v-if="profileTrendDims.length" v-model="profileDim" class="pf-sel trend-dim-sel">
                        <option value="all">综合 + 前 3 项能力</option>
                        <option v-for="d in profileTrendDims" :key="d" :value="d">综合 + {{ d }}</option>
                      </select>
                    </div>
                    <div v-if="trendChart" class="trend-wrap">
                      <svg :viewBox="`0 0 ${trendChart.W} ${trendChart.H}`" class="trend-svg">
                        <g v-for="g in trendChart.grid" :key="g.v">
                          <line :x1="trendChart.padL" :x2="trendChart.W - trendChart.padR" :y1="g.y" :y2="g.y" stroke="#edf2fa" stroke-width="1" />
                          <text :x="trendChart.padL - 8" :y="g.y + 4" text-anchor="end" font-size="10" fill="#a3aebe">{{ g.v }}</text>
                        </g>
                        <template v-for="s in trendChart.series" :key="s.name">
                          <polyline
                            v-for="(seg, si) in s.segments"
                            :key="s.name + '-seg-' + si"
                            :points="seg"
                            fill="none"
                            :stroke="s.color"
                            stroke-width="2.2"
                            stroke-linejoin="round"
                            stroke-linecap="round"
                          />
                          <circle
                            v-for="(d, di) in s.dots"
                            :key="s.name + '-dot-' + di"
                            :cx="d.x"
                            :cy="d.y"
                            r="3.6"
                            fill="#fff"
                            :stroke="s.color"
                            stroke-width="2.2"
                          />
                        </template>
                      </svg>
                      <div class="trend-legend">
                        <span v-for="s in trendChart.series" :key="s.name"><i :style="{ background: s.color }"></i>{{ s.name }}</span>
                      </div>
                      <div class="trend-labels">
                        <span v-for="(p, i) in profile.trend" :key="i">{{ p.date.slice(5) }} · {{ p.score }}分</span>
                      </div>
                    </div>
                    <div v-else class="dc-empty-cell">暂无评价数据，完成一次对练即可生成成长曲线</div>
                  </div>
                </div>
                <div v-else class="dc-empty-cell">该学员还没有完成过对练评价，暂无能力雷达与成长趋势</div>

                <div v-if="profile.tasks.length" class="pf-tasks">
                  <div class="dc-card-title">任务练习概览</div>
                  <table class="dc-table compact">
                    <thead><tr><th>任务</th><th>练习次数</th><th>平均分</th></tr></thead>
                    <tbody>
                      <tr v-for="t in profile.tasks" :key="t.taskId">
                        <td class="strong">{{ t.taskName }}</td><td>{{ t.count }}</td><td><b>{{ t.avgScore }}</b></td>
                      </tr>
                    </tbody>
                  </table>
                </div>
              </template>
              <div v-else class="dc-state">在左侧选择一名学员查看能力画像</div>
            </div>
          </div>
        </template>

        <!-- ================= 企业人才库 ================= -->
        <template v-else>
          <div class="talent-head">
            <div class="talent-chips">
              <span class="dc-level excellent">优秀 {{ students.filter((s: any) => s.level === '优秀').length }}</span>
              <span class="dc-level good">良好 {{ students.filter((s: any) => s.level === '良好').length }}</span>
              <span class="dc-level ok">达标 {{ students.filter((s: any) => s.level === '达标').length }}</span>
              <span class="dc-level weak">待提升 {{ students.filter((s: any) => s.level === '待提升').length }}</span>
              <span class="dc-level none">暂无数据 {{ students.filter((s: any) => s.level === '暂无数据').length }}</span>
            </div>
            <button class="btn btn-soft dc-btn" @click="exportTalentCsv"><Download :size="13" /> 导出人才库 CSV</button>
          </div>
          <div class="dc-table-wrap">
            <table class="dc-table">
              <thead>
                <tr><th>排名</th><th>学员</th><th>账号</th><th>所属机构 / 分组</th><th>练习次数</th><th>平均分</th><th>最高分</th><th>通关率</th><th>完成任务数</th><th>人才等级</th><th>最近练习</th></tr>
              </thead>
              <tbody>
                <tr v-for="(s, i) in pagedStudents" :key="s.userId">
                  <td><span class="pk-rank small" :class="'r' + ((talentPage - 1) * TALENT_PAGE_SIZE + i + 1)">{{ (talentPage - 1) * TALENT_PAGE_SIZE + i + 1 }}</span></td>
                  <td class="strong">{{ s.name }}</td>
                  <td class="muted">{{ s.username }}</td>
                  <td>{{ s.group }}</td>
                  <td>{{ s.practiceCount }}</td>
                  <td><b>{{ s.avgScore }}</b></td>
                  <td>{{ s.maxScore }}</td>
                  <td>{{ s.passRate }}%</td>
                  <td>{{ s.completedTasks }}</td>
                  <td><span class="dc-level" :class="levelClass(s.level)">{{ s.level }}</span></td>
                  <td class="muted">{{ s.lastAt ? fmtTime(s.lastAt) : '—' }}</td>
                </tr>
                <tr v-if="!students.length"><td colspan="11" class="dc-empty-cell">暂无学员数据</td></tr>
              </tbody>
            </table>
          </div>
          <div v-if="students.length > TALENT_PAGE_SIZE" class="dc-pager">
            <span class="pg-total">共 {{ students.length }} 名学员 · 第 {{ talentPage }} / {{ talentTotalPages }} 页</span>
            <button class="pg-num" :class="{ disabled: talentPage <= 1 }" @click="talentPage > 1 && talentPage--">‹</button>
            <button v-for="n in talentTotalPages" :key="n" class="pg-num" :class="{ active: talentPage === n }" @click="talentPage = n">{{ n }}</button>
            <button class="pg-num" :class="{ disabled: talentPage >= talentTotalPages }" @click="talentPage < talentTotalPages && talentPage++">›</button>
          </div>
        </template>
      </section>
    </div>

    <!-- 对练回看弹窗 -->
    <Modal v-model="recordOpen" :title="recordMeta ? `对练回看 · ${recordMeta.taskName}` : '对练回看'" width="760px">
      <div v-if="recordLoading" class="dc-state">正在加载对练记录…</div>
      <div v-else-if="recordDetail" class="rec-detail">
        <div class="rec-meta">
          <span>学员：<b>{{ recordMeta?.studentName }}</b></span>
          <span>客户角色：{{ recordMeta?.roleName || '—' }}</span>
          <span>模式：{{ recordMeta?.modeLabel }}</span>
          <span>用时：{{ fmtDuration(recordMeta?.durationMs || 0) }}</span>
          <template v-if="evalOfRecord()">
            <span>得分：<b class="blue">{{ evalOfRecord().totalScore }}</b> / {{ evalOfRecord().fullScore || 100 }}</span>
            <span class="dc-tag" :class="evalOfRecord().passResult === 'passed' ? 'green' : 'red'">{{ evalOfRecord().resultText }}</span>
          </template>
          <span v-else class="muted">该会话未生成评价报告</span>
        </div>
        <div v-if="recordDetail.session.recordingUrl" class="rec-audio-box">
          <span>对练录音</span>
          <audio :src="recordDetail.session.recordingUrl" controls preload="metadata" class="rec-audio"></audio>
        </div>
        <div v-if="evalOfRecord()?.overall?.overall" class="rec-overall">
          {{ evalOfRecord().overall.overall }}
        </div>
        <div class="rec-transcript">
          <div v-for="t in recordDetail.session.turns" :key="t.id" class="rec-turn" :class="t.speaker">
            <span class="rec-role">{{ t.speaker === 'ai' ? 'AI 客户' : '学员' }}</span>
            <div class="rec-bubble">{{ t.text }}<em v-if="t.interrupted">（已打断）</em></div>
          </div>
        </div>
        <div class="rec-foot">
          <span>{{ recordDetail.session.recordingUrl ? '可播放本次对练录音并回看逐轮对话与评价结果。' : '该会话未开启或未上传录音；文本回放包含学员发言、AI 客户回复与评价结果。' }}</span>
          <button class="pill-btn white" @click="recordOpen = false">关闭</button>
        </div>
      </div>
    </Modal>
  </div>
</template>

<style scoped>
.dc-head { display: flex; justify-content: space-between; align-items: flex-end; gap: 14px; margin: 4px 2px 14px; flex-wrap: wrap; }
.dc-title { display: flex; align-items: center; gap: 8px; font-size: 16px; font-weight: 700; color: #1f2d44; }
.title-bar { width: 3px; height: 15px; border-radius: 2px; background: var(--blue); display: inline-block; }
.dc-sub { margin-top: 6px; font-size: 12.5px; color: #8493a9; line-height: 1.6; }
.dc-head-right { display: flex; align-items: center; gap: 10px; }
.dc-time { font-size: 11.5px; color: #98a4b8; white-space: nowrap; }
.dc-refresh { height: 34px; padding: 0 12px; border-radius: 8px; font-size: 12.5px; display: inline-flex; align-items: center; gap: 5px; }
.dc-state { padding: 54px 0; text-align: center; font-size: 13px; color: #93a0b4; }
.dc-layout { display: grid; grid-template-columns: 196px minmax(0, 1fr); gap: 16px; align-items: start; }
.dc-nav { background: #fff; border: 1px solid #edf1f8; border-radius: 14px; padding: 10px 8px; display: flex; flex-direction: column; gap: 3px; position: sticky; top: 6px; }
.dc-nav-item { display: flex; align-items: center; gap: 8px; height: 40px; padding: 0 12px; border-radius: 9px; font-size: 13.5px; color: #475970; background: transparent; border: none; cursor: pointer; text-align: left; }
.dc-nav-item:hover { background: #f5f9ff; color: var(--blue); }
.dc-nav-item.active { background: linear-gradient(95deg, #4b8bff, #2f6bff); color: #fff; font-weight: 600; box-shadow: 0 6px 14px rgba(47, 107, 255, 0.24); }
.dc-badge { margin-left: auto; font-style: normal; font-size: 10.5px; background: #eef3fc; color: #5d78a6; border-radius: 999px; padding: 0 6px; line-height: 17px; }
.dc-nav-item.active .dc-badge { background: rgba(255, 255, 255, 0.25); color: #fff; }
.dc-nav-tip { margin-top: auto; display: flex; gap: 5px; font-size: 11px; color: #9aa7ba; line-height: 1.65; padding: 10px 8px 4px; border-top: 1px dashed #eef2f9; margin-top: 12px; }
.dc-body { min-width: 0; }
.dc-subtabs { display: flex; align-items: center; gap: 6px; border-bottom: 1px solid #edf1f8; margin-bottom: 12px; }
.dc-subtab { height: 38px; padding: 0 16px; font-size: 13px; color: #66768e; border-bottom: 2px solid transparent; margin-bottom: -1px; background: transparent; border-top: none; border-left: none; border-right: none; cursor: pointer; }
.dc-subtab:hover { color: var(--blue); }
.dc-subtab.active { color: var(--blue); font-weight: 700; border-bottom-color: var(--blue); }
.dc-note { margin-left: auto; font-size: 11.5px; color: #9aa7ba; }
.dc-filter { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 12px; }
.dc-field { display: flex; align-items: center; gap: 6px; font-size: 12px; color: #6c7c94; }
.dc-field em { font-style: normal; color: #a3aebe; }
.dc-ipt { height: 34px; border-radius: 8px; border: 1px solid #e2e9f5; background: #fafcff; padding: 0 10px; font-size: 12.5px; color: #2f4058; outline: none; width: 170px; }
.dc-ipt:focus { border-color: var(--blue); background: #fff; }
.dc-ipt.date { width: 132px; }
.dc-ipt.sel { width: 116px; }
.dc-btn { height: 34px; padding: 0 14px; border-radius: 8px; font-size: 12.5px; display: inline-flex; align-items: center; gap: 4px; }

.dc-table-wrap { background: #fff; border: 1px solid #edf1f8; border-radius: 12px; overflow-x: auto; }
.dc-table { width: 100%; border-collapse: collapse; min-width: 860px; }
.dc-table.compact { min-width: 0; }
.dc-table th { background: #f7faff; font-size: 12px; font-weight: 600; color: #7d8da4; text-align: left; padding: 10px 12px; white-space: nowrap; border-bottom: 1px solid #edf2fa; }
.dc-table td { padding: 11px 12px; font-size: 12.5px; color: #3b4b63; border-bottom: 1px solid #f3f6fb; white-space: nowrap; }
.dc-table tr:last-child td { border-bottom: none; }
.dc-table .strong { font-weight: 700; color: #1f2d44; }
.dc-table .muted { color: #8b99ad; }
.dc-table .blue { color: #2f6bff; }
.dc-table .ellipsis { max-width: 150px; overflow: hidden; text-overflow: ellipsis; display: table-cell; }
.dc-empty-cell { text-align: center !important; color: #98a4b8 !important; padding: 30px 12px !important; font-size: 12.5px; }
.dc-rate { color: #2f6bff; }
.dc-tag { display: inline-block; font-size: 11px; padding: 2px 8px; border-radius: 999px; white-space: nowrap; }
.dc-tag.green { background: #e8f8ef; color: #159a5c; }
.dc-tag.red { background: #fff1ee; color: #d0523d; }
.dc-tag.blue { background: #eaf2ff; color: #2f6bff; }
.dc-tag.orange { background: #fff3e3; color: #c9821c; }
.dc-tag.gray { background: #f1f4fa; color: #7f8ea5; }
.dc-level { display: inline-block; font-size: 11px; padding: 2px 8px; border-radius: 999px; white-space: nowrap; font-weight: 600; }
.dc-level.excellent { background: #efeaff; color: #6a4fe0; }
.dc-level.good { background: #e8f8ef; color: #159a5c; }
.dc-level.ok { background: #eaf2ff; color: #2f6bff; }
.dc-level.weak { background: #fff3e3; color: #c9821c; }
.dc-level.none { background: #f1f4fa; color: #8493a9; }
.dc-level.big { font-size: 13px; padding: 4px 12px; }

.dc-cards { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; margin-bottom: 14px; }
.dc-cards.small { grid-template-columns: repeat(4, minmax(0, 1fr)); }
.dc-stat { background: #fff; border: 1px solid #edf1f8; border-radius: 12px; padding: 14px 16px; display: flex; align-items: center; gap: 12px; }
.dc-stat b { display: block; font-size: 22px; font-weight: 800; color: #1f2d44; line-height: 1.15; }
.dc-stat em { font-style: normal; font-size: 12px; color: #8493a9; }
.ds-ico { width: 40px; height: 40px; border-radius: 11px; display: inline-flex; align-items: center; justify-content: center; flex: none; }
.ds-ico.blue { background: #eaf2ff; color: #2f6bff; }
.ds-ico.violet { background: #f0eaff; color: #6a4fe0; }
.ds-ico.green { background: #e8f8ef; color: #159a5c; }
.ds-ico.orange { background: #fff3e3; color: #c9821c; }
.dc-progress { display: flex; flex-direction: column; gap: 4px; min-width: 130px; }
.dp-bar { height: 6px; border-radius: 3px; background: #edf2fa; overflow: hidden; }
.dp-bar i { display: block; height: 100%; border-radius: 3px; background: linear-gradient(90deg, #6aa0ff, #2f6bff); }
.dc-progress span { font-size: 11px; color: #8b99ad; }
.dc-sop { margin-top: 16px; background: #fff; border: 1px solid #edf1f8; border-radius: 12px; padding: 14px 16px; }
.dc-card-title { display: flex; align-items: center; gap: 6px; font-size: 13.5px; font-weight: 700; color: #22324a; margin-bottom: 10px; }

.pk-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
.pk-card { background: #fff; border: 1px solid #edf1f8; border-radius: 13px; padding: 16px 16px 10px; }
.pk-row { display: flex; align-items: center; gap: 10px; padding: 9px 2px; border-bottom: 1px dashed #eef2f9; }
.pk-row:last-child { border-bottom: none; }
.pk-rank { width: 24px; height: 24px; border-radius: 7px; background: #f1f4fa; color: #7b8aa0; font-size: 12px; font-weight: 700; display: inline-flex; align-items: center; justify-content: center; flex: none; }
.pk-rank.r1 { background: #fff2c9; color: #b8860b; }
.pk-rank.r2 { background: #eef2fa; color: #6f819c; }
.pk-rank.r3 { background: #ffeadb; color: #b96b28; }
.pk-rank.small { width: 22px; height: 22px; font-size: 11px; }
.pk-main { flex: 1; min-width: 0; }
.pk-name { font-size: 13px; font-weight: 600; color: #2a3a52; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.pk-name i { font-style: normal; font-weight: 400; font-size: 11px; color: #93a0b4; margin-left: 6px; }
.pk-bar { height: 5px; border-radius: 3px; background: #eef3fb; margin-top: 6px; overflow: hidden; }
.pk-bar i { display: block; height: 100%; border-radius: 3px; background: linear-gradient(90deg, #7aa8ff, #3d74f5); }
.pk-score { text-align: right; flex: none; }
.pk-score b { display: block; font-size: 16px; color: #2f58c8; font-weight: 800; }
.pk-score span { font-size: 10.5px; color: #98a4b8; }
.pk-extra { font-size: 11.5px; color: #8b99ad; width: 62px; text-align: right; flex: none; }

.dc-hint { display: flex; align-items: flex-start; gap: 6px; font-size: 12px; color: #6b7c93; background: #f6f9ff; border: 1px solid #e8f0fc; border-radius: 9px; padding: 9px 12px; margin-bottom: 12px; line-height: 1.65; }
.dc-link { border: none; background: transparent; color: #2f6bff; font-size: 12.5px; cursor: pointer; padding: 2px 0; }
.dc-link:hover { text-decoration: underline; }

.pf-layout { display: grid; grid-template-columns: 236px minmax(0, 1fr); gap: 14px; align-items: start; }
.pf-list { background: #fff; border: 1px solid #edf1f8; border-radius: 12px; padding: 10px 8px; display: flex; flex-direction: column; gap: 3px; max-height: 680px; overflow-y: auto; }
.pf-search { display: flex; align-items: center; gap: 6px; height: 34px; padding: 0 9px; border: 1px solid #e6ecf6; border-radius: 8px; background: #f8faff; color: #98a4b8; margin-bottom: 6px; }
.pf-search input { flex: 1; border: none; outline: none; background: transparent; font-size: 12px; color: #2f4058; min-width: 0; }
.pf-student { display: flex; align-items: center; gap: 8px; padding: 8px 8px; border-radius: 9px; border: none; background: transparent; cursor: pointer; text-align: left; }
.pf-student:hover { background: #f5f9ff; }
.pf-student.active { background: #eef4ff; }
.pf-avatar { width: 30px; height: 30px; border-radius: 50%; background: linear-gradient(140deg, #6fa2ff, #3f74f2); color: #fff; font-size: 12px; font-weight: 700; display: inline-flex; align-items: center; justify-content: center; flex: none; }
.pf-main { flex: 1; min-width: 0; }
.pf-main b { display: block; font-size: 12.5px; color: #26364e; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.pf-main i { font-style: normal; font-size: 10.5px; color: #93a0b4; }
.pf-detail { background: #fff; border: 1px solid #edf1f8; border-radius: 12px; padding: 16px 18px; min-height: 360px; }
.pf-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.pf-name { font-size: 18px; font-weight: 800; color: #1f2d44; }
.pf-meta { margin-top: 3px; font-size: 12px; color: #8b99ad; }
.pf-stats { display: grid; grid-template-columns: repeat(5, 1fr); gap: 10px; margin: 14px 0; }
.pf-stats > div { background: #f8faff; border: 1px solid #eef3fb; border-radius: 10px; padding: 10px; text-align: center; }
.pf-stats b { display: block; font-size: 18px; font-weight: 800; color: #25447f; }
.pf-stats span { font-size: 11px; color: #8b99ad; }
.pf-charts { display: grid; grid-template-columns: 1fr 1.15fr; gap: 14px; }
.pf-chart-card { border: 1px solid #eef2f9; border-radius: 11px; padding: 12px 12px 10px; background: #fcfdff; display: flex; flex-direction: column; align-items: center; }
.pf-chart-card .dc-card-title { align-self: flex-start; }
.pf-dims { display: flex; gap: 6px; flex-wrap: wrap; justify-content: center; margin-top: 4px; }
.dim-tag { font-size: 11px; padding: 2px 8px; border-radius: 6px; }
.dim-tag.strong { background: #e8f8ef; color: #159a5c; }
.dim-tag.weak { background: #fff3e3; color: #c9821c; }
.trend-title-row { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.trend-dim-sel { width: auto; min-width: 130px; height: 28px; font-size: 11.5px; }
.trend-legend { display: flex; flex-wrap: wrap; gap: 5px 12px; justify-content: center; font-size: 11px; color: #5b6b83; padding-top: 4px; }
.trend-legend span { display: inline-flex; align-items: center; gap: 4px; }
.trend-legend i { width: 8px; height: 8px; border-radius: 50%; display: inline-block; }
.pf-filters { display: flex; gap: 6px; margin-bottom: 8px; }
.pf-sel { flex: 1; min-width: 0; height: 30px; border: 1px solid #e4ebf5; border-radius: 8px; background: #fff; font-size: 12px; color: #46566e; padding: 0 6px; outline: none; }
.pf-pager { justify-content: center; padding: 8px 0 2px; }
.rec-audio { height: 30px; max-width: 160px; vertical-align: middle; }
.rec-audio-box { display: flex; align-items: center; gap: 10px; background: #f7faff; border: 1px solid #e9effc; border-radius: 10px; padding: 9px 12px; font-size: 12.5px; color: #46566e; }
.rec-audio-box .rec-audio { max-width: 320px; flex: 1; }
.dc-pager { display: flex; align-items: center; justify-content: flex-end; gap: 5px; margin-top: 12px; }
.dc-pager .pg-total { font-size: 12px; color: #93a0b4; margin-right: 4px; }
.dc-pager .pg-num { min-width: 28px; height: 28px; border-radius: 7px; border: 1px solid #e8edf6; background: #fff; color: #55657c; font-size: 12px; cursor: pointer; display: inline-flex; align-items: center; justify-content: center; }
.dc-pager .pg-num.active { background: var(--blue); color: #fff; border-color: var(--blue); }
.dc-pager .pg-num.disabled { opacity: 0.45; cursor: not-allowed; }
.trend-wrap { width: 100%; }
.trend-svg { width: 100%; height: auto; display: block; }
.trend-labels { display: flex; flex-wrap: wrap; gap: 4px 10px; justify-content: center; font-size: 10.5px; color: #8b99ad; padding: 2px 4px 0; }
.pf-tasks { margin-top: 14px; }

.talent-head { display: flex; justify-content: space-between; align-items: center; gap: 10px; flex-wrap: wrap; margin-bottom: 12px; }
.talent-chips { display: flex; gap: 6px; flex-wrap: wrap; }

.rec-detail { display: flex; flex-direction: column; gap: 10px; }
.rec-meta { display: flex; align-items: center; gap: 6px 14px; flex-wrap: wrap; font-size: 12.5px; color: #5c6d85; background: #f8faff; border-radius: 9px; padding: 9px 12px; }
.rec-meta b { color: #1f2d44; }
.rec-overall { font-size: 12.5px; color: #4d5f79; line-height: 1.7; background: #f7faff; border-left: 3px solid #a9c6ff; border-radius: 0 8px 8px 0; padding: 8px 11px; }
.rec-transcript { max-height: 46vh; overflow-y: auto; display: flex; flex-direction: column; gap: 9px; padding: 4px 2px; }
.rec-turn { display: flex; flex-direction: column; gap: 3px; max-width: 86%; }
.rec-turn.ai { align-self: flex-start; }
.rec-turn.student { align-self: flex-end; align-items: flex-end; }
.rec-role { font-size: 10.5px; color: #98a4b8; }
.rec-bubble { font-size: 12.5px; line-height: 1.7; padding: 8px 11px; border-radius: 10px; white-space: pre-wrap; word-break: break-word; }
.rec-turn.ai .rec-bubble { background: #f3f7fd; color: #2f4058; border: 1px solid #eaf0f9; }
.rec-turn.student .rec-bubble { background: linear-gradient(120deg, #eef3ff, #e8efff); color: #2e4268; border: 1px solid #e3ebff; }
.rec-bubble em { font-style: normal; color: #98a4b8; }
.rec-foot { display: flex; align-items: center; justify-content: space-between; gap: 12px; font-size: 11.5px; color: #98a4b8; border-top: 1px dashed #eef2f9; padding-top: 10px; }
.rec-foot .pill-btn { height: 34px; min-width: 84px; font-size: 12.5px; }

@media (max-width: 1280px) {
  .pf-charts { grid-template-columns: 1fr; }
  .dc-cards { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .pk-grid { grid-template-columns: 1fr; }
}
@media (max-width: 1024px) {
  .dc-layout { grid-template-columns: 1fr; }
  .dc-nav { flex-direction: row; flex-wrap: wrap; position: static; }
  .dc-nav-tip { display: none; }
  .pf-layout { grid-template-columns: 1fr; }
}
</style>
