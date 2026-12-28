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
      <div class="page-title"><i class="title-bar"></i>大模型</div>
      <button class="btn btn-primary" @click="newOpen = true"><Plus :size="15" /> 新建剧本</button>
    </div>

    <div class="card scripts-card">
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
              <div class="sc-icon">金</div>
              <div class="sc-title">{{ s.name }}</div>
              <button class="cbx-btn" @click.stop="toggleSelect(s.id)">
                <span class="cbx" :class="{ on: selected.includes(s.id) }">
                  <Check v-if="selected.includes(s.id)" :size="11" :stroke-width="3" />
                </span>
              </button>
            </div>
            <div class="sc-meta">
              <div class="sc-row"><span>剧本ID</span><span class="sc-val">{{ s.id }}</span></div>
              <div class="sc-row"><span>更新时间</span><span class="sc-val">{{ s.updatedAt }} {{ s.creator }}</span></div>
            </div>
            <div class="sc-actions">
              <button class="hover-task" @click.stop="createTaskFromScript(s)">
                <MessageSquare :size="13" /> 会话任务
              </button>
              <div class="sc-icons">
                <button class="icon-btn" title="删除" @click.stop="removeScript(s)"><Trash2 :size="15" /></button>
                <button class="icon-btn" title="编辑" @click.stop="openEditor(s)"><Pencil :size="15" /></button>
                <button class="icon-btn" title="复制" @click.stop="copyScript(s)"><Copy :size="15" /></button>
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
.page-head { display: flex; align-items: center; justify-content: space-between; margin: 6px 2px 14px; }
.page-title { display: flex; align-items: center; gap: 8px; font-size: 15px; font-weight: 600; color: #2c3b52; }
.title-bar { width: 3px; height: 15px; border-radius: 2px; background: var(--blue); display: inline-block; }

.scripts-card { display: flex; min-height: 610px; padding: 16px 20px 12px 0; }
.groups { width: 210px; flex: none; border-right: 1px solid #f1f4fa; padding: 0 14px 0 6px; }
.group-row {
  display: flex; align-items: center; justify-content: space-between; height: 40px; padding: 0 12px;
  border-radius: 8px; cursor: pointer; font-size: 13.5px; color: #36465d; margin-bottom: 4px;
}
.group-row:hover { background: #f6f9ff; }
.group-row.active { background: #eef4ff; color: #253752; font-weight: 600; }
.group-row.sub { height: 38px; font-weight: 400; font-size: 13px; padding-left: 22px; color: #5f6e85; }
.group-row.sub .g-count { color: #98a4b8; font-size: 12px; margin-left: 4px; }
.g-name { flex: 1; }
.g-add { color: var(--blue); display: inline-flex; }
.group-search { margin: 4px 0 12px; }
.group-search input {
  width: 100%; height: 32px; border: 1px solid #e8edf6; border-radius: 6px; padding: 0 10px; font-size: 12.5px; outline: none;
}
.group-search input::placeholder { color: #b6c0cf; }
.group-search input:focus { border-color: var(--blue); }

.scripts-main { flex: 1; min-width: 0; padding: 0 0 0 22px; display: flex; flex-direction: column; }
.toolbar { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; }
.check-item { display: inline-flex; align-items: center; gap: 6px; font-size: 12.5px; color: #5d6d84; }
.cbx {
  width: 14px; height: 14px; border-radius: 3px; border: 1px solid #cfd8e6; background: #fff;
  display: inline-flex; align-items: center; justify-content: center; color: #fff; transition: all 0.12s; flex: none;
}
.cbx.on { background: var(--blue); border-color: var(--blue); }
.tb-label { font-size: 13px; color: #43536b; margin-left: 8px; }
.tb-input { width: 190px; height: 34px; }
.btn-sm { height: 34px; padding: 0 18px; border-radius: 6px; }
.batch-wrap { position: relative; margin-left: auto; }
.batch-btn { height: 34px; border-radius: 6px; font-size: 13px; padding: 0 14px; }
.batch-menu {
  position: absolute; right: 0; top: 40px; min-width: 148px; background: #fff; border-radius: 10px; padding: 6px;
  box-shadow: 0 12px 34px rgba(40, 62, 130, 0.16); border: 1px solid #eef2fa; z-index: 20;
}
.batch-menu button { display: block; width: 100%; text-align: left; padding: 8px 10px; border-radius: 7px; font-size: 12.5px; color: #44546b; }
.batch-menu button:hover { background: #f3f7ff; color: var(--blue); }

.cards { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-top: 16px; align-content: start; flex: 1; }
.script-card {
  position: relative; border-radius: 12px; padding: 16px 18px 12px; min-height: 158px;
  background: linear-gradient(160deg, #fbfdff 0%, #f6f9ff 62%, #eef4ff 100%);
  border: 1px solid #eef2f9; cursor: pointer; transition: all 0.18s; display: flex; flex-direction: column;
}
.script-card:hover { box-shadow: 0 12px 30px rgba(60, 100, 190, 0.12); transform: translateY(-1px); border-color: #dbe7fb; }
.script-card.selected { border-color: #b9d2ff; }
.sc-top { display: flex; align-items: flex-start; gap: 10px; }
.sc-icon {
  width: 38px; height: 38px; border-radius: 10px; background: #eaf2ff; color: #3470ff;
  display: flex; align-items: center; justify-content: center; font-size: 17px; font-weight: 700; flex: none;
}
.sc-title { flex: 1; font-size: 16px; font-weight: 700; color: #213048; padding-top: 6px; }
.cbx-btn { padding: 2px; margin-top: 2px; }
.sc-meta { margin-top: 10px; padding-left: 4px; display: flex; flex-direction: column; gap: 6px; }
.sc-row { display: flex; align-items: center; font-size: 12px; color: #95a1b5; }
.sc-row > span:first-child { width: 76px; flex: none; }
.sc-val { color: #7c8aa0; flex: 1; text-align: right; padding-right: 6px; font-size: 12px; }
.sc-actions { display: flex; align-items: center; justify-content: space-between; margin-top: auto; min-height: 30px; }
.hover-task {
  display: inline-flex; align-items: center; gap: 4px; height: 26px; padding: 0 12px; border-radius: 999px;
  background: linear-gradient(135deg, #6aa0ff, #2f6bff); color: #fff; font-size: 12px; font-weight: 600;
  box-shadow: 0 5px 12px rgba(47, 107, 255, 0.26); opacity: 0; transform: translateY(4px); transition: all 0.18s;
}
.script-card:hover .hover-task { opacity: 1; transform: translateY(0); }
.sc-icons { display: flex; gap: 2px; opacity: 0; transition: opacity 0.18s; }
.script-card:hover .sc-icons { opacity: 1; }
.big-empty { flex: 1; }
.scripts-card :deep(.pagination) { margin-top: auto; }
</style>
