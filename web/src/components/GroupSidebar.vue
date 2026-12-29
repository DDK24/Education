<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { Pencil, PlusCircle, Trash2 } from 'lucide-vue-next'
import Modal from '@/components/Modal.vue'
import { api } from '@/api'
import type { GroupInfo } from '@/api/types'
import { confirmDialog, toast } from '@/composables/feedback'

const props = defineProps<{
  kind: 'script' | 'task'
  items: { group?: string }[]
  total: number
  active: string
}>()
const emit = defineEmits<{
  (e: 'update:active', v: string): void
  (e: 'changed'): void
}>()

const groups = ref<GroupInfo[]>([])
const keyword = ref('')
const loading = ref(false)
const modal = ref({ open: false, mode: 'create' as 'create' | 'rename', oldName: '', value: '', saving: false })
const inputEl = ref<HTMLInputElement | null>(null)

const counts = computed(() => {
  const map = new Map<string, number>()
  for (const it of props.items) {
    const g = it.group || '未分组'
    map.set(g, (map.get(g) || 0) + 1)
  }
  return map
})

const displayGroups = computed(() => {
  const names: string[] = []
  for (const g of groups.value) if (!names.includes(g.name)) names.push(g.name)
  for (const name of counts.value.keys()) if (!names.includes(name)) names.push(name)
  if (!names.includes('未分组')) names.unshift('未分组')
  const ordered = ['未分组', ...names.filter((n) => n !== '未分组')]
  const kw = keyword.value.trim()
  return ordered
    .map((name) => ({ name, count: counts.value.get(name) || 0 }))
    .filter((g) => !kw || g.name.includes(kw))
})

async function load() {
  loading.value = true
  try {
    groups.value = await api.listGroups(props.kind)
  } catch (e) {
    /* 列表加载失败时仍按现有条目分组展示 */
  } finally {
    loading.value = false
  }
}
watch(
  () => props.kind,
  () => {
    keyword.value = ''
    load()
  }
)
load()
defineExpose({ load })

function select(name: string) {
  emit('update:active', name)
}
function openCreate() {
  modal.value = { open: true, mode: 'create', oldName: '', value: '', saving: false }
  focusInput()
}
function openRename(g: GroupInfo, e: Event) {
  e.stopPropagation()
  if (g.name === '未分组') {
    toast('内置分组「未分组」不可重命名', 'info')
    return
  }
  modal.value = { open: true, mode: 'rename', oldName: g.name, value: g.name, saving: false }
  focusInput()
}
function focusInput() {
  window.setTimeout(() => {
    inputEl.value?.focus()
    inputEl.value?.select()
  }, 60)
}
async function submitModal() {
  const value = modal.value.value.trim()
  if (!value) {
    toast('请输入分组名称', 'error')
    return
  }
  if (modal.value.saving) return
  modal.value.saving = true
  try {
    if (modal.value.mode === 'create') {
      await api.createGroup(props.kind, value)
      toast(`分组「${value}」已创建`, 'success')
    } else {
      await api.renameGroup(props.kind, modal.value.oldName, value)
      toast('分组已重命名', 'success')
      if (props.active === modal.value.oldName) emit('update:active', value)
    }
    modal.value.open = false
    await load()
    emit('changed')
  } catch (e: any) {
    toast(e.message || '操作失败', 'error')
  } finally {
    modal.value.saving = false
  }
}
async function removeGroup(g: GroupInfo, e: Event) {
  e.stopPropagation()
  if (g.name === '未分组') {
    toast('内置分组「未分组」不可删除', 'info')
    return
  }
  const label = props.kind === 'script' ? '剧本' : '任务'
  const ok = await confirmDialog({
    title: '删除分组',
    message: `确定删除分组「${g.name}」吗？该分组下的 ${g.count} 个${label}将移入「未分组」。`,
    okText: '删除',
    danger: true,
  })
  if (!ok) return
  try {
    const res = await api.deleteGroup(props.kind, g.name)
    toast(res.moved ? `分组已删除，${res.moved} 项已移入未分组` : '分组已删除', 'success')
    if (props.active === g.name) emit('update:active', 'all')
    await load()
    emit('changed')
  } catch (e: any) {
    toast(e.message || '删除失败', 'error')
  }
}
</script>

