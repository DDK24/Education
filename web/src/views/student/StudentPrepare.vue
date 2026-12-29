<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { CheckCircle2 } from 'lucide-vue-next'
import FocusTopBar from './components/FocusTopBar.vue'
import TrainingInfoModal from '@/components/TrainingInfoModal.vue'
import Modal from '@/components/Modal.vue'
import AiBall from '@/components/AiBall.vue'
import { api } from '@/api'
import type { StudentTaskDetail } from '@/api/types'
import { authState } from '@/stores/auth'
import { toast } from '@/composables/feedback'
import { modeLabel } from '@/utils/display'

const route = useRoute()
const router = useRouter()
const taskId = Number(route.params.id)

const detail = ref<StudentTaskDetail | null>(null)
const selectedRoleId = ref<number | null>(null)
const starting = ref(false)
const trainingOpen = ref(false)
const restOpen = ref(false)

const role = computed(() => detail.value?.roles.find((r) => r.id === selectedRoleId.value) || detail.value?.roles[0] || null)
const progress = computed(() => {
  const p = detail.value?.progress
  return {
    completedTimes: p?.completedTimes ?? 0,
    requiredTimes: p?.requiredTimes ?? detail.value?.task.requiredTimes ?? 0,
    requirementStatus: p?.requirementStatus || '待完成',
    maxScore: (p as any)?.maxScore ?? null,
    lastSessionId: (p as any)?.lastSessionId || '',
  }
})
const passed = computed(() => progress.value.requirementStatus === '已通过')

const totalRoles = computed(() => detail.value?.totalRoleCount ?? detail.value?.roles.length ?? 1)
const completedRoles = computed(() => {
  if (detail.value?.completedRoleCount !== undefined) return detail.value.completedRoleCount
  return (detail.value?.roleStats || []).filter((r) => r.practiced).length
})
const completionRate = computed(() => (totalRoles.value ? Math.round((completedRoles.value / totalRoles.value) * 100) : 0))
const needTimes = computed(() => Math.max(0, totalRoles.value - completedRoles.value))
const currentRoleStat = computed(() => detail.value?.roleStats?.find((r) => r.roleId === selectedRoleId.value) || null)
const ageText = computed(() => {
  const m = (role.value?.desc || '').match(/(\d{1,2}\s*岁)/)
  return m ? m[1] : ''
})
const primaryTags = computed(() => [role.value?.gender, ageText.value, role.value?.group].filter(Boolean) as string[])
const secondaryTags = computed(() => (role.value?.tags || []).slice(0, 2))
const roleInitial = computed(() => (role.value?.name || '客').slice(0, 1))

onMounted(async () => {
  try {
    const res = await api.studentTaskDetail(taskId)
    detail.value = res
    selectedRoleId.value = res.defaultRoleId || res.roles[0]?.id || null
  } catch (e: any) {
    toast(e.message || '任务加载失败', 'error')
    router.replace('/student/tasks')
  }
})

function pickRole(id: number) {
  if (starting.value) return
  selectedRoleId.value = id
}

async function startPractice() {
  if (starting.value || !detail.value || !role.value) return
  starting.value = true
  try {
    const session = await api.startSession(taskId, role.value.id)
    router.push(`/student/practice/${session.id}`)
  } catch (e: any) {
    toast(e.message || '开始练习失败，请稍后重试', 'error')
  } finally {
    starting.value = false
  }
}
</script>

