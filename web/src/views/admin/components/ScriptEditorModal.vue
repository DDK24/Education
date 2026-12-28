<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import {
  ArrowDown,
  ArrowUp,
  ChevronDown,
  ChevronRight,
  CirclePlus,
  CopyPlus,
  FileSpreadsheet,
  Maximize2,
  Minimize2,
  Pencil,
  PlayCircle,
  Plus,
  RotateCcw,
  RotateCw,
  SlidersHorizontal,
  Sparkles,
  Tag,
  Trash2,
  UserRound,
  Wand2,
  X,
} from 'lucide-vue-next'
import Modal from '@/components/Modal.vue'
import UserAvatar from '@/components/UserAvatar.vue'
import RadarChart from '@/components/RadarChart.vue'
import NewRoleDialog from './NewRoleDialog.vue'
import { api } from '@/api'
import type { FrameworkNode, RoleProfile, Script, ScriptScene } from '@/api/types'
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
const roleLibOpen = ref(false)
const newRoleOpen = ref(false)
const genLoading = ref(false)
const polishLoading = ref('')
const saving = ref(false)
const advancedOpen = ref(false)
const savedSnapshot = ref('')
const frameSettingsOpen = ref(false)
const frameSettings = reactive({ nodeCount: 0, granularity: 'medium', includeIndicator: true })
const nodeSettingsId = ref<string | null>(null)
const pvFull = ref(false)
const dirty = computed(() => !!savedSnapshot.value && !!draft.value && JSON.stringify(draft.value) !== savedSnapshot.value)
function toggleNodeSettings(id: string) {
  nodeSettingsId.value = nodeSettingsId.value === id ? null : id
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
    if (!draft.value.advanced) {
      draft.value.advanced = { followupStrategy: 'moderate', roleMemory: true, maxDurationMin: 30 }
    }
    originalRubricPrompt.value = props.script.rubric.overallPrompt
    sceneText.value = composeScene(props.script.scene)
    active.value = 'scene'
    showTags.value = false
    advancedOpen.value = false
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
    savedSnapshot.value = JSON.stringify(draft.value)
    frameSettingsOpen.value = false
    nodeSettingsId.value = null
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

function go(key: string) {
  active.value = key
  if (key === 'advanced') advancedOpen.value = true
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
  draft.value.roleIds = draft.value.roleIds.filter((r) => r !== id)
  if (pvRoleId.value === id) {
    pvRoleId.value = draft.value.roleIds[0] || null
    resetPreview()
  }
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
  nextTick(() => {
    const el = document.getElementById('ed-sec-frame')
    if (el && scrollEl.value) scrollEl.value.scrollTo({ top: el.offsetHeight + el.offsetTop, behavior: 'smooth' })
  })
}
async function removeNode(idx: number) {
  if (!draft.value) return
  const ok = await confirmDialog({
    title: '删除节点',
    message: `确定删除节点「${draft.value.framework.nodes[idx].title}」吗？删除后该节点对应的评价要点也会一并移除。`,
    okText: '删除',
    danger: true,
  })
  if (!ok || !draft.value) return
  draft.value.framework.nodes.splice(idx, 1)
  resequence()
}
function moveNode(idx: number, dir: -1 | 1) {
  if (!draft.value) return
  const target = idx + dir
  const list = draft.value.framework.nodes
  if (target < 0 || target >= list.length) return
  const [item] = list.splice(idx, 1)
  list.splice(target, 0, item)
  resequence()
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
    frameSettingsOpen.value = false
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
function pickPreviewNodeHint() {
  resetPreview()
  toast('预览已按当前框架刷新')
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
          <header class="ed-head">
            <div class="ed-title">
              <span>{{ draft.name }}</span>
              <button class="ed-pencil" title="编辑剧本信息" @click="emit('edit-meta')"><Pencil :size="13" /></button>
            </div>
            <button class="ed-close" title="关闭" @click="close"><X :size="19" /></button>
          </header>

          <div class="ed-body">
            <!-- 左侧锚点 -->
            <aside class="ed-anchors">
              <button
                v-for="s in sections"
                :key="s.key"
                class="anchor"
                :class="{ active: active === s.key }"
                @click="go(s.key)"
              >
                {{ s.label }}
              </button>
            </aside>

            <!-- 中间内容 -->
            <div class="ed-main">
              <div ref="scrollEl" class="ed-scroll">
                <!-- 场景设置 -->
                <section id="ed-sec-scene" class="sec">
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
                <section id="ed-sec-role" class="sec">
                  <div class="sec-head between">
                    <div class="sec-head-left">
                      <ChevronDown :size="16" />
                      <h3>角色设置</h3>
                    </div>
                    <div class="head-links">
                      <button class="link" @click="roleLibOpen = true"><UserRound :size="13" /> 角色库</button>
                      <button class="link" @click="newRoleOpen = true"><CirclePlus :size="13" /> 新建</button>
                    </div>
                  </div>
                  <div v-if="boundRoles.length" class="role-cards">
                    <div v-for="r in boundRoles" :key="r.id" class="role-card">
                      <UserAvatar :avatarKey="r.avatar" :size="46" />
                      <div class="rc-info">
                        <div class="rc-name">{{ r.name }}</div>
                        <div class="rc-sub">{{ r.gender }} · {{ r.group }}</div>
                      </div>
                      <button class="rc-remove" title="移除角色" @click="removeRole(r.id)"><X :size="12" /></button>
                    </div>
                  </div>
                  <div v-else class="role-empty">
                    <span class="muted">尚未绑定陪练角色，</span>
                    <button class="link" @click="roleLibOpen = true">从角色库选择</button>
                    <span class="muted">或</span>
                    <button class="link" @click="newRoleOpen = true">新建角色</button>
                  </div>
                </section>

                <!-- 会话框架 -->
                <section id="ed-sec-frame" class="sec">
                  <div class="sec-head between">
                    <div class="sec-head-left">
                      <ChevronDown :size="16" />
                      <h3>会话框架</h3>
                    </div>
                    <div class="frame-tools">
                      <button class="file-pill">
                        {{ draft.framework.fileName || draft.knowledgeFile?.name || '未关联话术文档' }}
                        <ChevronDown :size="12" />
                      </button>
                      <div class="frame-set-wrap">
                        <button class="icon-btn" :class="{ on: frameSettingsOpen }" title="框架设置" @click="frameSettingsOpen = !frameSettingsOpen"><SlidersHorizontal :size="14" /></button>
                        <transition name="fade">
                          <div v-if="frameSettingsOpen" class="frame-set-pop">
                            <div class="fsp-title">框架生成设置</div>
                            <label class="fsp-row">
                              <span>节点数量</span>
                              <select v-model.number="frameSettings.nodeCount" class="sel fsp-sel">
                                <option :value="0">默认（按颗粒度）</option>
                                <option v-for="n in [4, 5, 6, 7, 8]" :key="n" :value="n">{{ n }} 个节点</option>
                              </select>
                            </label>
                            <label class="fsp-row">
                              <span>生成颗粒度</span>
                              <select v-model="frameSettings.granularity" class="sel fsp-sel">
                                <option value="coarse">粗略（约 4 节点）</option>
                                <option value="medium">适中（约 6 节点）</option>
                                <option value="fine">细致（约 8 节点）</option>
                              </select>
                            </label>
                            <label class="fsp-check">
                              <input v-model="frameSettings.includeIndicator" type="checkbox" />
                              <span>同时生成每个节点的评价指标</span>
                            </label>
                            <div class="fsp-tip">设置会在下次「AI 重新生成」时生效。</div>
                            <div class="fsp-foot">
                              <button class="link" @click="frameSettingsOpen = false">完成</button>
                            </div>
                          </div>
                        </transition>
                      </div>
                      <button class="icon-btn" title="刷新" @click="resetPreview()"><RotateCw :size="14" /></button>
                      <button class="link ai-regen" :disabled="genLoading" @click="regenerateFramework">
                        <Sparkles :size="13" /> AI 重新生成
                      </button>
                    </div>
                  </div>

                  <div class="block-label">框架主题</div>
                  <textarea v-model="draft.framework.theme" class="theme-box" rows="3" placeholder="AI 将根据场景与话术文档生成框架主题"></textarea>

                  <div v-if="genLoading" class="gen-loading">
                    <span class="spinner" /> AI 正在生成会话框架，请稍候…
                  </div>
                  <template v-else>
                    <div v-for="(n, i) in draft.framework.nodes" :key="n.id" class="node-card">
                      <div class="node-head">
                        <div class="node-title-wrap">
                          <span class="node-seq">{{ i + 1 }}.</span>
                          <input v-model="n.title" class="node-title-input" placeholder="节点标题" />
                        </div>
                        <div class="node-acts">
                          <button class="icon-btn sm" title="预览该节点" @click="pickPreviewNodeHint"><PlayCircle :size="14" /></button>
                          <button class="icon-btn sm" title="上移节点" :disabled="i === 0" @click="moveNode(i, -1)"><ArrowUp :size="14" /></button>
                          <button class="icon-btn sm" title="下移节点" :disabled="i === draft.framework.nodes.length - 1" @click="moveNode(i, 1)"><ArrowDown :size="14" /></button>
                          <button class="icon-btn sm" :class="{ on: nodeSettingsId === n.id }" title="节点设置" @click="toggleNodeSettings(n.id)"><SlidersHorizontal :size="14" /></button>
                          <button class="icon-btn sm danger" title="删除节点" @click="removeNode(i)"><Trash2 :size="14" /></button>
                        </div>
                      </div>
                      <div v-if="nodeSettingsId === n.id" class="node-set-panel">
                        <label class="nsp-check">
                          <input v-model="n.required" type="checkbox" />
                          <span>必须覆盖该节点（未覆盖不进入下一节点）</span>
                        </label>
                        <label class="nsp-row">
                          <span>最多追问次数</span>
                          <input v-model.number="n.followupLimit" class="ipt nsp-ipt" type="number" min="0" max="10" />
                          <em>0 表示不限制</em>
                        </label>
                        <label class="nsp-row">
                          <span>节点提示</span>
                          <input v-model="n.hint" class="ipt nsp-ipt wide" maxlength="120" placeholder="学员端该节点的引导提示（可选）" />
                        </label>
                        <div class="nsp-tip">节点设置随剧本保存，用于预览调试与学员端对练时的节点引导。</div>
                      </div>
                      <div class="node-row">
                        <div class="node-label">框架描述：</div>
                        <textarea v-model="n.desc" class="node-input" rows="2" placeholder="描述客户在该节点的典型话术或行为"></textarea>
                      </div>
                      <div class="node-row">
                        <div class="node-label">评价指标：</div>
                        <textarea v-model="n.indicator" class="node-input" rows="2" placeholder="描述该节点对应的评价要点"></textarea>
                      </div>
                    </div>
                    <button class="add-node" @click="addNode"><Plus :size="14" /> 新增节点</button>
                  </template>
                </section>

                <!-- 能力雷达 -->
                <section id="ed-sec-rubric" class="sec">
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
                <section id="ed-sec-advanced" class="sec">
                  <button class="adv-head" @click="advancedOpen = !advancedOpen">
                    <component :is="advancedOpen ? ChevronDown : ChevronRight" :size="16" />
                    <h3>高级设置</h3>
                  </button>
                  <div v-if="advancedOpen" class="adv-panel">
                    <div class="adv-row">
                      <span class="adv-label">追问策略</span>
                      <label class="radio-pill">
                        <input v-model="draft.advanced.followupStrategy" type="radio" name="adv-follow" value="moderate" /> 适度追问
                      </label>
                      <label class="radio-pill">
                        <input v-model="draft.advanced.followupStrategy" type="radio" name="adv-follow" value="active" /> 积极追问
                      </label>
                      <label class="radio-pill">
                        <input v-model="draft.advanced.followupStrategy" type="radio" name="adv-follow" value="conservative" /> 保守追问
                      </label>
                    </div>
                    <div class="adv-row">
                      <span class="adv-label">角色记忆</span>
                      <label class="switch-pill">
                        <input v-model="draft.advanced.roleMemory" type="checkbox" />
                        <span>{{ draft.advanced.roleMemory ? '已开启：多轮对话中记住客户此前表达的信息，保持一致' : '已关闭：仅参考最近对话，不主动引用更早内容' }}</span>
                      </label>
                    </div>
                    <div class="adv-row">
                      <span class="adv-label">会话时长上限</span>
                      <div class="inline-input">
                        <input v-model.number="draft.advanced.maxDurationMin" class="ipt" type="number" min="0" max="240" style="width: 76px" /> 分钟
                        <span class="muted">0 表示不限制；到达上限自动结束并进入评价</span>
                      </div>
                    </div>
                    <div class="adv-tip">保存后立即生效：追问策略与角色记忆会写入 AI 客户回复的提示词；会话时长上限用于对练页倒计时与自动挂断。</div>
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
                  <UserAvatar :avatarKey="pvRole.avatar" :size="42" />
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
                        <UserAvatar :avatarKey="r.avatar" :size="26" />
                        <span>{{ r.name }}</span>
                      </button>
                    </div>
                  </transition>
                </div>

                <div ref="chatEl" class="pv-chat">
                  <div v-if="pvInitializing" class="pv-msg ai">
                    <UserAvatar :avatarKey="pvRole.avatar" :size="32" />
                    <div class="pv-bubble-wrap">
                      <div class="pv-name">{{ pvRole.name }}</div>
                      <div class="pv-bubble typing"><span class="typing-dots"><i></i><i></i><i></i></span></div>
                    </div>
                  </div>
                  <div v-for="(m, i) in pvMessages" :key="i" class="pv-msg" :class="m.role === 'user' ? 'me' : 'ai'">
                    <template v-if="m.role === 'assistant'">
                      <UserAvatar :avatarKey="pvRole.avatar" :size="32" />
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
                    <UserAvatar :avatarKey="pvRole.avatar" :size="32" />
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

  <!-- 角色库 -->
  <Modal v-model="roleLibOpen" title="角色库" width="560px" :padding="'6px 24px 20px'">
    <div class="lib-list">
      <div v-for="r in allRoles" :key="r.id" class="lib-item">
        <UserAvatar :avatarKey="r.avatar" :size="42" />
        <div class="lib-info">
          <div class="lib-name">{{ r.name }} <small>{{ r.gender }} · {{ r.group }}</small></div>
          <div class="lib-desc">{{ r.desc || '暂无描述' }}</div>
        </div>
        <button
          class="lib-btn"
          :class="{ on: draft?.roleIds.includes(r.id) }"
          @click="toggleBindRole(r)"
        >
          {{ draft?.roleIds.includes(r.id) ? '已选' : '选择' }}
        </button>
      </div>
      <div v-if="!allRoles.length" class="empty">角色库为空，请先新建角色</div>
    </div>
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
.icon-btn.on { background: #e9f1ff; color: var(--blue); }
.frame-set-pop { position: absolute; right: 0; top: 34px; width: 260px; background: #fff; border-radius: 12px; padding: 12px; box-shadow: 0 16px 40px rgba(40, 62, 130, 0.18); border: 1px solid #eef2fa; z-index: 40; display: flex; flex-direction: column; gap: 9px; }
.fsp-title { font-size: 12.5px; font-weight: 700; color: #2b3b53; }
.fsp-row { display: flex; align-items: center; justify-content: space-between; gap: 8px; font-size: 12px; color: #5b6b83; }
.fsp-sel { width: 140px; height: 30px; font-size: 12px; }
.fsp-check { display: flex; align-items: flex-start; gap: 6px; font-size: 12px; color: #4a5a72; line-height: 1.5; }
.fsp-tip { font-size: 11px; color: #98a4b8; line-height: 1.6; }
.fsp-foot { display: flex; justify-content: flex-end; border-top: 1px dashed #edf1f8; padding-top: 7px; }
.node-set-panel { margin: 0 0 10px; background: #f7faff; border: 1px solid #e9effc; border-radius: 10px; padding: 10px 12px; display: flex; flex-direction: column; gap: 8px; }
.nsp-check { display: flex; align-items: center; gap: 6px; font-size: 12px; color: #4a5a72; }
.nsp-row { display: flex; align-items: center; gap: 8px; font-size: 12px; color: #5b6b83; }
.nsp-row em { font-style: normal; font-size: 11px; color: #98a4b8; }
.nsp-ipt { width: 64px; height: 30px; font-size: 12px; }
.nsp-ipt.wide { flex: 1; width: auto; }
.nsp-tip { font-size: 11px; color: #98a4b8; line-height: 1.6; }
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
.ed-title { display: flex; align-items: center; gap: 8px; font-size: 17px; font-weight: 700; color: #1f2b3d; }
.ed-pencil { color: #a3aec0; display: inline-flex; padding: 4px; border-radius: 6px; }
.ed-pencil:hover { color: var(--blue); background: #f2f6ff; }
.ed-close { color: #93a0b4; width: 32px; height: 32px; border-radius: 8px; display: inline-flex; align-items: center; justify-content: center; }
.ed-close:hover { background: #f3f6fb; color: var(--ink); }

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
  color: #5f6e86;
  padding-left: 14px;
  border-radius: 6px;
  transition: color 0.15s;
}
.anchor:hover { color: var(--blue); }
.anchor.active { color: #1d2a3d; font-weight: 700; }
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
.sec-head { display: flex; align-items: center; gap: 6px; margin-bottom: 14px; color: #3d4c63; }
.sec-head.between { justify-content: space-between; }
.sec-head-left { display: flex; align-items: center; gap: 6px; }
.sec-head h3 { font-size: 17px; font-weight: 700; color: #1e2a3b; letter-spacing: 0.2px; display: inline-flex; align-items: center; gap: 6px; }
.head-links { display: flex; align-items: center; gap: 16px; }
.fld { margin-bottom: 14px; }
.scene-label-row { display: flex; align-items: center; justify-content: space-between; margin: 2px 0 8px; }
.scene-label-row .field-label { margin: 0; }
.ai-links { display: flex; align-items: center; gap: 16px; }
.ai-links .link[disabled] { opacity: 0.6; cursor: default; }

.scene-box {
  position: relative;
  border: 1px solid #e7ecf5;
  border-radius: 12px;
  background: #fbfcff;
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
  background: #eef3ff;
  color: var(--blue);
  font-size: 12.5px;
  max-width: 300px;
}
.file-chip:hover { background: #e3edff; }
.file-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.file-status { display: inline-flex; align-items: center; gap: 4px; font-size: 12px; color: #9aa6b9; }
.file-status.fail { color: var(--red); }
.file-tag-count { font-size: 11.5px; color: #8b99ad; white-space: nowrap; }
.tag-wrap { margin-left: auto; position: relative; flex: none; }
.tag-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  color: #7b8aa0;
  padding: 4px 8px;
  border-radius: 6px;
}
.tag-btn:hover, .tag-btn.active { background: #eef3ff; color: var(--blue); }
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
  border: 1px solid #eef2fa;
  box-shadow: 0 18px 46px rgba(40, 62, 130, 0.18);
  padding: 12px 14px;
  z-index: 30;
}
.tp-head { display: flex; align-items: center; justify-content: space-between; }
.tp-close {
  width: 22px; height: 22px; border-radius: 6px; display: inline-flex; align-items: center; justify-content: center;
  color: #98a5b8;
}
.tp-close:hover { background: #f3f6fb; color: #31425b; }
.tp-title { font-size: 12.5px; font-weight: 700; color: #31425b; }
.tp-foot { margin-top: 9px; font-size: 11px; color: #a3aec0; }
.pop-enter-active, .pop-leave-active { transition: opacity 0.14s ease, transform 0.14s ease; transform-origin: top right; }
.pop-enter-from, .pop-leave-to { opacity: 0; transform: translateY(-4px) scale(0.97); }
.tp-sub { font-size: 12px; color: #7c8aa0; margin: 6px 0 6px; }
.tp-chips { display: flex; flex-wrap: wrap; gap: 7px; }
.tp-chip { padding: 3px 9px; border-radius: 5px; background: #f3f5fb; color: #5d6d86; font-size: 12px; }
.tp-chip:hover { background: #e8f0ff; color: var(--blue); }
.tp-chip.active { background: #e2edff; color: var(--blue); font-weight: 600; }
.scene-text {
  width: 100%;
  border: none;
  outline: none;
  resize: none;
  background: transparent;
  font-size: 13.5px;
  line-height: 1.95;
  color: #2c3c54;
  padding: 4px 2px 0;
  font-family: inherit;
}
.scene-text::placeholder { color: #b3bdcc; }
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
  background: #f8fafd;
  border: 1px solid #eef2f8;
}
.role-card:hover { border-color: #dbe7fb; background: #fff; }
.rc-info { min-width: 0; }
.rc-name { font-size: 14px; font-weight: 600; color: #26364c; }
.rc-sub { font-size: 12px; color: #8c99ad; margin-top: 2px; }
.rc-remove {
  position: absolute; right: 6px; top: 6px; width: 18px; height: 18px; border-radius: 50%;
  display: none; align-items: center; justify-content: center; color: #98a5b8; background: #eef2f8;
}
.role-card:hover .rc-remove { display: inline-flex; }
.role-card:hover .rc-name { padding-right: 10px; }
.rc-remove:hover { color: var(--red); background: #ffecec; }
.role-empty { display: flex; align-items: center; gap: 6px; font-size: 13px; padding: 14px 16px; background: #f8fafd; border-radius: 12px; border: 1px dashed #dde5f1; }
.role-empty .link { font-size: 13px; }

/* 框架 */
.frame-tools { display: flex; align-items: center; gap: 6px; }
.file-pill {
  display: inline-flex; align-items: center; gap: 4px; height: 28px; padding: 0 8px; border-radius: 6px;
  font-size: 12.5px; color: #55709e;
}
.file-pill:hover { background: #f2f7ff; color: var(--blue); }
.ai-regen { font-weight: 600; margin-left: 6px; gap: 4px; }
.ai-regen[disabled] { opacity: 0.6; cursor: default; }
.block-label { font-size: 13.5px; font-weight: 600; color: #2e3f56; margin: 4px 0 8px; }
.theme-box {
  width: 100%; border: 1px solid #eef1f7; border-radius: 10px; background: #f8f9fc; padding: 12px 14px;
  font-size: 13px; line-height: 1.8; color: #46556c; resize: none; outline: none; margin-bottom: 12px; font-family: inherit;
}
.theme-box:focus { background: #fff; border-color: var(--blue-line); }
.gen-loading { display: flex; align-items: center; gap: 8px; color: #6b7c95; font-size: 13px; padding: 18px 4px; }
.node-card {
  background: #f8f9fc; border-radius: 12px; padding: 14px 16px 12px; margin-bottom: 12px;
  border: 1px solid transparent; transition: border-color 0.15s, background 0.15s;
}
.node-card:hover { background: #f6f8fd; border-color: #e4ecfa; }
.node-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 8px; }
.node-title-wrap { display: flex; align-items: center; gap: 6px; flex: 1; min-width: 0; }
.node-seq { font-size: 14.5px; font-weight: 700; color: #24344b; }
.node-title-input {
  flex: 1; border: 1px solid transparent; background: transparent; outline: none; border-radius: 6px;
  font-size: 14.5px; font-weight: 700; color: #24344b; height: 28px; padding: 0 6px; margin-left: -6px;
  min-width: 0;
}
.node-title-input:hover { background: #eef2f9; }
.node-title-input:focus { background: #fff; border-color: var(--blue-line); }
.node-acts { display: flex; align-items: center; gap: 2px; }
.icon-btn.sm { width: 24px; height: 24px; border-radius: 6px; }
.node-row { display: flex; align-items: flex-start; gap: 6px; margin-top: 4px; }
.node-label { flex: none; font-size: 13px; font-weight: 600; color: #2b3c53; line-height: 1.8; padding-top: 0; }
.node-input {
  flex: 1; border: 1px solid transparent; background: transparent; outline: none; resize: none;
  font-size: 13px; line-height: 1.8; color: #46556c; border-radius: 6px; padding: 1px 6px; font-family: inherit;
  min-height: 28px;
}
.node-input:hover { background: #eef2f9; }
.node-input:focus { background: #fff; border-color: var(--blue-line); }
.add-node {
  width: 100%; height: 38px; border-radius: 10px; border: 1px dashed #cfdaf0; color: #5b78c9;
  display: flex; align-items: center; justify-content: center; gap: 5px; font-size: 13px; background: #fbfcff;
}
.add-node:hover { border-color: var(--blue); color: var(--blue); background: #f5f9ff; }

/* 能力雷达 */
.rubric-tpl { display: flex; margin-bottom: 12px; }
.rubric-card {
  position: relative; border: 1px solid #edf1f8; border-radius: 12px; background: #fafbfe;
  display: flex; flex-direction: column; align-items: center; padding: 16px 12px 12px; margin-bottom: 16px;
}
.rubric-edit { position: absolute; right: 14px; top: 12px; gap: 4px; font-weight: 600; }
.rubric-name-hint { font-size: 11.5px; color: #98a4b8; margin-top: 4px; }
.overall-label { display: flex; align-items: center; gap: 10px; margin-bottom: 8px; }
.overall-box { border: 1px solid #e8edf5; border-radius: 10px; padding: 8px 12px 4px; background: #fff; }
.overall-box:focus-within { border-color: var(--blue); box-shadow: 0 0 0 3px rgba(47, 107, 255, 0.08); }
.overall-input { width: 100%; border: none; outline: none; resize: none; font-size: 13px; line-height: 1.75; color: #3d4d64; font-family: inherit; }

/* 高级设置 */
.adv-head { display: flex; align-items: center; gap: 6px; color: #3d4c63; }
.adv-head h3 { font-size: 16px; font-weight: 700; color: #2a394e; }
.adv-panel { margin-top: 12px; border: 1px solid #eef2f8; border-radius: 12px; padding: 14px 16px; background: #fafbfe; display: flex; flex-direction: column; gap: 12px; }
.adv-row { display: flex; align-items: center; gap: 14px; font-size: 12.5px; color: #5b6a82; flex-wrap: wrap; }
.adv-label { width: 80px; color: #34455d; font-weight: 600; }
.radio-pill { display: inline-flex; align-items: center; gap: 4px; cursor: pointer; }
.inline-input { display: inline-flex; align-items: center; gap: 6px; }
.adv-tip { font-size: 11.5px; color: #9ca8ba; }
.switch-pill { display: inline-flex; align-items: center; gap: 7px; font-size: 12.5px; color: #5b6a82; cursor: pointer; }
.switch-pill input { width: 15px; height: 15px; accent-color: var(--blue); }
.muted { color: #8d9aaf; font-size: 12.5px; }

.ed-foot {
  flex: none; height: 62px; display: flex; align-items: center; justify-content: center; gap: 14px;
  padding-bottom: 6px;
}
.ed-foot .pill-btn { min-width: 96px; height: 36px; padding: 0 28px; }

/* 预览调试 */
.ed-preview {
  width: 356px; flex: none; margin: 8px 14px 14px 0; border-radius: 14px;
  background: linear-gradient(180deg, #f6f9ff 0%, #f2f5ff 100%);
  border: 1px solid #edf2fb;
  display: flex; flex-direction: column; overflow: hidden; position: relative;
}
.pv-head { display: flex; align-items: center; justify-content: space-between; padding: 14px 14px 8px 16px; flex: none; }
.pv-title { font-size: 15px; font-weight: 700; color: #27364c; }
.pv-tools { display: flex; gap: 2px; }
.pv-role { position: relative; display: flex; align-items: center; gap: 10px; padding: 2px 16px 12px; cursor: pointer; flex: none; }
.pv-role-info { min-width: 0; }
.pv-role-name { font-size: 14px; font-weight: 600; color: #26364c; display: flex; align-items: center; gap: 4px; }
.pv-switch { color: #93a3bd; font-size: 13px; }
.pv-role-sub { font-size: 11.5px; color: #8b98ac; margin-top: 1px; }
.pv-menu {
  position: absolute; left: 14px; top: 48px; min-width: 150px; background: #fff; border-radius: 10px;
  box-shadow: 0 12px 34px rgba(40, 62, 130, 0.2); padding: 6px; z-index: 20;
}
.pv-menu-item { display: flex; align-items: center; gap: 8px; width: 100%; padding: 6px 8px; border-radius: 7px; font-size: 13px; color: #3d4d64; }
.pv-menu-item:hover { background: #f3f7ff; }
.pv-menu-item.active { color: var(--blue); font-weight: 600; background: #eef4ff; }
.pv-chat { flex: 1; overflow-y: auto; padding: 6px 14px 8px 16px; display: flex; flex-direction: column; gap: 12px; }
.pv-msg { display: flex; align-items: flex-start; gap: 8px; }
.pv-msg.me { justify-content: flex-end; }
.pv-bubble-wrap { max-width: 82%; min-width: 0; }
.pv-name { font-size: 11.5px; color: #8b98ac; margin-bottom: 3px; }
.pv-msg.me .pv-name { text-align: right; }
.pv-bubble {
  background: #fff; border-radius: 10px; padding: 9px 12px; font-size: 13px; line-height: 1.7; color: #34455d;
  box-shadow: 0 2px 8px rgba(70, 96, 160, 0.06); border: 1px solid #f0f3fa; word-break: break-word;
}
.pv-bubble.typing { width: 52px; padding: 10px 12px; }
.pv-bubble.me-bubble { background: #e8f0ff; border-color: #dbe8ff; color: #2b4b86; box-shadow: none; }
.pv-empty { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 10px; padding: 20px 30px; color: #94a1b5; font-size: 13px; text-align: center; line-height: 1.8; }
.pv-empty-ico { width: 52px; height: 52px; border-radius: 50%; background: #eaf1ff; color: #6f95e8; display: flex; align-items: center; justify-content: center; }
.pv-input-box {
  margin: 8px 12px 12px; flex: none; background: #fff; border-radius: 12px; padding: 8px 10px 8px;
  border: 1px solid #edf1f9; box-shadow: 0 4px 14px rgba(70, 96, 160, 0.06);
}
.pv-input-box:focus-within { border-color: var(--blue-line); }
.pv-input-tools { display: flex; gap: 2px; }
.pv-textarea { width: 100%; border: none; outline: none; resize: none; font-size: 12.5px; line-height: 1.7; color: #33445c; font-family: inherit; padding: 2px 4px; background: transparent; }
.pv-textarea::placeholder { color: #b5bfce; font-size: 12px; }
.pv-send-row { display: flex; justify-content: flex-end; }
.pv-send {
  width: 32px; height: 32px; border-radius: 50%; background: var(--pill-grad); color: #fff;
  display: flex; align-items: center; justify-content: center; box-shadow: 0 4px 12px rgba(47, 107, 255, 0.3);
  transition: all 0.15s;
}
.pv-send[disabled] { opacity: 0.35; box-shadow: none; cursor: not-allowed; }

/* 角色库 */
.lib-list { display: flex; flex-direction: column; gap: 10px; max-height: 420px; overflow-y: auto; }
.lib-item { display: flex; align-items: center; gap: 10px; padding: 10px 12px; border-radius: 10px; background: #f8fafd; border: 1px solid #eef2f8; }
.lib-info { flex: 1; min-width: 0; }
.lib-name { font-size: 13.5px; font-weight: 600; color: #26364c; }
.lib-name small { font-weight: 400; color: #8b98ac; font-size: 11.5px; margin-left: 6px; }
.lib-desc { font-size: 12px; color: #7c8aa0; margin-top: 2px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.lib-btn { height: 28px; min-width: 62px; border-radius: 999px; font-size: 12.5px; background: #e9f1ff; color: var(--blue); font-weight: 600; }
.lib-btn.on { background: #f1f4f9; color: #7e8ba0; }
</style>
