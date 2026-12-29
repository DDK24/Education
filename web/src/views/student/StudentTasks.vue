<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ChevronLeft, ChevronRight, Search } from 'lucide-vue-next'
import { api } from '@/api'
import type { StudentTaskItem } from '@/api/types'
import { toast } from '@/composables/feedback'
import { modeLabel } from '@/utils/display'

const route = useRoute()
const router = useRouter()

const loading = ref(true)
const tasks = ref<StudentTaskItem[]>([])
const keyword = ref(String(route.query.keyword || ''))
const appliedKeyword = ref(keyword.value)
const statusFilter = ref<'all' | 'ongoing' | 'done'>(['all', 'ongoing', 'done'].includes(String(route.query.status)) ? (route.query.status as any) : 'all')
const page = ref(Math.max(1, Number(route.query.page) || 1))
const PAGE_SIZE = 8

function syncQuery() {
  router.replace({
    path: route.path,
    query: {
      ...(appliedKeyword.value ? { keyword: appliedKeyword.value } : {}),
      ...(statusFilter.value !== 'all' ? { status: statusFilter.value } : {}),
      ...(page.value > 1 ? { page: String(page.value) } : {}),
    },
  })
}

watch([statusFilter], () => {
  page.value = 1
  syncQuery()
})
watch(page, syncQuery)

function doSearch() {
  appliedKeyword.value = keyword.value.trim()
  page.value = 1
  syncQuery()
}

const counts = computed(() => {
  const kw = appliedKeyword.value.toLowerCase()
  const base = tasks.value.filter((t) => !kw || `${t.name} ${t.desc || ''} ${t.group || ''}`.toLowerCase().includes(kw))
  return {
    all: base.length,
    ongoing: base.filter((t) => t.status === '进行中').length,
    done: base.filter((t) => t.progress?.requirementStatus === '已通过').length,
  }
})

const filtered = computed(() => {
  const kw = appliedKeyword.value.toLowerCase()
  return tasks.value.filter((t) => {
    if (kw && !`${t.name} ${t.desc || ''} ${t.group || ''}`.toLowerCase().includes(kw)) return false
    const passed = t.progress?.requirementStatus === '已通过'
    if (statusFilter.value === 'ongoing' && t.status !== '进行中') return false
    if (statusFilter.value === 'done' && !passed) return false
    return true
  })
})
const totalPages = computed(() => Math.max(1, Math.ceil(filtered.value.length / PAGE_SIZE)))
const paged = computed(() => filtered.value.slice((page.value - 1) * PAGE_SIZE, page.value * PAGE_SIZE))
watch(totalPages, (n) => {
  if (page.value > n) page.value = n
})

const covers = [
  { bg: '#1657e9' },
  { bg: '#0e8a76' },
  { bg: '#b97413' },
  { bg: '#6b4fd8' },
]
function coverStyle(i: number) {
  return { background: covers[i % covers.length].bg }
}
function coverTitle(t: StudentTaskItem) {
  const name = t.name || '实战对练'
  return name.length > 8 ? name.slice(2) : name
}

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

onMounted(load)
</script>

<template>
  <div class="page-pad stasks">
    <div class="page-head">
      <div>
        <h1 class="page-title">大模型陪练</h1>
        <p class="page-sub">把每一次练习当作真实通话：选一个任务，读懂要求，然后开始。</p>
      </div>
      <div class="page-actions">
        <button class="btn btn-outline" :disabled="loading" @click="load">刷新</button>
        <button class="btn btn-primary" @click="router.push('/student/reports')">查看练习记录</button>
      </div>
    </div>

    <div class="toolbar">
      <div class="fig-tabs">
        <button class="fig-tab" :class="{ active: statusFilter === 'all' }" @click="statusFilter = 'all'">
          全部任务 <b>{{ counts.all }}</b>
        </button>
        <button class="fig-tab" :class="{ active: statusFilter === 'ongoing' }" @click="statusFilter = 'ongoing'">
          进行中 <b>{{ counts.ongoing }}</b>
        </button>
        <button class="fig-tab" :class="{ active: statusFilter === 'done' }" @click="statusFilter = 'done'">
          已完成 <b>{{ counts.done }}</b>
        </button>
      </div>
      <div class="toolbar-right">
        <div class="search-box">
          <Search :size="14" />
          <input v-model="keyword" placeholder="搜索任务名称或描述" @keyup.enter="doSearch" />
        </div>
        <button class="btn btn-outline search-btn" @click="doSearch">查询</button>
      </div>
    </div>

    <div v-if="loading" class="task-grid">
      <div v-for="i in 2" :key="i" class="card sk-card"></div>
    </div>

    <div v-else-if="paged.length" class="task-grid">
      <div v-for="(t, i) in paged" :key="t.id" class="task-card" @click="goPrepare(t)">
        <div class="tc-cover" :style="coverStyle(i)">
          <div class="tc-cover-title">{{ coverTitle(t) }}</div>
          <div class="tc-cover-sub">{{ modeLabel(t.mode) }} · 实战对练</div>
        </div>
        <div class="tc-body">
          <div class="tc-name">{{ t.name }}</div>
          <p class="tc-desc">{{ t.desc || t.background || '暂无任务说明' }}</p>
          <div class="tc-tags">
            <span class="tag blue">{{ modeLabel(t.mode) }}</span>
            <span class="tag gray">{{ t.practicedCount ?? 0 }} 人练过</span>
          </div>
          <div class="tc-progress">
            <div class="tc-progress-row">
              <div class="tc-progress-label">
                我的进度
                <b>{{ t.progress?.completedTimes || 0 }} / {{ t.requiredTimes }} 次</b>
              </div>
              <button class="link" @click.stop="goPrepare(t)">开始对练 →</button>
            </div>
            <div class="tc-bar">
              <i
                :class="{ done: t.progress?.requirementStatus === '已通过' }"
                :style="{ width: Math.min(100, ((t.progress?.completedTimes || 0) / Math.max(1, t.requiredTimes)) * 100) + '%' }"
              ></i>
            </div>
          </div>
        </div>
      </div>
    </div>

    <div v-else class="empty-wrap">
      <div class="empty">
        <div class="empty-ico"><Search :size="24" /></div>
        <p>{{ tasks.length ? '没有符合筛选条件的任务' : '暂无可练习的任务，请等待老师发布' }}</p>
      </div>
    </div>

    <div class="task-foot">共 {{ filtered.length }} 个任务 · 点击任务卡片或「开始对练」进入准备页</div>

    <div v-if="!loading && filtered.length > PAGE_SIZE" class="pagination">
      <span class="pg-total">共 {{ filtered.length }} 条</span>
      <button class="pg-num" :class="{ disabled: page <= 1 }" @click="page > 1 && page--"><ChevronLeft :size="14" /></button>
      <button v-for="n in totalPages" :key="n" class="pg-num" :class="{ active: page === n }" @click="page = n">{{ n }}</button>
      <button class="pg-num" :class="{ disabled: page >= totalPages }" @click="page < totalPages && page++"><ChevronRight :size="14" /></button>
    </div>
  </div>
