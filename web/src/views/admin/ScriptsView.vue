<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Check,
  ChevronDown,
  Copy,
  MessageSquare,
  Pencil,
  Plus,
  PlusCircle,
  Search,
  Trash2,
} from 'lucide-vue-next'
import Pagination from '@/components/Pagination.vue'
import NewScriptDialog from './components/NewScriptDialog.vue'
import GroupSidebar from '@/components/GroupSidebar.vue'
import MoveGroupDialog from '@/components/MoveGroupDialog.vue'
import ScriptEditorModal from './components/ScriptEditorModal.vue'
import { api } from '@/api'
import type { Script } from '@/api/types'
import { confirmDialog, toast } from '@/composables/feedback'

const route = useRoute()
const router = useRouter()

const scripts = ref<Script[]>([])
const loading = ref(true)
const keyword = ref('')
const appliedKeyword = ref('')
const group = ref<'all' | string>('all')
const groupKeyword = ref('')
const selected = ref<number[]>([])
const page = ref(1)
const pageSize = ref(20)
const batchOpen = ref(false)
const moveOpen = ref(false)
const groupRef = ref<any>(null)

const newOpen = ref(false)
const metaOpen = ref(false)
const metaTarget = ref<Script | null>(null)
const editorOpen = ref(false)
const editorScript = ref<Script | null>(null)
const editorRef = ref<any>(null)

const groups = computed(() => {
  const map = new Map<string, number>()
  for (const s of scripts.value) {
    const g = s.group || '未分组'
    map.set(g, (map.get(g) || 0) + 1)
  }
  return Array.from(map, ([name, count]) => ({ name, count })).filter((g) => !groupKeyword.value || g.name.includes(groupKeyword.value))
})

const filtered = computed(() => {
  return scripts.value.filter((s) => {
    const kwOk = !appliedKeyword.value || s.name.includes(appliedKeyword.value)
    const groupOk = group.value === 'all' || (s.group || '未分组') === group.value
    return kwOk && groupOk
  })
})
const paged = computed(() => {
  const start = (page.value - 1) * pageSize.value
  return filtered.value.slice(start, start + pageSize.value)
})
const allChecked = computed(() => paged.value.length > 0 && paged.value.every((s) => selected.value.includes(s.id)))
watch([appliedKeyword, group, pageSize], () => {
  page.value = 1
})

async function loadScripts(keep = false) {
  try {
    const list = await api.listScripts()
    scripts.value = list
    if (!keep) selected.value = selected.value.filter((id) => list.some((s) => s.id === id))
  } catch (e: any) {
    toast(e.message || '加载失败', 'error')
  } finally {
    loading.value = false
  }
}

onMounted(async () => {
  await loadScripts()
  const editId = Number(route.query.edit)
  if (editId) {
    const target = scripts.value.find((s) => s.id === editId)
    if (target) openEditor(target)
    router.replace({ path: '/admin/scripts' })
  }
})

