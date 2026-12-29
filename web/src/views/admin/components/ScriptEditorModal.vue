<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import {
  ArrowUp,
  ChevronDown,
  FileSpreadsheet,
  Maximize2,
  Minimize2,
  Paperclip,
  Pencil,
  RotateCcw,
  SlidersHorizontal,
  Tag,
  UserRound,
  Wand2,
  X,
} from 'lucide-vue-next'
import Modal from '@/components/Modal.vue'
import UserAvatar from '@/components/UserAvatar.vue'
import RadarChart from '@/components/RadarChart.vue'
import NewRoleDialog from './NewRoleDialog.vue'
import { api } from '@/api'
import type { DocumentItem, FrameworkNode, RoleProfile, Script, ScriptAdvanced, ScriptScene } from '@/api/types'
import { CUSTOMER_TAGS, SCRIPT_TAGS } from '@/data/constants'
import { toast, confirmDialog } from '@/composables/feedback'
import { confirmLeave } from '@/composables/useUnsavedGuard'
import { clone } from '@/utils/clone'

const props = defineProps<{ modelValue: boolean; script: Script | null }>()
const emit = defineEmits<{
  (e: 'update:modelValue', v: boolean): void
  (e: 'saved', s: Script): void
  (e: 'edit-meta'): void
}>()
const router = useRouter()

const draft = ref<Script | null>(null)
const originalRubricPrompt = ref('')
const sceneText = ref('')
const active = ref('scene')
const showTags = ref(false)
const tagWrap = ref<HTMLElement | null>(null)
const selectedTagCount = computed(() => {
  const d = draft.value
  if (!d) return 0
  return (d.scriptTags?.length || 0) + (d.customerTags?.length || 0)
})
function onDocPointerDown(e: Event) {
  if (!showTags.value) return
  const el = tagWrap.value
  if (el && e.target instanceof Node && el.contains(e.target)) return
  showTags.value = false
}
function onDocKeydown(e: KeyboardEvent) {
  if (e.key === 'Escape') showTags.value = false
}
onMounted(() => {
  document.addEventListener('pointerdown', onDocPointerDown, true)
  document.addEventListener('keydown', onDocKeydown)
})
onBeforeUnmount(() => {
  document.removeEventListener('pointerdown', onDocPointerDown, true)
  document.removeEventListener('keydown', onDocKeydown)
})
const uploading = ref(false)
const fileInput = ref<HTMLInputElement | null>(null)
const scrollEl = ref<HTMLElement | null>(null)
const chatEl = ref<HTMLElement | null>(null)

const sections = [
  { key: 'scene', label: '场景设置' },
  { key: 'role', label: '角色设置' },
  { key: 'frame', label: '会话框架' },
  { key: 'rubric', label: '能力雷达' },
  { key: 'advanced', label: '高级设置' },
]

const agentOptions = [
  '通用 / 线上客服',
  '通用 / 线上营销',
  '通用 / 访谈对话',
  '品牌零售 / 门店导购',
  '证券 / 投资顾问',
  '教培 / 课程顾问',
  '保险 / 保险规划',
]

const rubricTemplates = ['理财产品营销', '保险客服能力', '门店导购能力']

const allRoles = ref<RoleProfile[]>([])
function roleAge(r: RoleProfile) {
  const m = (r.desc || '').match(/(\d{1,2})\s*岁/)
  return m ? `${m[1]} 岁` : ''
}
function roleJob(r: RoleProfile) {
  const parts = (r.desc || '')
    .split(/[，,。；;、\s]+/)
    .map((s) => s.trim())
    .filter(Boolean)
  const job = parts.find(
    (p) => !/\d+\s*岁/.test(p) && !/(性格|乐观|开朗|内向|未婚|已婚|未育|稳健|礼貌|收入|学历|兴趣)/.test(p)
  )
  if (job) return job
  return r.group && r.group !== '未分组' ? r.group : ''
}
function roleMeta(r: RoleProfile) {
  return [r.gender, roleAge(r), roleJob(r)].filter(Boolean).join(' · ')
}
function roleCardTags(r: RoleProfile) {
  if (r.tags?.length) return r.tags.slice(0, 4)
  const job = roleJob(r)
  return (r.desc || '')
    .split(/[，,。；;、\s]+/)
    .map((s) => s.trim())
    .filter((t) => t && !/\d+\s*岁/.test(t) && t !== job)
    .slice(0, 4)
}
const DEFAULT_ADVANCED: ScriptAdvanced = {
  followupStrategy: 'moderate',
  roleMemory: true,
  maxDurationMin: 30,
  speechRate: 'normal',
  allowInterrupt: true,
  autoEvaluate: true,
  keepRecording: true,
  autoFollowup: false,
}
const speechRateOptions: { value: ScriptAdvanced['speechRate']; label: string }[] = [
  { value: 'slow', label: '偏慢' },
  { value: 'normal', label: '标准' },
  { value: 'fast', label: '偏快' },
]
const durationOptions = computed(() => {
  const base = [15, 20, 30, 45, 60]
  const cur = Number(draft.value?.advanced?.maxDurationMin ?? 30)
  if (cur > 0 && !base.includes(cur)) return [...base, cur].sort((a, b) => a - b)
  return base
})
const roleLibOpen = ref(false)
const newRoleOpen = ref(false)
const docPickerOpen = ref(false)
const knowledgeDocs = ref<DocumentItem[]>([])
const genLoading = ref(false)
const polishLoading = ref('')
const saving = ref(false)
const savedSnapshot = ref('')
const frameSettings = reactive({ nodeCount: 0, granularity: 'medium', includeIndicator: true })
const selectedNodeId = ref<string | null>(null)
const pvFull = ref(false)
const dirty = computed(() => !!savedSnapshot.value && !!draft.value && JSON.stringify(draft.value) !== savedSnapshot.value)
function selectNode(id: string) {
  selectedNodeId.value = id
}

// 预览调试
const pvRoleId = ref<number | null>(null)
const pvMenuOpen = ref(false)
const pvMessages = ref<{ role: 'user' | 'assistant'; content: string }[]>([])
const pvInput = ref('')
const pvSending = ref(false)
const pvInitializing = ref(false)
const pvInputEl = ref<HTMLTextAreaElement | null>(null)

const boundRoles = computed(() => {
  if (!draft.value) return []
  return draft.value.roleIds.map((id) => allRoles.value.find((r) => r.id === id)).filter(Boolean) as RoleProfile[]
})
const defaultRole = computed(() => boundRoles.value[0] || null)
const pvRole = computed(() => {
  return boundRoles.value.find((r) => r.id === pvRoleId.value) || boundRoles.value[0] || null
})
const nodes = computed(() => draft.value?.framework.nodes || [])
const radarLabels = computed(() => draft.value?.rubric.dims.map((d) => d.name) || [])

watch(
  () => props.modelValue,
  async (v) => {
    if (!v || !props.script) return
    draft.value = clone(props.script)
    const adv: ScriptAdvanced = { ...DEFAULT_ADVANCED, ...(draft.value.advanced || {}) }
    if (!speechRateOptions.some((o) => o.value === adv.speechRate)) adv.speechRate = 'normal'
    draft.value.advanced = adv
    originalRubricPrompt.value = props.script.rubric.overallPrompt
    sceneText.value = composeScene(props.script.scene)
    active.value = 'scene'
    showTags.value = false
    docPickerOpen.value = false
    genLoading.value = false
    polishLoading.value = ''
    try {
      allRoles.value = await api.listRoles()
    } catch (e) {
      allRoles.value = []
    }
    if (draft.value.roleIds.length === 0 && allRoles.value.length) {
      // 新建剧本默认不自动绑定，由用户选择
    }
    pvRoleId.value = draft.value.roleIds[0] || null
    selectedNodeId.value = draft.value.framework.nodes[0]?.id || null
    savedSnapshot.value = JSON.stringify(draft.value)
    pvFull.value = false
    resetPreview(true)
    await nextTick()
    scrollEl.value?.scrollTo({ top: 0 })
  }
)

function composeScene(sc: ScriptScene): string {
  return `【场景】${sc.scene || ''}\n【你的角色】${sc.yourRole || ''}\n【沟通方式】${sc.communication || ''}\n【任务】${sc.task || ''}`
}
function parseScene(text: string): ScriptScene {
  const out: ScriptScene = { scene: '', yourRole: '', communication: '', task: '' }
  const map: Record<string, keyof ScriptScene> = {
    场景: 'scene',
    你的角色: 'yourRole',
    沟通方式: 'communication',
    任务: 'task',
  }
  let current: keyof ScriptScene | null = null
  for (const line of text.split('\n')) {
    const m = line.match(/^【(.+?)】(.*)$/)
    if (m && map[m[1]]) {
      current = map[m[1]]
      out[current] = m[2]
    } else if (current) {
      out[current] += (out[current] ? '\n' : '') + line
    }
  }
  return out
}

const sceneSubtitle = computed(() => {
  const raw = (draft.value?.scene as any)?.scene || ''
  return String(raw).split('\n')[0].slice(0, 60)
})

function go(key: string) {
  active.value = key
  const el = document.getElementById('ed-sec-' + key)
  if (el && scrollEl.value) {
    scrollEl.value.scrollTo({ top: el.offsetTop - 10, behavior: 'smooth' })
  }
}
async function close() {
  if (!(await confirmLeave(() => dirty.value, '剧本有未保存的修改，关闭后修改将丢失，确定关闭吗？'))) return
  emit('update:modelValue', false)
}

