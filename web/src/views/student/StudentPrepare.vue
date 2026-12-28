<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { CheckCircle2, Info, Phone, RotateCcw } from 'lucide-vue-next'
import FocusTopBar from './components/FocusTopBar.vue'
import TrainingInfoModal from '@/components/TrainingInfoModal.vue'
import UserAvatar from '@/components/UserAvatar.vue'
import AiBall from '@/components/AiBall.vue'
import { api } from '@/api'
import type { StudentTaskDetail } from '@/api/types'
import { toast } from '@/composables/feedback'

const route = useRoute()
const router = useRouter()
const taskId = Number(route.params.id)

const detail = ref<StudentTaskDetail | null>(null)
const selectedRoleId = ref<number | null>(null)
const starting = ref(false)
const trainingOpen = ref(false)

const role = computed(() => detail.value?.roles.find((r) => r.id === selectedRoleId.value) || detail.value?.roles[0] || null)
const progress = computed(() => {
  const p = detail.value?.progress
  return {
    completedTimes: p?.completedTimes ?? 0,
    requiredTimes: p?.requiredTimes ?? detail.value?.task.requiredTimes ?? 0,
    requirementStatus: p?.requirementStatus || '待完成',
  }
})
const passed = computed(() => progress.value.requirementStatus === '已通过')

