<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  ChevronDown,
  Info,
  PenLine,
  Phone,
  Star,
  UserRound,
} from 'lucide-vue-next'
import FocusTopBar from './components/FocusTopBar.vue'
import TrainingInfoModal from '@/components/TrainingInfoModal.vue'
import UserAvatar from '@/components/UserAvatar.vue'
import ScoreGauge from '@/components/ScoreGauge.vue'
import RadarChart from '@/components/RadarChart.vue'
import AiBall from '@/components/AiBall.vue'
import Modal from '@/components/Modal.vue'
import { api } from '@/api'
import type { Evaluation } from '@/api/types'
import { toast } from '@/composables/feedback'

const route = useRoute()
const router = useRouter()
const sessionId = String(route.params.sessionId)

const detail = ref<any>(null)
const evaluation = ref<Evaluation | null>(null)
const loading = ref(true)
const errorText = ref('')
const queryTab = String(route.query.tab || '')
const activeTab = ref<'utterance' | 'overall' | 'radar'>(
  queryTab === 'utterance' || queryTab === 'overall' || queryTab === 'radar' ? queryTab : 'utterance'
)
const expanded = ref(false)
const selectedRoleId = ref<number | 'random' | null>(null)
const starting = ref(false)
const feedbackOpen = ref(false)
const trainingOpen = ref(false)
const roleDetail = ref<any | null>(null)
const roleDetailOpen = ref(false)
const rating = ref(5)
const comment = ref('')
const submitting = ref(false)
let pollTimer: number | undefined

const task = computed(() => detail.value?.task || null)
const script = computed(() => detail.value?.script || null)
const roles = computed<any[]>(() => detail.value?.roles || [])
const progress = computed(() => detail.value?.progress || { completedTimes: 0, requiredTimes: 10, requirementStatus: '待完成' })
const passed = computed(() => evaluation.value?.passResult === 'passed')
const passedReq = computed(() => progress.value.requirementStatus === '已通过')
const nodeEvals = computed(() => evaluation.value?.nodeEvals || [])
const visibleNodeEvals = computed(() => (expanded.value ? nodeEvals.value : nodeEvals.value.slice(0, 3)))
const canExpand = computed(() => nodeEvals.value.length > 3)
const radarLabels = computed(() => (evaluation.value?.radar || []).map((r) => r.dim))
const radarValues = computed(() => (evaluation.value?.radar || []).map((r) => r.score))
const currentRoleId = computed(() => {
  if (selectedRoleId.value === 'random') return null
  return selectedRoleId.value
})

const tabs = [
  { key: 'overall', label: '对话总评' },
  { key: 'utterance', label: '话术评价' },
  { key: 'radar', label: '能力雷达' },
] as const

onMounted(async () => {
  try {
    const res = await api.getSession(sessionId)
    detail.value = res
    selectedRoleId.value = res.role.id
    if (!queryTab) {
      try {
        const raw = sessionStorage.getItem('report_tab')
        if (raw === 'utterance' || raw === 'overall' || raw === 'radar') activeTab.value = raw
      } catch (e) {
        /* ignore */
      }
    }
    await fetchEvaluation()
  } catch (e: any) {
    errorText.value = e.message || '报告加载失败'
    toast(errorText.value, 'error')
    loading.value = false
  }
})

onUnmounted(() => {
  if (pollTimer) window.clearTimeout(pollTimer)
})

async function fetchEvaluation() {
  try {
    const res = await api.getEvaluation(sessionId)
    if (res.status === 'done' && res.evaluation) {
      evaluation.value = res.evaluation
      if (detail.value) {
        detail.value.progress = {
          completedTimes: res.evaluation.completedTimes,
          requiredTimes: res.evaluation.requiredTimes,
          requirementStatus: res.evaluation.requirementStatus,
        }
      }
      loading.value = false
    } else {
      loading.value = true
      pollTimer = window.setTimeout(fetchEvaluation, 700)
    }
  } catch (e: any) {
    loading.value = false
    errorText.value = e.message || '评价报告生成失败'
  }
}