function search() {
  appliedKeyword.value = keyword.value.trim()
  page.value = 1
}
function selectAll() {
  if (allChecked.value) {
    selected.value = selected.value.filter((id) => !paged.value.some((s) => s.id === id))
  } else {
    for (const s of paged.value) if (!selected.value.includes(s.id)) selected.value.push(s.id)
  }
}
function toggleSelect(id: number) {
  const i = selected.value.indexOf(id)
  if (i >= 0) selected.value.splice(i, 1)
  else selected.value.push(id)
}
function clearSelected() {
  selected.value = []
}
async function batchDelete() {
  batchOpen.value = false
  if (!selected.value.length) {
    toast('请先选择要删除的剧本', 'error')
    return
  }
  const ok = await confirmDialog({
    title: '批量删除剧本',
    message: `确定删除已选中的 ${selected.value.length} 个剧本吗？删除后不可恢复。`,
    okText: '删除',
    danger: true,
  })
  if (!ok) return
  const ids = [...selected.value]
  const failed: string[] = []
  for (const id of ids) {
    try {
      await api.deleteScript(id)
    } catch (e: any) {
      const s = scripts.value.find((x) => x.id === id)
      failed.push(`${s?.name || id}：${e.message}`)
    }
  }
  selected.value = []
  await loadScripts()
  if (failed.length) toast(failed[0], 'error')
  else toast('删除成功', 'success')
}
async function removeScript(s: Script) {
  const ok = await confirmDialog({
    title: '删除剧本',
    message: `确定删除剧本「${s.name}」吗？删除后剧本配置与话术框架将无法恢复。`,
    okText: '删除',
    danger: true,
  })
  if (!ok) return
  try {
    await api.deleteScript(s.id)
    toast('删除成功', 'success')
    await loadScripts()
  } catch (e: any) {
    toast(e.message || '删除失败', 'error')
  }
}
async function copyScript(s: Script) {
  try {
    const copied = await api.copyScript(s.id)
    await loadScripts()
    toast(`已复制为「${copied.name}」`, 'success')
  } catch (e: any) {
    toast(e.message || '复制失败', 'error')
  }
}
function openEditor(s: Script) {
  editorScript.value = s
  editorOpen.value = true
}
function onCreated(s: Script) {
  openEditor(s)
  loadScripts()
}
function onEditMeta() {
  if (!editorScript.value) return
  metaTarget.value = editorScript.value
  metaOpen.value = true
}
function onMetaUpdated(updated: Script) {
  editorScript.value = { ...(editorScript.value as Script), ...updated }
  editorRef.value?.updateMeta(updated)
  loadScripts(true)
}
function onEditorSaved(updated: Script) {
  editorScript.value = updated
  loadScripts(true)
}
function onEditorClosed(v: boolean) {
  editorOpen.value = v
  if (!v) {
    editorScript.value = null
    loadScripts()
  }
}
function createTaskFromScript(s: Script) {
  router.push({ path: '/admin/tasks/new', query: { scriptId: String(s.id) } })
}
function openMove() {
  batchOpen.value = false
  if (!selected.value.length) {
    toast('请先选择要移动分组的剧本', 'error')
    return
  }
  moveOpen.value = true
}
function onMoved() {
  selected.value = []
  loadScripts()
}
</script>

