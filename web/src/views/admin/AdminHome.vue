<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { Settings2 } from 'lucide-vue-next'
import Modal from '@/components/Modal.vue'
import { api } from '@/api'
import type { DashboardData, ComplianceLogItem } from '@/api/types'
import { authState } from '@/stores/auth'
import { toast } from '@/composables/feedback'
import { agentBadge, fmtDateTime, fmtPercentChange, modeLabel, statusClass } from '@/utils/display'

const router = useRouter()

type RangeKey = 'week' | 'month'
const ranges: { key: RangeKey; label: string }[] = [
  { key: 'week', label: '本周' },
  { key: 'month', label: '本月' },
]
const range = ref<RangeKey>('week')
const loading = ref(true)
const data = ref<DashboardData | null>(null)
const complianceWords = ref<string[]>([])
const complianceLogs = ref<ComplianceLogItem[]>([])

const userName = computed(() => authState.user?.username || authState.user?.name || 'admin')
const greeting = computed(() => {
  const h = new Date().getHours()
  const word = h < 6 ? '夜深了' : h < 12 ? '上午好' : h < 14 ? '中午好' : h < 18 ? '下午好' : '晚上好'
  return `${word}，${userName.value}。`
})

/* 顶部指标：总用户数 / 活跃用户数 / 学习总时长 / 培训场次 */
const metrics = computed(() => {
  const d = data.value
  if (!d) return []
  const c = d.compare || { users: null, active: null, hours: null, training: null }
  return [
    { key: 'users', label: '总用户数', value: d.totalUsers, unit: '人', sub: `较上${range.value === 'week' ? '周' : '月'} ${fmtPercentChange(c.users)} · 新增 ${d.newUsers}`, dark: true },
    { key: 'active', label: '活跃用户数', value: d.activeUsers, unit: '人', sub: `活跃率 ${d.activeRate}% · 较上${range.value === 'week' ? '周' : '月'} ${fmtPercentChange(c.active)}`, dark: false },
    { key: 'hours', label: '学习总时长', value: d.totalLearningHours, unit: '小时', sub: `人均在线 ${d.avgOnlineTime} 分钟`, dark: false },
    { key: 'training', label: '培训场次', value: d.trainingSessions, unit: '场', sub: `考试人次 ${d.examCount}`, dark: false },
  ]
})

/* 任务看板：按本周 / 本月过滤 */
const boardTasks = computed(() => {
  const list = data.value?.tasks || []
  const now = Date.now()
  const span = (range.value === 'week' ? 7 : 30) * 24 * 3600 * 1000
  const inRange = list.filter((t) => {
    const ts = Date.parse((t.updatedAt || t.createdAt || '').replace(' ', 'T'))
    return Number.isFinite(ts) ? now - ts <= span : true
  })
  return (inRange.length ? inRange : list).slice(0, 4)
})

const scriptMap = computed(() => {
  const m: Record<number, any> = {}
  for (const s of data.value?.scripts || []) m[s.id] = s
  return m
})

function taskInitial(t: any) {
  const s = scriptMap.value[t.scriptId]
  const badge = agentBadge(s?.agentKey, s?.agentCategory, s?.name || t.name)
  return badge
}
const toneClass: Record<string, string> = { blue: 'blue', green: 'green', orange: 'orange', purple: 'purple', red: 'red' }

/* 副标题统计 */
const activeTaskCount = computed(() => (data.value?.tasks || []).filter((t) => t.status === '进行中').length)
const blockedCount = computed(() => complianceLogs.value.filter((l) => l.source === 'student' && l.action === 'blocked').length)
const aiFlagCount = computed(() => complianceLogs.value.filter((l) => l.source === 'ai').length)
const summary = computed(() => {
  const d = data.value
  if (!d) return '正在加载今日教学概况…'
  const pending = complianceLogs.value.length
  return `今天有 ${activeTaskCount.value} 个陪练任务进行中，${d.activeUsers} 位学员在线学习，合规侧有 ${pending} 条命中记录待查看。`
})