watch(activeTab, (tab) => {
  try {
    sessionStorage.setItem('report_tab', tab)
  } catch (e) {
    /* ignore */
  }
  if (route.query.tab !== tab) {
    router.replace({ path: route.path, query: { ...route.query, tab } })
  }
})

function pickRandom() {
  selectedRoleId.value = 'random'
}
function pickRole(r: any) {
  selectedRoleId.value = r.id
}
function detailOf(r: any) {
  roleDetail.value = r
  roleDetailOpen.value = true
}

async function startNew() {
  if (!detail.value || starting.value) return
  starting.value = true
  try {
    const roleId = typeof currentRoleId.value === 'number' ? currentRoleId.value : undefined
    const s = await api.startSession(Number(detail.value.task.id), roleId)
    router.push(`/student/practice/${s.id}`)
  } catch (e: any) {
    toast(e.message || '开始练习失败，请稍后重试', 'error')
  } finally {
    starting.value = false
  }
}
function finish() {
  router.push('/student/tasks')
}
async function submitFeedback() {
  if (!rating.value) {
    toast('请先选择评分', 'error')
    return
  }
  submitting.value = true
  try {
    await api.submitFeedback(sessionId, { rating: rating.value, comment: comment.value.trim() })
    toast('感谢您的评价，反馈已提交', 'success')
    feedbackOpen.value = false
    comment.value = ''
  } catch (e: any) {
    toast(e.message || '提交失败，请重试', 'error')
  } finally {
    submitting.value = false
  }
}
</script>

