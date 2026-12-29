<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { BookOpen, Briefcase, ClipboardList, Eye, FileText, FolderOpen, GraduationCap, RefreshCw, Search, Trash2, Upload } from 'lucide-vue-next'
import Modal from '@/components/Modal.vue'
import CourseManage from './CourseManage.vue'
import AssetManager from './AssetManager.vue'
import { api } from '@/api'
import type { DocumentItem, Script } from '@/api/types'
import { confirmDialog, toast } from '@/composables/feedback'

type KbTab = 'docs' | 'material' | 'question' | 'course' | 'case'
const route = useRoute()
const router = useRouter()
const kbTabs: { key: KbTab; label: string; icon: any }[] = [
  { key: 'docs', label: '文档知识', icon: BookOpen },
  { key: 'material', label: '素材库', icon: FolderOpen },
  { key: 'question', label: '试题库', icon: ClipboardList },
  { key: 'course', label: '公开课', icon: GraduationCap },
  { key: 'case', label: '案例库', icon: Briefcase },
]
const tab = computed<KbTab>(() => {
  const sec = String(route.params.section || 'docs')
  return kbTabs.some((t) => t.key === sec) ? (sec as KbTab) : 'docs'
})
const currentLabel = computed(() => kbTabs.find((t) => t.key === tab.value)?.label || '文档知识')
function setTab(key: KbTab) {
  if (key !== tab.value) router.push(`/admin/kb/${key}`)
}
const subText = computed(() => {
  const map: Record<KbTab, string> = {
    docs: '上传产品资料与话术文档，解析后的文本会自动注入对应剧本的 AI 对话、预览调试与框架生成，让 AI 按你的资料出题和回答。',
    material: '沉淀产品一页通、话术卡、视频脚本等素材，供课程制作与陪练内容复用。',
    question: '维护业务知识练习与考试题目（单选 / 多选 / 判断 / 简答），支撑考试与练习。',
    course: '管理公开课：创建课程、维护分类与大纲、发布或下架；发布后学员可在「学习中心」学习并统计学习人数。',
    case: '沉淀典型客户沟通案例（含反面案例），学员可在学习中心案例库中查阅学习。',
  }
  return map[tab.value]
})
const assetKind = computed<'material' | 'question' | 'case'>(() =>
  tab.value === 'question' ? 'question' : tab.value === 'case' ? 'case' : 'material'
)
const docs = ref<DocumentItem[]>([])
const scripts = ref<Script[]>([])
const loading = ref(true)
const keyword = ref('')
const appliedKeyword = ref('')
const statusFilter = ref<'all' | 'done' | 'pending'>('all')

const doneDocs = computed(() => docs.value.filter((d) => d.status === '已完成'))
const pendingDocs = computed(() => docs.value.filter((d) => d.status !== '已完成'))
const filteredDocs = computed(() => {
  if (statusFilter.value === 'done') return doneDocs.value
  if (statusFilter.value === 'pending') return pendingDocs.value
  return docs.value
})

function extLabel(filename: string) {
  const ext = (filename.split('.').pop() || '').toLowerCase()
  if (ext === 'xlsx' || ext === 'xls' || ext === 'csv') return { text: 'XLSX', tone: 'green' }
  if (ext === 'doc' || ext === 'docx') return { text: 'DOCX', tone: 'blue' }
  if (ext === 'pdf') return { text: 'PDF', tone: 'red' }
  if (ext === 'md' || ext === 'txt') return { text: (ext || 'MD').toUpperCase(), tone: 'gray' }
  return { text: (ext || 'FILE').toUpperCase().slice(0, 4), tone: 'gray' }
}
function estLines(d: DocumentItem) {
  return Math.max(1, Math.round((d.chars || 0) / 320))
}

const uploadOpen = ref(false)
const uploadScriptId = ref<number | null>(null)
const pickedFile = ref<File | null>(null)
const uploading = ref(false)
const fileInput = ref<HTMLInputElement | null>(null)

