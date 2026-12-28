<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { Plus, RefreshCw, Search, Trash2 } from 'lucide-vue-next'
import Modal from '@/components/Modal.vue'
import { api } from '@/api'
import type { AssetItem } from '@/api/types'
import { confirmDialog, toast } from '@/composables/feedback'

const props = defineProps<{ kind: 'material' | 'question' | 'case' }>()

const META: Record<string, { label: string; sub: string; add: string; category: string; contentLabel: string; contentPlaceholder: string; formats: string[] }> = {
  material: {
    label: '素材库',
    sub: '课程与陪练可复用的产品资料、话术卡与视频脚本素材。',
    add: '新增素材',
    category: '金融',
    contentLabel: '素材内容',
    contentPlaceholder: '填写素材正文，如产品要点、话术卡内容、视频脚本等',
    formats: ['文档', '话术卡', '视频', '图片'],
  },
  question: {
    label: '试题库',
    sub: '保险、金融、汽车等业务知识练习与考试题目。',
    add: '新增试题',
    category: '保险基础',
    contentLabel: '题干',
    contentPlaceholder: '请输入题干，例如：保险期间是指（ ）。',
    formats: ['单选', '多选', '判断', '简答'],
  },
  case: {
    label: '案例库',
    sub: '优秀与典型反面案例沉淀，支持学员在案例库中查看学习。',
    add: '新增案例',
    category: '通用',
    contentLabel: '案例内容',
    contentPlaceholder: '描述案例背景、客户情况、关键沟通点与参考处理方式',
    formats: ['文档', '视频'],
  },
}

const meta = computed(() => META[props.kind] || META.material)
const items = ref<AssetItem[]>([])
const loading = ref(true)
const keyword = ref('')
const appliedKeyword = ref('')
const page = ref(1)
const PAGE_SIZE = 9
const paged = computed(() => items.value.slice((page.value - 1) * PAGE_SIZE, page.value * PAGE_SIZE))
const totalPages = computed(() => Math.max(1, Math.ceil(items.value.length / PAGE_SIZE)))
const modalOpen = ref(false)
const saving = ref(false)
const form = reactive({
  title: '',
  category: '',
  content: '',
  optionsText: '',
  answer: '',
  format: '',
})

async function load() {
  loading.value = true
  try {
    items.value = await api.listAssets(props.kind, appliedKeyword.value)
  } catch (e: any) {
    toast(e.message || `加载${meta.value.label}失败`, 'error')
  } finally {
    loading.value = false
  }
}
function search() {
  appliedKeyword.value = keyword.value.trim()
  page.value = 1
  load()
}
function openCreate() {
  Object.assign(form, {
    title: '',
    category: meta.value.category,
    content: '',
    optionsText: '',
    answer: '',
    format: meta.value.formats[0],
  })
  modalOpen.value = true
}
async function save() {
  if (!form.title.trim()) {
    toast('请输入标题', 'error')
    return
  }
  if (props.kind === 'question' && !form.content.trim()) {
    toast('请输入题干内容', 'error')
    return
  }
  if (saving.value) return
  saving.value = true
  try {
    await api.createAsset({
      kind: props.kind,
      title: form.title.trim(),
      category: form.category.trim() || '通用',
      content: form.content,
      options: form.optionsText as any,
      answer: form.answer,
      format: form.format,
      tags: [],
    })
    toast(`${meta.value.label}新增成功`, 'success')
    modalOpen.value = false
    keyword.value = ''
    appliedKeyword.value = ''
    await load()
  } catch (e: any) {
    toast(e.message || '保存失败', 'error')
  } finally {
    saving.value = false
  }
}
async function removeOne(a: AssetItem) {
  const ok = await confirmDialog({
    title: `删除${a.kindLabel}`,
    message: `确定删除「${a.title}」吗？删除后不可恢复。`,
    okText: '删除',
    danger: true,
  })
  if (!ok) return
  try {
    await api.deleteAsset(a.id)
    toast('已删除', 'success')
    await load()
  } catch (e: any) {
    toast(e.message || '删除失败', 'error')
  }
}
watch(
  () => props.kind,
  () => {
    keyword.value = ''
    appliedKeyword.value = ''
    page.value = 1
    load()
  }
)
watch(totalPages, (n) => {
  if (page.value > n) page.value = n
})
onMounted(load)
</script>

