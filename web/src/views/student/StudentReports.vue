<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ChevronRight, ClipboardList } from 'lucide-vue-next'
import { api } from '@/api'
import type { ReportItem } from '@/api/types'
import { toast } from '@/composables/feedback'

const router = useRouter()
const list = ref<ReportItem[]>([])
const loading = ref(true)

async function load() {
  loading.value = true
  try {
    list.value = await api.listStudentReports()
  } catch (e: any) {
    toast(e.message || '加载失败', 'error')
  } finally {
    loading.value = false
  }
}
onMounted(load)

function fmtDate(s: string) {
  if (!s) return ''
  const d = new Date(s)
  if (Number.isNaN(d.getTime())) return s
  const p = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`
}
function fmtDuration(ms: number) {
  const sec = Math.max(0, Math.round((ms || 0) / 1000))
  const m = Math.floor(sec / 60)
  return m > 0 ? `${m} 分 ${sec % 60} 秒` : `${sec} 秒`
}
function openReport(r: ReportItem) {
  router.push(`/student/report/${r.sessionId}`)
}
function initialOf(r: ReportItem) {
  return (r.taskName || '练').slice(0, 1)
}
function toneOf(r: ReportItem) {
  const c = (r.taskName || '').includes('保险') ? 'green' : (r.taskName || '').includes('客服') ? 'amber' : 'blue'
  return c
}
</script>

<template>
  <div class="reports page-pad">
    <div class="page-head">
      <div>
        <h1 class="page-title">练习记录</h1>
        <p class="page-sub">每一次对练的报告都会保存在这里，可随时回看复盘。</p>
      </div>
      <div class="page-actions">
        <button class="btn btn-outline" :disabled="loading" @click="load">刷新</button>
        <button class="btn btn-primary" @click="router.push('/student/tasks')">去练习</button>
      </div>
    </div>

    <div v-if="loading" class="card rp-state">正在加载练习记录…</div>

    <div v-else-if="!list.length" class="card rp-state rp-empty">
      <div class="rp-empty-ico"><ClipboardList :size="30" /></div>
      <div class="rp-empty-title">还没有练习记录</div>
      <div class="rp-empty-desc">完成一次实时对练并挂断后，评价报告会自动出现在这里。</div>
      <button class="btn btn-primary" @click="router.push('/student/tasks')">去开始第一次练习</button>
    </div>

    <template v-else>
      <div v-if="list.length" class="rp-list">
        <button v-for="r in list" :key="r.sessionId" class="rp-card" @click="openReport(r)">
          <span class="rp-avatar" :class="toneOf(r)">{{ initialOf(r) }}</span>
          <div class="rp-main">
            <div class="rp-name">{{ r.taskName }}</div>
            <div class="rp-meta">
              <span v-if="r.roleName">客户 {{ r.roleName }}</span>
              <span>{{ fmtDate(r.createdAt) }}</span>
              <span>用时 {{ fmtDuration(r.durationMs) }}</span>
              <span class="rp-mode">实时语音</span>
            </div>
          </div>
          <div class="rp-req">
            <span class="rp-req-label">练习要求</span>
            <span class="rp-req-tag" :class="{ ok: r.requirementStatus === '已通过' }">
              {{ r.requirementStatus === '已通过' ? '已通过' : '待完成' }} {{ r.completedTimes }}/{{ r.requiredTimes }} 次
            </span>
          </div>
          <div class="rp-score-wrap">
            <div class="rp-score">{{ r.totalScore }}<small>分</small></div>
            <div class="rp-result" :class="r.passResult">{{ r.passResult === 'passed' ? '已通过' : '未通过' }}</div>
          </div>
          <ChevronRight :size="17" class="rp-arrow" />
        </button>
      </div>

      <div class="rp-count">共 {{ list.length }} 条记录 · 每次对练后由大模型自动评分并生成报告</div>

      <div class="rp-hint">
        <span class="rp-hint-bar"></span>
        <p>尚未开始的任务不会出现在这里；完成一次对练后，报告会自动归档到练习记录。</p>
        <button class="link" @click="router.push('/student/tasks')">去大模型陪练列表 →</button>
      </div>
    </template>
  </div>
</template>

<style scoped>
.reports { display: flex; flex-direction: column; }
.rp-state { padding: 44px 24px; text-align: center; font-size: 13.5px; color: #77736a; background: #fffdf9; border: 1px solid #e1dbcb; border-radius: 16px; }
.rp-empty { display: flex; flex-direction: column; align-items: center; gap: 10px; padding: 56px 24px; }
.rp-empty-ico { width: 64px; height: 64px; border-radius: 50%; background: #e9efff; color: #1657e9; display: flex; align-items: center; justify-content: center; }
.rp-empty-title { font-size: 16px; font-weight: 700; color: #16181c; }
.rp-empty-desc { font-size: 13px; color: #77736a; margin-bottom: 8px; }

.rp-list { display: flex; flex-direction: column; gap: 10px; margin-top: 4px; }
.rp-card {
  display: flex;
  align-items: center;
  gap: 18px;
  width: 100%;
  padding: 20px 24px;
  text-align: left;
  cursor: pointer;
  background: #fffdf9;
  border: 1px solid #e1dbcb;
  border-radius: 16px;
  transition: all 0.16s;
}
.rp-card:hover { border-color: #bdb5a3; box-shadow: 0 10px 26px rgba(23, 23, 28, 0.07); }
.rp-avatar {
  width: 42px;
  height: 42px;
  border-radius: 11px;
  background: #e9efff;
  color: #0f42bc;
  font-family: var(--font-serif);
  font-size: 19px;
  font-weight: 700;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: none;
}
.rp-avatar.green { background: #e1f2ed; color: #0e8a76; }
.rp-avatar.amber { background: #faefd9; color: #b97413; }
.rp-main { flex: 1; min-width: 0; }
.rp-name { font-size: 15.5px; font-weight: 700; color: #16181c; margin-bottom: 7px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.rp-meta { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; font-size: 11.5px; color: #77736a; }
.rp-mode { padding: 2px 9px; border-radius: 11px; background: #eae5d9; color: #3d4149; font-weight: 700; font-size: 10.5px; }
.rp-req { display: flex; flex-direction: column; align-items: flex-start; gap: 7px; min-width: 136px; flex: none; }
.rp-req-label { font-size: 11.5px; color: #9b978d; }
.rp-req-tag { font-size: 11px; font-weight: 700; padding: 3px 10px; border-radius: 11px; background: #faefd9; color: #b97413; white-space: nowrap; }
.rp-req-tag.ok { background: #e1f2ed; color: #0e8a76; }
.rp-score-wrap { display: flex; align-items: center; gap: 10px; flex: none; }
.rp-score { font-family: var(--font-serif); font-size: 30px; font-weight: 400; line-height: 1; color: #16181c; }
.rp-score small { margin-left: 3px; font-family: var(--font); font-size: 12px; font-weight: 600; color: #77736a; }
.rp-result { font-size: 11px; font-weight: 700; padding: 3px 10px; border-radius: 11px; background: #e1f2ed; color: #0e8a76; }
.rp-result.failed { background: #fdecea; color: #c0392b; }
.rp-arrow { color: #9b978d; flex-shrink: 0; }

.rp-count { margin-top: 18px; font-size: 12px; color: #9b978d; }
.rp-hint {
  margin-top: 14px;
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 16px 20px;
  background: #faf8f3;
  border: 1px solid #eae5d9;
  border-radius: 12px;
}
.rp-hint-bar { width: 2px; height: 16px; border-radius: 2px; background: #c9c2b3; flex: none; }
.rp-hint p { flex: 1; font-size: 12.5px; color: #77736a; }

@media (max-width: 900px) {
  .rp-card { flex-wrap: wrap; gap: 12px; }
  .rp-arrow { display: none; }
  .rp-hint { flex-wrap: wrap; }
}
</style>