const previewOpen = ref(false)
const previewDoc = ref<DocumentItem | null>(null)

const totalChars = computed(() => docs.value.reduce((sum, d) => sum + (d.chars || 0), 0))

async function load() {
  loading.value = true
  try {
    docs.value = await api.listDocuments(appliedKeyword.value)
  } catch (e: any) {
    toast(e.message || '加载文档失败', 'error')
  } finally {
    loading.value = false
  }
}
function search() {
  appliedKeyword.value = keyword.value.trim()
  load()
}
onMounted(async () => {
  load()
  try {
    scripts.value = await api.listScripts()
  } catch (e) {
    /* 剧本列表失败不影响文档列表 */
  }
})

function openUpload() {
  uploadScriptId.value = scripts.value[0]?.id ?? null
  pickedFile.value = null
  uploadOpen.value = true
}
function onPick(e: Event) {
  const f = (e.target as HTMLInputElement).files?.[0] || null
  pickedFile.value = f
}
async function submitUpload() {
  if (!pickedFile.value || !uploadScriptId.value || uploading.value) return
  uploading.value = true
  try {
    const res = await api.uploadKnowledge(uploadScriptId.value, pickedFile.value)
    if (res.status === '已完成') toast(`上传成功，已解析 ${res.chars} 字并绑定到剧本`, 'success')
    else toast(`文档「${res.name}」已上传，但解析失败，请检查文件内容`, 'error')
    uploadOpen.value = false
    pickedFile.value = null
    appliedKeyword.value = ''
    keyword.value = ''
    await load()
  } catch (e: any) {
    toast(e.message || '上传失败', 'error')
  } finally {
    uploading.value = false
  }
}

async function openPreview(doc: DocumentItem) {
  previewDoc.value = null
  previewOpen.value = true
  try {
    previewDoc.value = await api.getDocument(doc.id)
  } catch (e: any) {
    previewOpen.value = false
    toast(e.message || '加载文档内容失败', 'error')
  }
}

async function removeDoc(doc: DocumentItem) {
  const ok = await confirmDialog({
    title: '删除知识文档',
    message: `确定删除「${doc.filename}」吗？关联剧本的知识引用会同步解除，文件不可恢复。`,
    okText: '删除',
    danger: true,
  })
  if (!ok) return
  try {
    await api.deleteDocument(doc.id)
    toast('文档已删除', 'success')
    await load()
  } catch (e: any) {
    toast(e.message || '删除失败', 'error')
  }
}

function fmtSize(bytes: number) {
  if (!bytes) return '0 B'
  if (bytes < 1024) return `${bytes} B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`
  return `${(bytes / 1024 / 1024).toFixed(1)} MB`
}
function fmtDate(s: string) {
  return (s || '').slice(0, 16)
}
</script>

