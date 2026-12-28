<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Copy, Pencil, Plus, RefreshCw, Search, Sparkles, Target } from 'lucide-vue-next'
import { api } from '@/api'
import type { Script, Task } from '@/api/types'
import { toast } from '@/composables/feedback'
import { useQueryRef } from '@/composables/useQuerySync'

const router = useRouter()
const tab = useQueryRef<'rubrics' | 'plan'>('tab', ['rubrics', 'plan'], 'rubrics')
const loading = ref(true)
const scripts = ref<Script[]>([])
const tasks = ref<Task[]>([])
const keyword = ref('')
const copyingId = ref<number | null>(null)

const filtered = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  if (!kw) return scripts.value
  return scripts.value.filter((s) => `${s.name} ${s.agentType || ''} ${s.agentCategory || ''}`.toLowerCase().includes(kw))
})

const dimsOf = (s: Script) => (s.rubric?.dims || []).filter((d) => (d.name || '').trim())
const taskRefsOf = (s: Script) => tasks.value.filter((t) => t.scriptId === s.id).length

async function load() {
  loading.value = true
  try {
    const [sc, tk] = await Promise.all([api.listScripts(), api.listTasks()])
    scripts.value = sc
    tasks.value = tk
  } catch (e: any) {
    toast(e.message || '加载能力雷达模板失败', 'error')
  } finally {
    loading.value = false
  }
}
onMounted(load)

function editTemplate(s: Script) {
  router.push({ path: `/admin/rubrics/${s.id}/edit`, query: { from: 'ops' } })
}
async function copyTemplate(s: Script) {
  if (copyingId.value) return
  copyingId.value = s.id
  try {
    await api.copyScript(s.id)
    toast(`已复制「${s.name}」为新的雷达模板`, 'success')
    await load()
  } catch (e: any) {
    toast(e.message || '复制模板失败', 'error')
  } finally {
    copyingId.value = null
  }
}
</script>

<template>
  <div class="page-pad ops">
    <div class="page-head">
      <div>
        <h1 class="page-title">智能运营</h1>
        <p class="page-sub">能力雷达模板库与运营计划（能力雷达模板可编辑并同步到会话剧本）</p>
      </div>
      <div class="head-right">
        <button class="btn btn-soft" :disabled="loading" @click="load"><RefreshCw :size="14" /> 刷新</button>
        <button class="btn btn-primary" @click="router.push('/admin/scripts?new=1')"><Plus :size="14" /> 新建雷达模板</button>
      </div>
    </div>

    <div class="seg-tabs ops-tabs">
      <button class="seg" :class="{ active: tab === 'rubrics' }" @click="tab = 'rubrics'">能力雷达模板</button>
      <button class="seg" :class="{ active: tab === 'plan' }" @click="tab = 'plan'">运营计划</button>
    </div>

    <template v-if="tab === 'rubrics'">
      <div class="ops-toolbar">
        <div class="ops-search">
          <Search :size="14" />
          <input v-model="keyword" placeholder="搜索模板名称 / 智能体分类" />
        </div>
        <span class="ops-count">共 {{ filtered.length }} 个模板 · 被 {{ tasks.length }} 个任务引用</span>
      </div>

      <div v-if="loading" class="ops-state">正在加载模板…</div>
      <div v-else-if="!filtered.length" class="card empty">
        <div class="empty-ico"><Target :size="24" /></div>
        <p>暂无匹配的能力雷达模板</p>
      </div>
      <div v-else class="tpl-grid">
        <div v-for="s in filtered" :key="s.id" class="card tpl-card">
          <div class="tpl-head">
            <span class="tpl-ico"><Target :size="18" /></span>
            <div class="tpl-main">
              <div class="tpl-name">{{ s.name }}</div>
              <div class="tpl-meta">{{ s.agentCategory || '通用' }} · {{ s.agentType || '智能体' }}</div>
            </div>
            <span class="tag" :class="dimsOf(s).length ? 'blue' : 'gray'">{{ dimsOf(s).length }} 个维度</span>
          </div>
          <div class="tpl-dims">
            <template v-if="dimsOf(s).length">
              <span v-for="d in dimsOf(s).slice(0, 4)" :key="d.id" class="tpl-dim">{{ d.name }} <i>{{ d.maxScore }}分</i></span>
              <span v-if="dimsOf(s).length > 4" class="tpl-more">+{{ dimsOf(s).length - 4 }}</span>
            </template>
            <span v-else class="tpl-empty">尚未配置能力维度，点击编辑模板开始配置</span>
          </div>
          <div class="tpl-foot">
            <span class="tpl-ref">引用任务 {{ taskRefsOf(s) }} 个 · 更新于 {{ (s.updatedAt || '').slice(0, 16) }}</span>
            <div class="tpl-ops">
              <button class="btn btn-soft btn-xs" :disabled="copyingId === s.id" @click="copyTemplate(s)">
                <Copy :size="13" /> {{ copyingId === s.id ? '复制中…' : '复制' }}
              </button>
              <button class="btn btn-primary btn-xs" @click="editTemplate(s)"><Pencil :size="13" /> 编辑模板</button>
            </div>
          </div>
        </div>
      </div>
    </template>

    <template v-else>
      <div class="card plan-card">
        <div class="plan-ico"><Sparkles :size="26" /></div>
        <h3>运营计划规划中</h3>
        <p>后续将支持按周期创建学习与考试计划、自动推送任务给学员、按分组设置达标目标并跟踪完成率。当前版本不提供可点击的运营计划创建入口。</p>
        <div class="plan-tags">
          <span class="tag gray">周期学习计划 · 规划中</span>
          <span class="tag gray">自动推送提醒 · 规划中</span>
          <span class="tag gray">分组达标跟踪 · 规划中</span>
        </div>
      </div>
    </template>
  </div>