/* ---------------- 场景 ---------------- */
async function aiAssist(mode: 'polish' | 'write') {
  if (polishLoading.value) return
  polishLoading.value = mode
  try {
    const res = await api.aiPolish(sceneText.value, mode)
    sceneText.value = res.text
    toast(mode === 'polish' ? '已完成润色' : '已为你生成场景描述', 'success')
  } catch (e: any) {
    toast(e.message || 'AI 服务繁忙，请稍后重试', 'error')
  } finally {
    polishLoading.value = ''
  }
}
function triggerUpload() {
  fileInput.value?.click()
}
async function onFilePicked(e: Event) {
  const file = (e.target as HTMLInputElement).files?.[0]
  if (!file || !draft.value) return
  uploading.value = true
  draft.value.knowledgeFile = { name: file.name, status: '解析中' }
  try {
    const res = await api.uploadKnowledge(draft.value.id, file)
    draft.value.knowledgeFile = { name: res.name, status: res.status, docId: res.docId, chars: res.chars }
    draft.value.framework.fileName = res.name
    docPickerOpen.value = false
    if (res.status === '已完成') toast(`文档解析完成，已提取 ${res.chars} 字`, 'success')
    else toast('文档已上传，但解析失败，请检查文件内容', 'error')
  } catch (err: any) {
    draft.value.knowledgeFile = { name: file.name, status: '解析失败' }
    toast(err.message || '文档解析失败', 'error')
  } finally {
    uploading.value = false
    ;(e.target as HTMLInputElement).value = ''
  }
}
function toggleTag(list: 'script' | 'customer', tag: string) {
  if (!draft.value) return
  const arr = list === 'script' ? draft.value.scriptTags : draft.value.customerTags
  const i = arr.indexOf(tag)
  if (i >= 0) arr.splice(i, 1)
  else arr.push(tag)
}

/* ---------------- 角色 ---------------- */
function removeRole(id: number) {
  if (!draft.value) return
  const wasDefault = draft.value.roleIds[0] === id
  draft.value.roleIds = draft.value.roleIds.filter((r) => r !== id)
  if (pvRoleId.value === id || wasDefault) {
    pvRoleId.value = draft.value.roleIds[0] || null
    resetPreview()
  }
}
function setDefaultRole(id: number) {
  if (!draft.value || draft.value.roleIds[0] === id) return
  draft.value.roleIds = [id, ...draft.value.roleIds.filter((r) => r !== id)]
  pvRoleId.value = id
  resetPreview()
}
function toggleBindRole(role: RoleProfile) {
  if (!draft.value) return
  const i = draft.value.roleIds.indexOf(role.id)
  if (i >= 0) draft.value.roleIds.splice(i, 1)
  else draft.value.roleIds.push(role.id)
  if (!pvRoleId.value && draft.value.roleIds.length) {
    pvRoleId.value = draft.value.roleIds[0]
    resetPreview()
  }
}
async function onRoleCreated(role: RoleProfile) {
  allRoles.value = await api.listRoles()
  if (draft.value && !draft.value.roleIds.includes(role.id)) draft.value.roleIds.push(role.id)
  if (!pvRoleId.value) pvRoleId.value = role.id
}

/* ---------------- 会话框架 ---------------- */
async function openDocPicker() {
  docPickerOpen.value = true
  try {
    knowledgeDocs.value = await api.listDocuments()
  } catch (e) {
    knowledgeDocs.value = []
  }
}
function pickKnowledgeDoc(doc: DocumentItem) {
  if (!draft.value) return
  draft.value.knowledgeFile = { name: doc.filename, status: doc.status, docId: doc.id, chars: doc.chars }
  draft.value.framework.fileName = doc.filename
  docPickerOpen.value = false
}
function resequence() {
  if (!draft.value) return
  draft.value.framework.nodes.forEach((n, i) => (n.seq = i + 1))
}
function addNode() {
  if (!draft.value) return
  const n: FrameworkNode = {
    id: `n-${Date.now()}`,
    seq: draft.value.framework.nodes.length + 1,
    title: '新增节点',
    desc: '',
    indicator: '',
  }
  draft.value.framework.nodes.push(n)
  selectedNodeId.value = n.id
  nextTick(() => {
    const el = document.getElementById('ed-sec-frame')
    if (el && scrollEl.value) scrollEl.value.scrollTo({ top: el.offsetHeight + el.offsetTop, behavior: 'smooth' })
  })
}
async function removeNode(idx: number) {
  if (!draft.value) return
  const target = draft.value.framework.nodes[idx]
  if (!target) return
  const ok = await confirmDialog({
    title: '删除节点',
    message: `确定删除节点「${target.title}」吗？删除后该节点对应的评价要点也会一并移除。`,
    okText: '删除',
    danger: true,
  })
  if (!ok || !draft.value) return
  draft.value.framework.nodes.splice(idx, 1)
  resequence()
  if (selectedNodeId.value === target.id) {
    selectedNodeId.value = draft.value.framework.nodes[0]?.id || null
  }
}
async function regenerateFramework() {
  if (!draft.value || genLoading.value) return
  if (nodes.value.length) {
    const ok = await confirmDialog({
      title: 'AI 重新生成会话框架',
      message: '重新生成将覆盖当前已编辑的框架主题与节点内容，是否继续？',
      okText: '重新生成',
    })
    if (!ok || !draft.value) return
  }
  genLoading.value = true
  try {
    const res = await api.generateFramework(draft.value.id, {
      nodeCount: frameSettings.nodeCount || undefined,
      granularity: frameSettings.granularity,
      includeIndicator: frameSettings.includeIndicator,
    })
    draft.value.framework.theme = res.theme
    draft.value.framework.nodes = res.nodes
    draft.value.framework.fileName = draft.value.knowledgeFile?.name || draft.value.framework.fileName
    selectedNodeId.value = draft.value.framework.nodes[0]?.id || null
    toast('会话框架已重新生成', 'success')
  } catch (e: any) {
    toast(e.message || '生成失败，请稍后重试', 'error')
  } finally {
    genLoading.value = false
  }
}

/* ---------------- 能力雷达 ---------------- */
function resetOverallPrompt() {
  if (!draft.value) return
  draft.value.rubric.overallPrompt = originalRubricPrompt.value
  toast('已重置为默认总评提示词')
}
async function openRubricEditor() {
  if (!draft.value) return
  const ok = await saveDraft(true)
  if (!ok || !draft.value) return
  router.push({ path: `/admin/rubrics/${draft.value.id}/edit`, query: { script: String(draft.value.id) } })
}

