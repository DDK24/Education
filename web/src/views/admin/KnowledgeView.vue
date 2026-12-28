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
    <div class="kb-layout">
      <aside class="card kb-side">
        <div class="kb-side-title">知识库</div>
        <button
          v-for="t in kbTabs"
          :key="t.key"
          class="kb-side-item"
          :class="{ active: tab === t.key }"
          @click="setTab(t.key)"
        >
          <component :is="t.icon" :size="15" />
          <span class="kb-side-label">{{ t.label }}</span>
          <span v-if="t.key === 'docs'" class="kb-side-count">{{ docs.length }}</span>
        </button>
        <div class="kb-side-foot">文档知识保留真实解析与知识注入能力</div>
      </aside>

      <div class="kb-main">
    <div class="kb-head">
      <div>
        <div class="kb-title"><i class="title-bar"></i>{{ currentLabel }}</div>
        <div class="kb-sub">{{ subText }}</div>
      </div>
      <div v-if="tab === 'docs'" class="kb-actions">
        <button class="btn-white" @click="load()"><RefreshCw :size="14" /> 刷新</button>
        <button class="btn-primary" @click="openUpload"><Upload :size="14" /> 上传文档</button>
      </div>
    </div>

    <template v-if="tab === 'docs'">
    <div class="kb-summary">
      <div class="kb-chip"><span>文档总数</span><b>{{ docs.length }}</b></div>
      <div class="kb-chip"><span>已解析字数</span><b>{{ totalChars }}</b></div>
      <div class="kb-chip"><span>支持格式</span><b>txt / md / csv / xlsx / docx / pdf</b></div>
    </div>

    <div class="card kb-card">
      <div class="kb-toolbar">
        <div class="kb-search">
          <Search :size="14" />
          <input v-model="keyword" placeholder="搜索文档名、关联剧本或内容关键词" @keyup.enter="search" />
          <button @click="search">搜索</button>
        </div>
        <span class="kb-count">共 {{ docs.length }} 份文档</span>
      </div>

      <div v-if="loading" class="kb-state">正在加载文档…</div>
      <div v-else-if="!docs.length" class="kb-state kb-empty">
        <div class="kb-empty-ico"><BookOpen :size="28" /></div>
        <div class="kb-empty-title">{{ appliedKeyword ? '没有匹配的文档' : '知识库还是空的' }}</div>
        <div class="kb-empty-desc">{{ appliedKeyword ? '换个关键词试试，或清空搜索' : '上传一份产品资料或话术文档，AI 对练就会按你的资料来' }}</div>
        <button class="btn-primary" @click="openUpload"><Upload :size="14" /> 上传第一份文档</button>
      </div>

      <div v-else class="kb-table">
        <div class="kb-row kb-th">
          <span>文档</span>
          <span>关联剧本</span>
          <span>大小</span>
          <span>字数</span>
          <span>状态</span>
          <span>上传时间</span>
          <span>操作</span>
        </div>
        <div v-for="d in docs" :key="d.id" class="kb-row">
          <div class="kb-file">
            <span class="kb-file-ico"><FileText :size="16" /></span>
            <div class="kb-file-main">
              <div class="kb-file-name" :title="d.filename">{{ d.filename }}</div>
              <div class="kb-file-preview" :title="d.preview">{{ d.preview || '（暂无文本预览）' }}</div>
            </div>
          </div>
          <span class="kb-script">{{ d.scriptName || '—' }}</span>
          <span>{{ fmtSize(d.size) }}</span>
          <span>{{ d.chars }} 字</span>
          <span>
            <em class="kb-status" :class="{ fail: d.status !== '已完成' }">{{ d.status }}</em>
          </span>
          <span class="kb-time">{{ fmtDate(d.createdAt) }}</span>
          <span class="kb-ops">
            <button class="kb-op" @click="openPreview(d)"><Eye :size="13" /> 预览</button>
            <button class="kb-op danger" @click="removeDoc(d)"><Trash2 :size="13" /> 删除</button>
          </span>
        </div>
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
    </div>
  </div>
</template>

