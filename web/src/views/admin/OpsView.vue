<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Plus, X } from 'lucide-vue-next'
import Modal from '@/components/Modal.vue'
import { api } from '@/api'
import type { PushCampaign } from '@/api/types'
import { confirmDialog, toast } from '@/composables/feedback'

type PushFilter = '全部' | '进行中' | '已结束'
const FILTERS: PushFilter[] = ['全部', '进行中', '已结束']

const PUSH_TARGETS = [
  { label: '金融事业部 / 理财团队', org: '金融事业部', team: '理财团队' },
  { label: '金融事业部 / 保险团队', org: '金融事业部', team: '保险团队' },
  { label: '零售业务部 / 门店团队', org: '零售业务部', team: '门店团队' },
  { label: '全体学员', org: '', team: '' },
]

const router = useRouter()
const loading = ref(true)
const pushes = ref<PushCampaign[]>([])
const filter = ref<PushFilter>('全部')

const inProgressCount = computed(() => pushes.value.filter((p) => p.status === '进行中').length)
const coveredTeams = computed(() => {
  const teams = new Set(pushes.value.map((p) => p.targetTeam).filter(Boolean))
  return teams.size
})
const totalReach = computed(() => pushes.value.reduce((sum, p) => sum + (p.reach || 0), 0))
const totalOpened = computed(() => pushes.value.reduce((sum, p) => sum + (p.opened || 0), 0))
const avgOpenRate = computed(() => (totalReach.value ? Math.round((totalOpened.value / totalReach.value) * 100) : 0))
const channelSummary = computed(() => {
  const set = new Set<string>()
  pushes.value.forEach((p) => (p.channels || []).forEach((c) => set.add(c)))
  if (set.has('站内') && set.has('企微')) return '站内 + 企微双通道'
  const text = Array.from(set).join(' + ')
  return text ? `${text}通道` : '站内通道'
})

const filtered = computed(() =>
  filter.value === '全部' ? pushes.value : pushes.value.filter((p) => p.status === filter.value)
)

function targetText(p: PushCampaign) {
  const parts = [p.targetOrg, p.targetTeam].filter(Boolean)
  return parts.length ? parts.join(' / ') : '全体学员'
}

async function load(manual = false) {
  loading.value = true
  try {
    pushes.value = await api.listPushes()
    if (manual) toast('推送列表已刷新', 'success')
  } catch (e: any) {
    toast(e?.message || '加载推送列表失败', 'error')
  } finally {
    loading.value = false
  }
}
onMounted(() => load())

/* ---------------- 新建推送（M18） ---------------- */
const createOpen = ref(false)
const submitting = ref(false)
const form = reactive({
  title: '',
  target: PUSH_TARGETS[0].label,
  channel: '站内 + 企微',
  schedule: '',
})

function openCreate() {
  // 与 M18 样张一致的默认示例值，可直接修改后发布
  form.title = '12月理财新品冲刺 · 每日一练'
  form.target = PUSH_TARGETS[0].label
  form.channel = '站内 + 企微'
  form.schedule = '每日 09:00'
  createOpen.value = true
}

async function submitPush() {
  if (submitting.value) return
  const title = form.title.trim()
  if (!title) {
    toast('请填写推送主题', 'info')
    return
  }
  const target = PUSH_TARGETS.find((t) => t.label === form.target) || PUSH_TARGETS[0]
  submitting.value = true
  try {
    await api.createPush({
      title,
      schedule: form.schedule.trim(),
      targetOrg: target.org,
      targetTeam: target.team,
      channels: form.channel.split(/\s*\+\s*/).filter(Boolean),
      status: '进行中',
    })
    toast('推送已发布，学员端将收到待办提醒', 'success')
    createOpen.value = false
    await load()
  } catch (e: any) {
    toast(e?.message || '发布推送失败', 'error')
  } finally {
    submitting.value = false
  }
}

/* ---------------- 查看推送详情 ---------------- */
const detailOpen = ref(false)
const activePush = ref<PushCampaign | null>(null)
const updating = ref(false)

function openDetail(p: PushCampaign) {
  activePush.value = p
  detailOpen.value = true
}

