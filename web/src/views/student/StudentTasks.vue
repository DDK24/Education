<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ChevronLeft, ChevronRight, FileText, Play, Search, ClipboardCheck } from 'lucide-vue-next'
import { api } from '@/api'
import type { StudentTaskItem } from '@/api/types'
import { toast } from '@/composables/feedback'
import { agentBadge, modeLabel, statusClass } from '@/utils/display'

const route = useRoute()
const router = useRouter()

const loading = ref(true)
const tasks = ref<StudentTaskItem[]>([])
const keyword = ref(String(route.query.keyword || ''))
const statusFilter = ref<'all' | 'todo' | 'done'>(['all', 'todo', 'done'].includes(String(route.query.status)) ? (route.query.status as any) : 'all')
const page = ref(Math.max(1, Number(route.query.page) || 1))
const PAGE_SIZE = 8

function syncQuery() {
  router.replace({
    path: route.path,
    query: {
      ...(keyword.value ? { keyword: keyword.value } : {}),
      ...(statusFilter.value !== 'all' ? { status: statusFilter.value } : {}),
      ...(page.value > 1 ? { page: String(page.value) } : {}),
    },
  })
}

watch([keyword, statusFilter], () => {
  page.value = 1
  syncQuery()
})
watch(page, syncQuery)
watch(
  () => route.query.keyword,
  (v) => {
    if (String(v || '') !== keyword.value) keyword.value = String(v || '')
  }
)

const filtered = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  return tasks.value.filter((t) => {
    if (kw && !`${t.name} ${t.desc || ''} ${t.group || ''}`.toLowerCase().includes(kw)) return false
    const passed = t.progress?.requirementStatus === '已通过'
    if (statusFilter.value === 'todo' && passed) return false
    if (statusFilter.value === 'done' && !passed) return false
    return true
  })
})
const totalPages = computed(() => Math.max(1, Math.ceil(filtered.value.length / PAGE_SIZE)))
const paged = computed(() => filtered.value.slice((page.value - 1) * PAGE_SIZE, page.value * PAGE_SIZE))
watch(totalPages, (n) => {
  if (page.value > n) page.value = n
})

async function load() {
  loading.value = true
  try {
    tasks.value = await api.studentTasks()
  } catch (e: any) {
    toast(e?.message || '任务列表加载失败', 'error')
  } finally {
    loading.value = false
  }
}

function goPrepare(t: StudentTaskItem) {
  router.push(`/student/tasks/${t.id}`)
}

function goAnalysis(t: StudentTaskItem) {
  if (!t.lastSessionId) return
  router.push({ path: `/student/report/${t.lastSessionId}`, query: { tab: 'utterance' } })
}

onMounted(load)
</script>

<template>
  <div class="page-pad stasks">
    <div class="page-head">
      <div>
        <h1 class="page-title">大模型陪练</h1>
        <p class="page-sub">选择一个进行中的任务开始对练，完成后可查看回答解析</p>
      </div>
      <div class="head-tools">
        <div class="search-box">
          <Search :size="15" class="search-ico" />
          <input v-model="keyword" class="ipt search-ipt" placeholder="搜索任务名称 / 分组" />
        </div>
        <div class="seg-tabs">
          <button class="seg" :class="{ active: statusFilter === 'all' }" @click="statusFilter = 'all'">全部</button>
          <button class="seg" :class="{ active: statusFilter === 'todo' }" @click="statusFilter = 'todo'">待完成</button>
          <button class="seg" :class="{ active: statusFilter === 'done' }" @click="statusFilter = 'done'">已完成</button>
        </div>
      </div>
    </div>

    <div v-if="loading" class="task-grid">
      <div v-for="i in 4" :key="i" class="card sk-card"></div>
    </div>

    <div v-else-if="paged.length" class="task-grid">
      <div v-for="t in paged" :key="t.id" class="card task-card" @click="goPrepare(t)">
        <div class="tc-top">
          <span class="tc-ico" :class="agentBadge(t.agentKey, t.agentCategory, t.agentName).tone">
            {{ agentBadge(t.agentKey, t.agentCategory, t.agentName).char }}
          </span>
          <div class="tc-head-main">
            <div class="tc-name">{{ t.name }}</div>
            <div class="tc-tags">
              <span class="tag blue">{{ modeLabel(t.mode) }}</span>
              <span class="tag gray">{{ t.group || '未分组' }}</span>
              <span class="tag" :class="statusClass(t.status)">{{ t.status }}</span>
            </div>
          </div>
        </div>
        <p class="tc-desc">{{ t.desc || t.background || '暂无任务说明' }}</p>
        <div class="tc-progress">
          <div class="tc-progress-info">
            <span>练习进度</span>
            <b>{{ t.progress?.completedTimes || 0 }} / {{ t.requiredTimes }} 次</b>
          </div>
          <div class="tc-bar">
            <i :style="{ width: Math.min(100, ((t.progress?.completedTimes || 0) / Math.max(1, t.requiredTimes)) * 100) + '%' }"></i>
          </div>
          <div class="tc-progress-foot">
            <span>要求：{{ t.requiredTimes }} 次 · 通关分 {{ t.passScore }}</span>
            <span class="tag" :class="t.progress?.requirementStatus === '已通过' ? 'green' : 'orange'">
              {{ t.progress?.requirementStatus || '待完成' }}
            </span>
          </div>
        </div>
        <div class="tc-actions" @click.stop>
          <button class="btn btn-primary tc-btn" @click="goPrepare(t)"><Play :size="14" /> 去练习</button>
          <button
            class="btn btn-soft tc-btn"
            :disabled="!t.lastSessionId"
            :title="t.lastSessionId ? '查看最近一次练习的回答解析' : '还没有练习记录，先去练习一次吧'"
            @click="goAnalysis(t)"
          >
            <FileText :size="14" /> 回答解析
          </button>
        </div>
        <div v-if="t.lastSessionId" class="tc-last">
          <ClipboardCheck :size="13" /> 最近一次：{{ t.lastScore }} 分 · {{ t.lastPassResult === 'passed' ? '已通关' : '未通关' }}
        </div>
      </div>
    </div>

    <div v-else class="card empty-wrap">
      <div class="empty">
        <div class="empty-ico"><Search :size="24" /></div>
        <p>{{ tasks.length ? '没有符合筛选条件的任务' : '暂无可练习的任务，请等待老师发布' }}</p>
      </div>
    </div>

    <div v-if="!loading && filtered.length > PAGE_SIZE" class="pagination">
      <span class="pg-total">共 {{ filtered.length }} 条</span>
      <button class="pg-num" :class="{ disabled: page <= 1 }" @click="page > 1 && page--"><ChevronLeft :size="14" /></button>
      <button v-for="n in totalPages" :key="n" class="pg-num" :class="{ active: page === n }" @click="page = n">{{ n }}</button>
      <button class="pg-num" :class="{ disabled: page >= totalPages }" @click="page < totalPages && page++"><ChevronRight :size="14" /></button>
    </div>
  </div>