<style scoped>
.kb { max-width: 1320px; }
.kb-layout { display: grid; grid-template-columns: 196px minmax(0, 1fr); gap: 16px; align-items: start; }
.kb-side { padding: 14px 10px; display: flex; flex-direction: column; gap: 3px; position: sticky; top: 8px; }
.kb-side-title { padding: 4px 10px 10px; font-size: 15px; font-weight: 700; color: var(--ink); }
.kb-side-item {
  display: flex; align-items: center; gap: 8px; height: 40px; padding: 0 11px; border-radius: 10px; border: none;
  background: transparent; color: #4a5a72; font-size: 13.5px; cursor: pointer; text-align: left; transition: all 0.15s;
}
.kb-side-item:hover { background: #f3f7ff; color: var(--blue); }
.kb-side-item.active { background: linear-gradient(95deg, #4b8bff, #2f6bff); color: #fff; font-weight: 600; box-shadow: 0 6px 14px rgba(47, 107, 255, 0.24); }
.kb-side-label { flex: 1; }
.kb-side-count { font-size: 11px; background: #eef3fc; color: #5d78a6; border-radius: 999px; padding: 0 6px; line-height: 17px; }
.kb-side-item.active .kb-side-count { background: rgba(255, 255, 255, 0.22); color: #fff; }
.kb-side-foot { margin-top: 10px; padding: 10px 8px 2px; border-top: 1px dashed #e9eef6; font-size: 11px; color: #98a4b8; line-height: 1.65; }
.kb-main { min-width: 0; }
.kb-head { display: flex; justify-content: space-between; align-items: flex-end; gap: 16px; margin-bottom: 14px; }
.kb-title { display: flex; align-items: center; gap: 10px; font-size: 20px; font-weight: 700; color: var(--ink); }
.kb-sub { margin-top: 6px; margin-left: 14px; font-size: 12.5px; color: #7e8da3; line-height: 1.6; max-width: 760px; }
.kb-actions { display: flex; gap: 10px; flex: none; }
.btn-white, .btn-primary {
  display: inline-flex; align-items: center; gap: 6px; height: 36px; padding: 0 16px; border-radius: 10px;
  font-size: 13px; cursor: pointer; transition: all 0.18s ease; border: none;
}
.btn-white { background: #fff; border: 1px solid #e2e9f5; color: #42546c; }
.btn-white:hover { color: var(--blue); border-color: var(--blue-line); }
.btn-primary { background: linear-gradient(135deg, #5b93ff, #2f6bff); color: #fff; box-shadow: 0 8px 18px rgba(47, 107, 255, 0.24); }
.btn-primary:hover { filter: brightness(1.04); }
.btn-primary:disabled, .btn-white:disabled { opacity: 0.55; cursor: not-allowed; box-shadow: none; }

.kb-tabs { display: flex; gap: 6px; margin: 4px 0 14px; border-bottom: 1px solid #edf1f8; flex-wrap: wrap; }
.kb-tab {
  display: inline-flex; align-items: center; gap: 6px; height: 40px; padding: 0 16px; font-size: 13.5px;
  color: #66768e; border-bottom: 2px solid transparent; margin-bottom: -1px; transition: all 0.15s; cursor: pointer;
  background: transparent; border-top: none; border-left: none; border-right: none;
}
.kb-tab:hover { color: var(--blue); }
.kb-tab.active { color: var(--blue); font-weight: 700; border-bottom-color: var(--blue); }
.kb-tab-count { font-size: 11px; background: #eef3fc; color: #5d78a6; border-radius: 999px; padding: 0 6px; line-height: 17px; }
.kb-tab.active .kb-tab-count { background: #e4eeff; color: var(--blue); }

.kb-summary { display: flex; gap: 10px; margin-bottom: 12px; flex-wrap: wrap; }
.kb-chip {
  display: inline-flex; align-items: center; gap: 8px; height: 32px; padding: 0 14px; border-radius: 9px;
  background: #fff; border: 1px solid #eaf0fa; font-size: 12px; color: #8b98ac;
}
.kb-chip b { color: var(--ink); font-size: 13px; font-weight: 700; }

.kb-card { padding: 16px 20px 14px; }
.kb-toolbar { display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px; gap: 12px; }
.kb-search {
  display: flex; align-items: center; gap: 8px; height: 36px; padding: 0 6px 0 12px; width: 420px; max-width: 100%;
  background: #f7f9fd; border: 1px solid #e6ecf6; border-radius: 10px; color: #98a4b8;
}
.kb-search input { flex: 1; border: none; background: transparent; outline: none; font-size: 13px; color: var(--ink); }
.kb-search button {
  height: 26px; padding: 0 12px; border: none; border-radius: 7px; background: #e6eefc; color: var(--blue);
  font-size: 12px; cursor: pointer;
}
.kb-count { font-size: 12px; color: #98a4b8; }
.kb-state { padding: 40px 16px; text-align: center; font-size: 13px; color: #8b98ac; }
.kb-empty { display: flex; flex-direction: column; align-items: center; gap: 10px; }
.kb-empty-ico { width: 60px; height: 60px; border-radius: 50%; background: #eef4ff; color: var(--blue); display: flex; align-items: center; justify-content: center; }
.kb-empty-title { font-size: 15px; font-weight: 700; color: var(--ink); }
.kb-empty-desc { font-size: 12.5px; color: #98a4b8; margin-bottom: 6px; }

.kb-table { display: flex; flex-direction: column; }
.kb-row {
  display: grid; grid-template-columns: minmax(0, 2.4fr) 1.1fr 0.7fr 0.7fr 0.8fr 0.95fr 1.05fr;
  align-items: center; gap: 12px; padding: 12px 8px; border-bottom: 1px solid #f1f5fb; font-size: 12.5px; color: #42546c;
}
.kb-row:last-child { border-bottom: none; }
.kb-th { color: #98a4b8; font-size: 12px; padding: 8px; background: #fafcff; border-radius: 8px; border-bottom: none; }
.kb-file { display: flex; align-items: center; gap: 10px; min-width: 0; }
.kb-file-ico {
  width: 34px; height: 34px; border-radius: 9px; background: #eef4ff; color: var(--blue);
  display: inline-flex; align-items: center; justify-content: center; flex: none;
}
.kb-file-main { min-width: 0; }
.kb-file-name { font-size: 13.5px; font-weight: 600; color: var(--ink); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.kb-file-preview { margin-top: 3px; font-size: 11.5px; color: #98a4b8; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.kb-script { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.kb-status { font-style: normal; font-size: 11.5px; padding: 2px 8px; border-radius: 999px; background: #e9f8f0; color: #149c63; white-space: nowrap; }
.kb-status.fail { background: #fff0e8; color: #e35d2f; }
.kb-time { color: #7e8da3; white-space: nowrap; }
.kb-ops { display: flex; gap: 8px; }
.kb-op {
  display: inline-flex; align-items: center; gap: 3px; border: none; background: transparent; color: var(--blue);
  font-size: 12px; cursor: pointer; padding: 3px 4px; border-radius: 6px;
}
.kb-op:hover { background: #eef4ff; }
.kb-op.danger { color: #e35d2f; }
.kb-op.danger:hover { background: #fff0e8; }

.kb-form { display: flex; flex-direction: column; gap: 8px; }
.kb-label { font-size: 13px; font-weight: 600; color: #42546c; margin-top: 6px; }
.kb-select {
  height: 38px; padding: 0 12px; border-radius: 10px; border: 1px solid #e2e9f5; background: #fafcff;
  font-size: 13px; color: var(--ink); outline: none;
}
.kb-file-row { display: flex; align-items: center; gap: 10px; }
.kb-file-size { font-size: 12px; color: #98a4b8; }
.kb-tip { margin-top: 8px; font-size: 12px; color: #8b98ac; line-height: 1.7; background: #f7faff; border-radius: 9px; padding: 10px 12px; }
.kb-preview-meta { font-size: 12px; color: #8b98ac; margin-bottom: 8px; }
.kb-content {
  max-height: 52vh; overflow: auto; margin: 0; padding: 14px 16px; background: #f8fbff; border-radius: 10px;
  font-size: 12.5px; line-height: 1.85; color: #36465d; white-space: pre-wrap; word-break: break-word;
  font-family: inherit;
}
@media (max-width: 1100px) {
  .kb-row { grid-template-columns: minmax(0, 2fr) 1fr 0.7fr 0.7fr 0.8fr 1fr; }
  .kb-row > span:nth-child(3), .kb-row > span:nth-child(6) { display: none; }
}
</style>