<template>
  <div class="focus-page app-bg">
    <FocusTopBar
      :title="task?.name || '评价报告'"
      :starting="starting"
      status-text="已完成"
      status-tone="green"
      @back="router.push('/student/tasks')"
      @start="startNew"
      @training="trainingOpen = true"
    />

    <div v-if="detail && evaluation" class="rp-grid">
      <!-- 左侧角色列表 -->
      <section class="card roles-panel">
        <div class="role-item" :class="{ active: selectedRoleId === 'random' }" @click="pickRandom">
          <div class="random-avatar"><UserRound :size="22" /></div>
          <div class="ri-main">
            <div class="ri-name">随机客户</div>
            <div class="ri-sub">全部客户随机练习</div>
          </div>
          <span v-if="selectedRoleId === 'random'" class="using-tag">使用中</span>
          <button v-else class="choose-btn" @click.stop="pickRandom">选择</button>
        </div>

        <div
          v-for="r in roles"
          :key="r.id"
          class="role-item"
          :class="{ active: selectedRoleId === r.id }"
          @click="pickRole(r)"
        >
          <UserAvatar :avatar-key="r.avatar" :name="r.name" :size="48" />
          <div class="ri-main">
            <div class="ri-name">{{ r.name }}</div>
            <button class="ri-detail" @click.stop="detailOf(r)">详情 <span>&gt;</span></button>
          </div>
          <span v-if="selectedRoleId === r.id" class="using-tag">使用中</span>
          <button v-else class="choose-btn" @click.stop="pickRole(r)">选择</button>
        </div>
      </section>

      <!-- 中间报告 -->
      <section class="card report-card" :class="passed ? 'passed' : 'failed'">
        <div class="report-scroll">
          <div class="score-head">
            <ScoreGauge
              :score="evaluation.totalScore"
              :size="150"
              :stroke="8"
              :color="passed ? '#0E8A76' : '#C0392B'"
              :track="passed ? '#E1F2ED' : '#FDECEA'"
            />
            <div class="score-main">
              <div class="score-line">
                <span class="result-pill" :class="passed ? 'ok' : 'fail'">{{ passed ? '通过' : '未通过' }}</span>
                <span class="result-text">{{ evaluation.resultText }}</span>
              </div>
              <div class="score-meta">
                <span>满分：{{ evaluation.fullScore }}</span>
                <span>通关分：{{ evaluation.passScore }}</span>
              </div>
            </div>
          </div>

          <div class="rep-tabs">
            <button
              v-for="t in tabs"
              :key="t.key"
              class="rep-tab"
              :class="{ active: activeTab === t.key }"
              @click="activeTab = t.key"
            >
              {{ t.label }}
            </button>
          </div>

          <div class="rep-content">
            <!-- 话术评价 -->
            <template v-if="activeTab === 'utterance'">
              <div v-for="(ne, i) in visibleNodeEvals" :key="i" class="ne-item">
                <div class="ne-head">
                  <span class="ne-dot"></span>
                  <span class="ne-title">{{ ne.node }}</span>
                  <span class="ne-score" :class="{ zero: ne.score === 0 }">{{ ne.score }}分</span>
                </div>
                <p class="ne-comment">{{ ne.comment }}</p>
              </div>
              <div v-if="canExpand" class="expand-row">
                <button class="expand-btn" @click="expanded = !expanded">
                  {{ expanded ? '收起' : '展开' }}
                  <ChevronDown :size="13" :class="{ flip: expanded }" />
                </button>
              </div>
            </template>

            <!-- 对话总评 -->
            <template v-else-if="activeTab === 'overall'">
              <div class="ov-block">
                <h4>一、整体表现</h4>
                <p>{{ evaluation.overall.overall }}</p>
              </div>
              <div class="ov-block">
                <h4>二、优秀表现</h4>
                <ul class="ov-list good">
                  <li v-for="(s, i) in evaluation.overall.strengths" :key="i">{{ s }}</li>
                </ul>
              </div>
              <div class="ov-block">
                <h4>三、待提升项</h4>
                <ul class="ov-list improve">
                  <li v-for="(s, i) in evaluation.overall.improvements" :key="i">{{ s }}</li>
                </ul>
              </div>
            </template>

            <!-- 能力雷达 -->
            <template v-else>
              <div class="radar-block">
                <RadarChart :labels="radarLabels" :values="radarValues" :size="300" :show-values="false" />
              </div>
              <div class="dim-grid">
                <div v-for="r in evaluation.radar" :key="r.dim" class="dim-row">
                  <div class="dim-head">
                    <span>{{ r.dim }}</span>
                    <b class="num">{{ r.score }}<small>分</small></b>
                  </div>
                  <div class="dim-track">
                    <div
                      class="dim-fill"
                      :style="{ width: Math.min(100, r.score) + '%', background: passed ? 'linear-gradient(90deg,#0E8A76,#0E8A76)' : 'linear-gradient(90deg,#5B8BF0,#1657E9)' }"
                    ></div>
                  </div>
                </div>
              </div>
            </template>
          </div>
        </div>

        <div class="rep-actions">
          <button class="pill-btn white" @click="finish">结束练习</button>
          <button class="pill-btn" :disabled="starting" @click="startNew">
            <span v-if="starting" class="spinner" style="border-top-color: #fff; border-color: rgba(255, 255, 255, 0.4)" />
            <Phone v-else :size="15" /> 继续拨打
          </button>
        </div>
      </section>

      <!-- 右侧要求 -->
      <aside class="card req-panel">
        <div class="req-head">
          <div class="req-title">
            <b>要求</b>
            <span class="tag" :class="passedReq ? 'green' : 'blue'">{{ progress.requirementStatus }}</span>
          </div>
          <button class="link plain" @click="trainingOpen = true"><Info :size="13" /> 培训信息</button>
        </div>
        <div class="req-box">
          <div class="req-num"><b class="num">{{ progress.completedTimes }}</b> / {{ progress.requiredTimes }} 次</div>
          <div class="req-sub">练习次数</div>
        </div>
        <div class="req-tip">
          {{ passedReq ? '已达成要求，可继续拨打巩固练习效果' : `完成 ${progress.requiredTimes} 次练习后即可达成要求` }}
        </div>
      </aside>
    </div>

    <div v-else class="report-loading">
      <template v-if="loading">
        <span class="spinner" /> 正在生成评价报告，请稍候…
      </template>
      <template v-else>
        <span>{{ errorText || '报告加载失败' }}</span>
        <button class="btn btn-primary" @click="router.push('/student/tasks')">返回任务列表</button>
      </template>
    </div>

    <!-- 学员评价 -->
    <button class="feedback-fab" @click="feedbackOpen = true">
      <span class="ff-ico"><PenLine :size="16" /></span>
      <span>学员评价</span>
    </button>
    <AiBall />

    <TrainingInfoModal
      v-model="trainingOpen"
      :task="task"
      :progress="progress"
      :roles="roles"
      :role-stats="detail?.roleStats || []"
    />

    <Modal v-model="roleDetailOpen" :title="roleDetail?.name ? `客户详情 · ${roleDetail.name}` : '客户详情'" width="460px">
      <div v-if="roleDetail" class="rd-body">
        <div class="rd-head">
          <UserAvatar :avatar-key="roleDetail.avatar" :name="roleDetail.name" :size="52" />
          <div>
            <div class="rd-name">{{ roleDetail.name }}</div>
            <div class="rd-sub">性别：{{ roleDetail.gender }}</div>
          </div>
        </div>
        <div class="rd-label">客户描述</div>
        <p class="rd-desc">{{ roleDetail.desc || '暂无客户描述' }}</p>
      </div>
      <template #footer>
        <button class="pill-btn white" @click="roleDetailOpen = false">关闭</button>
        <button class="pill-btn" @click="pickRole(roleDetail); roleDetailOpen = false">选择该角色</button>
      </template>
    </Modal>

    <Modal v-model="feedbackOpen" title="学员评价" width="460px" :padding="'8px 26px 22px'">
      <div class="fb-body">
        <p class="fb-hint">您对本次智能陪练的整体体验是否满意？</p>
        <div class="fb-stars">
          <button v-for="n in 5" :key="n" class="star-btn" :class="{ on: n <= rating }" @click="rating = n">
            <Star :size="26" :fill="n <= rating ? '#DE5327' : 'none'" />
          </button>
          <span class="fb-score">{{ rating }} 分</span>
        </div>
        <textarea
          v-model="comment"
          class="ta fb-ta"
          rows="4"
          maxlength="500"
          placeholder="欢迎留下您对产品功能、对话体验或评价报告的建议（选填）"
        ></textarea>
        <div class="counter">{{ comment.length }}/500</div>
      </div>
      <template #footer>
        <button class="pill-btn white" @click="feedbackOpen = false">取消</button>
        <button class="pill-btn" :disabled="submitting" @click="submitFeedback">提交评价</button>
      </template>
    </Modal>
  </div>