<template>
  <div class="focus-page">
    <FocusTopBar
      :title="detail?.task.name || '练习准备'"
      :starting="starting"
      :status-text="`${detail ? modeLabel(detail.task.mode) : '实时语音'} · 准备`"
      @back="router.push('/student/tasks')"
      @start="startPractice"
      @training="trainingOpen = true"
      @score="router.push('/student/reports')"
      @rest="restOpen = true"
    />

    <div v-if="detail && role" class="prep-grid">
      <!-- 客户画像 -->
      <section class="role-panel">
        <div class="avatar-init">{{ roleInitial }}</div>
        <h2 class="role-name">{{ role.name }}</h2>
        <div class="role-tags">
          <span v-for="tg in primaryTags" :key="tg" class="rtag">{{ tg }}</span>
        </div>
        <div v-if="secondaryTags.length" class="role-tags secondary">
          <span v-for="tg in secondaryTags" :key="tg" class="rtag outline">{{ tg }}</span>
        </div>
        <div v-if="detail.roles.length > 1" class="role-switch">
          <button
            v-for="r in detail.roles"
            :key="r.id"
            class="role-chip"
            :class="{ active: r.id === selectedRoleId }"
            :title="r.name"
            @click="pickRole(r.id)"
          >
            {{ r.name }}
          </button>
        </div>
        <div class="role-divider"></div>
        <div class="desc-label">客户描述</div>
        <p class="desc-text">{{ role.desc || '暂无客户描述' }}</p>
        <div v-if="currentRoleStat" class="role-stat-line">
          {{ currentRoleStat.practiced ? `该角色已练习 ${currentRoleStat.practicedTimes} 次` : '该角色尚未练习' }}
        </div>
        <div class="role-note">
          <i>i</i>
          <span>对练中，AI 会以{{ role.name }}的身份主动与你通话，全程按真人节奏回应。</span>
        </div>
      </section>

      <!-- 本次名单 -->
      <section class="center-panel">
        <div class="cp-label">本次名单</div>
        <div class="stat-box">
          <div class="stat">
            <b>{{ completionRate }}<small>%</small></b>
          </div>
          <div class="stat">
            <b>{{ needTimes }}<small>次</small></b>
          </div>
          <div class="stat">
            <b>{{ progress.completedTimes }}<small>次</small></b>
          </div>
        </div>
        <div class="stat-labels">
          <span>名单完成率</span>
          <span>还需拨打</span>
          <span>已练习次数</span>
        </div>
        <button class="start-big" :disabled="starting" @click="startPractice">
          <span v-if="starting" class="spinner" style="border-top-color: #fff; border-color: rgba(255, 255, 255, 0.4)" />
          <template v-else>开始对练</template>
        </button>
        <div class="center-hint">点击「开始」后，AI 客户{{ role.name }}将主动与你通话</div>
        <div class="center-chips">
          <span>{{ modeLabel(detail.task.mode) }}</span>
          <span>会话时长上限 30 分钟</span>
          <span>练习次数 {{ progress.completedTimes }} / {{ progress.requiredTimes }}</span>
        </div>
        <div class="prep-line"></div>
        <div class="checklist">
          <div class="cl-title">准备清单</div>
          <div class="cl-grid">
            <div class="cl-item"><i></i>找一个安静的环境，戴上耳机效果更好</div>
            <div class="cl-item"><i></i>先看一眼「培训信息」里的评分维度与通关规则</div>
            <div class="cl-item"><i></i>像真实通话一样开场：自报家门、说明来意</div>
          </div>
        </div>
      </section>

      <!-- 要求 -->
      <aside class="req-panel">
        <div class="req-head">
          <h2>要求</h2>
          <span class="tag" :class="passed ? 'green' : 'orange'">{{ passed ? '已通过' : progress.requirementStatus }}</span>
        </div>
        <div class="req-box">
          <div class="req-num"><b>{{ progress.completedTimes }}</b><span>/ {{ progress.requiredTimes }} 次</span></div>
          <div class="req-sub">练习次数</div>
        </div>
        <div class="req-tip">
          {{ passed ? '已达成练习次数要求，可继续巩固练习' : `还差 ${Math.max(0, progress.requiredTimes - progress.completedTimes)} 次达到练习要求` }}
        </div>
        <div class="req-list">
          <div class="req-item"><span>通关分</span><b>{{ detail.task.passScore }} 分</b></div>
          <div class="req-item"><span>当前最高分</span><b>{{ progress.maxScore != null ? progress.maxScore + ' 分' : '—' }}</b></div>
          <div class="req-item"><span>结束时间</span><b>{{ detail.task.endTime || '不限' }}</b></div>
        </div>
        <button class="req-btn primary" @click="trainingOpen = true">培训信息：评分维度与通关规则</button>
        <button class="req-btn plain" @click="router.push('/student/reports')">查看上次练习报告{{ progress.maxScore != null ? `（${progress.maxScore} 分）` : '' }}</button>
        <div class="req-foot">本次为演示任务 · 学员 {{ authState.user?.username || authState.user?.name || '—' }}</div>
      </aside>
    </div>
    <div v-else class="prep-loading"><span class="spinner" /> 正在加载任务信息…</div>

    <!-- M14 休息一下 -->
    <Modal v-model="restOpen" title="休息一下" width="400px" :padding="'10px 26px 22px'">
      <div class="rest-body">
        <span class="rest-ico">休</span>
        <h3>喝口水，回来接着练。</h3>
        <p>准备页不会消耗练习次数，随时可以开始。</p>
      </div>
      <template #footer>
        <div class="rest-btns">
          <button class="pill-btn rest-full" @click="restOpen = false">继续对练</button>
          <button class="pill-btn white rest-full" @click="restOpen = false; router.push('/student/reports')">结束本次并评分</button>
        </div>
      </template>
    </Modal>

    <TrainingInfoModal
      v-model="trainingOpen"
      :task="detail?.task || null"
      :progress="detail?.progress || null"
      :roles="detail?.roles || []"
      :role-stats="detail?.roleStats || []"
    />
    <AiBall />
  </div>