async function toggleStatus() {
  if (!activePush.value || updating.value) return
  const next = activePush.value.status === '进行中' ? '已结束' : '进行中'
  updating.value = true
  try {
    const updated = await api.updatePush(activePush.value.id, { status: next })
    activePush.value = updated
    toast(next === '已结束' ? '推送已结束' : '推送已重新开启', 'success')
    await load()
  } catch (e: any) {
    toast(e?.message || '更新推送状态失败', 'error')
  } finally {
    updating.value = false
  }
}

async function removePush() {
  if (!activePush.value || updating.value) return
  const current = activePush.value
  const ok = await confirmDialog({
    title: '删除推送',
    message: `确定删除「${current.title}」吗？删除后不可恢复。`,
    okText: '删除',
    danger: true,
  })
  if (!ok) return
  updating.value = true
  try {
    await api.deletePush(current.id)
    toast('推送已删除', 'success')
    detailOpen.value = false
    activePush.value = null
    await load()
  } catch (e: any) {
    toast(e?.message || '删除推送失败', 'error')
  } finally {
    updating.value = false
  }
}

const REMINDERS = [
  { key: 'deadline', tone: 'orange', label: '截止提醒', desc: '任务快到期还没练完的学员' },
  { key: 'rank', tone: 'amber', label: '榜单播报', desc: '每周一推送上周榜单到团队群' },
  { key: 'recall', tone: 'blue', label: '召回提醒', desc: '7 天未练习的学员自动提醒' },
]
</script>