<template>
  <div class="kb page-pad">
    <div class="page-head">
      <div>
        <h1 class="page-title">知识库</h1>
        <p class="page-sub">上传产品资料与话术文档，解析后的文本会自动注入对应剧本的 AI 对话、预览调试与框架生成，让 AI 按你的资料出题和回答。</p>
      </div>
      <div v-if="tab === 'docs'" class="page-actions">
        <button class="btn btn-outline" @click="load()">刷新</button>
        <button class="btn btn-primary" @click="openUpload">上传文档</button>
      </div>
    </div>

    <!-- 素材 / 试题 / 公开课 / 案例不在 Figma 知识库页面范围内，已封存入口（仅保留文档知识） -->
    <div class="fig-tabs kb-section-tabs">
      <button class="fig-tab active">文档知识</button>
    </div>

    <template v-if="tab === 'docs'">
      <div class="card kb-card">
        <div class="kb-toolbar">
          <div class="fig-tabs">
            <button class="fig-tab" :class="{ active: statusFilter === 'all' }" @click="statusFilter = 'all'">
              全部文档 <b>{{ docs.length }}</b>
            </button>
            <button class="fig-tab" :class="{ active: statusFilter === 'done' }" @click="statusFilter = 'done'">
              已解析 <b>{{ doneDocs.length }}</b>
            </button>
            <button class="fig-tab" :class="{ active: statusFilter === 'pending' }" @click="statusFilter = 'pending'">
              解析中 <b>{{ pendingDocs.length }}</b>
            </button>
          </div>
          <div class="kb-toolbar-right">
            <span class="kb-format">支持 txt / md / csv / xlsx / docx / pdf</span>
            <div class="kb-search">
              <Search :size="14" />
              <input v-model="keyword" placeholder="搜索文档名、关联剧本或关键词" @keyup.enter="search" />
              <button @click="search">查询</button>
            </div>
          </div>
        </div>

        <div v-if="loading" class="kb-state">正在加载文档…</div>
        <div v-else-if="!filteredDocs.length" class="kb-state kb-empty">
          <div class="kb-empty-ico"><BookOpen :size="28" /></div>
          <div class="kb-empty-title">{{ appliedKeyword ? '没有匹配的文档' : '知识库还是空的' }}</div>
          <div class="kb-empty-desc">{{ appliedKeyword ? '换个关键词试试，或清空搜索' : '上传一份产品资料或话术文档，AI 对练就会按你的资料来' }}</div>
          <button class="btn btn-primary" @click="openUpload">上传第一份文档</button>
        </div>

        <div v-else class="kb-table">
          <div class="kb-row kb-th">
            <span>文档</span>
            <span>关联剧本</span>
            <span>解析结果</span>
            <span>操作</span>
          </div>
          <div v-for="d in filteredDocs" :key="d.id" class="kb-row">
            <div class="kb-file">
              <span class="kb-ext" :class="extLabel(d.filename).tone">{{ extLabel(d.filename).text }}</span>
              <div class="kb-file-main">
                <div class="kb-file-name" :title="d.filename">{{ d.filename }}</div>
                <div class="kb-file-meta">{{ fmtSize(d.size) }} · 上传于 {{ fmtDate(d.createdAt) }}</div>
              </div>
            </div>
            <span>
              <span v-if="d.scriptName" class="tag blue">{{ d.scriptName }}</span>
              <span v-else class="kb-none">未关联</span>
            </span>
            <span class="kb-parse">
              <em class="kb-status" :class="{ fail: d.status !== '已完成' }">{{ d.status === '已完成' ? '已解析' : '解析中' }}</em>
              <span class="kb-chars">{{ d.chars ? `${d.chars} 字 · ${estLines(d)} 段` : d.status }}</span>
            </span>
            <span class="kb-ops">
              <button class="link" @click="openPreview(d)">查看</button>
              <button class="link danger" @click="removeDoc(d)">删除</button>
            </span>
          </div>
        </div>
      </div>

      <div class="kb-info-grid">
        <div class="kb-info-card">
          <h3>资料怎么进入剧本的？</h3>
          <p>上传 → 自动解析并切片 → 在剧本的「场景设置 / 会话框架」里以标签形式引用。引用后，AI 客户会按资料里的产品信息追问，评分也会对照资料核对表述是否准确。</p>
        </div>
        <div class="kb-info-card">
          <h3>资料合规提示</h3>
          <p>涉及收益承诺、保本或绝对收益的表述即便写在资料里，也建议在剧本的「合集表达」维度里明确要求学员规避，合规词库可在「合规与审计」查看。</p>
        </div>
      </div>
    <!-- 上传弹窗 -->
    <Modal v-model="uploadOpen" title="上传知识文档" width="500px">
      <div class="kb-form">
        <label class="kb-label">关联剧本</label>
        <select v-model="uploadScriptId" class="kb-select">
          <option :value="null" disabled>请选择要绑定的剧本</option>
          <option v-for="s in scripts" :key="s.id" :value="s.id">{{ s.name }}</option>
        </select>
        <label class="kb-label">选择文件</label>
        <div class="kb-file-row">
          <button class="btn-white" @click="fileInput?.click()"><FileText :size="14" /> {{ pickedFile ? pickedFile.name : '选择文档' }}</button>
          <span v-if="pickedFile" class="kb-file-size">{{ fmtSize(pickedFile.size) }}</span>
          <input ref="fileInput" type="file" hidden accept=".txt,.md,.csv,.xlsx,.docx,.pdf" @change="onPick" />
        </div>
        <p class="kb-tip">
          支持 txt / md / csv / xlsx / docx / pdf，单个文件不超过 15MB。上传后会解析其中的纯文本并绑定到所选剧本，
          之后该剧本的实时对练（AI 客户回复）、预览调试与会话框架生成都会参考文档内容。
        </p>
      </div>
      <template #footer>
        <button class="pill-btn white" @click="uploadOpen = false">取消</button>
        <button class="pill-btn" :disabled="uploading || !pickedFile || !uploadScriptId" @click="submitUpload">
          {{ uploading ? '上传解析中…' : '上传并解析' }}
        </button>
      </template>
    </Modal>

    <!-- 文档预览弹窗 -->
    <Modal v-model="previewOpen" :title="previewDoc?.filename || '文档预览'" width="700px">
      <div v-if="previewDoc" class="kb-preview">
        <div class="kb-preview-meta">
          关联剧本：{{ previewDoc.scriptName || '—' }} · {{ previewDoc.chars }} 字 · 状态：{{ previewDoc.status }}
        </div>
        <pre class="kb-content">{{ previewDoc.content || '（文档没有可展示的文本内容）' }}</pre>
      </div>
      <div v-else class="kb-state">正在加载文档内容…</div>
    </Modal>
    </template>

    <CourseManage v-else-if="tab === 'course'" />
    <AssetManager v-else :kind="assetKind" />
  </div>