/* ---------------- 预览调试 ---------------- */
function extractOpening(): string {
  const desc = draft.value?.framework.nodes?.[0]?.desc || ''
  const m = desc.match(/[“"]([^”"]+)[”"]/)
  return m ? m[1] : '你好，我想了解一下咱们的理财产品，你这有什么推荐的吗？'
}
function resetPreview(initial = false) {
  pvMessages.value = []
  pvInput.value = ''
  pvSending.value = false
  pvMenuOpen.value = false
  if (!draft.value || !pvRole.value) {
    pvInitializing.value = false
    return
  }
  pvInitializing.value = true
  window.setTimeout(() => {
    if (!props.modelValue) return
    pvInitializing.value = false
    pvMessages.value = [{ role: 'assistant', content: extractOpening() }]
    scrollChat()
  }, initial ? 850 : 550)
}
function pickRole(id: number) {
  pvRoleId.value = id
  resetPreview()
}
async function scrollChat() {
  await nextTick()
  if (chatEl.value) chatEl.value.scrollTop = chatEl.value.scrollHeight
}
async function sendPreview() {
  const text = pvInput.value.trim()
  if (!text || pvSending.value || !pvRole.value || !draft.value) return
  pvMessages.value.push({ role: 'user', content: text })
  pvInput.value = ''
  pvSending.value = true
  scrollChat()
  try {
    const history = pvMessages.value.map((m) => ({ role: m.role, content: m.content }))
    const res = await api.previewChat(draft.value.id, pvRole.value.id, history)
    pvMessages.value.push({ role: 'assistant', content: res.reply })
  } catch (e: any) {
    pvMessages.value.push({ role: 'assistant', content: '（演示兜底）不好意思，我这边刚才没听清，可以再说一遍吗？' })
    toast(e.message || 'AI 回复失败，请重试', 'error')
  } finally {
    pvSending.value = false
    scrollChat()
  }
}
function onPreviewKeydown(e: KeyboardEvent) {
  if (e.key === 'Enter' && !e.ctrlKey && !e.metaKey && !e.shiftKey) {
    e.preventDefault()
    sendPreview()
  }
}

/* ---------------- 保存 ---------------- */
async function saveDraft(silent = false): Promise<boolean> {
  if (!draft.value) return false
  if (!draft.value.name.trim()) {
    toast('请输入剧本名称', 'error')
    return false
  }
  if (saving.value) return false
  saving.value = true
  try {
    const payload: Script = {
      ...clone(draft.value),
      scene: parseScene(sceneText.value),
    }
    const updated = await api.updateScript(payload.id, payload)
    draft.value = clone(updated)
    savedSnapshot.value = JSON.stringify(draft.value)
    emit('saved', updated)
    if (!silent) toast('保存成功', 'success')
    return true
  } catch (e: any) {
    toast(e.message || '保存失败', 'error')
    return false
  } finally {
    saving.value = false
  }
}
async function save() {
  const ok = await saveDraft(false)
  if (ok) close()
}

function updateMeta(patch: Partial<Script>) {
  if (!draft.value) return
  Object.assign(draft.value, patch)
}

defineExpose({ updateMeta })
</script>

<template>
  <teleport to="body">
    <transition name="fade">
      <div v-if="modelValue && draft" class="ed-overlay">
        <div class="editor">
          <div class="se-pagehead">
            <button class="se-back" @click="close">‹ 返回剧本库</button>
            <div class="se-titlebar">
              <div class="se-title-left">
                <div class="se-title-row">
                  <h1>{{ draft.name }}</h1>
                  <span class="tag green">启用中</span>
                  <span class="tag blue">{{ draft.agentType || '通用 / 线上营销' }}</span>
                </div>
                <p class="se-sub">{{ sceneSubtitle || '理财经理电话回访场景，大模型扮演有理财需求的客户，学员扮演理财客户经理。' }}</p>
              </div>
              <div class="se-actions">
                <button class="btn btn-outline" @click="close">取消</button>
                <button class="btn btn-outline" @click="resetPreview()">重置预览</button>
                <button class="btn btn-primary" :disabled="saving" @click="save">{{ saving ? '保存中…' : '保存' }}</button>
              </div>
            </div>
          </div>

          <div class="ed-body">
            <!-- 左侧锚点 -->
            <aside class="ed-anchors">
              <div class="anchor-title">剧本配置</div>
              <button
                v-for="s in sections"
                :key="s.key"
                class="anchor"
                :class="{ active: active === s.key }"
                @click="go(s.key)"
              >
                {{ s.label }}
              </button>
              <div class="anchor-note">五个页签各自成页，可点击跳转</div>
            </aside>

            <!-- 中间内容 -->
            <div class="ed-main">
              <div ref="scrollEl" class="ed-scroll">
                <!-- 场景设置 -->
                <section v-if="active === 'scene'" id="ed-sec-scene" class="sec">
                  <div class="sec-head">
                    <ChevronDown :size="16" />
                    <h3>场景设置</h3>
                  </div>
                  <div class="fld">
                    <label class="field-label">智能体</label>
                    <div class="sel-wrap">
                      <select v-model="draft.agentType" class="sel">
                        <option v-for="a in [...new Set([draft.agentType, ...agentOptions])]" :key="a">{{ a }}</option>
                      </select>
                      <ChevronDown :size="14" class="sel-arrow" />
                    </div>
                  </div>

                  <div class="scene-label-row">
                    <span class="field-label req">会话场景配置</span>
                    <div class="ai-links">
                      <button class="link" :disabled="!!polishLoading" @click="aiAssist('polish')">
                        <span v-if="polishLoading === 'polish'" class="spinner" style="width: 12px; height: 12px" />
                        <Pencil v-else :size="12" /> 帮我润色
                      </button>
                      <button class="link" :disabled="!!polishLoading" @click="aiAssist('write')">
                        <span v-if="polishLoading === 'write'" class="spinner" style="width: 12px; height: 12px" />
                        <Wand2 v-else :size="12" /> 帮我写
                      </button>
                    </div>
                  </div>

                  <div class="scene-box">
                    <div class="scene-file-row">
                      <button
                        class="file-chip"
                        :title="draft.knowledgeFile ? `${draft.knowledgeFile.name}（点击可重新上传）` : '上传话术文档'"
                        @click="triggerUpload"
                      >
                        <FileSpreadsheet :size="14" />
                        <span class="file-name">{{ draft.knowledgeFile?.name || '上传话术文档' }}</span>
                      </button>
                      <span v-if="draft.knowledgeFile" class="file-status" :class="{ fail: draft.knowledgeFile.status === '解析失败' }">
                        <span v-if="uploading || draft.knowledgeFile.status === '解析中'" class="spinner" style="width: 11px; height: 11px" />
                        {{ uploading ? '解析中' : draft.knowledgeFile.status }}
                      </span>
                      <span v-if="selectedTagCount" class="file-tag-count">已选 {{ selectedTagCount }} 个标签</span>

                      <div ref="tagWrap" class="tag-wrap">
                        <button
                          class="tag-btn"
                          :class="{ active: showTags }"
                          title="设置剧本与客户标签"
                          @click.stop="showTags = !showTags"
                        >
                          <Tag :size="13" /> 标签
                          <i v-if="selectedTagCount" class="tag-badge">{{ selectedTagCount }}</i>
                        </button>

                        <transition name="pop">
                          <div v-if="showTags" class="tag-pop" @click.stop>
                            <div class="tp-head">
                              <div class="tp-title">标签</div>
                              <button class="tp-close" title="收起" @click="showTags = false"><X :size="13" /></button>
                            </div>
                            <div class="tp-sub">剧本标签</div>
                            <div class="tp-chips">
                              <button
                                v-for="t in SCRIPT_TAGS"
                                :key="t"
                                class="tp-chip"
                                :class="{ active: draft.scriptTags.includes(t) }"
                                @click="toggleTag('script', t)"
                              >
                                {{ t }}
                              </button>
                            </div>
                            <div class="tp-sub">客户标签</div>
                            <div class="tp-chips">
                              <button
                                v-for="t in CUSTOMER_TAGS"
                                :key="t"
                                class="tp-chip"
                                :class="{ active: draft.customerTags.includes(t) }"
                                @click="toggleTag('customer', t)"
                              >
                                {{ t }}
                              </button>
                            </div>
                            <div class="tp-foot">点击标签即可勾选 / 取消，点击空白处或按 Esc 收起</div>
                          </div>
                        </transition>
                      </div>
                    </div>

                    <textarea
                      v-model="sceneText"
                      class="scene-text"
                      rows="7"
                      placeholder="请按【场景】【你的角色】【沟通方式】【任务】描述对练设定，也可点击右上角「帮我写」自动生成"
                    ></textarea>
                    <div class="scene-foot">
                      <button class="icon-btn" title="上传话术文档" @click="triggerUpload"><Paperclip :size="15" /></button>
                      <button class="icon-btn" title="格式整理" @click="sceneText = sceneText.replace(/\n{3,}/g, '\n\n').trim()">
                        <SlidersHorizontal :size="15" />
                      </button>
                    </div>
                  </div>
                </section>

                <!-- 角色设置 -->
                <section v-if="active === 'role'" id="ed-sec-role" class="sec role-sec">
                  <div class="tab-head">
                    <h3>角色设置</h3>
                    <p class="tab-sub">配置 AI 客户与学员的角色卡。一个剧本可以挂多个角色，对练任务会绑定其中一位作为客户。</p>
                  </div>

                  <div class="role-bind-row">
                    <span class="role-bind-label">本次对练绑定：</span>
                    <span v-if="defaultRole" class="role-bind-pill">{{ defaultRole.name }} · 当前客户</span>
                    <span v-else class="role-bind-empty">暂未绑定客户角色</span>
                    <div class="role-bind-actions">
                      <button class="fig-btn-outline" @click="roleLibOpen = true">角色库</button>
                      <button class="fig-btn-blue" @click="newRoleOpen = true">＋ 新建角色</button>
                    </div>
                  </div>

                  <div v-if="boundRoles.length" class="fig-role-list">
                    <div v-for="(r, idx) in boundRoles" :key="r.id" class="fig-role-card">
                      <div class="fig-role-avatar" :class="idx % 2 ? 'blue' : 'orange'">{{ (r.name || '客').slice(0, 1) }}</div>
                      <div class="fig-role-main">
                        <div class="fig-role-name-row">
                          <span class="fig-role-name">{{ r.name }}</span>
                          <span v-if="idx === 0" class="default-badge">默认客户</span>
                        </div>
                        <div class="fig-role-meta">{{ roleMeta(r) }}</div>
                        <div v-if="roleCardTags(r).length" class="fig-role-tags">
                          <span v-for="t in roleCardTags(r)" :key="t">{{ t }}</span>
                        </div>
                        <div v-if="idx === 0" class="fig-role-default-tip">对练页与预览调试将使用这位客户角色</div>
                        <button v-else class="fig-role-set-default" @click="setDefaultRole(r.id)">设为默认客户</button>
                      </div>
                      <div class="fig-role-actions">
                        <button title="在角色库中查看" @click="roleLibOpen = true">编辑</button>
                        <span class="fig-role-dot">·</span>
                        <button title="从当前剧本移除" @click="removeRole(r.id)">删除</button>
                      </div>
                    </div>
                  </div>
                  <div v-else class="role-empty">
                    <span class="muted">尚未绑定陪练角色，</span>
                    <button class="link" @click="roleLibOpen = true">从角色库选择</button>
                    <span class="muted">或</span>
                    <button class="link" @click="newRoleOpen = true">新建角色</button>
                  </div>

                  <div class="info-banner role-info">
                    <span class="info-i">i</span>
                    <p>「场景描述」里的「你的角色」描述的是客户性格与处境，角色卡决定对练页展示的头像、称呼与客户画像。两边保持一致，体验最自然。</p>
                  </div>

                  <div class="role-foot-row">
                    <span>需要更多角色？从角色库一键引用，或新建一个专属客户。</span>
                    <button class="fig-btn-soft" @click="roleLibOpen = true">打开角色库</button>
                  </div>
                </section>

                <!-- 会话框架 -->
                <section v-if="active === 'frame'" id="ed-sec-frame" class="sec frame-sec">
                  <div class="tab-head">
                    <h3>会话框架</h3>
                    <p class="tab-sub">框架决定这通电话的推进节奏：先聊什么、后聊什么、在哪些节点必须完成关键动作。</p>
                  </div>

                  <div class="frame-two-col">
                    <div class="fig-fld">
                      <label class="fig-label">框架来源文档</label>
                      <button class="fig-box fig-pick-box" title="点击选择知识库文档" @click="openDocPicker">
                        <span class="fig-box-text">{{ draft.knowledgeFile?.name || draft.framework.fileName || '选择知识库文档' }}</span>
                      </button>
                    </div>
                    <div class="fig-fld">
                      <label class="fig-label">节点数量</label>
                      <div class="fig-box fig-readonly">{{ nodes.length }} 个会话节点</div>
                    </div>
                  </div>

                  <div class="frame-theme-head">
                    <label class="fig-label">框架主题</label>
                    <button class="fig-btn-soft sm" :disabled="genLoading" @click="regenerateFramework">
                      <span v-if="genLoading" class="spinner" style="width: 12px; height: 12px" />
                      {{ genLoading ? '生成中…' : 'AI 重新生成' }}
                    </button>
                  </div>
                  <textarea
                    v-model="draft.framework.theme"
                    class="fig-textarea"
                    rows="3"
                    placeholder="AI 将根据场景与话术文档生成框架主题"
                  ></textarea>

                  <div class="frame-divider"></div>
                  <div class="frame-node-head">
                    <h4>会话节点</h4>
                    <button class="fig-btn-outline sm" :disabled="genLoading" @click="addNode">＋ 添加节点</button>
                  </div>
                  <div v-if="genLoading" class="gen-loading">
                    <span class="spinner" /> AI 正在生成会话框架，请稍候…
                  </div>
                  <div v-else class="frame-node-list">
                    <div
                      v-for="(n, i) in draft.framework.nodes"
                      :key="n.id"
                      class="frame-node"
                      :class="{ active: selectedNodeId === n.id }"
                      @click="selectNode(n.id)"
                    >
                      <span class="frame-node-seq" :class="{ active: selectedNodeId === n.id }">{{ i + 1 }}</span>
                      <input
                        v-model="n.title"
                        class="frame-node-input"
                        placeholder="节点标题"
                        @focus="selectNode(n.id)"
                      />
                      <button class="frame-node-del" @click.stop="removeNode(i)">删除</button>
                    </div>
                    <div v-if="!draft.framework.nodes.length" class="frame-node-empty">还没有会话节点，点击右上角「添加节点」开始配置</div>
                  </div>
                </section>

                <!-- 能力雷达 -->
                <section v-if="active === 'rubric'" id="ed-sec-rubric" class="sec">
                  <div class="sec-head">
                    <ChevronDown :size="16" />
                    <h3>能力雷达 <span class="help-dot">?</span></h3>
                  </div>
                  <div class="sel-wrap rubric-tpl">
                    <select v-model="draft.rubric.template" class="sel">
                      <option value="">请选择能力雷达模板</option>
                      <option v-for="t in [...new Set([draft.rubric.template, ...rubricTemplates])].filter(Boolean)" :key="t">{{ t }}</option>
                    </select>
                    <ChevronDown :size="14" class="sel-arrow" />
                  </div>
                  <div class="rubric-card">
                    <button class="link rubric-edit" @click="openRubricEditor"><Pencil :size="12" /> 编辑</button>
                    <RadarChart :labels="radarLabels" :values="radarLabels.map(() => 0)" :size="236" />
                    <div class="rubric-name-hint">{{ draft.rubric.name || '未命名能力雷达' }} · 共 {{ draft.rubric.dims.length }} 个能力维度</div>
                  </div>

                  <div class="overall-label">
                    <span class="block-label" style="margin: 0">总评 <span class="help-dot">?</span></span>
                    <button class="link" @click="resetOverallPrompt">重置</button>
                  </div>
                  <div class="overall-box">
                    <textarea
                      v-model="draft.rubric.overallPrompt"
                      class="overall-input"
                      rows="2"
                      maxlength="1500"
                      placeholder="请输入对话总评提示词，定义大模型对整场对话的评价要求"
                    ></textarea>
                    <div class="counter">{{ draft.rubric.overallPrompt.length }}/1500</div>
                  </div>
                </section>

                <!-- 高级设置 -->
                <section v-if="active === 'advanced'" id="ed-sec-advanced" class="sec adv-sec">
                  <div class="tab-head">
                    <h3>高级设置</h3>
                    <p class="tab-sub">控制 AI 客户的对话节奏与本次对练的留痕方式。</p>
                  </div>

                  <div class="adv-top-grid">
                    <div class="fig-fld">
                      <label class="fig-label">AI 客户语速</label>
                      <div class="speed-seg">
                        <button
                          v-for="s in speechRateOptions"
                          :key="s.value"
                          :class="{ active: draft.advanced.speechRate === s.value }"
                          @click="draft.advanced.speechRate = s.value"
                        >
                          {{ s.label }}
                        </button>
                      </div>
                    </div>
                    <div class="fig-fld">
                      <label class="fig-label">单次会话时长上限</label>
                      <div class="sel-wrap fig-select-wrap">
                        <select v-model.number="draft.advanced.maxDurationMin" class="fig-select">
                          <option v-for="m in durationOptions" :key="m" :value="m">{{ m }} 分钟</option>
                          <option :value="0">不限制</option>
                        </select>
                        <ChevronDown :size="14" class="sel-arrow" />
                      </div>
                    </div>
                  </div>

                  <div class="adv-switch-list">
                    <div class="adv-switch-row">
                      <div class="adv-switch-info">
                        <div class="adv-switch-title">允许学员打断</div>
                        <div class="adv-switch-desc">AI 客户说话时，学员可以随时插话，更接近真实通话</div>
                      </div>
                      <button
                        class="fig-switch"
                        :class="{ on: draft.advanced.allowInterrupt }"
                        role="switch"
                        :aria-checked="draft.advanced.allowInterrupt"
                        @click="draft.advanced.allowInterrupt = !draft.advanced.allowInterrupt"
                      >
                        <span></span>
                      </button>
                    </div>
                    <div class="adv-switch-row">
                      <div class="adv-switch-info">
                        <div class="adv-switch-title">挂断后自动评分</div>
                        <div class="adv-switch-desc">由大模型从能力雷达的维度打分并生成点评</div>
                      </div>
                      <button
                        class="fig-switch"
                        :class="{ on: draft.advanced.autoEvaluate }"
                        role="switch"
                        :aria-checked="draft.advanced.autoEvaluate"
                        @click="draft.advanced.autoEvaluate = !draft.advanced.autoEvaluate"
                      >
                        <span></span>
                      </button>
                    </div>
                    <div class="adv-switch-row">
                      <div class="adv-switch-info">
                        <div class="adv-switch-title">保留会话录音与转写</div>
                        <div class="adv-switch-desc">用于练习记录回看与合规审计</div>
                      </div>
                      <button
                        class="fig-switch"
                        :class="{ on: draft.advanced.keepRecording }"
                        role="switch"
                        :aria-checked="draft.advanced.keepRecording"
                        @click="draft.advanced.keepRecording = !draft.advanced.keepRecording"
                      >
                        <span></span>
                      </button>
                    </div>
                    <div class="adv-switch-row">
                      <div class="adv-switch-info">
                        <div class="adv-switch-title">客户主动追问</div>
                        <div class="adv-switch-desc">学员长时间沉默时，AI 客户会追问一句，避免冷场</div>
                      </div>
                      <button
                        class="fig-switch"
                        :class="{ on: draft.advanced.autoFollowup }"
                        role="switch"
                        :aria-checked="draft.advanced.autoFollowup"
                        @click="draft.advanced.autoFollowup = !draft.advanced.autoFollowup"
                      >
                        <span></span>
                      </button>
                    </div>
                  </div>

                  <div class="info-banner adv-info">
                    <span class="info-i">i</span>
                    <p>高级设置随剧本保存；任务的「会话节点提示 / 学员话术提示」开关在会话任务里单独控制。</p>
                  </div>
                </section>
              </div>

              <footer class="ed-foot">
                <button class="pill-btn" :disabled="saving" @click="save">
                  <span v-if="saving" class="spinner" style="border-top-color: #fff; border-color: rgba(255,255,255,0.4)" />
                  保存
                </button>
                <button class="pill-btn white" @click="close">取消</button>
              </footer>
            </div>

            <!-- 右侧预览调试 -->
            <aside class="ed-preview" :class="{ full: pvFull }">
              <div class="pv-head">
                <span class="pv-title">预览调试</span>
                <div class="pv-tools">
                  <button class="icon-btn sm" title="重置对话" @click="resetPreview()"><RotateCcw :size="14" /></button>
                  <button class="icon-btn sm" :title="pvFull ? '还原预览' : '放大预览'" @click="pvFull = !pvFull">
                    <Minimize2 v-if="pvFull" :size="14" />
                    <Maximize2 v-else :size="14" />
                  </button>
                </div>
              </div>

              <template v-if="pvRole">
                <div class="pv-role" @click="pvMenuOpen = !pvMenuOpen">
                  <UserAvatar :avatar-key="pvRole.avatar" :name="pvRole.name" :size="42" />
                  <div class="pv-role-info">
                    <div class="pv-role-name">{{ pvRole.name }} <span class="pv-switch">⇄</span></div>
                    <div class="pv-role-sub">{{ pvRole.gender }} · {{ pvRole.group }}</div>
                  </div>
                  <transition name="pop">
                    <div v-if="pvMenuOpen" class="pv-menu" @click.stop>
                      <button
                        v-for="r in boundRoles"
                        :key="r.id"
                        class="pv-menu-item"
                        :class="{ active: r.id === pvRoleId }"
                        @click="pickRole(r.id)"
                      >
                        <UserAvatar :avatar-key="r.avatar" :name="r.name" :size="26" />
                        <span>{{ r.name }}</span>
                      </button>
                    </div>
                  </transition>
                </div>

                <div ref="chatEl" class="pv-chat">
                  <div v-if="pvInitializing" class="pv-msg ai">
                    <UserAvatar :avatar-key="pvRole.avatar" :name="pvRole.name" :size="32" />
                    <div class="pv-bubble-wrap">
                      <div class="pv-name">{{ pvRole.name }}</div>
                      <div class="pv-bubble typing"><span class="typing-dots"><i></i><i></i><i></i></span></div>
                    </div>
                  </div>
                  <div v-for="(m, i) in pvMessages" :key="i" class="pv-msg" :class="m.role === 'user' ? 'me' : 'ai'">
                    <template v-if="m.role === 'assistant'">
                      <UserAvatar :avatar-key="pvRole.avatar" :name="pvRole.name" :size="32" />
                      <div class="pv-bubble-wrap">
                        <div class="pv-name">{{ pvRole.name }}</div>
                        <div class="pv-bubble">{{ m.content }}</div>
                      </div>
                    </template>
                    <template v-else>
                      <div class="pv-bubble-wrap">
                        <div class="pv-bubble me-bubble">{{ m.content }}</div>
                      </div>
                    </template>
                  </div>
                  <div v-if="pvSending" class="pv-msg ai">
                    <UserAvatar :avatar-key="pvRole.avatar" :name="pvRole.name" :size="32" />
                    <div class="pv-bubble-wrap">
                      <div class="pv-name">{{ pvRole.name }}</div>
                      <div class="pv-bubble typing"><span class="typing-dots"><i></i><i></i><i></i></span></div>
                    </div>
                  </div>
                </div>

                <div class="pv-input-box">
                  <textarea
                    ref="pvInputEl"
                    v-model="pvInput"
                    class="pv-textarea"
                    rows="2"
                    placeholder="请输入 (Enter发送) (Ctrl + Enter 换行)"
                    @keydown="onPreviewKeydown"
                  ></textarea>
                  <div class="pv-send-row">
                    <button class="pv-send" :disabled="!pvInput.trim() || pvSending" title="发送" @click="sendPreview">
                      <ArrowUp :size="16" :stroke-width="2.4" />
                    </button>
                  </div>
                </div>
              </template>
              <div v-else class="pv-empty">
                <div class="pv-empty-ico"><UserRound :size="22" /></div>
                <p>请先在「角色设置」中选择或新建角色，<br />即可在此预览角色对话效果。</p>
              </div>
            </aside>
          </div>

          <input
            ref="fileInput"
            type="file"
            accept=".xlsx,.xls,.docx,.pdf,.txt,.csv"
            style="display: none"
            @change="onFilePicked"
          />
        </div>
      </div>
    </transition>
  </teleport>

  <!-- 角色库（M11） -->
  <Modal v-model="roleLibOpen" title="角色库" width="700px" :padding="'4px 26px 20px'">
    <div class="lib-sub">跨剧本复用的 AI 客户角色卡 · 选择一个引用到当前剧本</div>
    <div class="lib-grid">
      <div
        v-for="(r, idx) in allRoles"
        :key="r.id"
        class="lib-card"
        :class="{ on: draft?.roleIds.includes(r.id) }"
        @click="toggleBindRole(r)"
      >
        <div class="lib-avatar" :class="['tone-' + (idx % 4)]">{{ (r.name || '客').slice(0, 1) }}</div>
        <div class="lib-info">
          <div class="lib-name-row">
            <span class="lib-name">{{ r.name }}</span>
            <span v-if="draft?.roleIds.includes(r.id)" class="lib-selected">已选</span>
          </div>
          <div class="lib-meta">{{ roleMeta(r) }}</div>
          <div class="lib-tags">
            <span v-for="t in (r.tags || []).slice(0, 2)" :key="t">{{ t }}</span>
          </div>
        </div>
      </div>
      <div v-if="!allRoles.length" class="empty" style="grid-column: 1 / -1">角色库为空，请先新建角色</div>
    </div>
    <div class="lib-foot-hint">
      <span>没有合适的角色？可以先新建，再引用到剧本里。</span>
      <button class="lib-add" @click="roleLibOpen = false; newRoleOpen = true">＋ 新建角色</button>
    </div>
    <template #footer>
      <button class="pill-btn white" @click="roleLibOpen = false">关闭</button>
      <button class="pill-btn" @click="roleLibOpen = false">引用所选角色</button>
    </template>
  </Modal>

  <!-- 选择知识库文档 -->
  <Modal v-model="docPickerOpen" title="选择知识库文档" width="560px">
    <div class="doc-pick-list">
      <button
        v-for="d in knowledgeDocs"
        :key="d.id"
        class="doc-pick-item"
        :class="{ on: draft?.knowledgeFile?.docId === d.id || draft?.knowledgeFile?.name === d.filename }"
        @click="pickKnowledgeDoc(d)"
      >
        <span class="doc-pick-name">{{ d.filename }}</span>
        <span class="doc-pick-meta">{{ d.status }} · {{ d.chars }} 字</span>
      </button>
      <div v-if="!knowledgeDocs.length" class="doc-pick-empty">知识库暂无文档，可上传一份新的资料文档</div>
    </div>
    <template #footer>
      <button class="pill-btn white" @click="triggerUpload">上传新文档</button>
      <button class="pill-btn" @click="docPickerOpen = false">关闭</button>
    </template>
  </Modal>

  <!-- 新建角色 -->
  <NewRoleDialog v-model="newRoleOpen" @created="onRoleCreated" />
</template>

<style scoped>
.ed-overlay {
  position: fixed;
  inset: 0;
  background: rgba(70, 86, 126, 0.45);
  backdrop-filter: blur(2px);
  z-index: 900;
  padding: 12px;
}
.frame-set-wrap { position: relative; }
.icon-btn.on { background: #E9EFFF; color: var(--blue); }
.frame-set-pop { position: absolute; right: 0; top: 34px; width: 260px; background: #fff; border-radius: 12px; padding: 12px; box-shadow: 0 16px 40px rgba(40, 62, 130, 0.18); border: 1px solid #FAF8F3; z-index: 40; display: flex; flex-direction: column; gap: 9px; }
.fsp-title { font-size: 12.5px; font-weight: 700; color: #2B2F36; }
.fsp-row { display: flex; align-items: center; justify-content: space-between; gap: 8px; font-size: 12px; color: #77736A; }
.fsp-sel { width: 140px; height: 30px; font-size: 12px; }
.fsp-check { display: flex; align-items: flex-start; gap: 6px; font-size: 12px; color: #2B2F36; line-height: 1.5; }
.fsp-tip { font-size: 11px; color: #9B978D; line-height: 1.6; }
.fsp-foot { display: flex; justify-content: flex-end; border-top: 1px dashed #FAF8F3; padding-top: 7px; }
.node-set-panel { margin: 0 0 10px; background: #FAF8F3; border: 1px solid #E9EFFF; border-radius: 10px; padding: 10px 12px; display: flex; flex-direction: column; gap: 8px; }
.nsp-check { display: flex; align-items: center; gap: 6px; font-size: 12px; color: #2B2F36; }
.nsp-row { display: flex; align-items: center; gap: 8px; font-size: 12px; color: #77736A; }
.nsp-row em { font-style: normal; font-size: 11px; color: #9B978D; }
.nsp-ipt { width: 64px; height: 30px; font-size: 12px; }
.nsp-ipt.wide { flex: 1; width: auto; }
.nsp-tip { font-size: 11px; color: #9B978D; line-height: 1.6; }
.ed-preview.full { position: fixed; inset: 18px; width: auto !important; max-width: none !important; z-index: 950; border-radius: 16px; box-shadow: 0 30px 90px rgba(24, 40, 92, 0.32); }
.ed-preview.full .pv-chat { max-height: none; flex: 1; }
.editor {
  width: 100%;
  height: 100%;
  background: #fff;
  border-radius: 18px;
  box-shadow: 0 30px 90px rgba(24, 40, 92, 0.28);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.ed-head {
  height: 58px;
  flex: none;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 22px 0 26px;
}
.ed-title { display: flex; align-items: center; gap: 8px; font-size: 17px; font-weight: 700; color: #0F42BC; }
.ed-pencil { color: #9B978D; display: inline-flex; padding: 4px; border-radius: 6px; }
.ed-pencil:hover { color: var(--blue); background: #FAF8F3; }
.ed-close { color: #9B978D; width: 32px; height: 32px; border-radius: 8px; display: inline-flex; align-items: center; justify-content: center; }
.ed-close:hover { background: #FAF8F3; color: var(--ink); }

.ed-body { flex: 1; min-height: 0; display: flex; }
.ed-anchors {
  width: 118px;
  flex: none;
  padding: 12px 0 0 22px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.anchor {
  position: relative;
  text-align: left;
  height: 38px;
  font-size: 14px;
  color: #77736A;
  padding-left: 14px;
  border-radius: 6px;
  transition: color 0.15s;
}
.anchor:hover { color: var(--blue); }
.anchor.active { color: #0F42BC; font-weight: 700; }
.anchor.active::before {
  content: "";
  position: absolute;
  left: 0;
  top: 8px;
  bottom: 8px;
  width: 3px;
  border-radius: 3px;
  background: var(--blue);
}
.ed-main { flex: 1; min-width: 0; display: flex; flex-direction: column; }
.ed-scroll { flex: 1; overflow-y: auto; padding: 6px 36px 8px 6px; }
.sec { margin-bottom: 26px; }
.sec-head { display: flex; align-items: center; gap: 6px; margin-bottom: 14px; color: #2B2F36; }
.sec-head.between { justify-content: space-between; }
.sec-head-left { display: flex; align-items: center; gap: 6px; }
.sec-head h3 { font-size: 17px; font-weight: 700; color: #0F42BC; letter-spacing: 0.2px; display: inline-flex; align-items: center; gap: 6px; }
.head-links { display: flex; align-items: center; gap: 16px; }
.fld { margin-bottom: 14px; }
.scene-label-row { display: flex; align-items: center; justify-content: space-between; margin: 2px 0 8px; }
.scene-label-row .field-label { margin: 0; }
.ai-links { display: flex; align-items: center; gap: 16px; }
.ai-links .link[disabled] { opacity: 0.6; cursor: default; }

.scene-box {
  position: relative;
  border: 1px solid #EFEADF;
  border-radius: 12px;
  background: #FAF8F3;
  padding: 10px 14px 8px;
}
.scene-file-row { display: flex; align-items: center; gap: 10px; margin-bottom: 4px; position: relative; }
.file-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 30px;
  padding: 0 10px;
  border-radius: 8px;
  background: #E9EFFF;
  color: var(--blue);
  font-size: 12.5px;
  max-width: 300px;
}
.file-chip:hover { background: #E9EFFF; }
.file-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.file-status { display: inline-flex; align-items: center; gap: 4px; font-size: 12px; color: #9B978D; }
.file-status.fail { color: var(--red); }
.file-tag-count { font-size: 11.5px; color: #77736A; white-space: nowrap; }
.tag-wrap { margin-left: auto; position: relative; flex: none; }
.tag-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  color: #77736A;
  padding: 4px 8px;
  border-radius: 6px;
}
.tag-btn:hover, .tag-btn.active { background: #E9EFFF; color: var(--blue); }
.tag-badge {
  font-style: normal;
  min-width: 15px;
  height: 15px;
  padding: 0 4px;
  border-radius: 999px;
  background: var(--blue);
  color: #fff;
  font-size: 10px;
  line-height: 15px;
  text-align: center;
}
.tag-pop {
  position: absolute;
  right: 0;
  top: 32px;
  width: 316px;
  background: #fff;
  border-radius: 12px;
  border: 1px solid #FAF8F3;
  box-shadow: 0 18px 46px rgba(40, 62, 130, 0.18);
  padding: 12px 14px;
  z-index: 30;
}
.tp-head { display: flex; align-items: center; justify-content: space-between; }
.tp-close {
  width: 22px; height: 22px; border-radius: 6px; display: inline-flex; align-items: center; justify-content: center;
  color: #9B978D;
}
.tp-close:hover { background: #FAF8F3; color: #2B2F36; }
.tp-title { font-size: 12.5px; font-weight: 700; color: #2B2F36; }
.tp-foot { margin-top: 9px; font-size: 11px; color: #9B978D; }
.pop-enter-active, .pop-leave-active { transition: opacity 0.14s ease, transform 0.14s ease; transform-origin: top right; }
.pop-enter-from, .pop-leave-to { opacity: 0; transform: translateY(-4px) scale(0.97); }
.tp-sub { font-size: 12px; color: #77736A; margin: 6px 0 6px; }
.tp-chips { display: flex; flex-wrap: wrap; gap: 7px; }
.tp-chip { padding: 3px 9px; border-radius: 5px; background: #FAF8F3; color: #77736A; font-size: 12px; }
.tp-chip:hover { background: #E9EFFF; color: var(--blue); }
.tp-chip.active { background: #E9EFFF; color: var(--blue); font-weight: 600; }
.scene-text {
  width: 100%;
  border: none;
  outline: none;
  resize: none;
  background: transparent;
  font-size: 13.5px;
  line-height: 1.95;
  color: #2B2F36;
  padding: 4px 2px 0;
  font-family: inherit;
}
.scene-text::placeholder { color: #9B978D; }
.scene-foot { display: flex; justify-content: flex-end; gap: 4px; }

/* 角色 */
.role-cards { display: flex; flex-wrap: wrap; gap: 14px; }
.role-card {
  position: relative;
  display: flex;
  align-items: center;
  gap: 11px;
  width: 186px;
  padding: 12px 14px;
  border-radius: 12px;
  background: #FAF8F3;
  border: 1px solid #FAF8F3;
}
.role-card:hover { border-color: #E9EFFF; background: #fff; }
.rc-info { min-width: 0; }
.rc-name { font-size: 14px; font-weight: 600; color: #0F42BC; }
.rc-sub { font-size: 12px; color: #77736A; margin-top: 2px; }
.rc-remove {
  position: absolute; right: 6px; top: 6px; width: 18px; height: 18px; border-radius: 50%;
  display: none; align-items: center; justify-content: center; color: #9B978D; background: #FAF8F3;
}
.role-card:hover .rc-remove { display: inline-flex; }
.role-card:hover .rc-name { padding-right: 10px; }
.rc-remove:hover { color: var(--red); background: #FDECEA; }
.role-empty { display: flex; align-items: center; gap: 6px; font-size: 13px; padding: 14px 16px; background: #FAF8F3; border-radius: 12px; border: 1px dashed #EFEADF; }
.role-empty .link { font-size: 13px; }

/* 框架 */
.frame-tools { display: flex; align-items: center; gap: 6px; }
.file-pill {
  display: inline-flex; align-items: center; gap: 4px; height: 28px; padding: 0 8px; border-radius: 6px;
  font-size: 12.5px; color: #77736A;
}
.file-pill:hover { background: #FAF8F3; color: var(--blue); }
.ai-regen { font-weight: 600; margin-left: 6px; gap: 4px; }
.ai-regen[disabled] { opacity: 0.6; cursor: default; }
.block-label { font-size: 13.5px; font-weight: 600; color: #2B2F36; margin: 4px 0 8px; }
.theme-box {
  width: 100%; border: 1px solid #FAF8F3; border-radius: 10px; background: #FAF8F3; padding: 12px 14px;
  font-size: 13px; line-height: 1.8; color: #2B2F36; resize: none; outline: none; margin-bottom: 12px; font-family: inherit;
}
.theme-box:focus { background: #fff; border-color: var(--blue-line); }
.gen-loading { display: flex; align-items: center; gap: 8px; color: #77736A; font-size: 13px; padding: 18px 4px; }
.node-card {
  background: #FAF8F3; border-radius: 12px; padding: 14px 16px 12px; margin-bottom: 12px;
  border: 1px solid transparent; transition: border-color 0.15s, background 0.15s;
}
.node-card:hover { background: #FAF8F3; border-color: #E9EFFF; }
.node-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 8px; }
.node-title-wrap { display: flex; align-items: center; gap: 6px; flex: 1; min-width: 0; }
.node-seq { font-size: 14.5px; font-weight: 700; color: #0F42BC; }
.node-title-input {
  flex: 1; border: 1px solid transparent; background: transparent; outline: none; border-radius: 6px;
  font-size: 14.5px; font-weight: 700; color: #0F42BC; height: 28px; padding: 0 6px; margin-left: -6px;
  min-width: 0;
}
.node-title-input:hover { background: #FAF8F3; }
.node-title-input:focus { background: #fff; border-color: var(--blue-line); }
.node-acts { display: flex; align-items: center; gap: 2px; }
.icon-btn.sm { width: 24px; height: 24px; border-radius: 6px; }
.node-row { display: flex; align-items: flex-start; gap: 6px; margin-top: 4px; }
.node-label { flex: none; font-size: 13px; font-weight: 600; color: #2B2F36; line-height: 1.8; padding-top: 0; }
.node-input {
  flex: 1; border: 1px solid transparent; background: transparent; outline: none; resize: none;
  font-size: 13px; line-height: 1.8; color: #2B2F36; border-radius: 6px; padding: 1px 6px; font-family: inherit;
  min-height: 28px;
}
.node-input:hover { background: #FAF8F3; }
.node-input:focus { background: #fff; border-color: var(--blue-line); }
.add-node {
  width: 100%; height: 38px; border-radius: 10px; border: 1px dashed #C7D8FB; color: #1657E9;
  display: flex; align-items: center; justify-content: center; gap: 5px; font-size: 13px; background: #FAF8F3;
}
.add-node:hover { border-color: var(--blue); color: var(--blue); background: #FAF8F3; }

/* 能力雷达 */
.rubric-tpl { display: flex; margin-bottom: 12px; }
.rubric-card {
  position: relative; border: 1px solid #FAF8F3; border-radius: 12px; background: #FAF8F3;
  display: flex; flex-direction: column; align-items: center; padding: 16px 12px 12px; margin-bottom: 16px;
}
.rubric-edit { position: absolute; right: 14px; top: 12px; gap: 4px; font-weight: 600; }
.rubric-name-hint { font-size: 11.5px; color: #9B978D; margin-top: 4px; }
.overall-label { display: flex; align-items: center; gap: 10px; margin-bottom: 8px; }
.overall-box { border: 1px solid #EFEADF; border-radius: 10px; padding: 8px 12px 4px; background: #fff; }
.overall-box:focus-within { border-color: var(--blue); box-shadow: 0 0 0 3px rgba(22, 87, 233, 0.08); }
.overall-input { width: 100%; border: none; outline: none; resize: none; font-size: 13px; line-height: 1.75; color: #2B2F36; font-family: inherit; }

/* 高级设置 */
.adv-head { display: flex; align-items: center; gap: 6px; color: #2B2F36; }
.adv-head h3 { font-size: 16px; font-weight: 700; color: #2B2F36; }
.adv-panel { margin-top: 12px; border: 1px solid #FAF8F3; border-radius: 12px; padding: 14px 16px; background: #FAF8F3; display: flex; flex-direction: column; gap: 12px; }
.adv-row { display: flex; align-items: center; gap: 14px; font-size: 12.5px; color: #77736A; flex-wrap: wrap; }
.adv-label { width: 80px; color: #2B2F36; font-weight: 600; }
.radio-pill { display: inline-flex; align-items: center; gap: 4px; cursor: pointer; }
.inline-input { display: inline-flex; align-items: center; gap: 6px; }
.adv-tip { font-size: 11.5px; color: #9B978D; }
.switch-pill { display: inline-flex; align-items: center; gap: 7px; font-size: 12.5px; color: #77736A; cursor: pointer; }
.switch-pill input { width: 15px; height: 15px; accent-color: var(--blue); }
.muted { color: #77736A; font-size: 12.5px; }

.ed-foot {
  flex: none; height: 62px; display: flex; align-items: center; justify-content: center; gap: 14px;
  padding-bottom: 6px;
}
.ed-foot .pill-btn { min-width: 96px; height: 36px; padding: 0 28px; }

/* 预览调试 */
.ed-preview {
  width: 356px; flex: none; margin: 8px 14px 14px 0; border-radius: 14px;
  background: linear-gradient(180deg, #FAF8F3 0%, #FAF8F3 100%);
  border: 1px solid #FAF8F3;
  display: flex; flex-direction: column; overflow: hidden; position: relative;
}
.pv-head { display: flex; align-items: center; justify-content: space-between; padding: 14px 14px 8px 16px; flex: none; }
.pv-title { font-size: 15px; font-weight: 700; color: #0F42BC; }
.pv-tools { display: flex; gap: 2px; }
.pv-role { position: relative; display: flex; align-items: center; gap: 10px; padding: 2px 16px 12px; cursor: pointer; flex: none; }
.pv-role-info { min-width: 0; }
.pv-role-name { font-size: 14px; font-weight: 600; color: #0F42BC; display: flex; align-items: center; gap: 4px; }
.pv-switch { color: #9B978D; font-size: 13px; }
.pv-role-sub { font-size: 11.5px; color: #77736A; margin-top: 1px; }
.pv-menu {
  position: absolute; left: 14px; top: 48px; min-width: 150px; background: #fff; border-radius: 10px;
  box-shadow: 0 12px 34px rgba(40, 62, 130, 0.2); padding: 6px; z-index: 20;
}
.pv-menu-item { display: flex; align-items: center; gap: 8px; width: 100%; padding: 6px 8px; border-radius: 7px; font-size: 13px; color: #2B2F36; }
.pv-menu-item:hover { background: #FAF8F3; }
.pv-menu-item.active { color: var(--blue); font-weight: 600; background: #E9EFFF; }
.pv-chat { flex: 1; overflow-y: auto; padding: 6px 14px 8px 16px; display: flex; flex-direction: column; gap: 12px; }
.pv-msg { display: flex; align-items: flex-start; gap: 8px; }
.pv-msg.me { justify-content: flex-end; }
.pv-bubble-wrap { max-width: 82%; min-width: 0; }
.pv-name { font-size: 11.5px; color: #77736A; margin-bottom: 3px; }
.pv-msg.me .pv-name { text-align: right; }
.pv-bubble {
  background: #fff; border-radius: 10px; padding: 9px 12px; font-size: 13px; line-height: 1.7; color: #2B2F36;
  box-shadow: 0 2px 8px rgba(70, 96, 160, 0.06); border: 1px solid #FAF8F3; word-break: break-word;
}
.pv-bubble.typing { width: 52px; padding: 10px 12px; }
.pv-bubble.me-bubble { background: #E9EFFF; border-color: #E9EFFF; color: #0F42BC; box-shadow: none; }
.pv-empty { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 10px; padding: 20px 30px; color: #9B978D; font-size: 13px; text-align: center; line-height: 1.8; }
.pv-empty-ico { width: 52px; height: 52px; border-radius: 50%; background: #E9EFFF; color: #1657E9; display: flex; align-items: center; justify-content: center; }
.pv-input-box {
  margin: 8px 12px 12px; flex: none; background: #fff; border-radius: 12px; padding: 8px 10px 8px;
  border: 1px solid #FAF8F3; box-shadow: 0 4px 14px rgba(70, 96, 160, 0.06);
}
.pv-input-box:focus-within { border-color: var(--blue-line); }
.pv-input-tools { display: flex; gap: 2px; }
.pv-textarea { width: 100%; border: none; outline: none; resize: none; font-size: 12.5px; line-height: 1.7; color: #2B2F36; font-family: inherit; padding: 2px 4px; background: transparent; }
.pv-textarea::placeholder { color: #9B978D; font-size: 12px; }
.pv-send-row { display: flex; justify-content: flex-end; }
.pv-send {
  width: 32px; height: 32px; border-radius: 50%; background: var(--pill-grad); color: #fff;
  display: flex; align-items: center; justify-content: center; box-shadow: 0 4px 12px rgba(22, 87, 233, 0.3);
  transition: all 0.15s;
}
.pv-send[disabled] { opacity: 0.35; box-shadow: none; cursor: not-allowed; }

/* 角色库（M11） */
.lib-sub { font-size: 12px; color: #77736a; margin: -2px 0 16px; }
.lib-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
.lib-card {
  display: flex;
  align-items: flex-start;
  gap: 14px;
  padding: 16px 16px 14px;
  border: 1px solid #e1dbcb;
  border-radius: 14px;
  background: #fffdf9;
  cursor: pointer;
  transition: all 0.15s;
}
.lib-card:hover { border-color: #b9c9f0; }
.lib-card.on { border: 1.5px solid #1657e9; box-shadow: 0 0 0 2px rgba(22, 87, 233, 0.08); }
.lib-avatar {
  width: 54px;
  height: 54px;
  border-radius: 50%;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-family: var(--font-serif);
  font-size: 23px;
  font-weight: 700;
  flex: none;
}
.lib-avatar.tone-0 { background: radial-gradient(circle at 30% 25%, #ffe6da, #fbd5c4); color: #de5327; }
.lib-avatar.tone-1 { background: radial-gradient(circle at 30% 25%, #e4ecff, #cfdcff); color: #1657e9; }
.lib-avatar.tone-2 { background: radial-gradient(circle at 30% 25%, #dff4ee, #c9ebdf); color: #0e8a76; }
.lib-avatar.tone-3 { background: radial-gradient(circle at 30% 25%, #fbf0d9, #f5e2b8); color: #b97413; }
.lib-info { flex: 1; min-width: 0; }
.lib-name-row { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.lib-name { font-size: 15px; font-weight: 700; color: #16181c; }
.lib-selected { padding: 2px 9px; border-radius: 11px; background: #1657e9; color: #fff; font-size: 10.5px; font-weight: 700; }
.lib-meta { margin-top: 4px; font-size: 11.5px; color: #77736a; }
.lib-tags { margin-top: 10px; display: flex; flex-wrap: wrap; gap: 5px; }
.lib-tags span { padding: 2px 9px; border-radius: 11px; border: 1px solid #e5e0d2; color: #77736a; font-size: 10.5px; }
.lib-foot-hint {
  margin-top: 18px;
  padding-top: 16px;
  border-top: 1px solid #eae5d9;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 10px;
}
.lib-foot-hint span { font-size: 11.5px; color: #9b978d; }
.lib-add { height: 34px; padding: 0 14px; border-radius: 9px; background: #eae5d9; color: #2b2f36; font-size: 12.5px; font-weight: 700; }
.lib-add:hover { background: #e0d9c9; }

/* ===== Figma A4-A8 剧本配置页布局 ===== */
.ed-overlay {
  position: fixed;
  inset: 62px 0 0 236px;
  background: #f4f1ea;
  backdrop-filter: none;
  padding: 0;
  z-index: 35;
  overflow: auto;
}
.editor {
  width: 100%;
  height: auto;
  min-height: 100%;
  background: #f4f1ea;
  border-radius: 0;
  box-shadow: none;
  display: flex;
  flex-direction: column;
  overflow: visible;
}
.se-pagehead { padding: 22px 32px 0; }
.se-back { font-size: 12px; color: #77736a; padding: 2px 0; background: transparent; }
.se-back:hover { color: #16181c; }
.se-titlebar { display: flex; align-items: flex-start; justify-content: space-between; gap: 16px; margin-top: 12px; }
.se-title-row { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.se-title-row h1 { font-size: 24px; font-weight: 700; color: #16181c; line-height: 1.3; }
.se-sub { margin-top: 8px; font-size: 12.5px; color: #77736a; }
.se-actions { display: flex; align-items: center; gap: 10px; flex: none; }
.ed-body {
  display: grid;
  grid-template-columns: 204px minmax(0, 1fr) 330px;
  gap: 16px;
  align-items: start;
  flex: none;
  min-height: 0;
  padding: 20px 32px 32px;
}
.ed-anchors {
  width: auto;
  padding: 14px 10px 12px;
  background: #fffdf9;
  border: 1px solid #e1dbcb;
  border-radius: 16px;
  display: flex;
  flex-direction: column;
  gap: 4px;
  position: sticky;
  top: 78px;
}
.anchor-title { font-size: 12px; color: #9b978d; padding: 4px 12px 10px; }
.anchor {
  text-align: left;
  height: 36px;
  font-size: 13px;
  color: #77736a;
  padding: 0 12px;
  border-radius: 9px;
  display: flex;
  align-items: center;
  gap: 8px;
  transition: all 0.15s;
}
.anchor::before { content: ''; width: 5px; height: 5px; border-radius: 50%; background: #c9c2b3; flex: none; }
.anchor:hover { background: #f9f7f2; color: #1657e9; }
.anchor.active { background: #e9efff; color: #1657e9; font-weight: 700; }
.anchor.active::before { background: #1657e9; }
.anchor-note { margin-top: 12px; padding: 10px 12px 2px; border-top: 1px solid #eae5d9; font-size: 10.5px; color: #9b978d; line-height: 1.6; }
.ed-main { flex: none; min-width: 0; display: block; }
.ed-scroll {
  flex: none;
  overflow: visible;
  padding: 22px 22px 18px;
  background: #fffdf9;
  border: 1px solid #e1dbcb;
  border-radius: 16px;
}
.sec { margin-bottom: 0; }
.sec-head { margin-bottom: 16px; color: #16181c; }
.sec-head h3 { font-size: 15px; font-weight: 700; color: #16181c; }
.ed-foot { display: none; }
.sec-head svg { color: #9b978d; }
.ed-preview {
  width: auto !important;
  position: static !important;
  height: auto;
  max-height: none;
  background: #fffdf9;
  border: 1px solid #e1dbcb;
  border-radius: 16px;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  position: sticky !important;
  top: 78px;
}
.pv-head { padding: 16px 16px 10px; }
.pv-title { font-size: 14px; font-weight: 700; color: #16181c; }
.pv-role { border-radius: 10px; background: #f9f7f2; margin: 0 12px 10px; padding: 8px 10px; }
.pv-chat { padding: 6px 14px 10px; max-height: 420px; overflow-y: auto; background: #fffdf9; }
.pv-input-box { margin: 0 12px 12px; border: 1px solid #d3ccba; border-radius: 10px; background: #f9f7f2; }
.pv-send { background: #1657e9; }
.pv-tip { padding: 0 14px 12px; font-size: 10.5px; color: #9b978d; }

@media (max-width: 1100px) {
  .ed-overlay { left: 68px; }
  .ed-body { grid-template-columns: 170px minmax(0, 1fr); }
  .ed-preview { grid-column: 1 / -1; position: static !important; }
}
@media (max-width: 760px) {
  .ed-overlay { left: 0; top: 0; }
  .ed-body { grid-template-columns: 1fr; padding: 14px; }
  .ed-anchors { position: static; flex-direction: row; flex-wrap: wrap; }
  .anchor-title, .anchor-note { display: none; }
  .se-pagehead { padding: 16px 14px 0; }
}

/* ===== Figma A5 角色设置 / A6 会话框架 / A8 高级设置 ===== */
.tab-head { margin-bottom: 18px; }
.tab-head h3 { font-size: 16px; font-weight: 700; color: #16181c; line-height: 1.4; }
.tab-sub { margin-top: 6px; font-size: 12.5px; color: #77736a; line-height: 1.65; }

.fig-btn-soft,
.fig-btn-outline,
.fig-btn-blue {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 4px;
  height: 34px;
  padding: 0 18px;
  border-radius: 10px;
  font-size: 12.5px;
  font-weight: 700;
  white-space: nowrap;
  flex: none;
  transition: all 0.15s;
}
.fig-btn-soft { background: #eeeadf; color: #2b2f36; }
.fig-btn-soft:hover { background: #e4dfd1; }
.fig-btn-soft[disabled] { opacity: 0.65; cursor: default; }
.fig-btn-soft.sm { height: 30px; padding: 0 14px; border-radius: 8px; font-size: 12px; }
.fig-btn-outline { background: #fffdf9; border: 1px solid #d9d2c2; color: #2b2f36; }
.fig-btn-outline:hover { border-color: #b9c9f0; color: #1657e9; }
.fig-btn-outline[disabled] { opacity: 0.6; cursor: default; }
.fig-btn-outline.sm { height: 30px; padding: 0 12px; border-radius: 8px; font-size: 12px; }
.fig-btn-blue { background: #1657e9; color: #fff; }
.fig-btn-blue:hover { background: #1149c9; }

/* A5 角色设置 */
.role-bind-row { display: flex; align-items: center; gap: 10px; margin-bottom: 16px; flex-wrap: wrap; }
.role-bind-label { font-size: 12.5px; color: #77736a; }
.role-bind-pill {
  display: inline-flex; align-items: center; height: 28px; padding: 0 14px; border-radius: 999px;
  background: #16181c; color: #fff; font-size: 12px; font-weight: 600;
}
.role-bind-empty { font-size: 12px; color: #9b978d; }
.role-bind-actions { margin-left: auto; display: flex; align-items: center; gap: 10px; }
.fig-role-list { display: flex; flex-direction: column; gap: 12px; }
.fig-role-card {
  position: relative; display: flex; align-items: flex-start; gap: 16px;
  padding: 16px 18px 14px; background: #f9f7f2; border: 1px solid #e1dbcb; border-radius: 14px;
}
.fig-role-avatar {
  width: 60px; height: 60px; border-radius: 50%; flex: none;
  display: inline-flex; align-items: center; justify-content: center;
  font-family: var(--font-serif); font-size: 24px; font-weight: 600; line-height: 1;
}
.fig-role-avatar.orange { background: #fbe4d9; color: #d9532b; }
.fig-role-avatar.blue { background: #e8efff; color: #1657e9; }
.fig-role-main { flex: 1; min-width: 0; }
.fig-role-name-row { display: flex; align-items: center; gap: 8px; padding-right: 72px; min-height: 24px; }
.fig-role-name { font-size: 16px; font-weight: 700; color: #16181c; }
.default-badge {
  display: inline-flex; align-items: center; height: 20px; padding: 0 8px; border-radius: 999px;
  background: #dff3ec; color: #0f8a72; font-size: 11px; font-weight: 600;
}
.fig-role-meta { margin-top: 5px; font-size: 12.5px; color: #77736a; line-height: 1.5; }
.fig-role-tags { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 9px; }
.fig-role-tags span {
  display: inline-flex; align-items: center; height: 22px; padding: 0 10px; border-radius: 999px;
  border: 1px solid #d9d2c2; color: #77736a; font-size: 11px;
}
.fig-role-default-tip { margin-top: 10px; font-size: 11.5px; color: #9b978d; line-height: 1.5; }
.fig-role-set-default { margin-top: 8px; font-size: 12px; font-weight: 700; color: #1657e9; }
.fig-role-set-default:hover { color: #0f42bc; }
.fig-role-actions {
  position: absolute; top: 16px; right: 18px; display: flex; align-items: center; gap: 6px;
  font-size: 12px; color: #9b978d;
}
.fig-role-actions button { font-size: 12px; color: #9b978d; }
.fig-role-actions button:hover { color: #1657e9; }
.fig-role-dot { color: #c9c2b3; }

.info-banner {
  display: flex; align-items: flex-start; gap: 8px;
  padding: 14px 16px; border-radius: 12px;
  background: #e8efff; color: #1657e9; font-size: 12.5px; line-height: 1.8;
}
.info-banner p { margin: 0; }
.info-i {
  flex: none; width: 16px; height: 16px; margin-top: 3px;
  display: inline-flex; align-items: center; justify-content: center;
  font-family: Georgia, 'Times New Roman', serif; font-size: 14px; font-weight: 700; line-height: 1;
}
.role-info { margin-top: 16px; }
.role-foot-row {
  display: flex; align-items: center; justify-content: space-between; gap: 16px;
  margin-top: 18px; padding-top: 16px; border-top: 1px solid #eae5d9;
  font-size: 12.5px; color: #77736a;
}

/* A6 会话框架 */
.frame-two-col { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 16px; }
.fig-fld { display: flex; flex-direction: column; gap: 8px; min-width: 0; }
.fig-label { font-size: 12.5px; font-weight: 700; color: #16181c; line-height: 1.4; }
.fig-box {
  width: 100%; min-height: 40px; padding: 0 12px;
  border: 1px solid #e1dbcb; border-radius: 10px; background: #fbf9f4;
  color: #2b2f36; font-size: 13px; display: flex; align-items: center; text-align: left;
}
.fig-box-text { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.fig-pick-box { cursor: pointer; transition: border-color 0.15s, background 0.15s; }
.fig-pick-box:hover { border-color: #b9c9f0; background: #fffdf9; }
.fig-readonly { color: #77736a; }
.frame-theme-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 8px; }
.fig-textarea {
  width: 100%; border: 1px solid #e1dbcb; border-radius: 12px; background: #fbf9f4;
  padding: 11px 12px; font-size: 13px; line-height: 1.8; color: #2b2f36;
  resize: none; outline: none; font-family: inherit; transition: border-color 0.15s, background 0.15s;
}
.fig-textarea:focus { background: #fff; border-color: #b9c9f0; }
.frame-divider { height: 1px; background: #eae5d9; margin: 16px 0 14px; }
.frame-node-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px; }
.frame-node-head h4 { font-size: 13.5px; font-weight: 700; color: #16181c; }
.frame-node-list { display: flex; flex-direction: column; gap: 10px; }
.frame-node { display: flex; align-items: center; gap: 10px; }
.frame-node-seq {
  width: 26px; height: 26px; border-radius: 50%; background: #efeadf; color: #9b978d;
  font-size: 12px; font-weight: 600; display: inline-flex; align-items: center; justify-content: center;
  flex: none; transition: all 0.15s;
}
.frame-node-seq.active { background: #16181c; color: #fff; }
.frame-node-input {
  flex: 1; min-width: 0; height: 40px; border: 1px solid #e1dbcb; border-radius: 10px;
  background: #fbf9f4; padding: 0 12px; font-size: 13px; color: #2b2f36;
  outline: none; font-family: inherit; transition: border-color 0.15s, background 0.15s;
}
.frame-node-input:focus { background: #fff; border-color: #b9c9f0; }
.frame-node-del { flex: none; width: 34px; font-size: 12px; color: #9b978d; text-align: center; }
.frame-node-del:hover { color: #d9532b; }
.frame-node-empty { padding: 18px 0; text-align: center; font-size: 12.5px; color: #9b978d; }

/* A8 高级设置 */
.adv-top-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; padding-bottom: 16px; }
.speed-seg { display: inline-flex; align-items: center; gap: 2px; height: 40px; padding: 3px; border-radius: 10px; background: #eeeadf; }
.speed-seg button {
  height: 34px; min-width: 58px; padding: 0 14px; border-radius: 8px;
  font-size: 12.5px; color: #77736a; transition: all 0.15s;
}
.speed-seg button:hover { color: #2b2f36; }
.speed-seg button.active { background: #fffdf9; color: #16181c; font-weight: 700; box-shadow: 0 1px 3px rgba(40, 62, 130, 0.08); }
.fig-select-wrap { width: 100%; }
.fig-select {
  width: 100%; appearance: none; -webkit-appearance: none; height: 40px;
  padding: 0 32px 0 12px; border: 1px solid #e1dbcb; border-radius: 10px;
  background: #fbf9f4; font-size: 13px; color: #2b2f36; outline: none; cursor: pointer;
  transition: border-color 0.15s, background 0.15s;
}
.fig-select:focus { background: #fff; border-color: #b9c9f0; }
.fig-select-wrap .sel-arrow { right: 12px; }
.adv-switch-row {
  display: flex; align-items: center; justify-content: space-between; gap: 16px;
  padding: 13px 0; border-bottom: 1px solid #eae5d9;
}
.adv-switch-row:first-child { border-top: 1px solid #eae5d9; }
.adv-switch-row:last-child { border-bottom: none; }
.adv-switch-title { font-size: 13px; font-weight: 700; color: #16181c; line-height: 1.5; }
.adv-switch-desc { margin-top: 3px; font-size: 11.5px; color: #9b978d; line-height: 1.6; }
.fig-switch {
  position: relative; width: 40px; height: 22px; border-radius: 999px; background: #d9d2c4;
  flex: none; padding: 0; transition: background 0.15s;
}
.fig-switch span {
  position: absolute; top: 3px; left: 3px; width: 16px; height: 16px; border-radius: 50%;
  background: #fff; box-shadow: 0 1px 2px rgba(0, 0, 0, 0.12); transition: transform 0.15s;
}
.fig-switch.on { background: #1657e9; }
.fig-switch.on span { transform: translateX(18px); }
.adv-info { margin-top: 18px; }

/* 选择知识库文档弹窗 */
.doc-pick-list { display: flex; flex-direction: column; gap: 8px; max-height: 320px; overflow-y: auto; padding: 2px 0 4px; }
.doc-pick-item {
  display: flex; align-items: center; justify-content: space-between; gap: 12px;
  min-height: 44px; padding: 8px 12px; border: 1px solid #e1dbcb; border-radius: 10px;
  background: #fbf9f4; text-align: left;
}
.doc-pick-item:hover { border-color: #b9c9f0; background: #fffdf9; }
.doc-pick-item.on { border-color: #1657e9; background: #e8efff; }
.doc-pick-name { font-size: 13px; color: #16181c; font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.doc-pick-meta { flex: none; font-size: 11.5px; color: #9b978d; }
.doc-pick-empty { padding: 18px 0; text-align: center; font-size: 12.5px; color: #9b978d; }

@media (max-width: 760px) {
  .frame-two-col, .adv-top-grid { grid-template-columns: 1fr; }
  .role-foot-row { flex-direction: column; align-items: flex-start; }
}
</style>