</template>

<style scoped>
.stasks { display: flex; flex-direction: column; gap: 16px; }
.page-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 14px; flex-wrap: wrap; }
.page-title { font-size: 21px; font-weight: 800; color: #1b2a44; margin: 0; }
.page-sub { margin: 5px 0 0; font-size: 12.5px; color: #8b99ad; }
.head-tools { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.search-box { position: relative; }
.search-ico { position: absolute; left: 11px; top: 50%; transform: translateY(-50%); color: #98a4b8; }
.search-ipt { width: 220px; height: 34px; padding-left: 32px; font-size: 12.5px; }

.task-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; }
.task-card { padding: 16px; cursor: pointer; transition: all 0.16s; display: flex; flex-direction: column; gap: 11px; }
.task-card:hover { border-color: #cfe0ff; box-shadow: 0 12px 28px rgba(60, 100, 200, 0.1); transform: translateY(-1px); }
.tc-top { display: flex; gap: 12px; align-items: flex-start; }
.tc-ico { width: 44px; height: 44px; border-radius: 13px; display: inline-flex; align-items: center; justify-content: center; font-size: 18px; font-weight: 800; flex: none; }
.tc-ico.blue { background: #edf3ff; color: #3b74f5; }
.tc-ico.orange { background: #fff4e6; color: #d98a24; }
.tc-ico.green { background: #e9f9f0; color: #1f9d61; }
.tc-ico.purple { background: #f2efff; color: #7c63f0; }
.tc-ico.red { background: #fff0ee; color: #e0573f; }
.tc-head-main { min-width: 0; }
.tc-name { font-size: 15.5px; font-weight: 700; color: #1b2a44; }
.tc-tags { margin-top: 6px; display: flex; flex-wrap: wrap; gap: 5px; }
.tc-desc { margin: 0; font-size: 12.5px; color: #6b7c93; line-height: 1.7; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; min-height: 42px; }
.tc-progress { background: #fafcff; border: 1px solid #eef2fa; border-radius: 10px; padding: 10px 12px; }
.tc-progress-info { display: flex; align-items: center; justify-content: space-between; font-size: 12px; color: #7b8aa0; }
.tc-progress-info b { color: #2b3b53; font-size: 12.5px; }
.tc-bar { margin-top: 7px; height: 7px; border-radius: 999px; background: #eef2f9; overflow: hidden; }
.tc-bar i { display: block; height: 100%; border-radius: 999px; background: linear-gradient(90deg, #6aa0ff, #2f6bff); }
.tc-progress-foot { margin-top: 8px; display: flex; align-items: center; justify-content: space-between; font-size: 11.5px; color: #98a4b8; }
.tc-actions { display: flex; gap: 8px; }
.tc-btn { flex: 1; height: 36px; display: inline-flex; align-items: center; justify-content: center; gap: 6px; font-size: 13px; }
.tc-last { display: inline-flex; align-items: center; gap: 5px; font-size: 11.5px; color: #8b99ad; }
.empty-wrap { padding: 30px; }
.sk-card { height: 230px; border-radius: 14px; background: linear-gradient(90deg, #eef2f8 25%, #f7f9fc 37%, #eef2f8 63%); background-size: 400% 100%; animation: sk 1.2s ease infinite; }
@keyframes sk { 0% { background-position: 100% 0; } 100% { background-position: 0 0; } }
.pagination { display: flex; align-items: center; justify-content: flex-end; gap: 5px; }
.pg-total { font-size: 12px; color: #8b99ad; margin-right: 4px; }
.pg-num { min-width: 28px; height: 28px; border-radius: 7px; border: 1px solid #e8edf6; background: #fff; color: #55657c; font-size: 12px; cursor: pointer; display: inline-flex; align-items: center; justify-content: center; }
.pg-num.active { background: #2f6bff; color: #fff; border-color: #2f6bff; }
.pg-num.disabled { opacity: 0.45; cursor: not-allowed; }

@media (max-width: 900px) {
  .task-grid { grid-template-columns: 1fr; }
}
</style>