<template>
  <div class="am">
    <div class="am-head">
      <div class="am-title">{{ meta.label }}<span>{{ items.length }}</span></div>
      <div class="am-tools">
        <div class="am-search">
          <Search :size="14" />
          <input v-model="keyword" :placeholder="`搜索${meta.label}标题、分类或内容`" @keyup.enter="search" />
          <button @click="search">搜索</button>
        </div>
        <button class="btn-soft am-btn" @click="load"><RefreshCw :size="14" /> 刷新</button>
        <button class="btn-primary am-btn" @click="openCreate"><Plus :size="14" /> {{ meta.add }}</button>
      </div>
    </div>
    <div class="am-sub">{{ meta.sub }}</div>

    <div v-if="loading" class="am-state">正在加载{{ meta.label }}…</div>
    <div v-else-if="!items.length" class="am-state am-empty">
      暂无{{ meta.label }}内容，点击「{{ meta.add }}」创建第一条
    </div>
    <div v-else class="am-grid">
      <div v-for="a in paged" :key="a.id" class="am-card">
        <div class="am-card-head">
          <span class="am-tag">{{ a.category || '通用' }}</span>
          <span class="am-format">{{ a.format || a.kindLabel }}</span>
          <button class="am-del" title="删除" @click="removeOne(a)"><Trash2 :size="14" /></button>
        </div>
        <div class="am-card-title">{{ a.title }}</div>
        <div class="am-card-content">{{ a.content }}</div>
        <template v-if="kind === 'question' && a.options?.length">
          <div class="am-options">
            <span v-for="(o, i) in a.options" :key="i">{{ o }}</span>
          </div>
          <div v-if="a.answer" class="am-answer">参考答案：{{ a.answer }}</div>
        </template>
        <template v-else-if="kind === 'question' && a.answer">
          <div class="am-answer">参考答案：{{ a.answer }}</div>
        </template>
        <div class="am-card-foot">{{ (a.createdAt || '').slice(0, 16) }}</div>
      </div>
    </div>

    <div v-if="items.length > PAGE_SIZE" class="am-pager">
      <span class="am-pager-total">共 {{ items.length }} 条 · 第 {{ page }} / {{ totalPages }} 页</span>
      <button class="am-pg" :class="{ disabled: page <= 1 }" @click="page > 1 && page--">‹</button>
      <button v-for="n in totalPages" :key="n" class="am-pg" :class="{ active: page === n }" @click="page = n">{{ n }}</button>
      <button class="am-pg" :class="{ disabled: page >= totalPages }" @click="page < totalPages && page++">›</button>
    </div>

    <Modal v-model="modalOpen" :title="meta.add" width="600px">
      <div class="am-form">
        <div class="am-form-row">
          <label class="am-label req">标题</label>
          <input v-model="form.title" class="ipt am-ipt" maxlength="160" :placeholder="`请输入${meta.label}标题`" />
        </div>
        <div class="am-form-grid">
          <div class="am-form-col">
            <label class="am-label">分类</label>
            <input v-model="form.category" class="ipt am-ipt" maxlength="40" placeholder="如：金融 / 保险基础" />
          </div>
          <div class="am-form-col">
            <label class="am-label">{{ kind === 'question' ? '题型' : '格式' }}</label>
            <select v-model="form.format" class="am-sel">
              <option v-for="f in meta.formats" :key="f" :value="f">{{ f }}</option>
            </select>
          </div>
        </div>
        <div class="am-form-row">
          <label class="am-label" :class="{ req: kind === 'question' }">{{ meta.contentLabel }}</label>
          <textarea v-model="form.content" class="ipt am-ta" rows="4" :placeholder="meta.contentPlaceholder"></textarea>
        </div>
        <template v-if="kind === 'question'">
          <div class="am-form-row">
            <label class="am-label">选项（每行一个，可留空）</label>
            <textarea v-model="form.optionsText" class="ipt am-ta" rows="3" placeholder="A. 保险合同约定的有效保障期间&#10;B. 投保人缴纳保费的期间"></textarea>
          </div>
          <div class="am-form-row">
            <label class="am-label">参考答案</label>
            <input v-model="form.answer" class="ipt am-ipt" placeholder="如：A. 保险合同约定的有效保障期间" />
          </div>
        </template>
      </div>
      <template #footer>
        <button class="pill-btn white" @click="modalOpen = false">取消</button>
        <button class="pill-btn" :disabled="saving" @click="save">{{ saving ? '保存中…' : '保存' }}</button>
      </template>
    </Modal>
  </div>
</template>