<template>
  <div class="scripts page-pad">
    <div class="page-head">
      <div>
        <h1 class="page-title">大模型陪练</h1>
        <p class="page-sub">剧本定义「怎么聊」，会话任务定义「谁来练、练几次、多少分算过」。先配好剧本，再发布任务。</p>
      </div>
      <div class="page-actions">
        <button class="btn btn-primary" @click="newOpen = true">＋ 新建剧本</button>
      </div>
    </div>

    <div class="fig-tabs lib-tabs">
      <button class="fig-tab active">剧本库 {{ scripts.length }}</button>
      <button class="fig-tab" @click="router.push('/admin/tasks')">会话任务</button>
    </div>

    <div class="scripts-card">
      <!-- 左侧分组 -->
      <GroupSidebar
        ref="groupRef"
        kind="script"
        :items="scripts"
        :total="scripts.length"
        :active="group"
        @update:active="group = $event; page = 1"
        @changed="loadScripts(true)"
      />

      <!-- 右侧内容 -->
      <div class="scripts-main">
        <div class="toolbar">
          <button class="check-item" @click="selectAll">
            <span class="cbx" :class="{ on: allChecked }"><Check v-if="allChecked" :size="11" :stroke-width="3" /></span>
            全选
          </button>
          <button class="link plain" @click="clearSelected">清空已选</button>
          <span class="tb-label">剧本名称</span>
          <input v-model="keyword" class="ipt tb-input" placeholder="请输入剧本名称" @keyup.enter="search" />
          <button class="btn btn-primary btn-sm" @click="search">查询</button>
          <div class="batch-wrap">
            <button class="btn btn-soft batch-btn" @click="batchOpen = !batchOpen">
              批量操作 <ChevronDown :size="13" />
            </button>
            <transition name="fade">
              <div v-if="batchOpen" class="batch-menu" @mouseleave="batchOpen = false">
                <button @click="batchDelete">批量删除 <span v-if="selected.length">（{{ selected.length }}）</span></button>
                <button @click="openMove">批量移动分组 <span v-if="selected.length">（{{ selected.length }}）</span></button>
              </div>
            </transition>
          </div>
        </div>

        <div v-if="paged.length" class="cards">
          <div
            v-for="s in paged"
            :key="s.id"
            class="script-card"
            :class="{ selected: selected.includes(s.id) }"
            @click="openEditor(s)"
          >
            <div class="sc-top">
              <div class="sc-icon" :class="s.id % 2 === 0 ? 'green' : 'blue'">{{ s.name.slice(0, 1) }}</div>
              <div class="sc-head">
                <div class="sc-title">{{ s.name }}</div>
                <div class="sc-desc">{{ s.scene?.scene || s.scene?.task || '暂无场景说明' }}</div>
              </div>
              <button class="cbx-btn" @click.stop="toggleSelect(s.id)">
                <span class="cbx" :class="{ on: selected.includes(s.id) }">
                  <Check v-if="selected.includes(s.id)" :size="11" :stroke-width="3" />
                </span>
              </button>
            </div>
            <div class="sc-tags">
              <span class="tag blue">{{ s.agentCategory || '通用' }}</span>
              <span class="tag gray">{{ s.roleIds?.length || 0 }} 个角色</span>
              <span class="tag gray">{{ s.framework?.nodes?.length || 0 }} 个会话节点</span>
              <span class="tag green">启用中</span>
            </div>
            <div class="sc-meta">
              <div class="sc-col"><span>剧本 ID</span><b>{{ s.id }}</b></div>
              <div class="sc-col"><span>关联任务</span><b>{{ s.scriptTags?.[0] || '—' }}</b></div>
              <div class="sc-col"><span>最近更新</span><b>{{ (s.updatedAt || '').slice(0, 16) }}</b></div>
            </div>
            <div class="sc-actions">
              <button class="link" @click.stop="openEditor(s)">配置剧本 →</button>
              <div class="sc-icons">
                <button class="edit-btn" @click.stop="openEditor(s)">编辑</button>
                <button class="icon-btn" title="删除" @click.stop="removeScript(s)"><Trash2 :size="14" /></button>
                <button class="icon-btn" title="复制" @click.stop="copyScript(s)"><Copy :size="14" /></button>
                <button class="icon-btn" title="由剧本创建任务" @click.stop="createTaskFromScript(s)"><MessageSquare :size="14" /></button>
              </div>
            </div>
          </div>
        </div>
        <div v-else class="empty big-empty">
          <div class="empty-ico"><Search :size="20" /></div>
          <span>{{ loading ? '正在加载剧本…' : '暂无剧本，点击右上角「新建剧本」开始创建' }}</span>
        </div>

        <Pagination v-model:page="page" v-model:page-size="pageSize" :total="filtered.length" :page-sizes="[10, 20, 50]" />
      </div>
    </div>

    <MoveGroupDialog v-model="moveOpen" kind="script" :ids="selected" @moved="onMoved" />
    <NewScriptDialog v-model="newOpen" @created="onCreated" />
    <NewScriptDialog v-model="metaOpen" :script="metaTarget" @updated="onMetaUpdated" />
    <ScriptEditorModal
      ref="editorRef"
      :model-value="editorOpen"
      :script="editorScript"
      @update:model-value="onEditorClosed"
      @saved="onEditorSaved"
      @edit-meta="onEditMeta"
    />
  </div>
</template>