</template>

<style scoped>
.stasks { display: flex; flex-direction: column; }

.toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 16px;
}
.fig-tab b { font-weight: 700; font-size: 11.5px; color: #9b978d; }
.fig-tab.active b { color: #1657e9; }
.toolbar-right { display: flex; align-items: center; gap: 8px; }
.search-box {
  display: flex;
  align-items: center;
  gap: 7px;
  height: 36px;
  width: 220px;
  padding: 0 12px;
  background: #fffdf9;
  border: 1px solid #e1dbcb;
  border-radius: 10px;
  color: #9b978d;
}
.search-box:focus-within { border-color: #1657e9; }
.search-box input { flex: 1; border: none; outline: none; background: transparent; font-size: 12.5px; color: #16181c; min-width: 0; }
.search-box input::placeholder { color: #9b978d; }
.search-btn { height: 36px; padding: 0 18px; }

.task-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 20px; }
.task-card {
  background: #fffdf9;
  border: 1px solid #e1dbcb;
  border-radius: 16px;
  padding: 16px;
  cursor: pointer;
  transition: all 0.16s;
}
.task-card:hover { box-shadow: 0 12px 30px rgba(23, 23, 28, 0.09); transform: translateY(-1px); }
.tc-cover {
  height: 118px;
  border-radius: 12px;
  padding: 26px 20px 14px;
  display: flex;
  flex-direction: column;
  justify-content: space-between;
}
.tc-cover-title {
  font-family: var(--font-serif);
  font-size: 26px;
  font-weight: 700;
  color: #fff;
  line-height: 1.22;
}
.tc-cover-sub { font-size: 11px; color: rgba(255, 255, 255, 0.86); }
.tc-body { padding: 20px 4px 2px; }
.tc-name { font-size: 17px; font-weight: 700; color: #16181c; line-height: 1.5; }
.tc-desc {
  margin: 5px 0 0;
  font-size: 12.5px;
  line-height: 1.65;
  color: #77736a;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  min-height: 41px;
}
.tc-tags { margin-top: 14px; display: flex; align-items: center; gap: 8px; }
.tc-progress { margin-top: 24px; padding-top: 16px; border-top: 1px solid #eae5d9; }
.tc-progress-row { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.tc-progress-label { font-size: 11.5px; color: #77736a; display: flex; align-items: baseline; gap: 8px; }
.tc-progress-label b { font-family: var(--font-serif); font-size: 14px; font-weight: 700; color: #16181c; }
.tc-bar { margin-top: 12px; height: 6px; border-radius: 3px; background: #eae5d9; overflow: hidden; }
.tc-bar i { display: block; height: 100%; border-radius: 3px; background: #1657e9; transition: width 0.3s; }
.tc-bar i.done { background: #0e8a76; }
.task-foot { margin-top: 18px; font-size: 12px; color: #9b978d; }
.sk-card { height: 372px; border-radius: 16px; background: linear-gradient(90deg, #efeae0 25%, #faf8f3 37%, #efeae0 63%); background-size: 400% 100%; animation: sk 1.2s ease infinite; }
@keyframes sk { 0% { background-position: 100% 0; } 100% { background-position: 0 0; } }

@media (max-width: 980px) {
  .task-grid { grid-template-columns: 1fr; }
  .search-box { width: 170px; }
}
</style>
