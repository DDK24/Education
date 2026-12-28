<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ChevronRight, ClipboardList, RotateCcw } from 'lucide-vue-next'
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
</script>

<template>
  <div class="reports page-pad">
    <div class="rp-head">
      <div>
        <div class="rp-title"><i class="title-bar"></i>练习记录</div>
        <div class="rp-sub">每一次对练的报告都会保存在这里，可随时回看复盘。</div>
      </div>
      <div class="rp-actions">
        <button class="btn-white" @click="load"><RotateCcw :size="14" /> 刷新</button>
        <button class="btn-primary" @click="router.push('/student/tasks')">去练习</button>
      </div>
    </div>

    <div v-if="loading" class="card rp-state">正在加载练习记录…</div>

    <div v-else-if="!list.length" class="card rp-state rp-empty">
      <div class="rp-empty-ico"><ClipboardList :size="30" /></div>
      <div class="rp-empty-title">还没有练习记录</div>
      <div class="rp-empty-desc">完成一次实时对练并挂断后，评价报告会自动出现在这里。</div>
      <button class="btn-primary" @click="router.push('/student/tasks')">去开始第一次练习</button>
    </div>

    <div v-else class="rp-list">
      <button v-for="r in list" :key="r.sessionId" class="card rp-card" @click="openReport(r)">
        <div class="rp-main">
          <div class="rp-name">{{ r.taskName }}</div>
          <div class="rp-meta">
            <span v-if="r.roleName">客户：{{ r.roleName }}</span>
            <span>{{ fmtDate(r.createdAt) }}</span>
            <span>用时 {{ fmtDuration(r.durationMs) }}</span>
          </div>
        </div>
        <div class="rp-req">
          <span class="rp-req-label">练习要求</span>
          <span class="rp-req-tag" :class="{ ok: r.requirementStatus === '已通过' }">
            {{ r.requirementStatus }} · {{ r.completedTimes }}/{{ r.requiredTimes }} 次
          </span>
        </div>
        <div class="rp-score-wrap">
          <div class="rp-score" :class="r.passResult">
            {{ r.totalScore }}<span class="rp-score-unit">分</span>
          </div>
          <div class="rp-result" :class="r.passResult">{{ r.passResult === 'passed' ? '已通过' : '未通过' }}</div>
        </div>
        <ChevronRight :size="18" class="rp-arrow" />
      </button>
    </div>
  </div>
</template>

<style scoped>
.reports { max-width: 1180px; }
.rp-head { display: flex; align-items: flex-end; justify-content: space-between; margin-bottom: 16px; }
.rp-title { display: flex; align-items: center; gap: 10px; font-size: 20px; font-weight: 700; color: var(--ink); }
.rp-sub { margin-top: 6px; margin-left: 14px; font-size: 13px; color: #7e8da3; }
.rp-actions { display: flex; gap: 10px; }
.btn-white, .btn-primary {
  display: inline-flex; align-items: center; gap: 6px; height: 36px; padding: 0 18px; border-radius: 10px;
  font-size: 13.5px; cursor: pointer; transition: all 0.18s ease;
}
.btn-white { background: #fff; border: 1px solid #e2e9f5; color: #42546c; }
.btn-white:hover { color: var(--blue); border-color: var(--blue-line); }
.btn-primary { background: linear-gradient(135deg, #5b93ff, #2f6bff); color: #fff; border: none; box-shadow: 0 8px 18px rgba(47, 107, 255, 0.25); }
.btn-primary:hover { filter: brightness(1.04); }
.rp-state { padding: 44px 24px; text-align: center; font-size: 13.5px; color: #7e8da3; }
.rp-empty { display: flex; flex-direction: column; align-items: center; gap: 10px; padding: 56px 24px; }
.rp-empty-ico { width: 64px; height: 64px; border-radius: 50%; background: #eef4ff; color: var(--blue); display: flex; align-items: center; justify-content: center; }
.rp-empty-title { font-size: 16px; font-weight: 700; color: var(--ink); }
.rp-empty-desc { font-size: 13px; color: #8b98ac; margin-bottom: 8px; }
.rp-list { display: flex; flex-direction: column; gap: 12px; }
.rp-card {
  display: flex; align-items: center; gap: 24px; width: 100%; padding: 20px 24px; text-align: left; cursor: pointer;
  border: 1px solid #eaf0fa; transition: all 0.18s ease;
}
.rp-card:hover { transform: translateY(-1px); border-color: var(--blue-line); box-shadow: 0 12px 28px rgba(47, 107, 255, 0.12); }
.rp-main { flex: 1; min-width: 0; }
.rp-name { font-size: 15.5px; font-weight: 700; color: var(--ink); margin-bottom: 8px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.rp-meta { display: flex; flex-wrap: wrap; gap: 14px; font-size: 12.5px; color: #8b98ac; }
.rp-req { display: flex; flex-direction: column; align-items: flex-start; gap: 6px; min-width: 138px; }
.rp-req-label { font-size: 12px; color: #9aa7ba; }
.rp-req-tag { font-size: 12.5px; padding: 3px 10px; border-radius: 999px; background: #fff4e8; color: #d97a2b; white-space: nowrap; }
.rp-req-tag.ok { background: #e9f8f0; color: #149c63; }
.rp-score-wrap { display: flex; flex-direction: column; align-items: flex-end; min-width: 88px; }
.rp-score { font-size: 30px; font-weight: 800; line-height: 1.1; color: #2f6bff; }
.rp-score.failed { color: #ef6c3f; }
.rp-score-unit { margin-left: 2px; font-size: 12px; font-weight: 600; color: #8b98ac; }
.rp-result { margin-top: 4px; font-size: 12px; padding: 2px 10px; border-radius: 999px; background: #e9f8f0; color: #149c63; }
.rp-result.failed { background: #fff0e8; color: #e35d2f; }
.rp-arrow { color: #b3bfd1; flex-shrink: 0; }
@media (max-width: 900px) {
  .rp-card { flex-wrap: wrap; gap: 12px; }
  .rp-arrow { display: none; }
}
</style>