/* 资源总览 */
const resourcePrimary = computed(() => {
  const list = (data.value?.resourceDetail || []).filter((r) => typeof r.value === 'number')
  if (!list.length) return { label: '资源总数', value: data.value?.resourceTotal || 0 }
  return [...list].sort((a, b) => (b.value as number) - (a.value as number))[0] as { label: string; value: number }
})
const resourceRest = computed(() => {
  const list = (data.value?.resourceDetail || []).filter((r) => r.label !== resourcePrimary.value.label)
  return list.map((r) => `${r.label} ${typeof r.value === 'number' ? r.value : 0}`)
})
const donutStyle = computed(() => {
  const total = Math.max(1, data.value?.resourceTotal || 0)
  const pct = Math.min(100, Math.round((Number(resourcePrimary.value.value) / total) * 100))
  return { background: `conic-gradient(#1657e9 0 ${pct * 3.6}deg, #eae5d9 ${pct * 3.6}deg 360deg)` }
})

/* 任务总览 */
const statusColumns = ['进行中', '未开始', '已结束', '已暂停']
const statusCounts = computed(() => {
  const m: Record<string, number> = { 进行中: 0, 未开始: 0, 已结束: 0, 已暂停: 0 }
  for (const s of data.value?.taskOverview || []) {
    const key = s.status.replace(/\(\d+\)$/, '')
    if (key in m) m[key] = s.value
  }
  return m
})
const taskTotal = computed(() => data.value?.taskTotal || 0)
const taskBar = computed(() => {
  if (!taskTotal.value) return 0
  return Math.min(100, Math.round((statusCounts.value['进行中'] / taskTotal.value) * 100))
})

