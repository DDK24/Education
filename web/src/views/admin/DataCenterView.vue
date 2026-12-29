<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { X } from 'lucide-vue-next'
import Modal from '@/components/Modal.vue'
import { api } from '@/api'
import type {
  AnalyticsOverview,
  AnalyticsSummary,
  AnalyticsTaskCompletionItem,
  AnalyticsTaskDetail,
  AnalyticsTeamRank,
  StudentProfile,
} from '@/api/types'
import { toast } from '@/composables/feedback'

type RangeKey = 'quarter' | 'month' | 'week'
const RANGES: { key: RangeKey; label: string }[] = [
  { key: 'quarter', label: '本季' },
  { key: 'month', label: '本月' },
  { key: 'week', label: '本周' },
]

const route = useRoute()
const router = useRouter()
const range = ref<RangeKey>('week')
const loading = ref(true)
const overview = ref<AnalyticsOverview | null>(null)

const rangeLabel = computed(() => RANGES.find((r) => r.key === range.value)?.label || '本周')

const EMPTY_SUMMARY: AnalyticsSummary = {
  totalSessions: 0,
  sessionComparePct: null,
  participants: 0,
  studentTotal: 0,
  coverageRate: 0,
  avgScore: 0,
  passScore: 60,
  passGap: 0,
  passRate: 0,
  totalHours: 0,
}

const summary = computed<AnalyticsSummary>(() => overview.value?.summary || EMPTY_SUMMARY)
const compareText = computed(() => {
  const v = summary.value.sessionComparePct
  if (v === null || v === undefined) return '较上周期 —'
  return `较上周期 ${v >= 0 ? '+' : ''}${v}%`
})
const hoursText = computed(() => {
  const h = Number(summary.value.totalHours || 0)
  return Number.isInteger(h) ? String(h) : h.toFixed(1)
})

const trendPoints = computed(() => overview.value?.trend?.points || [])
const trendMax = computed(() => {
  if (overview.value?.trend) return overview.value.trend.max
  return trendPoints.value.reduce((m, p) => Math.max(m, p.value), 0)
})
function barHeight(value: number) {
  if (!value) return 2
  const max = Math.max(1, trendMax.value)
  return Math.max(8, Math.round((value / max) * 100))
}
function isPeak(value: number) {
  return value > 0 && value === trendMax.value
}

const completionItems = computed<AnalyticsTaskCompletionItem[]>(() => overview.value?.taskCompletion?.items || [])
const reachRate = computed(() => overview.value?.taskCompletion?.reachRate ?? 0)
const taskDetail = computed<AnalyticsTaskDetail[]>(() => overview.value?.taskDetail || [])
const teamRanking = computed<AnalyticsTeamRank[]>(() => overview.value?.teamRanking || [])
const students = computed<any[]>(() => overview.value?.students || [])
const TONES = ['blue', 'green', 'orange', 'purple']
function toneOf(index: number) {
  return TONES[index % TONES.length]
}

function fmtDuration(sec: number) {
  const s = Math.max(0, Math.round(sec || 0))
  if (!s) return '—'
  const m = Math.floor(s / 60)
  const rest = s % 60
  if (m && rest) return `${m} 分 ${rest} 秒`
  if (m) return `${m} 分`
  return `${rest} 秒`
}

async function load(manual = false) {
  loading.value = true
  try {
    overview.value = await api.getAnalyticsOverview(range.value)
    if (manual) toast('数据中心已刷新', 'success')
  } catch (e: any) {
    toast(e?.message || '加载数据中心失败', 'error')
  } finally {
    loading.value = false
  }
}

watch(range, () => load())
onMounted(async () => {
  await load()
  syncProfileFromQuery()
})