<style scoped>
.lib-tabs { margin-bottom: 16px; }
.scripts-card { display: flex; align-items: flex-start; gap: 18px; min-height: 560px; }
.scripts-card :deep(.groups) {
  width: 208px;
  flex: none;
  background: #fffdf9;
  border: 1px solid #e1dbcb;
  border-radius: 16px;
  padding: 14px 12px;
  align-self: flex-start;
}
.scripts-card :deep(.group-row) {
  border-radius: 10px;
  height: 38px;
  padding: 0 12px;
  margin-bottom: 4px;
  font-size: 13.5px;
  color: #77736a;
}
.scripts-card :deep(.group-row:hover) { background: #f4f1ea; }
.scripts-card :deep(.group-row.active) { background: #16181c; color: #fff; font-weight: 700; }
.scripts-card :deep(.group-row.active .g-count) { color: #a2a5ac; }
.scripts-card :deep(.group-row.sub) { padding-left: 14px; }
.scripts-card :deep(.g-add) { color: #1657e9; }
.scripts-card :deep(.group-search input) {
  height: 34px;
  border: 1px solid #e1dbcb;
  border-radius: 9px;
  background: #f9f7f2;
  padding: 0 10px;
}

.scripts-main { flex: 1; min-width: 0; display: flex; flex-direction: column; }
.toolbar { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; margin-bottom: 4px; }
.check-item { display: inline-flex; align-items: center; gap: 6px; font-size: 12.5px; color: #77736a; }
.cbx {
  width: 14px; height: 14px; border-radius: 4px; border: 1px solid #c9c2b3; background: #fffdf9;
  display: inline-flex; align-items: center; justify-content: center; color: #fff; transition: all 0.12s; flex: none;
}
.cbx.on { background: #1657e9; border-color: #1657e9; }
.tb-label { display: none; }
.tb-input { width: 200px; height: 36px; background: #fffdf9; }
.btn-sm { height: 36px; padding: 0 18px; }
.batch-wrap { position: relative; margin-left: auto; }
.batch-btn { height: 36px; border-radius: 10px; font-size: 13px; padding: 0 14px; background: #fffdf9; border: 1px solid #d3ccba; color: #2b2f36; font-weight: 700; }
.batch-menu {
  position: absolute; right: 0; top: 42px; min-width: 156px; background: #fffdf9; border-radius: 12px; padding: 6px;
  box-shadow: 0 14px 34px rgba(23, 23, 28, 0.14); border: 1px solid #e1dbcb; z-index: 20;
}
.batch-menu button { display: block; width: 100%; text-align: left; padding: 8px 10px; border-radius: 8px; font-size: 12.5px; color: #2b2f36; }
.batch-menu button:hover { background: #f4f1ea; color: #1657e9; }

.cards { display: grid; grid-template-columns: 1fr 1fr; gap: 18px; margin-top: 12px; align-content: start; flex: 1; }
.script-card {
  position: relative;
  border-radius: 16px;
  padding: 22px 22px 16px;
  min-height: 220px;
  background: #fffdf9;
  border: 1px solid #e1dbcb;
  cursor: pointer;
  transition: all 0.18s;
  display: flex;
  flex-direction: column;
}
.script-card:hover { box-shadow: 0 12px 30px rgba(23, 23, 28, 0.08); transform: translateY(-1px); }
.script-card.selected { border-color: #1657e9; }
.sc-top { display: flex; align-items: flex-start; gap: 12px; }
.sc-icon {
  width: 40px; height: 40px; border-radius: 11px; background: #e9efff; color: #0f42bc;
  display: flex; align-items: center; justify-content: center; font-family: var(--font-serif); font-size: 18px; font-weight: 700; flex: none;
}
.sc-icon.green { background: #e1f2ed; color: #0e8a76; }
.sc-head { flex: 1; min-width: 0; }
.sc-title { font-size: 16px; font-weight: 700; color: #16181c; line-height: 1.4; }
.sc-desc {
  margin-top: 4px; font-size: 12px; color: #77736a; line-height: 1.6;
  display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden;
}
.cbx-btn { padding: 2px; margin-top: 2px; opacity: 0; transition: opacity 0.15s; }
.script-card:hover .cbx-btn, .script-card.selected .cbx-btn { opacity: 1; }
.sc-tags { margin-top: 14px; display: flex; flex-wrap: wrap; gap: 6px; }
.sc-meta { margin-top: 16px; padding-top: 14px; border-top: 1px solid #eae5d9; display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; }
.sc-col { display: flex; flex-direction: column; gap: 3px; min-width: 0; }
.sc-col > span { font-size: 11px; color: #9b978d; }
.sc-col > b { font-size: 12.5px; font-weight: 700; color: #16181c; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.sc-actions { display: flex; align-items: center; justify-content: space-between; margin-top: 14px; min-height: 30px; }
.sc-actions .link { font-size: 12.5px; }
.sc-icons { display: flex; align-items: center; gap: 4px; }
.edit-btn { height: 28px; padding: 0 14px; border-radius: 8px; background: #eae5d9; color: #2b2f36; font-size: 12px; font-weight: 700; }
.edit-btn:hover { background: #e0d9c9; }
.big-empty { flex: 1; }
.scripts-card :deep(.pagination) { margin-top: 16px; }

@media (max-width: 1180px) {
  .cards { grid-template-columns: 1fr; }
}
@media (max-width: 900px) {
  .scripts-card { flex-direction: column; }
  .scripts-card :deep(.groups) { width: 100%; }
}
</style>