<style scoped>
.am-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
.am-title { display: flex; align-items: center; gap: 8px; font-size: 15px; font-weight: 700; color: #24344c; }
.am-title span { font-size: 11px; font-weight: 600; color: #2f6bff; background: #eaf2ff; border-radius: 999px; padding: 1px 8px; }
.am-tools { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.am-search {
  display: flex; align-items: center; gap: 7px; height: 36px; padding: 0 6px 0 11px; width: 300px;
  background: #f7f9fd; border: 1px solid #e6ecf6; border-radius: 9px; color: #98a4b8;
}
.am-search input { flex: 1; border: none; background: transparent; outline: none; font-size: 12.5px; color: #26364e; min-width: 0; }
.am-search button { height: 26px; padding: 0 10px; border: none; border-radius: 6px; background: #e6eefc; color: var(--blue); font-size: 12px; cursor: pointer; }
.am-btn { height: 36px; padding: 0 14px; border-radius: 9px; font-size: 12.5px; display: inline-flex; align-items: center; gap: 5px; }
.btn-soft { background: #fff; border: 1px solid #e2e9f5; color: #42546c; }
.btn-soft:hover { color: var(--blue); border-color: var(--blue-line); }
.btn-primary { background: linear-gradient(135deg, #5b93ff, #2f6bff); color: #fff; border: none; box-shadow: 0 8px 18px rgba(47, 107, 255, 0.22); }
.am-sub { margin: 8px 0 14px; font-size: 12.5px; color: #8695aa; }
.am-state { padding: 44px 0; text-align: center; font-size: 13px; color: #93a0b4; }
.am-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(320px, 1fr)); gap: 14px; }
.am-card {
  background: #fff; border: 1px solid #edf1f8; border-radius: 13px; padding: 14px 16px 12px;
  box-shadow: 0 4px 14px rgba(60, 90, 160, 0.05); display: flex; flex-direction: column;
}
.am-card-head { display: flex; align-items: center; gap: 6px; }
.am-tag { font-size: 11px; color: #2f6bff; background: #ebf2ff; border-radius: 5px; padding: 2px 8px; }
.am-format { font-size: 11px; color: #7b8aa0; background: #f3f6fb; border-radius: 5px; padding: 2px 7px; }
.am-del { margin-left: auto; color: #a4b0c2; width: 26px; height: 26px; border-radius: 7px; display: inline-flex; align-items: center; justify-content: center; }
.am-del:hover { background: #fff1ee; color: #e0533a; }
.am-card-title { margin-top: 9px; font-size: 14px; font-weight: 700; color: #1f2d44; line-height: 1.5; }
.am-card-content { margin-top: 7px; font-size: 12.5px; color: #5c6d85; line-height: 1.75; white-space: pre-wrap; display: -webkit-box; -webkit-line-clamp: 4; -webkit-box-orient: vertical; overflow: hidden; }
.am-options { margin-top: 8px; display: flex; flex-direction: column; gap: 3px; font-size: 12px; color: #5f6f86; }
.am-answer { margin-top: 8px; font-size: 12px; color: #159a5c; background: #effaf4; border-radius: 7px; padding: 6px 9px; line-height: 1.6; }
.am-card-foot { margin-top: 10px; font-size: 11px; color: #a3aebe; }
.am-pager { margin-top: 16px; display: flex; align-items: center; justify-content: flex-end; gap: 5px; }
.am-pager-total { font-size: 12px; color: #93a0b4; margin-right: 4px; }
.am-pg { min-width: 28px; height: 28px; border-radius: 7px; border: 1px solid #e8edf6; background: #fff; color: #55657c; font-size: 12px; cursor: pointer; display: inline-flex; align-items: center; justify-content: center; }
.am-pg.active { background: var(--blue); color: #fff; border-color: var(--blue); }
.am-pg.disabled { opacity: 0.45; cursor: not-allowed; }
.am-form { display: flex; flex-direction: column; gap: 12px; }
.am-form-row { display: flex; flex-direction: column; gap: 6px; }
.am-form-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.am-form-col { display: flex; flex-direction: column; gap: 6px; }
.am-label { font-size: 12.5px; color: #46566e; font-weight: 600; }
.am-label.req::before { content: '* '; color: #e0533a; }
.am-ipt { height: 38px; width: 100%; border-radius: 9px; }
.am-sel { height: 38px; padding: 0 10px; border-radius: 9px; border: 1px solid #e2e9f5; background: #fafcff; font-size: 13px; color: #2f4058; outline: none; }
.am-ta { height: auto; padding: 9px 11px; resize: vertical; line-height: 1.7; border-radius: 9px; }
</style>