<template>
  <div class="page-pad ops">
    <!-- 页头 -->
    <div class="page-head">
      <div>
        <h1 class="page-title">智能运营</h1>
        <p class="page-sub">把对练推到该练的人面前：批量推送、按时提醒、榜单播报，让练习变成一件有节奏的事。</p>
      </div>
      <div class="page-actions">
        <button class="btn btn-primary ops-create" @click="openCreate"><Plus :size="16" /> 新建推送</button>
      </div>
    </div>

    <!-- 三张统计卡 -->
    <div class="ops-kpis">
      <div class="ops-kpi">
        <div class="kpi-label">进行中的推送</div>
        <div class="kpi-num">{{ inProgressCount }}</div>
        <div class="kpi-sub">覆盖 {{ coveredTeams }} 个团队</div>
      </div>
      <div class="ops-kpi">
        <div class="kpi-label">累计触达</div>
        <div class="kpi-num">{{ totalReach }}<small>人次</small></div>
        <div class="kpi-sub">{{ channelSummary }}</div>
      </div>
      <div class="ops-kpi dark">
        <div class="kpi-label">平均打开率</div>
        <div class="kpi-num">{{ avgOpenRate }}<small>%</small></div>
        <div class="kpi-sub">点击推送后直接进入对练任务</div>
      </div>
    </div>

    <div class="ops-grid">
      <!-- 推送列表 -->
      <section class="ops-panel list-panel">
        <div class="panel-head">
          <h2 class="panel-title">推送列表</h2>
          <div class="fig-tabs">
            <button
              v-for="f in FILTERS"
              :key="f"
              class="fig-tab"
              :class="{ active: filter === f }"
              @click="filter = f"
            >
              {{ f }}
            </button>
          </div>
        </div>

        <div v-if="loading && !pushes.length" class="ops-state">正在加载推送列表…</div>
        <div v-else-if="!filtered.length" class="ops-empty">
          {{ filter === '全部' ? '还没有推送，点击右上角「新建推送」开始第一次推送。' : `暂无${filter}的推送` }}
        </div>
        <div v-else class="push-list">
          <div v-for="p in filtered" :key="p.id" class="push-row">
            <div class="push-main">
              <div class="push-title">{{ p.title }}</div>
              <div class="push-sub">{{ p.schedule || '—' }}</div>
            </div>
            <div class="push-target">
              <div class="target-main">{{ targetText(p) }}</div>
              <div class="target-sub">{{ p.channelText }}</div>
            </div>
            <div class="push-count">{{ p.reach }} 触达 · {{ p.opened }} 打开</div>
            <div class="push-status">
              <span class="status-chip" :class="p.status === '进行中' ? 'running' : 'ended'">{{ p.status }}</span>
            </div>
            <button class="push-view" @click="openDetail(p)">查看</button>
          </div>
        </div>
      </section>

      <!-- 右栏：运营提醒 + 推送之后去哪了 -->
      <aside class="ops-rail">
        <section class="ops-panel remind-panel">
          <div class="panel-head tight">
            <h2 class="panel-title">运营提醒</h2>
            <span class="panel-sub">按学员状态自动触发</span>
          </div>
          <div class="remind-list">
            <div v-for="r in REMINDERS" :key="r.key" class="remind-row">
              <i class="remind-dot" :class="r.tone"></i>
              <b>{{ r.label }}</b>
              <span>{{ r.desc }}</span>
            </div>
          </div>
        </section>

        <section class="ops-panel guide-panel">
          <h2 class="panel-title">推送之后去哪了？</h2>
          <p class="guide-text">
            学员在学员端首页与「大模型陪练」列表看到任务，点击推送可直接落到任务准备页开始对练。学员范围的自动推送在会话任务里配置。
          </p>
          <button class="guide-link" @click="router.push('/admin/tasks')">去配置会话任务 →</button>
        </section>
      </aside>
    </div>

    <!-- 新建学习推送（M18） -->
    <Modal v-model="createOpen" width="616px" :padding="'4px 26px 24px'">
      <template #header>
        <div class="push-modal-head">
          <div>
            <div class="pm-title">新建学习推送</div>
            <div class="pm-sub">把对练任务推到该练的人面前</div>
          </div>
          <button class="pm-close" @click="createOpen = false"><X :size="18" /></button>
        </div>
      </template>
      <div class="push-form">
        <label class="pf-field">
          <span class="pf-label req">推送主题</span>
          <input v-model="form.title" class="ipt" placeholder="例如：12月理财新品冲刺 · 每日一练" @keyup.enter="submitPush" />
        </label>
        <div class="pf-row">
          <label class="pf-field">
            <span class="pf-label">推送对象</span>
            <div class="sel-wrap">
              <select v-model="form.target" class="sel">
                <option v-for="t in PUSH_TARGETS" :key="t.label" :value="t.label">{{ t.label }}</option>
              </select>
              <span class="sel-arrow">▾</span>
            </div>
          </label>
          <label class="pf-field">
            <span class="pf-label">推送渠道</span>
            <div class="sel-wrap">
              <select v-model="form.channel" class="sel">
                <option value="站内 + 企微">站内 + 企微</option>
                <option value="站内">站内</option>
                <option value="企微">企微</option>
              </select>
              <span class="sel-arrow">▾</span>
            </div>
          </label>
        </div>
        <label class="pf-field">
          <span class="pf-label">推送时间</span>
          <input v-model="form.schedule" class="ipt" placeholder="例如：每日 09:00" @keyup.enter="submitPush" />
        </label>
        <div class="pf-tip">推送后，对象范围内的学员会在学员端收到待办提醒；新加入该范围的员工也会自动收到。</div>
      </div>
      <template #footer>
        <button class="btn btn-outline pm-btn" @click="createOpen = false">取消</button>
        <button class="btn btn-primary pm-btn" :disabled="submitting" @click="submitPush">
          {{ submitting ? '发布中…' : '发布推送' }}
        </button>
      </template>
    </Modal>

    <!-- 推送详情 -->
    <Modal v-model="detailOpen" width="560px" :padding="'4px 26px 22px'">
      <template #header>
        <div class="push-modal-head">
          <div>
            <div class="pm-title">推送详情</div>
            <div class="pm-sub">查看学习推送的触达与打开情况</div>
          </div>
          <button class="pm-close" @click="detailOpen = false"><X :size="18" /></button>
        </div>
      </template>
      <div v-if="activePush" class="detail-body">
        <div class="detail-head">
          <div class="detail-title">{{ activePush.title }}</div>
          <span class="status-chip" :class="activePush.status === '进行中' ? 'running' : 'ended'">{{ activePush.status }}</span>
        </div>
        <div class="detail-grid">
          <div class="dg-item"><span>推送对象</span><b>{{ targetText(activePush) }}</b></div>
          <div class="dg-item"><span>推送渠道</span><b>{{ activePush.channelText }}</b></div>
          <div class="dg-item"><span>推送时间</span><b>{{ activePush.schedule || '—' }}</b></div>
          <div class="dg-item"><span>触达 / 打开</span><b>{{ activePush.reach }} 触达 · {{ activePush.opened }} 打开（{{ activePush.openRate }}%）</b></div>
          <div class="dg-item"><span>创建时间</span><b>{{ activePush.createdAt || '—' }}</b></div>
          <div class="dg-item"><span>最近更新</span><b>{{ activePush.updatedAt || '—' }}</b></div>
        </div>
        <p v-if="activePush.content" class="detail-content">{{ activePush.content }}</p>
        <div class="detail-tip">点击推送的学员会直接进入对练任务准备页；学员端首页与「大模型陪练」列表会展示该任务。</div>
      </div>
      <template #footer>
        <button v-if="activePush" class="btn btn-danger pm-btn" :disabled="updating" @click="removePush">删除推送</button>
        <span class="foot-spacer"></span>
        <button v-if="activePush" class="btn btn-outline pm-btn" :disabled="updating" @click="toggleStatus">
          {{ activePush.status === '进行中' ? '结束推送' : '重新开启' }}
        </button>
        <button class="btn btn-primary pm-btn" @click="detailOpen = false">关闭</button>
      </template>
    </Modal>
  </div>