<template>
  <aside class="groups">
    <div class="group-row" :class="{ active: props.active === 'all' }" @click="select('all')">
      <span class="g-name">全部{{ kind === 'script' ? '剧本' : '任务' }} ({{ total }})</span>
      <button class="g-add" title="新建分组" @click.stop="openCreate"><PlusCircle :size="17" /></button>
    </div>
    <div class="group-search">
      <input v-model="keyword" placeholder="请输入分组名称" />
    </div>
    <div
      v-for="g in displayGroups"
      :key="g.name"
      class="group-row sub"
      :class="{ active: props.active === g.name }"
      @click="select(g.name)"
    >
      <span class="g-name">{{ g.name }}</span>
      <span class="g-count">({{ g.count }})</span>
      <span class="g-ops">
        <button class="g-op" title="重命名分组" @click="openRename(g, $event)"><Pencil :size="12" /></button>
        <button v-if="g.name !== '未分组'" class="g-op danger" title="删除分组" @click="removeGroup(g, $event)"><Trash2 :size="12" /></button>
      </span>
    </div>
    <div v-if="!displayGroups.length && !loading" class="g-empty">没有匹配的分组</div>

    <Modal
      :model-value="modal.open"
      :title="modal.mode === 'create' ? '新建分组' : '重命名分组'"
      width="420px"
      @update:model-value="modal.open = $event"
    >
      <div class="gm-body">
        <label class="gm-label">分组名称</label>
        <input
          ref="inputEl"
          v-model="modal.value"
          class="ipt gm-ipt"
          maxlength="30"
          placeholder="请输入分组名称（最多 30 字）"
          @keyup.enter="submitModal"
        />
        <div class="gm-tip">
          {{ modal.mode === 'create' ? '新建分组后，可通过「批量移动分组」把条目移入该分组' : '重命名后，该分组下的条目会同步使用新名称' }}
        </div>
      </div>
      <template #footer>
        <button class="pill-btn white" @click="modal.open = false">取消</button>
        <button class="pill-btn" :disabled="modal.saving" @click="submitModal">{{ modal.saving ? '保存中…' : '保存' }}</button>
      </template>
    </Modal>
  </aside>
</template>

<style scoped>
.groups { width: 210px; flex: none; border-right: 1px solid #FAF8F3; padding: 0 14px 0 6px; }
.group-row {
  display: flex; align-items: center; justify-content: space-between; gap: 4px; height: 40px; padding: 0 12px;
  border-radius: 8px; cursor: pointer; font-size: 13.5px; color: #2B2F36; margin-bottom: 4px;
}
.group-row:hover { background: #FAF8F3; }
.group-row.active { background: #E9EFFF; color: #0F42BC; font-weight: 600; }
.group-row.sub { height: 38px; font-weight: 400; font-size: 13px; padding-left: 22px; color: #77736A; }
.group-row.sub .g-count { color: #9B978D; font-size: 12px; margin-left: 2px; }
.g-name { flex: 1; min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.g-add { color: var(--blue); display: inline-flex; flex: none; }
.g-ops { display: none; align-items: center; gap: 2px; flex: none; }
.group-row.sub:hover .g-ops { display: inline-flex; }
.group-row.sub:hover .g-count { display: none; }
.g-op { width: 22px; height: 22px; border-radius: 6px; display: inline-flex; align-items: center; justify-content: center; color: #77736A; }
.g-op:hover { background: #E9EFFF; color: var(--blue); }
.g-op.danger:hover { background: #FDECEA; color: #C0392B; }
.group-search { margin: 4px 0 12px; }
.group-search input {
  width: 100%; height: 32px; border: 1px solid #EFEADF; border-radius: 6px; padding: 0 10px; font-size: 12.5px; outline: none;
}
.group-search input::placeholder { color: #9B978D; }
.group-search input:focus { border-color: var(--blue); }
.g-empty { font-size: 12px; color: #9B978D; text-align: center; padding: 12px 0; }
.gm-body { padding: 6px 0 2px; }
.gm-label { display: block; font-size: 13px; color: #2B2F36; margin-bottom: 8px; }
.gm-ipt { width: 100%; height: 40px; }
.gm-tip { margin-top: 9px; font-size: 11.5px; color: #9B978D; line-height: 1.6; }
</style>