/* ---------------- 导出报表 ---------------- */
function exportReport() {
  if (!overview.value) return
  const s = summary.value
  const rows: (string | number)[][] = [
    ['数据中心报表', rangeLabel.value],
    ['生成时间', overview.value.generatedAt],
    [],
    ['核心指标', '数值', '说明'],
    ['对练次数', s.totalSessions, compareText.value],
    ['参与人数', s.participants, `覆盖率 ${s.coverageRate}%`],
    ['平均得分', s.avgScore, `距通关差 ${s.passGap} 分`],
    ['通关率', `${s.passRate}%`, `练习总时长 ${hoursText.value} 小时`],
    [],
    ['对练次数趋势（按天统计）'],
    ['星期', ...trendPoints.value.map((p) => p.label)],
    ['次数', ...trendPoints.value.map((p) => p.value)],
    [],
    ['任务完成情况'],
    ['任务', '练过人数', '平均分', '进度'],
    ...completionItems.value.map((t) => [t.name, t.learners, t.avgScore, `${t.percent}%`]),
    ['练习次数达标率', '', '', `${reachRate.value}%`],
    [],
    ['任务明细'],
    ['任务', '模式', '练过人数', '平均分', '最高分', '通关率', '平均用时'],
    ...taskDetail.value.map((t) => [
      t.taskName,
      t.modeLabel,
      t.learners,
      t.avgScore,
      t.maxScore,
      `${t.passRate}%`,
      fmtDuration(t.avgDurationSec),
    ]),
    [],
    ['团队排行'],
    ['团队', '均分', '学员数', '练习次数'],
    ...teamRanking.value.map((t) => [t.team, t.avgScore, t.studentCount, t.practiceCount]),
  ]
  const csv = rows
    .map((row) => row.map((x) => `"${String(x ?? '').replace(/"/g, '""')}"`).join(','))
    .join('\n')
  const blob = new Blob(['\ufeff' + csv], { type: 'text/csv;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = `数据中心报表_${rangeLabel.value}.csv`
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1200)
  toast('数据中心报表已导出 CSV', 'success')
}

/* ---------------- 学员画像（M4） ---------------- */
const profileOpen = ref(false)
const profileLoading = ref(false)
const profile = ref<StudentProfile | null>(null)
const selectedUserId = ref<number | null>(null)
let autoProfileOpened = false

const profileTrend = computed(() => (profile.value?.trend || []).slice(-6))
const spark = computed(() => {
  const pts = profileTrend.value.map((p) => p.score)
  const W = 520
  const H = 110
  const padX = 16
  const padY = 18
  const xy = pts.map((v, i) => ({
    x: pts.length === 1 ? W / 2 : padX + (i * (W - padX * 2)) / (pts.length - 1),
    y: padY + (H - padY * 2) * (1 - Math.max(0, Math.min(100, v)) / 100),
    v,
  }))
  return { W, H, xy, points: xy.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(' ') }
})
const lastScore = computed(() => {
  const list = profileTrend.value
  return list.length ? list[list.length - 1].score : 0
})

async function selectProfileStudent(userId: number) {
  if (profileLoading.value) return
  selectedUserId.value = userId
  profileLoading.value = true
  profile.value = null
  try {
    profile.value = await api.getStudentProfile(userId)
  } catch (e: any) {
    toast(e?.message || '加载学员画像失败', 'error')
  } finally {
    profileLoading.value = false
  }
}

function openProfileModal() {
  profileOpen.value = true
  if (!students.value.length) {
    profile.value = null
    return
  }
  if (selectedUserId.value && profile.value) return
  const first = students.value.find((s) => (s.evaluationCount || 0) > 0) || students.value[0]
  if (first) selectProfileStudent(first.userId)
}

watch(selectedUserId, (id) => {
  if (id && !profileLoading.value && profile.value?.student.userId !== id) selectProfileStudent(id)
})

function syncProfileFromQuery() {
  if (route.query.tab === 'profile' && !autoProfileOpened && !profileOpen.value) {
    autoProfileOpened = true
    openProfileModal()
  }
}
watch(() => route.query.tab, syncProfileFromQuery)
watch(students, syncProfileFromQuery)
watch(profileOpen, (open) => {
  if (!open) {
    if (route.query.tab === 'profile') router.replace({ path: '/admin/data' })
    autoProfileOpened = false
  }
})

function sendReminder() {
  if (!profile.value) return
  toast(`已向 ${profile.value.student.name} 发送练习提醒`, 'success')
  profileOpen.value = false
}
</script>

<template>
  <div class="page-pad dc">
    <!-- 页头 -->
    <div class="page-head dc-head">
      <div>
        <h1 class="page-title">数据中心</h1>
        <p class="page-sub">对练数据从练习记录汇总而来：看趋势、看任务、看团队，把「练了多少」变成「练得怎么样」。</p>
      </div>
      <div class="dc-actions">
        <button class="dc-export" :disabled="loading" @click="exportReport">导出报表</button>
        <div class="dc-ranges">
          <button
            v-for="r in RANGES"
            :key="r.key"
            class="dc-range"
            :class="{ active: range === r.key }"
            @click="range = r.key"
          >
            {{ r.label }}
          </button>
        </div>
      </div>
    </div>

    <!-- 四张指标卡 -->
    <div class="dc-metrics">
      <div class="dc-metric dark">
        <div class="dm-label">对练次数</div>
        <div class="dm-num">{{ summary.totalSessions }}<small>次</small></div>
        <div class="dm-sub">{{ compareText }}</div>
      </div>
      <div class="dc-metric">
        <div class="dm-label">参与人数</div>
        <div class="dm-num">{{ summary.participants }}<small>人</small></div>
        <div class="dm-sub">覆盖率 {{ summary.coverageRate }}%</div>
      </div>
      <div class="dc-metric">
        <div class="dm-label">平均得分</div>
        <div class="dm-num">{{ summary.avgScore }}<small>分</small></div>
        <div class="dm-sub">距通关差 {{ summary.passGap }} 分</div>
      </div>
      <div class="dc-metric">
        <div class="dm-label">通关率</div>
        <div class="dm-num">{{ summary.passRate }}<small>%</small></div>
        <div class="dm-sub">练习总时长 {{ hoursText }} 小时</div>
      </div>
    </div>

    <!-- 中部：趋势 + 任务完成情况 -->
    <div class="dc-mid">
      <section class="dc-card trend-card">
        <div class="dc-card-head">
          <div class="ch-left">
            <h2 class="dc-card-title">对练次数趋势</h2>
            <span class="dc-card-sub">按天统计</span>
          </div>
          <span class="dc-card-hint">最高 {{ trendMax }} 次</span>
        </div>
        <div v-if="trendPoints.length" class="trend-chart">
          <div v-for="pt in trendPoints" :key="pt.label" class="trend-col">
            <span class="trend-val" :class="{ peak: isPeak(pt.value) }">{{ pt.value }}</span>
            <div class="trend-bar-wrap">
              <i
                class="trend-bar"
                :class="{ peak: isPeak(pt.value) }"
                :style="{ height: barHeight(pt.value) + '%' }"
                :title="`${pt.label} ${pt.value} 次`"
              ></i>
            </div>
            <span class="trend-day">{{ pt.label }}</span>
          </div>
        </div>
        <div v-else class="dc-empty">当前周期暂无对练数据</div>
      </section>

      <section class="dc-card completion-card">
        <div class="dc-card-head">
          <h2 class="dc-card-title">任务完成情况</h2>
        </div>
        <div v-if="completionItems.length || reachRate" class="tc-list">
          <div v-for="item in completionItems" :key="item.key" class="tc-row">
            <div class="tc-head">
              <b>{{ item.name }}</b>
              <span>{{ item.learners }} 人 · 均分 {{ item.avgScore }}</span>
            </div>
            <div class="tc-track"><i :class="item.tone" :style="{ width: item.percent + '%' }"></i></div>
          </div>
          <div class="tc-row">
            <div class="tc-head">
              <b>练习次数达标率</b>
              <span>{{ reachRate }}%</span>
            </div>
            <div class="tc-track"><i class="orange" :style="{ width: reachRate + '%' }"></i></div>
          </div>
        </div>
        <div v-else class="dc-empty">当前周期暂无任务完成数据</div>
      </section>
    </div>

    <!-- 底部：任务明细 + 团队排行 -->
    <div class="dc-bottom">
      <section class="dc-card detail-card">
        <div class="dc-card-head">
          <h2 class="dc-card-title">任务明细</h2>
          <button class="dc-manage" @click="router.push('/admin/tasks')">管理任务 →</button>
        </div>
        <div class="task-table-wrap">
          <table class="task-table">
            <thead>
              <tr>
                <th class="col-task">任务</th>
                <th class="col-mode">模式</th>
                <th class="col-learners">练过人数</th>
                <th class="col-avg">平均分</th>
                <th class="col-max">最高分</th>
                <th class="col-pass">通关率</th>
                <th class="col-dur">平均用时</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="t in taskDetail" :key="t.taskId">
                <td class="cell-task">{{ t.taskName }}</td>
                <td><span class="mode-chip">{{ t.modeLabel }}</span></td>
                <td>{{ t.learners }}</td>
                <td>{{ t.avgScore }}</td>
                <td>{{ t.maxScore }}</td>
                <td>{{ t.passRate }}%</td>
                <td>{{ fmtDuration(t.avgDurationSec) }}</td>
              </tr>
              <tr v-if="!taskDetail.length">
                <td colspan="7" class="cell-empty">当前周期暂无任务练习数据</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section class="dc-card team-card">
        <div class="dc-card-head">
          <h2 class="dc-card-title">团队排行</h2>
        </div>
        <div v-if="teamRanking.length" class="team-list">
          <div v-for="(t, i) in teamRanking" :key="t.team" class="team-row">
            <div class="team-head">
              <b>{{ t.team }}</b>
              <span>均分 {{ t.avgScore }}</span>
            </div>
            <div class="team-track"><i :class="toneOf(i)" :style="{ width: Math.min(100, Math.max(0, t.avgScore)) + '%' }"></i></div>
          </div>
        </div>
        <div v-else class="dc-empty">当前周期暂无团队练习数据</div>
      </section>
    </div>

    <!-- 学员画像（M4） -->
    <Modal v-model="profileOpen" width="760px" :padding="'4px 26px 22px'">
      <template #header>
        <div class="pf-modal-head">
          <div>
            <div class="pf-modal-title">学员画像</div>
            <div class="pf-modal-sub">从练习记录里长出来的个人训练档案</div>
          </div>
          <button class="pf-close" @click="profileOpen = false"><X :size="18" /></button>
        </div>
      </template>
      <div v-if="profileLoading" class="dc-empty">正在生成学员画像…</div>
      <div v-else-if="profile" class="pf-body">
        <div class="pf-top">
          <div class="pf-student">
            <span class="pf-avatar">{{ (profile.student.name || '学').slice(0, 1) }}</span>
            <div class="pf-stu-main">
              <b>{{ profile.student.name }}</b>
              <small>{{ profile.student.group }} · 累计练习 {{ profile.summary.practiceCount }} 次</small>
            </div>
          </div>
          <div class="sel-wrap pf-sel-wrap">
            <select v-model="selectedUserId" class="sel pf-sel">
              <option v-for="s in students" :key="s.userId" :value="s.userId">{{ s.name }}</option>
            </select>
            <span class="sel-arrow">▾</span>
          </div>
        </div>

        <div class="pf-stats">
          <div class="pf-stat">
            <span>最高得分</span>
            <div class="pf-stat-num">{{ profile.summary.maxScore }}<small>分</small></div>
            <em>通关分 {{ summary.passScore || 60 }}</em>
          </div>
          <div class="pf-stat">
            <span>练习次数</span>
            <div class="pf-stat-num">{{ profile.summary.practiceCount }}<small>次</small></div>
            <em>通关率 {{ profile.summary.passRate }}%</em>
          </div>
          <div class="pf-stat">
            <span>是否通关</span>
            <div class="pf-pass" :class="{ ok: profile.summary.passedCount > 0 }">
              {{ profile.summary.passedCount > 0 ? '已通过' : '待完成' }}
            </div>
            <em>{{ profile.summary.passedCount > 0 ? '继续保持' : '继续加油' }}</em>
          </div>
        </div>

        <div class="pf-trend">
          <div class="pf-trend-head">
            <b>近 6 次得分走势</b>
            <span>最近一次 {{ lastScore }} 分</span>
          </div>
          <svg v-if="spark.xy.length" :viewBox="`0 0 ${spark.W} ${spark.H}`" class="pf-spark">
            <polyline
              v-if="spark.xy.length > 1"
              :points="spark.points"
              fill="none"
              stroke="#1657e9"
              stroke-width="2.2"
              stroke-linejoin="round"
              stroke-linecap="round"
            />
            <circle
              v-for="(p, i) in spark.xy"
              :key="i"
              :cx="p.x"
              :cy="p.y"
              r="4"
              :fill="i === spark.xy.length - 1 ? '#de5327' : '#1657e9'"
            />
          </svg>
          <div v-else class="dc-empty">暂无评价数据，完成一次对练即可生成成长曲线</div>
        </div>

        <div class="pf-tags">
          <span v-for="d in profile.weakDims" :key="'w-' + d" class="pf-tag warn">待提升：{{ d }}</span>
          <span v-for="d in profile.strongDims" :key="'s-' + d" class="pf-tag good">优势：{{ d }}</span>
          <span v-if="!profile.weakDims.length && !profile.strongDims.length" class="pf-tag">暂无能力维度数据</span>
        </div>
      </div>
      <div v-else class="dc-empty">暂无学员数据</div>
      <template #footer>
        <button class="btn btn-outline pf-btn" @click="profileOpen = false">关闭</button>
        <button class="btn btn-primary pf-btn" :disabled="!profile" @click="sendReminder">发送练习提醒</button>
      </template>
    </Modal>
  </div>
</template>

<style scoped>
.dc { display: flex; flex-direction: column; }
.dc-head { align-items: flex-end; flex-wrap: wrap; }
.dc-actions { display: flex; align-items: center; gap: 12px; flex: none; }
.dc-export, .dc-range {
  height: 38px;
  padding: 0 18px;
  border-radius: 10px;
  border: 1px solid var(--line);
  background: var(--surface);
  color: var(--ink);
  font-size: 13px;
  font-weight: 700;
  white-space: nowrap;
  transition: all 0.15s ease;
}
.dc-export:hover, .dc-range:hover { border-color: var(--blue); color: var(--blue); }
.dc-export[disabled] { opacity: 0.5; cursor: not-allowed; }
.dc-ranges { display: flex; align-items: center; gap: 10px; }
.dc-range { min-width: 62px; padding: 0 15px; }
.dc-range.active { background: var(--blue); border-color: var(--blue); color: #fff; }
.dc-range.active:hover { color: #fff; }

.dc-metrics { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; margin-bottom: 14px; }
.dc-metric {
  min-height: 112px;
  padding: 18px 24px 16px;
  border-radius: 16px;
  background: var(--surface);
  border: 1px solid var(--line);
  display: flex;
  flex-direction: column;
  justify-content: center;
}
.dc-metric.dark { background: #16181c; border-color: #16181c; }
.dm-label { font-size: 12.5px; color: var(--muted); }
.dc-metric.dark .dm-label { color: #a9acb3; }
.dm-num {
  margin-top: 4px;
  font-family: var(--font-serif);
  font-size: 32px;
  font-weight: 400;
  line-height: 1.2;
  color: var(--ink);
  display: flex;
  align-items: baseline;
  gap: 6px;
}
.dc-metric.dark .dm-num { color: #f4f1ea; }
.dm-num small { font-family: var(--font); font-size: 12px; font-weight: 500; color: var(--muted); }
.dc-metric.dark .dm-num small { color: #a9acb3; }
.dm-sub { margin-top: 8px; font-size: 11.5px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.dc-metric.dark .dm-sub { color: #a9acb3; }

.dc-card { background: var(--surface); border: 1px solid var(--line); border-radius: 16px; padding: 20px 24px; }
.dc-card-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 14px; }
.ch-left { display: flex; align-items: baseline; gap: 10px; min-width: 0; }
.dc-card-title { font-size: 15px; font-weight: 700; color: var(--ink); white-space: nowrap; }
.dc-card-sub { font-size: 11.5px; color: var(--light); white-space: nowrap; }
.dc-card-hint { font-size: 11.5px; color: var(--light); white-space: nowrap; }
.dc-empty { padding: 34px 0; text-align: center; font-size: 12.5px; color: var(--light); }

.dc-mid { display: grid; grid-template-columns: minmax(0, 1fr) 390px; gap: 14px; margin-bottom: 14px; align-items: stretch; }
.dc-bottom { display: grid; grid-template-columns: minmax(0, 1fr) 390px; gap: 14px; align-items: stretch; }

/* 对练次数趋势 */
.trend-card { min-height: 270px; display: flex; flex-direction: column; }
.trend-chart { flex: 1; display: flex; align-items: flex-end; justify-content: space-between; gap: 8px; padding: 8px 14px 0; }
.trend-col { flex: 1; min-width: 0; display: flex; flex-direction: column; align-items: center; justify-content: flex-end; gap: 7px; }
.trend-val { font-size: 11.5px; color: var(--light); line-height: 1.2; }
.trend-val.peak { color: var(--ink); font-weight: 600; }
.trend-bar-wrap { width: 30px; height: 152px; display: flex; align-items: flex-end; justify-content: center; }
.trend-bar { display: block; width: 30px; border-radius: 6px; background: #e4ecff; transition: height 0.3s ease; }
.trend-bar.peak { background: var(--blue); }
.trend-day { font-size: 11.5px; color: var(--light); line-height: 1.2; }

/* 任务完成情况 */
.completion-card { min-height: 270px; display: flex; flex-direction: column; }
.completion-card .dc-card-head { margin-bottom: 20px; }
.tc-list { display: flex; flex-direction: column; gap: 20px; }
.tc-head { display: flex; align-items: baseline; justify-content: space-between; gap: 10px; }
.tc-head b { font-size: 12.5px; font-weight: 700; color: var(--ink); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.tc-head span { font-size: 11.5px; color: var(--muted); white-space: nowrap; flex: none; }
.tc-track { margin-top: 9px; height: 7px; border-radius: 4px; background: var(--line-2); overflow: hidden; }
.tc-track i { display: block; height: 100%; border-radius: 4px; transition: width 0.3s ease; }
.tc-track i.blue { background: var(--blue); }
.tc-track i.green { background: var(--green); }
.tc-track i.orange { background: #de5327; }
.tc-track i.purple { background: var(--purple); }

/* 任务明细 */
.detail-card { padding-bottom: 12px; }
.dc-manage { font-size: 12px; font-weight: 700; color: var(--muted); white-space: nowrap; }
.dc-manage:hover { color: var(--blue); }
.task-table-wrap { overflow-x: auto; }
.task-table { width: 100%; border-collapse: collapse; min-width: 560px; }
.task-table th {
  text-align: left;
  padding: 0 10px 10px 0;
  font-size: 11.5px;
  font-weight: 500;
  color: var(--light);
  white-space: nowrap;
  border-bottom: 1px solid var(--line-2);
}
.task-table td {
  padding: 14px 10px 14px 0;
  font-size: 12.5px;
  color: var(--ink-2);
  white-space: nowrap;
  border-bottom: 1px solid var(--line-2);
}
.task-table tbody tr:last-child td { border-bottom: none; }
.task-table th:last-child, .task-table td:last-child { padding-right: 0; }
.task-table .col-task { width: 34%; }
.task-table .col-mode { width: 74px; }
.task-table .col-learners { width: 72px; }
.task-table .col-avg { width: 60px; }
.task-table .col-max { width: 60px; }
.task-table .col-pass { width: 58px; }
.task-table .col-dur { width: 82px; }
.cell-task { font-weight: 700; color: var(--ink); }
.mode-chip {
  display: inline-flex;
  align-items: center;
  padding: 3px 10px;
  border-radius: 11px;
  background: var(--blue-soft);
  color: var(--blue);
  font-size: 11.5px;
  font-weight: 700;
  line-height: 1.4;
}
.cell-empty { text-align: center !important; color: var(--light) !important; padding: 26px 0 !important; font-size: 12.5px; }

/* 团队排行 */
.team-card { min-height: 200px; }
.team-list { display: flex; flex-direction: column; gap: 19px; }
.team-head { display: flex; align-items: baseline; justify-content: space-between; gap: 10px; }
.team-head b { font-size: 12.5px; font-weight: 700; color: var(--ink); }
.team-head span { font-size: 11.5px; color: var(--muted); }
.team-track { margin-top: 9px; height: 7px; border-radius: 4px; background: var(--line-2); overflow: hidden; }
.team-track i { display: block; height: 100%; border-radius: 4px; transition: width 0.3s ease; }
.team-track i.blue { background: var(--blue); }
.team-track i.green { background: var(--green); }
.team-track i.orange { background: #de5327; }
.team-track i.purple { background: var(--purple); }

/* 学员画像 M4 */
.pf-modal-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; padding: 22px 26px 12px; }
.pf-modal-title { font-size: 20px; font-weight: 700; color: var(--ink); line-height: 1.3; }
.pf-modal-sub { margin-top: 4px; font-size: 12px; color: var(--muted); }
.pf-close { width: 30px; height: 30px; border-radius: 9px; display: inline-flex; align-items: center; justify-content: center; color: var(--light); flex: none; }
.pf-close:hover { background: #efeae0; color: var(--ink); }
.pf-body { display: flex; flex-direction: column; gap: 16px; padding-top: 4px; }
.pf-top { display: flex; align-items: center; justify-content: space-between; gap: 16px; }
.pf-student { display: flex; align-items: center; gap: 12px; min-width: 0; }
.pf-avatar {
  width: 44px;
  height: 44px;
  border-radius: 50%;
  background: linear-gradient(140deg, #8fd6c7, #2b9e8b);
  color: #fff;
  font-size: 17px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: none;
}
.pf-stu-main { display: flex; flex-direction: column; gap: 2px; min-width: 0; }
.pf-stu-main b { font-size: 16px; font-weight: 700; color: var(--ink); }
.pf-stu-main small { font-size: 11.5px; color: var(--muted); }
.pf-sel-wrap { width: 168px; flex: none; }
.pf-sel { height: 34px; font-size: 12.5px; }

.pf-stats { display: grid; grid-template-columns: 1fr 1.15fr 1fr; gap: 12px; }
.pf-stat { border: 1px solid var(--line-2); border-radius: 12px; padding: 12px 16px; display: flex; flex-direction: column; gap: 3px; background: var(--surface); }
.pf-stat > span { font-size: 11.5px; color: var(--muted); }
.pf-stat-num { font-family: var(--font-serif); font-size: 24px; line-height: 1.25; color: var(--ink); display: flex; align-items: baseline; gap: 4px; }
.pf-stat-num small { font-family: var(--font); font-size: 11.5px; color: var(--muted); }
.pf-stat em { font-style: normal; font-size: 11px; color: var(--light); }
.pf-pass {
  display: inline-flex;
  align-items: center;
  align-self: flex-start;
  padding: 3px 10px;
  border-radius: 99px;
  background: var(--line-2);
  color: var(--muted);
  font-size: 11.5px;
  font-weight: 700;
  margin: 2px 0;
}
.pf-pass.ok { background: var(--green-soft); color: var(--green); }

.pf-trend { border-top: 1px solid var(--line-2); padding-top: 14px; }
.pf-trend-head { display: flex; align-items: baseline; justify-content: space-between; gap: 10px; margin-bottom: 6px; }
.pf-trend-head b { font-size: 12.5px; font-weight: 700; color: var(--ink); }
.pf-trend-head span { font-size: 11.5px; color: var(--light); }
.pf-spark { width: 100%; height: 128px; display: block; }
.pf-tags { display: flex; flex-wrap: wrap; gap: 8px; }
.pf-tag { padding: 4px 12px; border-radius: 11px; font-size: 11.5px; font-weight: 600; background: var(--line-2); color: var(--muted); }
.pf-tag.warn { background: var(--amber-soft); color: #d0572e; }
.pf-tag.good { background: var(--green-soft); color: var(--green); }
.pf-btn { height: 38px; min-width: 76px; padding: 0 18px; font-size: 13px; }

@media (max-width: 1180px) {
  .dc-mid, .dc-bottom { grid-template-columns: 1fr; }
  .dc-metrics { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
@media (max-width: 820px) {
  .dc-actions { flex-wrap: wrap; }
  .dc-metrics { grid-template-columns: 1fr; }
  .pf-stats { grid-template-columns: 1fr; }
  .pf-top { flex-direction: column; align-items: flex-start; }
}
</style>