</template>

<style scoped>
.ops { display: flex; flex-direction: column; }
.ops-create { padding: 0 18px; }

.ops-kpis { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 16px; margin-bottom: 18px; }
.ops-kpi {
  min-height: 112px;
  padding: 18px 24px 16px;
  border-radius: 16px;
  background: var(--surface);
  border: 1px solid var(--line);
  display: flex;
  flex-direction: column;
  justify-content: center;
}
.ops-kpi.dark { background: #16181c; border-color: #16181c; }
.kpi-label { font-size: 12.5px; color: var(--muted); }
.ops-kpi.dark .kpi-label { color: #a9acb3; }
.kpi-num {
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
.ops-kpi.dark .kpi-num { color: #f4f1ea; }
.kpi-num small { font-family: var(--font); font-size: 12px; font-weight: 500; color: var(--muted); }
.ops-kpi.dark .kpi-num small { color: #a9acb3; }
.kpi-sub { margin-top: 8px; font-size: 11.5px; color: var(--muted); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.ops-kpi.dark .kpi-sub { color: #a9acb3; }

.ops-grid { display: grid; grid-template-columns: minmax(0, 1fr) 390px; gap: 14px; align-items: start; }
.ops-rail { display: flex; flex-direction: column; gap: 16px; }
.ops-panel { background: var(--surface); border: 1px solid var(--line); border-radius: 16px; padding: 20px 24px; }
.panel-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 8px; }
.panel-head.tight { justify-content: flex-start; align-items: baseline; gap: 12px; margin-bottom: 16px; }
.panel-title { font-size: 15px; font-weight: 700; color: var(--ink); }
.panel-sub { font-size: 11.5px; color: var(--light); }
.fig-tabs { background: #efeae0; }

.list-panel { padding-bottom: 10px; }
.ops-state { padding: 44px 0; text-align: center; font-size: 13px; color: var(--light); }
.ops-empty { padding: 40px 0; text-align: center; font-size: 12.5px; color: var(--light); }
.push-list { display: flex; flex-direction: column; }
.push-row {
  display: grid;
  grid-template-columns: minmax(0, 1.6fr) minmax(0, 1.05fr) minmax(0, 0.95fr) auto 40px;
  align-items: center;
  gap: 14px;
  padding: 17px 0;
  border-top: 1px solid var(--line-2);
}
.push-main, .push-target { min-width: 0; }
.push-title { font-size: 13.5px; font-weight: 700; color: var(--ink); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.push-sub { margin-top: 4px; font-size: 11.5px; color: var(--light); }
.target-main { font-size: 12.5px; color: var(--ink-2); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.target-sub { margin-top: 4px; font-size: 11.5px; color: var(--light); }
.push-count { font-size: 12.5px; color: var(--ink-2); white-space: nowrap; }
.status-chip {
  display: inline-flex;
  align-items: center;
  padding: 3px 10px;
  border-radius: 11px;
  font-size: 11.5px;
  font-weight: 700;
  white-space: nowrap;
}
.status-chip.running { background: var(--green-soft); color: var(--green); }
.status-chip.ended { background: #efeae0; color: var(--muted); }
.push-view { font-size: 12.5px; font-weight: 700; color: var(--blue); text-align: right; white-space: nowrap; }
.push-view:hover { color: var(--blue-deep); }

.remind-panel { padding: 20px 24px 22px; }
.remind-list { display: flex; flex-direction: column; gap: 16px; }
.remind-row { display: flex; align-items: center; gap: 4px; font-size: 12.5px; }
.remind-dot { width: 6px; height: 6px; border-radius: 50%; flex: none; margin-right: 8px; }
.remind-dot.orange { background: #de5327; }
.remind-dot.amber { background: var(--amber); }
.remind-dot.blue { background: var(--blue); }
.remind-row b { font-size: 12.5px; font-weight: 700; color: var(--ink); width: 72px; flex: none; }
.remind-row span { font-size: 12px; color: var(--muted); line-height: 1.6; }

.guide-panel { padding: 20px 24px 24px; }
.guide-text { margin: 12px 0 10px; font-size: 12.5px; color: var(--muted); line-height: 1.85; }
.guide-link { font-size: 12.5px; font-weight: 700; color: var(--blue); }
.guide-link:hover { color: var(--blue-deep); }

.push-modal-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; padding: 22px 26px 12px; }
.pm-title { font-size: 22px; font-weight: 700; color: var(--ink); line-height: 1.3; }
.pm-sub { margin-top: 4px; font-size: 12.5px; color: var(--muted); }
.pm-close {
  width: 30px;
  height: 30px;
  border-radius: 9px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: var(--light);
  flex: none;
}
.pm-close:hover { background: #efeae0; color: var(--ink); }
.push-form { display: flex; flex-direction: column; gap: 14px; padding-top: 4px; }
.pf-field { display: flex; flex-direction: column; gap: 7px; min-width: 0; }
.pf-label { font-size: 12.5px; font-weight: 700; color: var(--ink-2); }
.pf-label.req::before { content: "* "; color: #de5327; }
.pf-row { display: grid; grid-template-columns: 1fr 1fr; gap: 18px; }
.pf-tip {
  margin-top: 2px;
  padding: 13px 16px;
  border-radius: 10px;
  background: var(--blue-soft);
  color: var(--blue-deep);
  font-size: 12px;
  line-height: 1.7;
}
.pm-btn { height: 38px; min-width: 76px; padding: 0 18px; font-size: 13px; }

.detail-body { display: flex; flex-direction: column; gap: 14px; padding-top: 4px; }
.detail-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.detail-title { font-size: 16px; font-weight: 700; color: var(--ink); }
.detail-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.dg-item { display: flex; flex-direction: column; gap: 4px; padding: 10px 12px; border: 1px solid var(--line-2); border-radius: 10px; background: var(--surface-2); }
.dg-item span { font-size: 11.5px; color: var(--light); }
.dg-item b { font-size: 12.5px; color: var(--ink); font-weight: 600; word-break: break-all; }
.detail-content { font-size: 12.5px; color: var(--muted); line-height: 1.75; }
.detail-tip { padding: 11px 14px; border-radius: 10px; background: var(--blue-soft); color: var(--blue-deep); font-size: 12px; line-height: 1.7; }
.foot-spacer { flex: 1; }

@media (max-width: 1180px) {
  .ops-grid { grid-template-columns: 1fr; }
  .ops-rail { display: grid; grid-template-columns: 1fr 1fr; align-items: start; }
}
@media (max-width: 900px) {
  .ops-kpis { grid-template-columns: 1fr; }
  .ops-rail { grid-template-columns: 1fr; }
  .push-row { grid-template-columns: minmax(0, 1fr) auto auto; row-gap: 8px; }
  .push-target { grid-column: 1 / -1; }
  .push-count { grid-column: 1 / 2; }
  .pf-row { grid-template-columns: 1fr; }
  .detail-grid { grid-template-columns: 1fr; }
}
</style>