</template>

<style scoped>
.focus-page { min-height: 100vh; display: flex; flex-direction: column; }
.rd-body { display: flex; flex-direction: column; gap: 10px; }
.rd-head { display: flex; align-items: center; gap: 12px; }
.rd-name { font-size: 15px; font-weight: 700; color: #0F42BC; }
.rd-sub { margin-top: 3px; font-size: 12px; color: #77736A; }
.rd-label { font-size: 12px; color: #77736A; font-weight: 600; }
.rd-desc { margin: 0; font-size: 13px; color: #2B2F36; line-height: 1.8; white-space: pre-wrap; }
.rp-grid {
  flex: 1; display: grid; grid-template-columns: 330px minmax(0, 1fr) 292px; gap: 16px;
  padding: 4px 22px 20px; min-height: 0;
}
.roles-panel, .report-card, .req-panel { height: calc(100vh - 88px); min-height: 640px; }

/* 角色列表 */
.roles-panel { padding: 12px 10px; overflow-y: auto; }
.role-item {
  display: flex; align-items: center; gap: 10px; padding: 12px 12px; border-radius: 12px; cursor: pointer;
  transition: background 0.15s; margin-bottom: 4px; position: relative;
}
.role-item:hover { background: #FAF8F3; }
.role-item.active { background: linear-gradient(100deg, #FAF8F3, #FAF8F3); }
.random-avatar {
  width: 48px; height: 48px; border-radius: 50%; flex: none; display: flex; align-items: center; justify-content: center;
  background: linear-gradient(145deg, #E9EFFF, #5B8BF0); color: #fff; box-shadow: 0 4px 10px rgba(130, 124, 240, 0.25);
}
.ri-main { flex: 1; min-width: 0; }
.ri-name { font-size: 14.5px; font-weight: 600; color: #0F42BC; }
.ri-sub { font-size: 11.5px; color: #9B978D; margin-top: 2px; }
.ri-detail { font-size: 11.5px; color: #9B978D; margin-top: 2px; display: inline-flex; align-items: center; gap: 2px; padding: 0; }
.ri-detail:hover { color: var(--blue); }
.using-tag {
  font-size: 11px; color: #1657E9; border: 1px solid #5B8BF0; border-radius: 999px; padding: 2px 9px; background: #FAF8F3; white-space: nowrap;
}
.choose-btn {
  height: 26px; padding: 0 12px; border-radius: 999px; background: linear-gradient(135deg, #1657E9, #1657E9); color: #fff;
  font-size: 12px; font-weight: 600; box-shadow: 0 4px 10px rgba(22, 87, 233, 0.24); white-space: nowrap;
}

/* 报告 */
.report-card { display: flex; flex-direction: column; overflow: hidden; padding: 0; }
.report-card.failed { background: #fff; }
.report-scroll { flex: 1; overflow-y: auto; }
.score-head {
  display: flex; align-items: center; gap: 28px; padding: 24px 34px 14px; border-radius: 16px 16px 0 0;
}
.report-card.failed .score-head { background: linear-gradient(180deg, #FDECEA 0%, #FDECEA 46%, #ffffff 100%); }
.report-card.passed .score-head { background: linear-gradient(180deg, #E1F2ED 0%, #E1F2ED 46%, #ffffff 100%); }
.score-main { display: flex; flex-direction: column; gap: 10px; }
.score-line { display: flex; align-items: center; gap: 12px; }
.result-pill { display: inline-flex; align-items: center; height: 28px; padding: 0 16px; border-radius: 999px; font-size: 13.5px; font-weight: 700; color: #fff; }
.result-pill.fail { background: linear-gradient(135deg, #E9A79F, #C0392B); box-shadow: 0 4px 12px rgba(242, 90, 80, 0.24); }
.result-pill.ok { background: linear-gradient(135deg, #0E8A76, #0E8A76); box-shadow: 0 4px 12px rgba(34, 181, 115, 0.24); }
.result-text { font-size: 17px; font-weight: 600; color: #0F42BC; }
.score-meta { display: flex; align-items: center; gap: 26px; font-size: 13.5px; color: #77736A; }

.rep-tabs { display: flex; align-items: center; gap: 30px; padding: 10px 34px 0; border-bottom: 1px solid #FAF8F3; flex: none; }
.rep-tab { position: relative; padding: 8px 2px 12px; font-size: 14.5px; color: #77736A; transition: color 0.15s; }
.rep-tab:hover { color: var(--blue); }
.rep-tab.active { color: var(--blue); font-weight: 700; }
.rep-tab.active::after { content: ""; position: absolute; left: 0; right: 0; bottom: -1px; height: 2.5px; border-radius: 2px; background: var(--blue); }
.rep-content { padding: 14px 34px 18px; }

.ne-item { padding: 10px 0 14px; border-bottom: 1px dashed #FAF8F3; }
.ne-item:last-of-type { border-bottom: none; }
.ne-head { display: flex; align-items: center; gap: 8px; }
.ne-dot { width: 13px; height: 13px; border-radius: 50%; border: 2px solid #1657E9; position: relative; flex: none; }
.ne-dot::after { content: ""; position: absolute; inset: 2.5px; border-radius: 50%; background: #1657E9; }
.ne-title { font-size: 14.5px; font-weight: 700; color: #0F42BC; flex: 1; }
.ne-score { font-size: 14.5px; font-weight: 700; color: #1657E9; }
.ne-score.zero { color: #9B978D; }
.ne-comment { margin: 6px 0 0 21px; font-size: 13px; line-height: 1.85; color: #77736A; white-space: pre-wrap; }
.expand-row { display: flex; justify-content: center; padding: 12px 0 4px; }
.expand-btn {
  display: inline-flex; align-items: center; gap: 4px; height: 32px; padding: 0 22px; border-radius: 999px; background: #fff;
  border: 1px solid #EFEADF; color: #77736A; font-size: 12.5px; box-shadow: 0 3px 10px rgba(70, 96, 160, 0.06);
}
.expand-btn:hover { color: var(--blue); border-color: var(--blue-line); }
.expand-btn .flip { transform: rotate(180deg); }
.expand-btn svg { transition: transform 0.2s; }

.ov-block { margin-bottom: 18px; }
.ov-block:last-child { margin-bottom: 4px; }
.ov-block h4 { font-size: 14.5px; font-weight: 700; color: #0F42BC; margin-bottom: 8px; }
.ov-block p { font-size: 13.5px; line-height: 1.9; color: #2B2F36; }
.ov-list { display: flex; flex-direction: column; gap: 7px; }
.ov-list li { position: relative; padding-left: 16px; font-size: 13.5px; line-height: 1.8; color: #2B2F36; }
.ov-list li::before { content: ""; position: absolute; left: 2px; top: 10px; width: 6px; height: 6px; border-radius: 50%; }
.ov-list.good li::before { background: #0E8A76; }
.ov-list.improve li::before { background: #DE5327; }

.radar-block { display: flex; justify-content: center; padding: 6px 0 2px; }
.dim-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px 26px; padding: 4px 6px 8px; }
.dim-head { display: flex; align-items: baseline; justify-content: space-between; font-size: 13px; color: #2B2F36; margin-bottom: 6px; }
.dim-head b { font-size: 15px; color: #2B2F36; }
.dim-head small { font-size: 11px; font-weight: 500; color: #77736A; margin-left: 2px; }
.dim-track { height: 7px; border-radius: 999px; background: #FAF8F3; overflow: hidden; }
.dim-fill { height: 100%; border-radius: 999px; transition: width 0.5s; }

.rep-actions { flex: none; display: flex; gap: 16px; padding: 10px 34px 20px; background: #fff; }
.rep-actions .pill-btn { flex: 1; height: 44px; font-size: 15px; min-width: 0; }
.rep-actions .pill-btn.white { background: #fff; border: 1px solid #EFEADF; color: #2B2F36; box-shadow: 0 4px 12px rgba(70, 96, 160, 0.1); }
.rep-actions .pill-btn.white:hover { color: var(--blue); border-color: var(--blue-line); }
.rep-actions .pill-btn.white { background: #fff; border: 1px solid #EFEADF; color: #2B2F36; box-shadow: 0 4px 12px rgba(70, 96, 160, 0.1); }
.rep-actions .pill-btn.white:hover { color: var(--blue); border-color: var(--blue-line); }

/* 要求 */
.req-panel { padding: 18px 18px 20px; }
.req-head { display: flex; align-items: center; justify-content: space-between; }
.req-title { display: flex; align-items: center; gap: 8px; }
.req-title b { font-size: 16px; font-weight: 700; color: #0F42BC; }
.req-head .link { font-size: 12px; }
.req-box { margin-top: 14px; border-radius: 10px; background: linear-gradient(180deg, #FAF8F3, #FAF8F3); border: 1px solid #FAF8F3; padding: 20px 16px; text-align: center; }
.req-num { font-size: 16px; color: #77736A; }
.req-num b { font-size: 25px; font-weight: 700; color: #0F42BC; }
.req-sub { margin-top: 6px; font-size: 12px; color: #9B978D; }
.req-tip { margin-top: 14px; font-size: 12px; color: #9B978D; line-height: 1.65; padding: 0 2px; }

.report-loading { flex: 1; display: flex; align-items: center; justify-content: center; gap: 8px; color: #77736A; font-size: 13px; flex-direction: column; }
.report-loading .btn { margin-top: 10px; }

.feedback-fab {
  position: fixed; right: 24px; bottom: 84px; z-index: 70; width: 62px; padding: 10px 0 9px; border-radius: 14px; background: #fff;
  box-shadow: 0 10px 26px rgba(70, 100, 190, 0.18); display: flex; flex-direction: column; align-items: center; gap: 5px;
  font-size: 11.5px; color: #77736A; transition: all 0.15s;
}
.feedback-fab:hover { transform: translateY(-2px); color: var(--blue); }
.ff-ico { width: 30px; height: 30px; border-radius: 9px; background: linear-gradient(140deg, #E9EFFF, #E9EFFF); color: #1657E9; display: flex; align-items: center; justify-content: center; }

.fb-hint { font-size: 13px; color: #2B2F36; margin-bottom: 10px; }
.fb-stars { display: flex; align-items: center; gap: 4px; margin-bottom: 14px; }
.star-btn { color: #EFEADF; display: inline-flex; padding: 2px; transition: transform 0.12s; }
.star-btn.on { color: #DE5327; }
.star-btn:hover { transform: scale(1.1); }
.fb-score { margin-left: 8px; font-size: 13px; color: #77736A; }
.fb-ta { background: #FAF8F3; border-color: #FAF8F3; }

/* Figma 对齐：评价报告暖色浅色主题 */
.focus-page { background: #f4f1ea; }
.rp-grid { grid-template-columns: 224px minmax(0, 1fr) 280px; gap: 16px; padding: 6px 24px 24px; }
.roles-panel, .report-card, .req-panel {
  background: #fffdf9;
  border: 1px solid #e1dbcb;
  border-radius: 16px;
  height: calc(100vh - 92px);
  min-height: 620px;
}
.report-card.failed, .report-card.passed { background: #fffdf9; }
.score-head, .report-card.failed .score-head, .report-card.passed .score-head {
  background: #faf8f3 !important;
  border-bottom: 1px solid #eae5d9;
  padding: 22px 26px;
}
.rep-tabs { padding: 0 24px; gap: 26px; border-bottom: 1px solid #eae5d9; }
.rep-tab { padding: 14px 2px; font-size: 13.5px; }
.rep-tab.active { color: #16181c; font-weight: 700; }
.rep-tab.active::after { height: 2px; background: #1657e9; }
.rep-content { padding: 20px 26px 24px; }
.rep-actions { border-top: 1px solid #eae5d9; padding: 14px 24px; background: #fffdf9; }
.req-panel { padding: 20px 20px 18px; }
.req-box { background: #f9f7f2; border: 1px solid #e1dbcb; border-radius: 12px; }
.req-title b { color: #16181c; font-size: 14px; }
.role-item { border-radius: 12px; }
.role-item.active { background: #f9f7f2; border-color: #e1dbcb; }
.feedback-fab { background: #16181c; color: #f4f1ea; box-shadow: 0 10px 24px rgba(22, 24, 28, 0.22); }
</style>