const totalRoles = computed(() => detail.value?.totalRoleCount ?? detail.value?.roles.length ?? 0)
const completedRoles = computed(() => {
  if (detail.value?.completedRoleCount !== undefined) return detail.value.completedRoleCount
  return (detail.value?.roleStats || []).filter((r) => r.practiced).length
})
const completionRate = computed(() => (totalRoles.value ? Math.round((completedRoles.value / totalRoles.value) * 100) : 0))
const needTimes = computed(() => Math.max(0, totalRoles.value - completedRoles.value))
const currentRoleStat = computed(() => detail.value?.roleStats?.find((r) => r.roleId === selectedRoleId.value) || null)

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
  <div class="focus-page app-bg">
    <FocusTopBar
      :title="detail?.task.name || '练习准备'"
      :starting="starting"
      status-text="就绪"
      status-tone="blue"
      @back="router.push('/student/tasks')"
      @start="startPractice"
      @training="trainingOpen = true"
    />

    <div v-if="detail && role" class="prep-grid">
      <!-- 客户画像 + 角色切换 -->
      <section class="card role-panel">
        <div v-if="detail.roles.length > 1" class="role-switch">
          <button
            v-for="r in detail.roles"
            :key="r.id"
            class="role-chip"
            :class="{ active: r.id === selectedRoleId }"
            :title="r.name"
            @click="pickRole(r.id)"
          >
            <UserAvatar :avatar-key="r.avatar" :size="30" />
            <span>{{ r.name }}</span>
            <CheckCircle2 v-if="detail.roleStats?.find((s) => s.roleId === r.id)?.practiced" :size="12" class="role-done" />
          </button>
        </div>
        <div class="avatar-wrap">
          <UserAvatar :avatar-key="role.avatar" :size="148" />
        </div>
        <h2 class="role-name">{{ role.name }}</h2>
        <div class="role-gender">性别：{{ role.gender }}</div>
        <div v-if="currentRoleStat" class="role-stat-line">
          <span v-if="currentRoleStat.practiced">该角色已练习 {{ currentRoleStat.practicedTimes }} 次</span>
          <span v-else>该角色尚未练习</span>
        </div>
        <div class="role-divider"></div>
        <div class="desc-label">客户描述</div>
        <p class="desc-text">{{ role.desc || '暂无客户描述' }}</p>
      </section>

      <!-- 练习统计 -->
      <section class="card center-panel">
        <div class="stat-box">
          <div class="stat">
            <b class="num">{{ completionRate }}%</b>
            <span>名单完成率（{{ completedRoles }}/{{ totalRoles }} 角色）</span>
          </div>
          <div class="stat-line"></div>
          <div class="stat">
            <b class="num">{{ needTimes }}次</b>
            <span>还需拨打</span>
          </div>
        </div>
        <button class="pill-btn start-big" :disabled="starting" @click="startPractice">
          <span v-if="starting" class="spinner" style="border-top-color: #fff; border-color: rgba(255, 255, 255, 0.4)" />
          <Phone v-else :size="15" /> 开始
        </button>
        <div class="center-hint">点击「开始」后，AI 客户将主动与你通话 · 当前角色：{{ role.name }}</div>
        <button v-if="detail.roles.length > 1" class="switch-tip" title="切换其他客户角色进行练习" @click="pickRole(detail.roles[(detail.roles.findIndex((r) => r.id === selectedRoleId) + 1) % detail.roles.length].id)">
          <RotateCcw :size="13" /> 换一个客户角色
        </button>
      </section>

      <!-- 要求 -->
      <aside class="card req-panel">
        <div class="req-head">
          <div class="req-title">
            <b>要求</b>
            <span class="tag" :class="passed ? 'green' : 'blue'">{{ progress.requirementStatus }}</span>
          </div>
          <button class="link plain" @click="trainingOpen = true"><Info :size="13" /> 培训信息</button>
        </div>
        <div class="req-box">
          <div class="req-num"><b class="num">{{ progress.completedTimes }}</b> / {{ progress.requiredTimes }} 次</div>
          <div class="req-sub">练习次数</div>
        </div>
        <div class="req-tip">
          {{ passed ? '已达成练习次数要求，可继续巩固练习' : `还差 ${Math.max(0, progress.requiredTimes - progress.completedTimes)} 次达到练习要求` }}
        </div>
        <div class="req-list">
          <div class="req-item">
            <span>对练模式</span>
            <b>{{ detail.task.mode === 'realtime' ? '实时语音' : detail.task.mode === 'sentence' ? '一句话语音' : '文本' }}</b>
          </div>
          <div class="req-item">
            <span>通关分</span>
            <b>{{ detail.task.passScore }} 分</b>
          </div>
          <div class="req-item">
            <span>截止时间</span>
            <b>{{ detail.task.endTime || '不限' }}</b>
          </div>
          <div class="req-item">
            <span>可练习角色</span>
            <b>{{ detail.roles.length }} 个</b>
          </div>
        </div>
      </aside>
    </div>
    <div v-else class="prep-loading"><span class="spinner" /> 正在加载任务信息…</div>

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
.focus-page { min-height: 100vh; display: flex; flex-direction: column; }
.prep-grid {
  flex: 1; display: grid; grid-template-columns: 356px minmax(0, 1fr) 296px; gap: 16px;
  padding: 6px 22px 22px; min-height: 0; align-items: stretch;
}
.role-panel, .center-panel, .req-panel { min-height: calc(100vh - 92px); }
.role-panel { padding: 22px 26px 26px; display: flex; flex-direction: column; align-items: center; }
.role-switch { width: 100%; display: flex; flex-wrap: wrap; gap: 6px; justify-content: center; margin-bottom: 16px; }
.role-chip {
  display: inline-flex; align-items: center; gap: 5px; padding: 3px 9px 3px 4px; border-radius: 999px; border: 1px solid #e6ecf7;
  background: #fff; font-size: 11.5px; color: #55657c; cursor: pointer; position: relative; transition: all 0.15s;
}
.role-chip:hover { border-color: #bcd3ff; color: #2f6bff; }
.role-chip.active { border-color: #2f6bff; background: #edf3ff; color: #2f6bff; font-weight: 600; }
.role-done { color: #18a05c; }
.avatar-wrap {
  width: 166px; height: 166px; border-radius: 50%; display: flex; align-items: center; justify-content: center;
  background: conic-gradient(from 200deg, #d9e6ff, #eef3ff, #e4dcff, #d9e6ff); padding: 5px;
  box-shadow: 0 12px 30px rgba(86, 120, 210, 0.16);
}
.avatar-wrap :deep(.avatar) { border: 3px solid #fff; }
.role-name { margin-top: 18px; font-size: 26px; font-weight: 700; color: #1d2a3d; letter-spacing: 0.5px; }
.role-gender { margin-top: 10px; font-size: 14px; color: #6c7b91; }
.role-stat-line { margin-top: 6px; font-size: 12px; color: #8b99ad; }
.role-divider { width: 100%; height: 1px; background: #edf1f8; margin: 18px 0 18px; }
.desc-label { width: 100%; font-size: 13px; color: #8c99ad; margin-bottom: 10px; }
.desc-text { width: 100%; font-size: 14.5px; line-height: 1.85; color: #3d4d65; }

.center-panel { display: flex; flex-direction: column; align-items: center; justify-content: center; padding: 30px; }
.stat-box {
  width: min(460px, 100%); height: 98px; display: flex; align-items: center; border-radius: 12px;
  background: linear-gradient(180deg, #f8f9fd, #f4f6fb); border: 1px solid #f0f3f9;
}
.stat { flex: 1; display: flex; flex-direction: column; align-items: center; gap: 5px; }
.stat b { font-size: 24px; font-weight: 700; color: #26364d; letter-spacing: 0.2px; }
.stat span { font-size: 12.5px; color: #8a97ab; }
.stat-line { width: 1px; height: 38px; background: #e6ebf4; }
.start-big { margin-top: 48px; height: 42px; min-width: 152px; font-size: 15px; font-weight: 600; }
.center-hint { margin-top: 16px; font-size: 12px; color: #a2aec0; }
.switch-tip { margin-top: 10px; display: inline-flex; align-items: center; gap: 4px; border: none; background: transparent; font-size: 12px; color: #3b74f5; cursor: pointer; }
.switch-tip:hover { color: #2458d6; }

.req-panel { padding: 18px 18px 20px; }
.req-head { display: flex; align-items: center; justify-content: space-between; }
.req-title { display: flex; align-items: center; gap: 8px; }
.req-title b { font-size: 16px; font-weight: 700; color: #1f2c3f; }
.req-head .link { font-size: 12px; }
.req-box {
  margin-top: 14px; border-radius: 10px; background: linear-gradient(180deg, #f8f9fd, #f4f6fb);
  border: 1px solid #f0f3f9; padding: 20px 16px; text-align: center;
}
.req-num { font-size: 16px; color: #5e6e86; }
.req-num b { font-size: 25px; font-weight: 700; color: #26364d; }
.req-sub { margin-top: 6px; font-size: 12px; color: #909db0; }
.req-tip { margin-top: 14px; font-size: 12px; color: #9aa7ba; line-height: 1.6; padding: 0 2px; }
.req-list { margin-top: 16px; border-top: 1px dashed #e9eef6; padding-top: 12px; display: flex; flex-direction: column; gap: 10px; }
.req-item { display: flex; align-items: center; justify-content: space-between; font-size: 12.5px; color: #8b99ad; }
.req-item b { color: #33455f; font-weight: 600; }
.prep-loading { flex: 1; display: flex; align-items: center; justify-content: center; gap: 8px; color: #7c8aa0; font-size: 13px; }

@media (max-width: 1180px) {
  .prep-grid { grid-template-columns: 1fr; }
  .role-panel, .center-panel, .req-panel { min-height: auto; }
}
</style>