</template>

<style scoped>
.ops { display: flex; flex-direction: column; gap: 14px; }
.page-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; }
.page-title { font-size: 21px; font-weight: 800; color: #1b2a44; margin: 0; }
.page-sub { margin: 5px 0 0; font-size: 12.5px; color: #8b99ad; }
.head-right { display: flex; gap: 8px; }
.ops-tabs { align-self: flex-start; }
.ops-toolbar { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.ops-search { display: flex; align-items: center; gap: 7px; height: 34px; padding: 0 11px; width: 300px; background: #fff; border: 1px solid #e6ecf6; border-radius: 9px; color: #98a4b8; }
.ops-search input { flex: 1; border: none; background: transparent; outline: none; font-size: 12.5px; color: #26364e; }
.ops-count { font-size: 12px; color: #8b99ad; }
.ops-state { padding: 40px; text-align: center; font-size: 13px; color: #93a0b4; }
.tpl-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 13px; }
.tpl-card { padding: 15px 16px; display: flex; flex-direction: column; gap: 11px; }
.tpl-head { display: flex; align-items: flex-start; gap: 10px; }
.tpl-ico { width: 36px; height: 36px; border-radius: 10px; background: #edf3ff; color: #3b74f5; display: inline-flex; align-items: center; justify-content: center; flex: none; }
.tpl-main { flex: 1; min-width: 0; }
.tpl-name { font-size: 14.5px; font-weight: 700; color: #1f2d44; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.tpl-meta { margin-top: 3px; font-size: 11.5px; color: #8b99ad; }
.tpl-dims { display: flex; flex-wrap: wrap; gap: 6px; min-height: 26px; align-items: center; }
.tpl-dim { font-size: 11.5px; background: #f4f7fc; color: #46566e; border-radius: 6px; padding: 3px 8px; }
.tpl-dim i { font-style: normal; color: #2f6bff; font-weight: 600; }
.tpl-more { font-size: 11.5px; color: #8b99ad; }
.tpl-empty { font-size: 12px; color: #a3aebe; }
.tpl-foot { display: flex; align-items: center; justify-content: space-between; gap: 8px; border-top: 1px dashed #edf1f8; padding-top: 10px; }
.tpl-ref { font-size: 11.5px; color: #98a4b8; }
.tpl-ops { display: flex; gap: 6px; flex: none; }
.btn-xs { height: 30px; padding: 0 11px; font-size: 12px; display: inline-flex; align-items: center; gap: 4px; }
.plan-card { padding: 40px 24px; text-align: center; display: flex; flex-direction: column; align-items: center; gap: 10px; }
.plan-ico { width: 58px; height: 58px; border-radius: 50%; background: #f2efff; color: #7c63f0; display: inline-flex; align-items: center; justify-content: center; }
.plan-card h3 { margin: 4px 0 0; font-size: 16px; color: #1f2d44; }
.plan-card p { margin: 0; max-width: 520px; font-size: 12.5px; color: #7b8aa0; line-height: 1.8; }
.plan-tags { display: flex; gap: 8px; flex-wrap: wrap; justify-content: center; margin-top: 6px; }

@media (max-width: 1000px) {
  .tpl-grid { grid-template-columns: 1fr; }
}
</style>