/* 常用功能 */
const ALL_COMMON = [
  { key: 'profile', label: '学员画像', desc: '看每位学员的训练档案', tone: 'orange', to: '/admin/data?tab=profile' },
  { key: 'script', label: '新建剧本', desc: '搭一套可复用的剧本', tone: 'blue', to: '/admin/scripts?new=1' },
  { key: 'upload', label: '上传资料', desc: '产品资料与话术文档', tone: 'green', to: '/admin/kb/docs?upload=1' },
  { key: 'compliance', label: '合规词库', desc: `${complianceWords.value.length || 0} 条红线词与命中记录`, tone: 'amber', to: '/admin/compliance' },
]
const commonVisible = ref<string[]>(['profile', 'script', 'upload', 'compliance'])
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
const rankTaskId = ref<number | 'all'>('all')
const rankRows = computed(() => data.value?.ranking?.llm || [])
const rankOptions = computed(() => rankRows.value.map((r) => ({ id: r.taskId, name: r.taskName })))
const rankFiltered = computed(() => {
  const rows = rankRows.value
  if (rankTaskId.value === 'all') return rows
  return rows.filter((r) => r.taskId === rankTaskId.value)
})
const rankTop = computed(() => {
  const rows = rankFiltered.value
  if (!rows.length) return null
  return [...rows].sort((a, b) => b.topScore - a.topScore)[0]
})
const rankMost = computed(() => {
  const rows = rankFiltered.value
  if (!rows.length) return null
  return [...rows].sort((a, b) => b.mostPractice - a.mostPractice)[0]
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

async function loadCompliance() {
  try {
    const [w, logs] = await Promise.all([api.listComplianceWords(), api.listComplianceLogs(100)])
    complianceWords.value = w.words || []
    complianceLogs.value = logs || []
  } catch (e) {
    /* ignore */
  }
}

watch(range, load)
onMounted(() => {
  try {
    const saved = JSON.parse(localStorage.getItem('admin_common_fns') || 'null')
    if (Array.isArray(saved) && saved.length) commonVisible.value = saved.filter((k) => ['profile', 'script', 'upload', 'compliance'].includes(k))
  } catch (e) {
    /* ignore */
  }
  load()
  loadCompliance()
})
</script>

<template>
  <div class="page-pad home">
    <!-- 页头 -->
    <div class="hero-head">
      <div>
        <h1 class="hero-title">{{ greeting }}</h1>
        <p class="hero-sub">{{ summary }}</p>
      </div>
      <div class="hero-actions">
        <button class="btn btn-outline" @click="router.push('/admin/data')">查看数据中心</button>
        <button class="btn btn-primary" @click="router.push('/admin/tasks/new')">＋ 新建会话任务</button>
      </div>
    </div>

    <!-- 四项指标 -->
    <div class="kpi-grid">
      <template v-if="loading && !data">
        <div v-for="i in 4" :key="i" class="kpi-card">
          <div class="sk sk-line" style="width: 42%"></div>
          <div class="sk sk-num"></div>
          <div class="sk sk-line" style="width: 62%"></div>
        </div>
      </template>
      <template v-else>
        <div v-for="m in metrics" :key="m.key" class="kpi-card" :class="{ dark: m.dark }">
          <div class="kpi-label">{{ m.label }}</div>
          <div class="kpi-num">{{ m.value }}<small>{{ m.unit }}</small></div>
          <div class="kpi-sub">{{ m.sub }}</div>
        </div>
      </template>
    </div>

    <div class="home-grid">
      <div class="home-main">
        <!-- 任务看板 -->
        <section class="panel board">
          <div class="panel-head">
            <div class="ph-left">
              <h2 class="panel-title">任务看板</h2>
              <span class="panel-sub">进行中的陪练任务与学员完成情况</span>
            </div>
            <div class="ph-right">
              <div class="fig-tabs">
                <button v-for="r in ranges" :key="r.key" class="fig-tab" :class="{ active: range === r.key }" @click="range = r.key">
                  {{ r.label }}
                </button>
              </div>
              <button class="link" @click="router.push('/admin/tasks')">全部任务 →</button>
            </div>
          </div>
          <div class="board-list">
            <div v-for="t in boardTasks" :key="t.id" class="board-row">
              <div class="task-avatar" :class="toneClass[taskInitial(t).tone]">{{ taskInitial(t).char }}</div>
              <div class="task-main">
                <div class="task-name">{{ t.name }}</div>
                <div class="task-desc">{{ modeLabel(t.mode) }} · {{ t.desc || 'AI 扮演真实客户' }}</div>
              </div>
              <div class="task-meta">
                <span class="tag blue">{{ modeLabel(t.mode) }}</span>
                <span class="tag" :class="statusClass(t.status)"><i class="dot"></i>{{ t.status }}</span>
                <span class="task-people">{{ t.practicedCount || 0 }} 人练过</span>
                <span class="task-time">{{ fmtDateTime(t.updatedAt).slice(5) }}</span>
                <button class="link" @click="router.push(`/admin/tasks/${t.id}/edit`)">去编辑 →</button>
              </div>
            </div>
            <div v-if="!boardTasks.length && !loading" class="empty">
              <p>暂无陪练任务，点击右上角新建会话任务</p>
            </div>
          </div>
        </section>

        <!-- 资源总览 + 任务总览 -->
        <div class="bottom-two">
          <section class="panel mini">
            <div class="panel-head">
              <h2 class="panel-title">资源总览</h2>
              <button class="link plain" @click="router.push('/admin/kb/docs')">管理资源</button>
            </div>
            <div v-if="data" class="res-body">
              <div class="donut" :style="donutStyle"><i>{{ data.resourceTotal }}</i></div>
              <div class="res-info">
                <div class="res-primary">{{ resourcePrimary.label }} <b>{{ resourcePrimary.value }}</b></div>
                <div v-for="(line, idx) in resourceRest.slice(0, 2)" :key="idx" class="res-line">{{ line }}</div>
              </div>
            </div>
          </section>

          <section class="panel mini">
            <div class="panel-head">
              <h2 class="panel-title">任务总览</h2>
              <button class="link plain" @click="router.push('/admin/tasks')">全部任务</button>
            </div>
            <div v-if="data" class="ov-body">
              <div class="ov-cols">
                <div v-for="s in statusColumns" :key="s" class="ov-col">
                  <span>{{ s }}</span>
                  <b>{{ statusCounts[s] }}</b>
                </div>
              </div>
              <div class="ov-bar"><i :style="{ width: taskBar + '%' }"></i></div>
            </div>
          </section>
        </div>
      </div>

      <!-- 右栏 -->
      <aside class="home-rail">
        <section class="panel rail-card">
          <div class="panel-head">
            <h2 class="panel-title">常用功能</h2>
            <button class="icon-btn" title="自定义常用功能" @click="openCommonModal"><Settings2 :size="15" /></button>
          </div>
          <div class="common-list">
            <button v-for="c in commonItems" :key="c.key" class="common-row" @click="router.push(c.to)">
              <i class="common-dot" :class="c.tone"></i>
              <b>{{ c.label }}</b>
              <small>{{ c.desc }}</small>
              <em>›</em>
            </button>
          </div>
        </section>

        <section class="panel rail-card">
          <div class="panel-head">
            <h2 class="panel-title">机构 &amp; 部门排行</h2>
            <select v-model="rankTaskId" class="rank-sel">
              <option value="all">大模型对练</option>
              <option v-for="o in rankOptions" :key="o.id" :value="o.id">{{ o.name }}</option>
            </select>
          </div>
          <div v-if="rankTop && rankMost" class="rank-list">
            <div class="rank-row">
              <span class="rank-badge top">1</span>
              <div class="rank-main">
                <b>最高得分 {{ rankTop.group }}</b>
                <small>{{ rankTop.taskName }}</small>
              </div>
              <div class="rank-val">{{ rankTop.topScore }}<small>分</small></div>
            </div>
            <div class="rank-row">
              <span class="rank-badge">2</span>
              <div class="rank-main">
                <b>最多练习 {{ rankMost.group }}</b>
                <small>{{ rankMost.taskName }}</small>
              </div>
              <div class="rank-val">{{ rankMost.mostPractice }}<small>次</small></div>
            </div>
          </div>
          <div v-else class="empty" style="padding: 16px 0">暂无大模型对练练习数据</div>
        </section>

        <section class="panel rail-card">
          <div class="panel-head">
            <h2 class="panel-title">合规速览</h2>
            <span class="warn-chip">今日需关注</span>
          </div>
          <div class="compliance-stats">
            <div class="cs-col">
              <span>红线词</span>
              <b>{{ complianceWords.length }}</b>
            </div>
            <div class="cs-col">
              <span>学员拦截</span>
              <b class="red">{{ blockedCount }}</b>
            </div>
            <div class="cs-col">
              <span>输出标记</span>
              <b class="amber">{{ aiFlagCount }}</b>
            </div>
          </div>
          <button class="compliance-btn" @click="router.push('/admin/compliance')">查看合规与审计 →</button>
        </section>
      </aside>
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
.home { display: flex; flex-direction: column; }
.hero-head { display: flex; align-items: flex-end; justify-content: space-between; gap: 16px; margin-bottom: 24px; }
.hero-title { font-size: 30px; font-weight: 700; line-height: 1.3; color: #16181c; letter-spacing: 0.2px; }
.hero-sub { margin-top: 8px; font-size: 13.5px; color: #77736a; }
.hero-actions { display: flex; align-items: center; gap: 10px; flex: none; }

.kpi-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 16px; margin-bottom: 20px; }
.kpi-card {
  min-height: 116px;
  padding: 18px 22px 16px;
  border-radius: 16px;
  background: #fffdf9;
  border: 1px solid #e1dbcb;
  display: flex;
  flex-direction: column;
  justify-content: center;
}
.kpi-card.dark { background: #16181c; border-color: #16181c; }
.kpi-label { font-size: 12.5px; color: #77736a; }
.kpi-card.dark .kpi-label { color: #a9acb3; }
.kpi-num {
  margin-top: 4px;
  font-family: var(--font-serif);
  font-size: 32px;
  font-weight: 400;
  line-height: 1.2;
  color: #16181c;
  display: flex;
  align-items: baseline;
  gap: 6px;
}
.kpi-card.dark .kpi-num { color: #f4f1ea; }
.kpi-num small { font-family: var(--font); font-size: 12px; font-weight: 500; color: #77736a; }
.kpi-card.dark .kpi-num small { color: #a9acb3; }
.kpi-sub { margin-top: 8px; font-size: 11.5px; color: #77736a; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.kpi-card.dark .kpi-sub { color: #a9acb3; }

.sk { border-radius: 6px; background: linear-gradient(90deg, #efeae0 25%, #faf8f3 37%, #efeae0 63%); background-size: 400% 100%; animation: sk 1.2s ease infinite; }
.sk-line { height: 11px; }
.sk-num { height: 28px; width: 52%; margin: 10px 0 10px; }
@keyframes sk { 0% { background-position: 100% 0; } 100% { background-position: 0 0; } }

.home-grid { display: grid; grid-template-columns: minmax(0, 1fr) 368px; gap: 32px; align-items: start; }
.home-main { display: flex; flex-direction: column; gap: 18px; min-width: 0; }
.home-rail { display: flex; flex-direction: column; gap: 18px; }
.panel { background: #fffdf9; border: 1px solid #e1dbcb; border-radius: 16px; padding: 20px 22px; }
.board { padding: 20px 22px 8px; }
.panel-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 14px; }
.ph-left { display: flex; align-items: baseline; gap: 10px; min-width: 0; }
.ph-right { display: flex; align-items: center; gap: 16px; flex: none; }
.panel-title { font-size: 15px; font-weight: 700; color: #16181c; }
.panel-sub { font-size: 12px; color: #9b978d; }
.board-list { display: flex; flex-direction: column; }
.board-row {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 16px 0;
  border-top: 1px solid #eae5d9;
}
.task-avatar {
  width: 38px;
  height: 38px;
  border-radius: 11px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-serif);
  font-size: 17px;
  font-weight: 700;
  flex: none;
  background: #e9efff;
  color: #0f42bc;
}
.task-avatar.green { background: #e1f2ed; color: #0e8a76; }
.task-avatar.orange { background: #faefd9; color: #b97413; }
.task-avatar.purple { background: #efeafe; color: #6b4fd8; }
.task-avatar.red { background: #fdecea; color: #c0392b; }
.task-main { flex: 1; min-width: 120px; }
.task-name { font-size: 14px; font-weight: 700; color: #16181c; }
.task-desc { margin-top: 3px; font-size: 11.5px; color: #9b978d; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 250px; }
.task-meta { display: flex; align-items: center; gap: 10px; flex: none; }
.task-meta .dot { width: 5px; height: 5px; border-radius: 50%; background: currentColor; display: inline-block; }
.task-people { font-size: 12px; color: #77736a; white-space: nowrap; }
.task-time { font-size: 11px; color: #9b978d; white-space: nowrap; }

.bottom-two { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
.mini { padding: 18px 22px; }
.res-body { display: flex; align-items: center; gap: 24px; }
.donut {
  width: 70px;
  height: 70px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  flex: none;
  position: relative;
}
.donut i {
  width: 46px;
  height: 46px;
  border-radius: 50%;
  background: #fffdf9;
  display: flex;
  align-items: center;
  justify-content: center;
  font-style: normal;
  font-family: var(--font-serif);
  font-size: 20px;
  color: #16181c;
}
.res-info { display: flex; flex-direction: column; gap: 4px; }
.res-primary { font-size: 12.5px; font-weight: 700; color: #16181c; display: flex; align-items: baseline; gap: 10px; }
.res-primary b { font-weight: 700; }
.res-line { font-size: 11.5px; color: #9b978d; }
.ov-cols { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; }
.ov-col { display: flex; flex-direction: column; gap: 2px; }
.ov-col span { font-size: 11.5px; color: #77736a; }
.ov-col b { font-family: var(--font-serif); font-size: 22px; font-weight: 400; color: #16181c; line-height: 1.3; }
.ov-bar { margin-top: 12px; height: 7px; border-radius: 4px; background: #eae5d9; overflow: hidden; }
.ov-bar i { display: block; height: 100%; border-radius: 4px; background: #1657e9; transition: width 0.3s; }

.rail-card { padding: 18px 22px; }
.common-list { display: flex; flex-direction: column; gap: 6px; }
.common-row {
  display: flex;
  align-items: center;
  gap: 10px;
  height: 42px;
  padding: 0 2px;
  text-align: left;
  border-radius: 8px;
}
.common-row:hover b { color: #1657e9; }
.common-dot { width: 6px; height: 6px; border-radius: 50%; flex: none; background: #1657e9; }
.common-dot.orange { background: #de5327; }
.common-dot.blue { background: #1657e9; }
.common-dot.green { background: #0e8a76; }
.common-dot.amber { background: #b97413; }
.common-row b { font-size: 13px; font-weight: 700; color: #16181c; white-space: nowrap; }
.common-row small { flex: 1; font-size: 11.5px; color: #9b978d; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.common-row em { font-style: normal; font-size: 15px; font-weight: 700; color: #9b978d; }

.rank-sel {
  border: none;
  background: transparent;
  font-size: 11.5px;
  color: #9b978d;
  outline: none;
  cursor: pointer;
  max-width: 120px;
  text-align: right;
}
.rank-list { display: flex; flex-direction: column; }
.rank-row { display: flex; align-items: center; gap: 12px; padding: 12px 0; border-top: 1px solid #eae5d9; }
.rank-row:first-child { border-top: none; padding-top: 4px; }
.rank-badge {
  width: 34px;
  height: 34px;
  border-radius: 50%;
  background: #eae5d9;
  color: #2b2f36;
  font-family: var(--font-serif);
  font-size: 15px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: none;
}
.rank-badge.top { background: #de5327; color: #fff; }
.rank-main { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.rank-main b { font-size: 13.5px; font-weight: 700; color: #16181c; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.rank-main small { font-size: 11.5px; color: #9b978d; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.rank-val { font-family: var(--font-serif); font-size: 26px; color: #16181c; flex: none; display: flex; align-items: baseline; gap: 3px; }
.rank-val small { font-family: var(--font); font-size: 11.5px; font-weight: 700; color: #77736a; }

.warn-chip { padding: 3px 11px; border-radius: 11px; background: #faefd9; color: #b97413; font-size: 11px; font-weight: 700; }
.compliance-stats {
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  padding: 12px 0 14px;
  border-top: 1px solid #eae5d9;
  border-bottom: 1px solid #eae5d9;
}
.cs-col { display: flex; flex-direction: column; gap: 2px; padding-left: 2px; border-left: 1px solid #eae5d9; }
.cs-col:first-child { border-left: none; padding-left: 0; }
.cs-col:nth-child(2) { padding-left: 12px; }
.cs-col:nth-child(3) { padding-left: 12px; }
.cs-col span { font-size: 11.5px; color: #77736a; }
.cs-col b { font-family: var(--font-serif); font-size: 28px; font-weight: 400; color: #16181c; line-height: 1.3; }
.cs-col b.red { color: #c0392b; }
.cs-col b.amber { color: #b97413; }
.compliance-btn {
  margin-top: 14px;
  width: 100%;
  height: 34px;
  border-radius: 9px;
  background: #eae5d9;
  color: #2b2f36;
  font-size: 12px;
  font-weight: 700;
}
.compliance-btn:hover { background: #e0d9c9; }

.common-pick { display: flex; flex-direction: column; gap: 8px; }
.common-pick-item { display: flex; align-items: flex-start; gap: 10px; padding: 10px 12px; border: 1px solid #eae5d9; border-radius: 10px; cursor: pointer; }
.common-pick-item input { margin-top: 3px; accent-color: #1657e9; }
.common-pick-item span { display: flex; flex-direction: column; gap: 2px; }
.common-pick-item b { font-size: 13px; color: #16181c; }
.common-pick-item small { font-size: 11.5px; color: #9b978d; }

@media (max-width: 1280px) {
  .home-grid { grid-template-columns: minmax(0, 1fr) 320px; gap: 20px; }
}
@media (max-width: 1120px) {
  .kpi-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); }
  .home-grid { grid-template-columns: 1fr; }
  .home-rail { display: grid; grid-template-columns: 1fr 1fr; align-items: start; }
  .home-rail .rail-card:last-child { grid-column: 1 / -1; }
}
@media (max-width: 820px) {
  .hero-head { flex-direction: column; align-items: flex-start; }
  .bottom-two { grid-template-columns: 1fr; }
  .board-row { flex-wrap: wrap; }
  .task-meta { flex-wrap: wrap; }
  .home-rail { grid-template-columns: 1fr; }
  .home-rail .rail-card:last-child { grid-column: auto; }
}
</style>