</template>

<style scoped>
.kb { display: flex; flex-direction: column; }
.kb-section-tabs { margin-bottom: 16px; align-self: flex-start; }
.fig-tab b { font-weight: 700; font-size: 11.5px; color: #9b978d; margin-left: 3px; }
.fig-tab.active b { color: #1657e9; }

.kb-card { padding: 16px 22px 10px; }
.kb-toolbar { display: flex; align-items: center; justify-content: space-between; gap: 14px; flex-wrap: wrap; margin-bottom: 8px; }
.kb-toolbar-right { display: flex; align-items: center; gap: 14px; }
.kb-format { font-size: 11.5px; color: #9b978d; }
.kb-search {
  display: flex; align-items: center; gap: 8px; height: 36px; padding: 0 10px 0 12px; width: 260px; max-width: 100%;
  background: #f9f7f2; border: 1px solid #e1dbcb; border-radius: 10px; color: #9b978d;
}
.kb-search:focus-within { border-color: #1657e9; }
.kb-search input { flex: 1; border: none; background: transparent; outline: none; font-size: 12.5px; color: #16181c; min-width: 0; }
.kb-search input::placeholder { color: #a8a294; }
.kb-search button {
  height: 24px; padding: 0 10px; border: none; border-radius: 7px; background: #e9efff; color: #1657e9;
  font-size: 11.5px; font-weight: 700; cursor: pointer;
}
.kb-state { padding: 40px 16px; text-align: center; font-size: 13px; color: #77736a; }
.kb-empty { display: flex; flex-direction: column; align-items: center; gap: 10px; }
.kb-empty-ico { width: 60px; height: 60px; border-radius: 50%; background: #e9efff; color: #1657e9; display: flex; align-items: center; justify-content: center; }
.kb-empty-title { font-size: 15px; font-weight: 700; color: #16181c; }
.kb-empty-desc { font-size: 12.5px; color: #9b978d; margin-bottom: 6px; }

.kb-table { display: flex; flex-direction: column; }
.kb-row {
  display: grid;
  grid-template-columns: minmax(0, 2.2fr) 1.1fr 1.1fr 0.7fr;
  align-items: center;
  gap: 16px;
  padding: 16px 8px;
  border-bottom: 1px solid #eae5d9;
  font-size: 12.5px;
  color: #2b2f36;
}
.kb-row:last-child { border-bottom: none; }
.kb-th {
  color: #9b978d;
  font-size: 12px;
  padding: 8px;
  border-bottom: 1px solid #eae5d9;
}
.kb-file { display: flex; align-items: center; gap: 12px; min-width: 0; }
.kb-ext {
  width: 38px;
  height: 38px;
  border-radius: 10px;
  background: #e9efff;
  color: #0f42bc;
  font-size: 9.5px;
  font-weight: 800;
  letter-spacing: 0.2px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex: none;
}
.kb-ext.green { background: #e1f2ed; color: #0e8a76; }
.kb-ext.blue { background: #e9efff; color: #0f42bc; }
.kb-ext.red { background: #fdecea; color: #c0392b; }
.kb-ext.gray { background: #efeae0; color: #77736a; }
.kb-file-main { min-width: 0; }
.kb-file-name { font-size: 13.5px; font-weight: 700; color: #16181c; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.kb-file-meta { margin-top: 4px; font-size: 11.5px; color: #9b978d; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.kb-none { font-size: 12px; color: #9b978d; }
.kb-parse { display: flex; align-items: center; gap: 10px; }
.kb-status { font-style: normal; font-size: 11px; font-weight: 700; padding: 3px 10px; border-radius: 11px; background: #e1f2ed; color: #0e8a76; white-space: nowrap; }
.kb-status.fail { background: #faefd9; color: #b97413; }
.kb-chars { font-size: 11.5px; color: #77736a; white-space: nowrap; }
.kb-ops { display: flex; gap: 12px; justify-content: flex-end; }

.kb-info-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-top: 18px; }
.kb-info-card { background: #fffdf9; border: 1px solid #e1dbcb; border-radius: 16px; padding: 20px 22px; }
.kb-info-card h3 { font-size: 14px; font-weight: 700; color: #16181c; margin-bottom: 8px; }
.kb-info-card p { font-size: 12px; line-height: 1.8; color: #77736a; }

.kb-form { display: flex; flex-direction: column; gap: 8px; }
.kb-label { font-size: 13px; font-weight: 600; color: #2b2f36; margin-top: 6px; }
.kb-select {
  height: 40px; padding: 0 12px; border-radius: 10px; border: 1px solid #d3ccba; background: #f9f7f2;
  font-size: 13px; color: #16181c; outline: none;
}
.kb-file-row { display: flex; align-items: center; gap: 10px; }
.kb-file-size { font-size: 12px; color: #9b978d; }
.kb-tip { margin-top: 8px; font-size: 12px; color: #77736a; line-height: 1.7; background: #f9f7f2; border-radius: 9px; padding: 10px 12px; }
.kb-preview-meta { font-size: 12px; color: #77736a; margin-bottom: 8px; }
.kb-content {
  max-height: 52vh; overflow: auto; margin: 0; padding: 14px 16px; background: #f9f7f2; border-radius: 10px;
  font-size: 12.5px; line-height: 1.85; color: #2b2f36; white-space: pre-wrap; word-break: break-word;
  font-family: inherit;
}
@media (max-width: 1000px) {
  .kb-row { grid-template-columns: minmax(0, 1.6fr) 1fr 1fr 0.6fr; gap: 10px; }
  .kb-chars { display: none; }
  .kb-format { display: none; }
  .kb-info-grid { grid-template-columns: 1fr; }
}
@media (max-width: 720px) {
  .kb-row { grid-template-columns: minmax(0, 1fr) 0.8fr; }
  .kb-row > *:nth-child(3) { display: none; }
  .kb-th > *:nth-child(3) { display: none; }
}
</style>