</template>

<style scoped>
.focus-page { min-height: 100vh; display: flex; flex-direction: column; background: #f4f1ea; }
.prep-grid {
  flex: 1;
  display: grid;
  grid-template-columns: 300px minmax(0, 1fr) 330px;
  gap: 18px;
  padding: 26px 36px 32px;
  align-items: stretch;
  max-width: 1440px;
  width: 100%;
  margin: 0 auto;
}
.role-panel, .center-panel, .req-panel {
  background: #fffdf9;
  border: 1px solid #e1dbcb;
  border-radius: 16px;
  min-height: 470px;
}

/* 左：客户画像 */
.role-panel { padding: 28px 24px 22px; display: flex; flex-direction: column; align-items: center; }
.avatar-init {
  width: 96px;
  height: 96px;
  border-radius: 50%;
  background: radial-gradient(circle at 30% 25%, #ffe8dc, #fbd6c5);
  border: 1px solid #efcdbb;
  color: #de5327;
  font-family: var(--font-serif);
  font-size: 42px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: none;
  box-shadow: 0 0 0 6px #faf1e9;
}
.role-name { margin-top: 22px; font-size: 25px; font-weight: 700; color: #16181c; }
.role-tags { margin-top: 12px; display: flex; flex-wrap: wrap; justify-content: center; gap: 6px; }
.rtag {
  height: 24px;
  padding: 0 10px;
  border-radius: 12px;
  background: #eae5d9;
  color: #3d4149;
  font-size: 11.5px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
}
.rtag.outline { background: transparent; border: 1px solid #d3ccba; color: #77736a; font-weight: 500; }
.role-tags.secondary { margin-top: 6px; }
.role-switch { margin-top: 12px; display: flex; flex-wrap: wrap; justify-content: center; gap: 6px; }
.role-chip {
  padding: 3px 11px;
  border-radius: 12px;
  border: 1px solid #d3ccba;
  background: #f9f7f2;
  color: #77736a;
  font-size: 11.5px;
  font-weight: 700;
}
.role-chip.active { border-color: #1657e9; background: #e9efff; color: #1657e9; }
.role-divider { width: 100%; height: 1px; background: #eae5d9; margin: 18px 0 16px; }
.desc-label { width: 100%; font-size: 12px; color: #77736a; margin-bottom: 8px; }
.desc-text { width: 100%; font-size: 12.5px; line-height: 1.85; color: #3d4149; }
.role-stat-line { width: 100%; margin-top: 10px; font-size: 11.5px; color: #9b978d; }
.role-note { margin-top: auto; padding-top: 16px; display: flex; gap: 8px; font-size: 11.5px; line-height: 1.65; color: #9b978d; }
.role-note i {
  width: 15px;
  height: 15px;
  border-radius: 50%;
  border: 1px solid #c9c2b3;
  font-style: normal;
  font-size: 9px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: none;
  margin-top: 1px;
}

/* 中：准备与统计 */
.center-panel { padding: 34px 34px 26px; display: flex; flex-direction: column; align-items: center; }
.cp-label { font-size: 12px; color: #9b978d; }
.stat-box {
  margin-top: 14px;
  width: min(496px, 100%);
  height: 92px;
  background: #f9f7f2;
  border: 1px solid #e1dbcb;
  border-radius: 12px;
  display: flex;
  align-items: center;
}
.stat { flex: 1; display: flex; align-items: center; justify-content: center; position: relative; }
.stat-labels { margin-top: 8px; width: min(496px, 100%); display: flex; }
.stat-labels span { flex: 1; text-align: center; font-size: 11.5px; color: #77736a; }
.stat + .stat::before { content: ''; position: absolute; left: 0; top: 8px; bottom: 8px; width: 1px; background: #e1dbcb; }
.stat b { font-family: var(--font-serif); font-size: 38px; font-weight: 400; line-height: 1; color: #16181c; display: flex; align-items: baseline; gap: 2px; }
.stat b small { font-family: var(--font); font-size: 11px; font-weight: 500; color: #77736a; }
.stat span { font-size: 11.5px; color: #77736a; }
.start-big {
  margin-top: 44px;
  width: 184px;
  height: 52px;
  border-radius: 10px;
  background: #1657e9;
  color: #fff;
  font-size: 15px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  transition: background 0.16s;
}
.start-big:hover { background: #1149c9; }
.start-big[disabled] { opacity: 0.7; cursor: not-allowed; }
.center-hint { margin-top: 20px; font-size: 12px; color: #9b978d; }
.center-chips { margin-top: 14px; display: flex; flex-wrap: wrap; justify-content: center; gap: 8px; }
.center-chips span {
  height: 26px;
  padding: 0 12px;
  border-radius: 13px;
  background: #eae5d9;
  color: #2b2f36;
  font-size: 11.5px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
}
.prep-line { width: 100%; height: 1px; background: #eae5d9; margin: 28px 0 20px; }
.checklist { width: 100%; }
.cl-title { font-size: 13px; font-weight: 700; color: #16181c; }
.cl-grid { margin-top: 14px; display: grid; grid-template-columns: 1fr 1fr; gap: 12px 24px; }
.cl-item { display: flex; align-items: flex-start; gap: 8px; font-size: 12px; line-height: 1.6; color: #3d4149; }
.cl-item i { width: 5px; height: 5px; border-radius: 50%; background: #1657e9; flex: none; margin-top: 6px; }

/* 右：要求 */
.req-panel { padding: 22px 22px 20px; display: flex; flex-direction: column; }
.req-head { display: flex; align-items: center; justify-content: space-between; }
.req-head h2 { font-size: 14px; font-weight: 700; color: #16181c; }
.req-box {
  margin-top: 16px;
  background: #f9f7f2;
  border: 1px solid #e1dbcb;
  border-radius: 12px;
  padding: 18px 16px 14px;
  text-align: center;
}
.req-num { display: flex; align-items: baseline; justify-content: center; gap: 5px; }
.req-num b { font-family: var(--font-serif); font-size: 36px; font-weight: 400; line-height: 1.1; color: #16181c; }
.req-num span { font-size: 12px; color: #77736a; }
.req-sub { margin-top: 4px; font-size: 11.5px; color: #9b978d; }
.req-tip { margin-top: 12px; font-size: 11.5px; line-height: 1.6; color: #9b978d; }
.req-list { margin-top: 14px; padding-top: 14px; border-top: 1px solid #eae5d9; display: flex; flex-direction: column; gap: 12px; }
.req-item { display: flex; align-items: center; justify-content: space-between; gap: 10px; font-size: 12px; color: #77736a; }
.req-item b { color: #16181c; font-weight: 700; font-size: 12.5px; text-align: right; }
.req-btn {
  margin-top: 10px;
  width: 100%;
  min-height: 38px;
  padding: 8px 12px;
  border-radius: 10px;
  font-size: 12.5px;
  font-weight: 700;
  line-height: 1.4;
}
.req-btn.primary { margin-top: auto; background: #1657e9; color: #fff; }
.req-btn.primary:hover { background: #1149c9; }
.req-btn.plain { background: #eae5d9; color: #2b2f36; }
.req-btn.plain:hover { background: #e0d9c9; }
.req-foot { margin-top: 12px; font-size: 11px; color: #9b978d; }
.prep-loading { flex: 1; display: flex; align-items: center; justify-content: center; gap: 8px; color: #77736a; font-size: 13px; }

@media (max-width: 1180px) {
  .prep-grid { grid-template-columns: 1fr; padding: 20px; }
  .role-panel, .center-panel, .req-panel { min-height: auto; }
  .req-btn.primary { margin-top: 16px; }
}

.rest-body { display: flex; flex-direction: column; align-items: center; text-align: center; padding: 4px 0 6px; }
.rest-ico { width: 44px; height: 44px; border-radius: 50%; background: #efeae0; color: #2b2f36; font-family: var(--font-serif); font-size: 20px; font-weight: 700; display: inline-flex; align-items: center; justify-content: center; }
.rest-body h3 { margin-top: 14px; font-size: 15px; font-weight: 700; color: #16181c; }
.rest-body p { margin-top: 8px; font-size: 11.5px; color: #9b978d; }
.rest-btns { width: 100%; display: flex; flex-direction: column; gap: 8px; }
.rest-full { width: 100%; height: 40px; }
</style>
