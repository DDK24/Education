<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  ArrowDown,
  ArrowLeft,
  ArrowUp,
  Bold,
  Bot,
  Braces,
  Check,
  ChevronDown,
  ChevronRight,
  CirclePlus,
  GitBranch,
  GripVertical,
  Italic,
  Mic,
  MicOff,
  Play,
  Plus,
  Save,
  Trash2,
  Underline,
  X,
} from 'lucide-vue-next'
import { api } from '@/api'
import type { SopNode, SopScript } from '@/api/types'
import { confirmDialog, toast } from '@/composables/feedback'
import { confirmLeave, useUnsavedGuard } from '@/composables/useUnsavedGuard'

interface UiBranch {
  keywordsText: string
  targetId: string
}
interface UiNode {
  id: string
  type: 'question' | 'jump'
  title: string
  prompt: string
  modelAnswer: string
  keywordsText: string
  score: number
  maxAttempts: number
  branches: UiBranch[]
  nextId: string
  hint: string
  kwDraft?: string
}

const route = useRoute()
const router = useRouter()
const scriptId = Number(route.params.id)

const loading = ref(true)
const saving = ref(false)
const script = ref<SopScript | null>(null)
const nodes = ref<UiNode[]>([])
const basic = reactive({
  name: '',
  scene: '',
  description: '',
  status: '草稿' as '草稿' | '启用',
  passScore: 60,
  intro: '',
  examDurationMin: 0,
  randomCount: 0,
})

/* 折叠 / 拖拽 / 未保存保护 */
const collapsed = ref<Record<string, boolean>>({})
const dragIndex = ref<number | null>(null)
const savedSnapshot = ref('')
const activeTa = ref<HTMLTextAreaElement | null>(null)
const VAR_OPTIONS = ['{{客户姓名}}', '{{机构名称}}', '{{产品名称}}', '{{金额}}', '{{日期}}']

function snapshot() {
  return JSON.stringify({
    basic: { ...basic },
    nodes: nodes.value.map((n) => ({ ...n, kwDraft: '' })),
  })
}
const dirty = computed(() => !!savedSnapshot.value && snapshot() !== savedSnapshot.value)
useUnsavedGuard(() => dirty.value)

const questionCount = computed(() => nodes.value.filter((n) => n.type === 'question').length)
const totalScore = computed(() => nodes.value.reduce((sum, n) => sum + (n.type === 'question' ? Number(n.score) || 0 : 0), 0))

function newId() {
  return `n-${Date.now().toString(36)}${Math.random().toString(36).slice(2, 5)}`
}
function splitKw(text: string): string[] {
  return text
    .split(/[,，、;；/\n]+/)
    .map((x) => x.trim())
    .filter(Boolean)
    .slice(0, 20)
}
function toUi(n: SopNode): UiNode {
  return {
    id: n.id,
    type: n.type === 'jump' ? 'jump' : 'question',
    title: n.title || '',
    prompt: n.prompt || '',
    modelAnswer: n.modelAnswer || '',
    keywordsText: (n.keywords || []).join('，'),
    score: Number(n.score) || 0,
    maxAttempts: Number(n.maxAttempts) || 2,
    branches: (n.branches || []).map((b) => ({ keywordsText: (b.keywords || []).join('，'), targetId: b.targetId || '' })),
    nextId: n.nextId || '',
    hint: n.hint || '',
    kwDraft: '',
  }
}
function toPayloadNode(n: UiNode): SopNode {
  return {
    id: n.id,
    type: n.type,
    title: n.title.trim() || (n.type === 'jump' ? '跳转节点' : '对练节点'),
    prompt: n.prompt,
    modelAnswer: n.modelAnswer,
    keywords: splitKw(n.keywordsText),
    score: n.type === 'question' ? Math.max(0, Math.min(100, Number(n.score) || 0)) : 0,
    maxAttempts: Math.max(1, Math.min(5, Number(n.maxAttempts) || 2)),
    branches: n.branches
      .map((b) => ({ keywords: splitKw(b.keywordsText), targetId: b.targetId }))
      .filter((b) => b.keywords.length && b.targetId),
    nextId: n.nextId || null,
    hint: n.hint,
  }
}

async function load() {
  loading.value = true
  try {
    const data = await api.getSopScript(scriptId)
    script.value = data
    basic.name = data.name
    basic.scene = data.scene
    basic.description = data.description || ''
    basic.status = data.status
    basic.passScore = data.config?.passScore ?? 60
    basic.intro = data.config?.intro || ''
    basic.examDurationMin = data.config?.examDurationMin ?? 0
    basic.randomCount = data.config?.randomCount ?? 0
    nodes.value = data.nodes.map(toUi)
    if (!testNodeId.value || !nodes.value.some((n) => n.id === testNodeId.value && n.type === 'question')) {
      testNodeId.value = nodes.value.find((n) => n.type === 'question')?.id || ''
    }
    savedSnapshot.value = snapshot()
  } catch (e: any) {
    toast(e.message || 'SOP 剧本加载失败', 'error')
    router.replace('/admin/sop')
  } finally {
    loading.value = false
  }
}
onMounted(load)

function addNode(type: 'question' | 'jump') {
  nodes.value.push({
    id: newId(),
    type,
    title: type === 'jump' ? '跳转节点' : '新对练节点',
    prompt: '',
    modelAnswer: '',
    keywordsText: '',
    score: type === 'jump' ? 0 : 10,
    maxAttempts: 2,
    branches: [],
    nextId: '',
    hint: '',
  })
}
async function removeNode(idx: number) {
  const node = nodes.value[idx]
  const ok = await confirmDialog({
    title: '删除节点',
    message: `确定删除节点「${node.title || '未命名'}」吗？指向该节点的分支与下一步配置会自动清除。`,
    okText: '删除',
    danger: true,
  })
  if (!ok) return
  const removedId = node.id
  nodes.value.splice(idx, 1)
  nodes.value.forEach((n) => {
    if (n.nextId === removedId) n.nextId = ''
    n.branches = n.branches.filter((b) => b.targetId !== removedId)
  })
  if (testNodeId.value === removedId) {
    testNodeId.value = nodes.value.find((n) => n.type === 'question')?.id || ''
  }
}
function moveNode(idx: number, dir: -1 | 1) {
  const target = idx + dir
  if (target < 0 || target >= nodes.value.length) return
  const arr = [...nodes.value]
  const [item] = arr.splice(idx, 1)
  arr.splice(target, 0, item)
  nodes.value = arr
}
function onDragStart(idx: number, e: DragEvent) {
  dragIndex.value = idx
  e.dataTransfer?.setData('text/plain', String(idx))
  if (e.dataTransfer) e.dataTransfer.effectAllowed = 'move'
}
function onDrop(idx: number) {
  const from = dragIndex.value
  dragIndex.value = null
  if (from === null || from === idx) return
  const arr = [...nodes.value]
  const [item] = arr.splice(from, 1)
  arr.splice(idx, 0, item)
  nodes.value = arr
}
function toggleCollapse(id: string) {
  collapsed.value[id] = !collapsed.value[id]
}

/* 关键要点 chips */
function addKeyword(node: UiNode, raw?: string) {
  const parts = splitKw(raw ?? node.kwDraft ?? '')
  if (!parts.length) return
  const merged = Array.from(new Set([...splitKw(node.keywordsText), ...parts])).slice(0, 20)
  node.keywordsText = merged.join('，')
  node.kwDraft = ''
}
function removeKeyword(node: UiNode, kw: string) {
  node.keywordsText = splitKw(node.keywordsText).filter((k) => k !== kw).join('，')
}
function onKwKey(e: KeyboardEvent, node: UiNode) {
  if (e.key === 'Enter' || e.key === ',' || e.key === '，') {
    e.preventDefault()
    addKeyword(node)
  }
}

/* 话术富文本标记与变量插入 */
function onTaFocus(e: FocusEvent) {
  activeTa.value = e.target as HTMLTextAreaElement
}
function wrapMark(left: string, right = left) {
  const ta = activeTa.value
  if (!ta) return
  const start = ta.selectionStart ?? ta.value.length
  const end = ta.selectionEnd ?? ta.value.length
  const selected = ta.value.slice(start, end) || '重点话术'
  ta.value = ta.value.slice(0, start) + left + selected + right + ta.value.slice(end)
  ta.dispatchEvent(new Event('input'))
  const pos = start + left.length + selected.length + right.length
  ta.focus()
  ta.setSelectionRange(pos, pos)
}
function insertVar(v: string) {
  const ta = activeTa.value
  if (!ta) return
  const start = ta.selectionStart ?? ta.value.length
  const end = ta.selectionEnd ?? ta.value.length
  ta.value = ta.value.slice(0, start) + v + ta.value.slice(end)
  ta.dispatchEvent(new Event('input'))
  const pos = start + v.length
  ta.focus()
  ta.setSelectionRange(pos, pos)
}
function addBranch(node: UiNode) {
  node.branches.push({ keywordsText: '', targetId: '' })
}
function removeBranch(node: UiNode, idx: number) {
  node.branches.splice(idx, 1)
}
function targetOptions(node: UiNode) {
  return nodes.value.filter((n) => n.id !== node.id)
}
function nodeLabel(id: string) {
  const idx = nodes.value.findIndex((n) => n.id === id)
  if (idx < 0) return '未知节点'
  const n = nodes.value[idx]
  return `${idx + 1}. ${n.title || '未命名'}${n.type === 'jump' ? '（跳转）' : ''}`
}

async function save(silent = true): Promise<boolean> {
  if (!basic.name.trim()) {
    toast('请输入 SOP 剧本名称', 'error')
    return false
  }
  if (!questionCount.value) {
    toast('至少需要一个对练节点', 'error')
    return false
  }
  if (saving.value) return false
  saving.value = true
  try {
    const payload = {
      name: basic.name.trim(),
      scene: basic.scene.trim() || '通用业务场景',
      description: basic.description,
      status: basic.status,
      config: {
        passScore: Math.max(0, Math.min(100, Number(basic.passScore) || 60)),
        intro: basic.intro,
        examDurationMin: Math.max(0, Math.min(300, Number(basic.examDurationMin) || 0)),
        randomCount: Math.max(0, Math.min(200, Number(basic.randomCount) || 0)),
      },
      nodes: nodes.value.map(toPayloadNode),
    }
    const updated = await api.updateSopScript(scriptId, payload)
    script.value = updated
    savedSnapshot.value = snapshot()
    if (!silent) toast('SOP 剧本已保存', 'success')
    return true
  } catch (e: any) {
    toast(e.message || '保存失败', 'error')
    return false
  } finally {
    saving.value = false
  }
}
async function manualSave() {
  await save(false)
}
async function onBack() {
  if (!(await confirmLeave(() => dirty.value))) return
  router.push('/admin/sop')
}
async function toggleStatus() {
  const prev = basic.status
  basic.status = prev === '启用' ? '草稿' : '启用'
  const ok = await save(false)
  if (!ok) basic.status = prev
  else toast(basic.status === '启用' ? '已启用，学员端可开始 SOP 对练' : '已设为草稿，学员端不再展示', 'success')
}

/* ---------------- 测试机器人 ---------------- */
const testNodeId = ref('')
const testText = ref('')
const testLoading = ref(false)
const testResult = ref<any>(null)
const testError = ref('')
const testMode = ref<'node' | 'random'>('node')
const testCount = ref(1)
const testVoiceOn = ref(false)
const questionNodes = computed(() => nodes.value.filter((n) => n.type === 'question'))
const testNode = computed(() => nodes.value.find((n) => n.id === testNodeId.value) || null)
const hintList = computed(() => {
  if (testResult.value?.flowHint) return testResult.value.flowHint
  return questionNodes.value.map((n, i) => ({
    id: n.id,
    title: n.title || '未命名',
    score: n.score,
    index: i + 1,
    current: testMode.value === 'node' && n.id === testNodeId.value,
  }))
})
watch(questionNodes, (list) => {
  if (!list.some((n) => n.id === testNodeId.value)) testNodeId.value = list[0]?.id || ''
})
let testRecognition: any = null
function toggleTestVoice() {
  if (testVoiceOn.value) {
    try {
      testRecognition?.stop()
    } catch (e) {
      /* ignore */
    }
    testVoiceOn.value = false
    return
  }
  const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition
  if (!SR) {
    toast('当前浏览器不支持语音识别，请使用文字输入测试', 'info')
    return
  }
  try {
    testRecognition = new SR()
    testRecognition.lang = 'zh-CN'
    testRecognition.interimResults = true
    testRecognition.continuous = false
    const base = testText.value
    testRecognition.onresult = (ev: any) => {
      let text = ''
      for (let i = 0; i < ev.results.length; i++) text += ev.results[i][0].transcript
      testText.value = base + text
    }
    testRecognition.onerror = () => {
      testVoiceOn.value = false
      toast('语音识别失败，请重试或使用文字输入', 'info')
    }
    testRecognition.onend = () => {
      testVoiceOn.value = false
    }
    testVoiceOn.value = true
    testRecognition.start()
  } catch (e) {
    testVoiceOn.value = false
    toast('语音测试启动失败，请使用文字输入', 'info')
  }
}
async function runTest() {
  if (!testText.value.trim()) {
    toast('请输入一段测试回答', 'error')
    return
  }
  testLoading.value = true
  testError.value = ''
  testResult.value = null
  try {
    const ok = await save(true)
    if (!ok) return
    const res = await api.testSop(
      scriptId,
      testMode.value === 'random' ? null : testNodeId.value || null,
      testText.value.trim(),
      testMode.value,
      testCount.value
    )
    testResult.value = res
  } catch (e: any) {
    testError.value = e.message || '测试失败，请稍后重试'
  } finally {
    testLoading.value = false
  }
}
function resetTest() {
  testText.value = ''
  testResult.value = null
  testError.value = ''
}
</script>

<template>
  <div class="se page-pad">
    <div class="se-head">
      <button class="se-back" @click="onBack"><ArrowLeft :size="16" /> 返回 SOP 列表</button>
      <div class="se-title-wrap">
        <input v-model="basic.name" class="se-title-ipt" maxlength="100" placeholder="SOP 剧本名称" />
        <span class="se-status" :class="{ on: basic.status === '启用' }">{{ basic.status }}</span>
        <span class="se-meta">{{ questionCount }} 个对练节点 · 满分 {{ totalScore }} · 通关分 {{ basic.passScore }}</span>
      </div>
      <div class="se-actions">
        <button class="pill-btn white se-btn" @click="toggleStatus">{{ basic.status === '启用' ? '设为草稿' : '启用剧本' }}</button>
        <button class="pill-btn se-btn" :disabled="saving" @click="manualSave">
          <Save :size="14" /> {{ saving ? '保存中…' : '保存' }}
        </button>
      </div>
    </div>

    <div v-if="loading" class="se-state">正在加载 SOP 剧本…</div>
    <div v-else class="se-grid">
      <!-- 左：流程画布 -->
      <div class="se-flow">
        <div class="card se-config">
          <div class="se-card-title">基础信息</div>
          <div class="se-config-grid">
            <label class="se-field">
              <span>业务场景</span>
              <input v-model="basic.scene" class="ipt se-ipt" placeholder="如：政务 / 汽车 / 保险客服" />
            </label>
            <label class="se-field sm">
              <span>通关分</span>
              <input v-model.number="basic.passScore" class="ipt se-ipt" type="number" min="0" max="100" />
            </label>
            <label class="se-field sm">
              <span>考试限时(分)</span>
              <input v-model.number="basic.examDurationMin" class="ipt se-ipt" type="number" min="0" max="300" title="0 表示不限时" />
            </label>
            <label class="se-field sm">
              <span>随机抽题数</span>
              <input v-model.number="basic.randomCount" class="ipt se-ipt" type="number" min="0" max="200" title="0 表示按原顺序全部出题" />
            </label>
            <label class="se-field">
              <span>剧本说明</span>
              <input v-model="basic.description" class="ipt se-ipt" placeholder="一句话说明适用场景与训练目标" />
            </label>
          </div>
          <div class="se-config-hint">考试限时：0 表示不限时，到点自动交卷；随机抽题数：0 表示按顺序全部出题，大于 0 且小于对练节点数时随机抽取。</div>
          <label class="se-field">
            <span>开场说明（展示在学员对练页）</span>
            <input v-model="basic.intro" class="ipt se-ipt" placeholder="如：请按照标准流程解答客户问题，系统将实时评分" />
          </label>
        </div>

        <div class="flow-bar">
          <div class="flow-title">
            <GitBranch :size="15" /> 对话流程编排
            <span class="flow-tip">自上而下为主流程；分支按关键词跳转，跳转节点仅负责路由、不参与作答</span>
          </div>
          <div class="flow-actions">
            <button class="btn-flow" @click="addNode('question')"><Plus :size="13" /> 对练节点</button>
            <button class="btn-flow jump" @click="addNode('jump')"><CirclePlus :size="13" /> 跳转节点</button>
          </div>
        </div>

        <div v-if="!nodes.length" class="card se-empty">还没有节点，点击「对练节点」添加第一个提问节点</div>

        <div
          v-for="(node, idx) in nodes"
          :key="node.id"
          class="flow-item"
          :class="{ dragging: dragIndex === idx }"
          @dragover.prevent
          @drop="onDrop(idx)"
        >
          <div class="node-card" :class="{ jump: node.type === 'jump', collapsed: collapsed[node.id] }">
            <div class="node-head">
              <button class="node-drag" draggable="true" title="拖拽排序" @dragstart="onDragStart(idx, $event)"><GripVertical :size="14" /></button>
              <button class="node-collapse" :title="collapsed[node.id] ? '展开节点' : '收起节点'" @click="toggleCollapse(node.id)">
                <ChevronRight v-if="collapsed[node.id]" :size="14" />
                <ChevronDown v-else :size="14" />
              </button>
              <span class="node-no" :class="{ jump: node.type === 'jump' }">{{ idx + 1 }}</span>
              <span class="node-type" :class="{ jump: node.type === 'jump' }">{{ node.type === 'jump' ? '跳转节点' : '对练节点' }}</span>
              <input v-model="node.title" class="node-title-ipt" maxlength="60" placeholder="节点名称，如：确认补贴资格" @focus="collapsed[node.id] = false" />
              <div class="node-tools">
                <button title="上移" :disabled="idx === 0" @click="moveNode(idx, -1)"><ArrowUp :size="14" /></button>
                <button title="下移" :disabled="idx === nodes.length - 1" @click="moveNode(idx, 1)"><ArrowDown :size="14" /></button>
                <button class="danger" title="删除节点" @click="removeNode(idx)"><Trash2 :size="14" /></button>
              </div>
            </div>

            <template v-if="node.type === 'question'">
              <div v-show="!collapsed[node.id]" class="node-body">
                <div class="node-col">
                  <label class="node-label">客户 / 业务场景（对练时展示给学员）</label>
                  <textarea v-model="node.prompt" class="ipt node-ta" rows="2" placeholder="如：客户：我想申请新能源汽车购车补贴，需要满足什么条件？"></textarea>
                  <label class="node-label">标准话术（用于相似度比对与话术纠错）</label>
                  <div class="rich-toolbar">
                    <button type="button" title="加粗" @mousedown.prevent="wrapMark('**')"><Bold :size="13" /></button>
                    <button type="button" title="斜体" @mousedown.prevent="wrapMark('*')"><Italic :size="13" /></button>
                    <button type="button" title="下划线" @mousedown.prevent="wrapMark('__')"><Underline :size="13" /></button>
                    <span class="rich-sep"></span>
                    <Braces :size="13" class="rich-var-ico" />
                    <button v-for="v in VAR_OPTIONS" :key="v" type="button" class="rich-var" @mousedown.prevent="insertVar(v)">{{ v }}</button>
                  </div>
                  <textarea v-model="node.modelAnswer" class="ipt node-ta" rows="2" placeholder="填写标准参考话术，学员作答后可提示纠正" @focus="onTaFocus"></textarea>
                  <div class="node-grid3">
                    <div class="node-field">
                      <span>关键要点（命中≥50%通过，回车 / 逗号添加）</span>
                      <div class="kw-editor">
                        <span v-for="k in splitKw(node.keywordsText)" :key="k" class="kw-chip">
                          {{ k }} <button type="button" @click="removeKeyword(node, k)">×</button>
                        </span>
                        <input
                          v-model="node.kwDraft"
                          class="kw-input"
                          placeholder="输入要点后回车添加"
                          @keydown="onKwKey($event, node)"
                          @blur="addKeyword(node)"
                        />
                      </div>
                    </div>
                    <label class="node-field xs">
                      <span>分值</span>
                      <input v-model.number="node.score" class="ipt node-ipt" type="number" min="0" max="100" />
                    </label>
                    <label class="node-field xs">
                      <span>最多尝试</span>
                      <input v-model.number="node.maxAttempts" class="ipt node-ipt" type="number" min="1" max="5" />
                    </label>
                  </div>
                  <label class="node-field">
                    <span>提示（可选）</span>
                    <input v-model="node.hint" class="ipt node-ipt" placeholder="给学员的流程提示，如：先讲期限再讲申报时间" />
                  </label>
                </div>
              </div>
            </template>
            <template v-else>
              <div v-show="!collapsed[node.id]" class="node-jump-tip">
                跳转节点不参与作答与计分：命中所配置的分支关键词时跳转到目标节点；未命中时走「默认下一节点」，未设置则按列表顺序继续。
              </div>
            </template>

            <div v-show="!collapsed[node.id]" class="node-routing">
              <div class="routing-head">
                <span class="routing-title"><GitBranch :size="13" /> 分支跳转（按学员回答关键词）</span>
                <button class="routing-add" @click="addBranch(node)"><Plus :size="12" /> 添加分支</button>
              </div>
              <div v-for="(br, bi) in node.branches" :key="bi" class="branch-row">
                <span class="branch-if">若命中</span>
                <input v-model="br.keywordsText" class="ipt branch-ipt" placeholder="关键词，逗号分隔，如：异地，外地" />
                <span class="branch-if">→ 跳转到</span>
                <select v-model="br.targetId" class="branch-sel">
                  <option value="">选择目标节点</option>
                  <option v-for="t in targetOptions(node)" :key="t.id" :value="t.id">{{ nodeLabel(t.id) }}</option>
                </select>
                <button class="node-del" title="删除分支" @click="removeBranch(node, bi)"><X :size="13" /></button>
              </div>
              <div class="branch-next">
                <span>默认下一节点</span>
                <select v-model="node.nextId" class="branch-sel">
                  <option value="">按顺序进入下一节点 / 结束</option>
                  <option v-for="t in targetOptions(node)" :key="t.id" :value="t.id">{{ nodeLabel(t.id) }}</option>
                </select>
              </div>
            </div>
          </div>
          <div v-if="idx < nodes.length - 1" class="flow-arrow">↓</div>
        </div>
      </div>

      <!-- 右：测试机器人 -->
      <aside class="se-side">
        <div class="card test-card">
          <div class="se-card-title"><Bot :size="16" /> 机器人实时测试</div>
          <p class="test-sub">选择节点并输入一段学员回答，即时查看关键字命中、话术相似度、得分与跳转结果；测试不会产生练习记录。</p>
          <div class="test-mode-row">
            <label class="se-field">
              <span>测试模式</span>
              <select v-model="testMode" class="test-ipt">
                <option value="node">指定节点测试</option>
                <option value="random">随机出题测试</option>
              </select>
            </label>
            <label v-if="testMode === 'node'" class="se-field">
              <span>测试节点</span>
              <select v-model="testNodeId" class="test-ipt">
                <option v-for="n in questionNodes" :key="n.id" :value="n.id">{{ nodeLabel(n.id) }}（{{ n.score }} 分）</option>
              </select>
            </label>
            <label v-else class="se-field">
              <span>随机抽题数量</span>
              <input v-model.number="testCount" class="test-ipt" type="number" min="1" :max="Math.max(1, questionNodes.length)" />
            </label>
          </div>
          <div v-if="testMode === 'node' && testNode" class="test-prompt">
            <div class="tp-label">节点场景</div>
            <div class="tp-text">{{ testNode.prompt || '（未填写客户/业务场景）' }}</div>
            <template v-if="testNode.keywordsText.trim()">
              <div class="tp-label" style="margin-top: 8px">评分要点</div>
              <div class="kw-preview">
                <span v-for="k in splitKw(testNode.keywordsText)" :key="k">{{ k }}</span>
              </div>
            </template>
            <template v-if="testNode.modelAnswer.trim()">
              <div class="tp-label" style="margin-top: 8px">标准话术</div>
              <div class="tp-answer">{{ testNode.modelAnswer }}</div>
            </template>
          </div>
          <div v-else-if="testMode === 'random'" class="test-prompt">
            <div class="tp-label">随机出题</div>
            <div class="tp-text">发送测试时将从 {{ questionNodes.length }} 个对练节点中随机抽取 1 题，按该节点的评分要点与标准话术评分。</div>
          </div>
          <div class="flow-hint">
            <div class="tp-label">流程提示（当前节点高亮）</div>
            <div class="fh-list">
              <span v-for="h in hintList" :key="h.id" class="fh-item" :class="{ current: h.current }">
                {{ h.index }}. {{ h.title }} · {{ h.score }}分
              </span>
              <span v-if="!hintList.length" class="chip-none">暂无对练节点</span>
            </div>
          </div>
          <label class="se-field">
            <span class="test-ans-label">
              学员回答
              <button type="button" class="voice-test-btn" :class="{ on: testVoiceOn }" @click="toggleTestVoice">
                <MicOff v-if="testVoiceOn" :size="12" /><Mic v-else :size="12" />
                {{ testVoiceOn ? '停止语音' : '语音测试' }}
              </button>
            </span>
            <textarea v-model="testText" class="ipt test-ta" rows="3" placeholder="输入一段学员回答，例如：需要在政策执行期内购买，并在2022年7月到2023年1月完成申报……" @keydown.ctrl.enter="runTest"></textarea>
          </label>
          <div class="test-actions">
            <button class="pill-btn" :disabled="testLoading" @click="runTest"><Play :size="14" /> {{ testLoading ? '测试中…' : '发送测试' }}</button>
            <button class="pill-btn white" @click="resetTest">清空</button>
          </div>
          <div v-if="testError" class="test-error">{{ testError }}</div>

          <div v-if="testResult" class="test-result">
            <div class="tr-head">
              <span class="tr-pass" :class="{ fail: !testResult.result.passed }">
                <Check v-if="testResult.result.passed" :size="13" /> {{ testResult.result.passed ? '要点命中' : '未命中' }}
              </span>
              <span class="tr-score">{{ testResult.result.score }} <i>/ {{ testResult.result.maxScore }} 分</i></span>
              <span class="tr-sim">相似度 {{ testResult.result.similarity }}%</span>
            </div>
            <div class="tr-row">
              <span class="tr-label">关键字命中</span>
              <div class="tr-chips">
                <span v-for="k in testResult.result.matchedKeywords" :key="k" class="chip-hit">{{ k }} ✓</span>
                <span v-for="k in testResult.result.missingKeywords" :key="k" class="chip-miss">{{ k }} ✗</span>
                <span v-if="!testResult.result.matchedKeywords.length && !testResult.result.missingKeywords.length" class="chip-none">无评分要点</span>
              </div>
            </div>
            <div class="tr-feedback">{{ testResult.result.feedback }}</div>
            <div v-if="testResult.result.suggestion" class="tr-suggestion">{{ testResult.result.suggestion }}</div>
            <div v-if="testResult.answerAnalysis && (testResult.answerAnalysis.items.length || testResult.answerAnalysis.rules.length)" class="analysis">
              <div class="tp-label">答案解析</div>
              <div v-if="testResult.answerAnalysis.items.length" class="an-items">
                <span
                  v-for="it in testResult.answerAnalysis.items"
                  :key="it.keyword"
                  class="an-item"
                  :class="{ hit: it.hit }"
                >
                  {{ it.hit ? '✓' : '✗' }} {{ it.keyword }} +{{ it.points }}/{{ it.maxPoints }}
                </span>
              </div>
              <div v-for="(r, i) in testResult.answerAnalysis.rules" :key="i" class="an-rule" :class="{ ok: r.hit }">
                <Check v-if="r.hit" :size="12" /><X v-else :size="12" /> {{ r.text }}
              </div>
            </div>
            <div class="tr-next">
              下一节点：
              <b>{{ testResult.nextNodeId ? testResult.nextNodeTitle : '流程结束' }}</b>
              <span v-if="!testResult.result.passed" class="tr-note">（未通过时将停留在当前节点重试，直到通过或达到最多尝试次数）</span>
            </div>
          </div>
        </div>
      </aside>
    </div>
  </div>
</template>

<style scoped>
.se-head { display: flex; align-items: center; gap: 14px; margin: 4px 2px 14px; flex-wrap: wrap; }
.se-back { display: inline-flex; align-items: center; gap: 5px; height: 34px; padding: 0 12px; border-radius: 9px; background: #fff; border: 1px solid #e2e9f5; color: #46566e; font-size: 12.5px; cursor: pointer; }
.se-back:hover { color: var(--blue); border-color: var(--blue-line); }
.se-title-wrap { display: flex; align-items: center; gap: 10px; flex: 1; min-width: 260px; flex-wrap: wrap; }
.se-title-ipt { font-size: 18px; font-weight: 700; color: #1f2d44; border: 1px solid transparent; background: transparent; border-radius: 8px; padding: 4px 8px; min-width: 220px; flex: 1; max-width: 420px; outline: none; }
.se-title-ipt:hover, .se-title-ipt:focus { border-color: #dbe5f5; background: #fff; }
.se-status { font-size: 11.5px; padding: 2px 9px; border-radius: 999px; background: #fff3e3; color: #c9821c; white-space: nowrap; }
.se-status.on { background: #e8f8ef; color: #159a5c; }
.se-meta { font-size: 12px; color: #8b99ad; white-space: nowrap; }
.se-actions { display: flex; gap: 8px; }
.se-btn { height: 36px; min-width: 96px; font-size: 13px; display: inline-flex; align-items: center; justify-content: center; gap: 5px; }
.se-state { padding: 60px 0; text-align: center; color: #8b99ad; font-size: 13px; }
.se-grid { display: grid; grid-template-columns: minmax(0, 1fr) 390px; gap: 16px; align-items: start; }
.se-config { padding: 14px 18px 14px; margin-bottom: 14px; }
.se-card-title { display: flex; align-items: center; gap: 6px; font-size: 14px; font-weight: 700; color: #22324a; margin-bottom: 10px; }
.se-config-grid { display: grid; grid-template-columns: 1.1fr 92px 104px 104px 1.5fr; gap: 10px; margin-bottom: 8px; }
.se-config-hint { font-size: 11.5px; color: #98a4b8; margin-bottom: 10px; line-height: 1.6; }
.se-field { display: flex; flex-direction: column; gap: 5px; font-size: 12px; color: #64748b; }
.se-field > span { font-size: 11.5px; color: #7b8aa0; }
.se-ipt { height: 36px; border-radius: 8px; }
.flow-bar { display: flex; align-items: center; justify-content: space-between; gap: 10px; margin-bottom: 10px; flex-wrap: wrap; }
.flow-title { display: flex; align-items: center; gap: 6px; font-size: 13.5px; font-weight: 700; color: #2b3b53; }
.flow-tip { font-weight: 400; font-size: 11.5px; color: #93a0b4; margin-left: 4px; }
.flow-actions { display: flex; gap: 8px; }
.btn-flow { height: 32px; padding: 0 12px; border-radius: 8px; border: 1px solid #cfe0ff; background: #f2f7ff; color: #2f6bff; font-size: 12.5px; display: inline-flex; align-items: center; gap: 4px; cursor: pointer; }
.btn-flow:hover { background: #e6f0ff; }
.btn-flow.jump { border-color: #e2d9ff; background: #f6f3ff; color: #6a4fe0; }
.btn-flow.jump:hover { background: #eee8ff; }
.se-empty { padding: 36px 20px; text-align: center; color: #93a0b4; font-size: 13px; }
.flow-item { display: flex; flex-direction: column; align-items: stretch; }
.node-card { background: #fff; border: 1px solid #e7edf8; border-radius: 13px; padding: 12px 14px 12px; box-shadow: 0 4px 14px rgba(60, 90, 160, 0.05); }
.node-card.jump { border-color: #e4dcff; background: #fcfbff; }
.node-head { display: flex; align-items: center; gap: 6px; }
.node-drag, .node-collapse { width: 24px; height: 24px; border-radius: 6px; display: inline-flex; align-items: center; justify-content: center; color: #9aa8bc; background: transparent; border: none; cursor: pointer; flex: none; }
.node-drag { cursor: grab; }
.node-drag:hover, .node-collapse:hover { background: #eef4ff; color: var(--blue); }
.node-card.collapsed .node-head { padding-bottom: 0; }
.flow-item.dragging { opacity: 0.55; }
.rich-toolbar { display: flex; align-items: center; gap: 4px; flex-wrap: wrap; background: #f7f9fd; border: 1px solid #e8eef8; border-radius: 8px; padding: 4px 6px; }
.rich-toolbar button { height: 26px; min-width: 26px; padding: 0 6px; border-radius: 6px; border: none; background: transparent; color: #55657c; display: inline-flex; align-items: center; justify-content: center; cursor: pointer; font-size: 11px; }
.rich-toolbar button:hover { background: #e9f1ff; color: #2f6bff; }
.rich-sep { width: 1px; height: 16px; background: #dfe7f3; margin: 0 3px; }
.rich-var-ico { color: #7b8aa0; }
.rich-toolbar .rich-var { background: #fff; border: 1px solid #e3eaf6; font-size: 10.5px; color: #5b6b83; }
.kw-editor { display: flex; flex-wrap: wrap; align-items: center; gap: 5px; min-height: 36px; padding: 4px 6px; border: 1px solid #e2e9f5; border-radius: 8px; background: #fafcff; }
.kw-editor:focus-within { border-color: var(--blue); box-shadow: 0 0 0 3px rgba(47, 107, 255, 0.1); }
.kw-chip { display: inline-flex; align-items: center; gap: 2px; height: 24px; padding: 0 4px 0 8px; border-radius: 999px; background: #eaf2ff; color: #2f6bff; font-size: 11.5px; }
.kw-chip button { border: none; background: transparent; color: #6a8fe0; cursor: pointer; font-size: 13px; line-height: 1; padding: 0 2px; }
.kw-chip button:hover { color: #e0533a; }
.kw-input { flex: 1; min-width: 120px; height: 26px; border: none; background: transparent; outline: none; font-size: 12px; color: #26364e; }
.test-mode-row { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; margin-bottom: 8px; }
.test-ans-label { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
.voice-test-btn { display: inline-flex; align-items: center; gap: 3px; height: 24px; padding: 0 8px; border-radius: 999px; border: 1px solid #dbe5f5; background: #fff; color: #4a5a72; font-size: 11px; cursor: pointer; }
.voice-test-btn:hover { border-color: #b9d0ff; color: #2f6bff; }
.voice-test-btn.on { background: #fff1ee; border-color: #f3b8ae; color: #d0523d; }
.flow-hint { margin-top: 10px; background: #f8faff; border: 1px solid #edf2fb; border-radius: 10px; padding: 9px 11px; }
.fh-list { display: flex; flex-direction: column; gap: 4px; }
.fh-item { font-size: 11.5px; color: #6b7c93; padding: 3px 6px; border-radius: 6px; }
.fh-item.current { background: #eaf2ff; color: #2f6bff; font-weight: 600; }
.analysis { display: flex; flex-direction: column; gap: 5px; background: #fbfcff; border: 1px solid #edf2fb; border-radius: 9px; padding: 8px 10px; }
.an-items { display: flex; flex-wrap: wrap; gap: 4px; }
.an-item { font-size: 11px; border-radius: 5px; padding: 2px 7px; background: #fff1ee; color: #c0533d; }
.an-item.hit { background: #eaf9f1; color: #159a5c; }
.an-rule { display: flex; align-items: flex-start; gap: 4px; font-size: 11.5px; color: #7b8aa0; line-height: 1.55; }
.an-rule.ok { color: #159a5c; }
.an-rule :deep(svg) { flex: none; margin-top: 2px; }
.node-no { width: 24px; height: 24px; border-radius: 7px; background: #eaf2ff; color: #2f6bff; font-size: 12px; font-weight: 700; display: inline-flex; align-items: center; justify-content: center; flex: none; }
.node-no.jump { background: #f0eaff; color: #6a4fe0; }
.node-type { font-size: 11px; padding: 2px 7px; border-radius: 5px; background: #eef4ff; color: #3b70f0; white-space: nowrap; }
.node-type.jump { background: #f2ecff; color: #6a4fe0; }
.node-title-ipt { flex: 1; min-width: 0; height: 32px; border: 1px solid transparent; background: transparent; border-radius: 7px; padding: 0 8px; font-size: 14px; font-weight: 700; color: #1f2d44; outline: none; }
.node-title-ipt:hover, .node-title-ipt:focus { border-color: #dbe5f5; background: #f9fbff; }
.node-tools { display: flex; gap: 3px; flex: none; }
.node-tools button { width: 26px; height: 26px; border-radius: 7px; display: inline-flex; align-items: center; justify-content: center; color: #7b8aa0; background: transparent; border: none; cursor: pointer; }
.node-tools button:hover { background: #eef4ff; color: var(--blue); }
.node-tools button.danger:hover { background: #fff1ee; color: #e0533a; }
.node-tools button:disabled { opacity: 0.35; cursor: not-allowed; }
.node-body { margin-top: 10px; display: flex; flex-direction: column; gap: 8px; }
.node-col { display: flex; flex-direction: column; gap: 8px; }
.node-label { font-size: 11.5px; color: #7b8aa0; }
.node-ta { height: auto; padding: 8px 10px; border-radius: 8px; resize: vertical; line-height: 1.65; font-size: 12.5px; }
.node-grid3 { display: grid; grid-template-columns: minmax(0, 2fr) 90px 100px; gap: 8px; }
.node-field { display: flex; flex-direction: column; gap: 4px; font-size: 11.5px; color: #7b8aa0; }
.node-ipt { height: 34px; border-radius: 8px; font-size: 12.5px; }
.node-jump-tip { margin-top: 9px; font-size: 12px; color: #7b6bb0; background: #f5f1ff; border-radius: 8px; padding: 8px 10px; line-height: 1.7; }
.node-routing { margin-top: 10px; padding-top: 10px; border-top: 1px dashed #eef2f9; display: flex; flex-direction: column; gap: 7px; }
.routing-head { display: flex; align-items: center; justify-content: space-between; }
.routing-title { display: inline-flex; align-items: center; gap: 4px; font-size: 12px; font-weight: 600; color: #5b6b83; }
.routing-add { display: inline-flex; align-items: center; gap: 3px; font-size: 12px; color: #2f6bff; background: transparent; border: none; cursor: pointer; }
.routing-add:hover { text-decoration: underline; }
.branch-row { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
.branch-if { font-size: 11.5px; color: #7b8aa0; white-space: nowrap; }
.branch-ipt { height: 30px; flex: 1; min-width: 140px; border-radius: 7px; font-size: 12px; }
.branch-sel { height: 30px; flex: 1; min-width: 150px; border-radius: 7px; border: 1px solid #e2e9f5; background: #fafcff; font-size: 12px; color: #34455d; padding: 0 8px; outline: none; }
.node-del { width: 24px; height: 24px; border-radius: 6px; display: inline-flex; align-items: center; justify-content: center; color: #a4b0c2; background: transparent; border: none; cursor: pointer; }
.node-del:hover { background: #fff1ee; color: #e0533a; }
.branch-next { display: flex; align-items: center; gap: 8px; font-size: 11.5px; color: #7b8aa0; }
.branch-next .branch-sel { flex: 0 1 240px; }
.flow-arrow { text-align: center; color: #b8c5da; font-size: 18px; line-height: 26px; height: 26px; }

.se-side { position: sticky; top: 10px; }
.test-card { padding: 16px 16px 16px; }
.test-sub { font-size: 11.5px; color: #8b99ad; line-height: 1.7; margin-bottom: 10px; }
.test-ipt { height: 36px; border-radius: 8px; border: 1px solid #e2e9f5; background: #fafcff; font-size: 12.5px; color: #2f4058; padding: 0 9px; outline: none; width: 100%; }
.test-prompt { margin-top: 10px; background: #f8faff; border: 1px solid #edf2fb; border-radius: 10px; padding: 10px 11px; }
.tp-label { font-size: 11px; color: #93a0b4; margin-bottom: 3px; }
.tp-text { font-size: 12.5px; color: #34455d; line-height: 1.65; }
.tp-answer { font-size: 12px; color: #5b6b83; line-height: 1.65; background: #fff; border-radius: 7px; padding: 6px 8px; }
.kw-preview { display: flex; flex-wrap: wrap; gap: 4px; }
.kw-preview span { font-size: 11px; color: #2f6bff; background: #eaf2ff; border-radius: 4px; padding: 1px 6px; }
.test-ta { height: auto; padding: 8px 10px; border-radius: 8px; resize: vertical; line-height: 1.65; font-size: 12.5px; margin-top: 2px; }
.test-actions { display: flex; gap: 8px; margin-top: 10px; }
.test-actions .pill-btn { height: 36px; flex: 1; min-width: 0; font-size: 13px; display: inline-flex; align-items: center; justify-content: center; gap: 5px; }
.test-error { margin-top: 10px; font-size: 12px; color: #d04a3f; background: #fff2ef; border-radius: 8px; padding: 8px 10px; }
.test-result { margin-top: 12px; border-top: 1px dashed #e9eef7; padding-top: 12px; display: flex; flex-direction: column; gap: 8px; }
.tr-head { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.tr-pass { display: inline-flex; align-items: center; gap: 3px; font-size: 11.5px; padding: 2px 8px; border-radius: 999px; background: #e8f8ef; color: #159a5c; font-weight: 600; }
.tr-pass.fail { background: #fff2ef; color: #d0523d; }
.tr-score { font-size: 18px; font-weight: 800; color: #1f2d44; }
.tr-score i { font-style: normal; font-size: 11.5px; color: #93a0b4; font-weight: 400; }
.tr-sim { margin-left: auto; font-size: 11.5px; color: #7b8aa0; }
.tr-row { display: flex; flex-direction: column; gap: 4px; }
.tr-label { font-size: 11px; color: #93a0b4; }
.tr-chips { display: flex; flex-wrap: wrap; gap: 4px; }
.chip-hit { font-size: 11px; color: #159a5c; background: #eaf9f1; border-radius: 4px; padding: 1px 6px; }
.chip-miss { font-size: 11px; color: #d0523d; background: #fff1ee; border-radius: 4px; padding: 1px 6px; }
.chip-none { font-size: 11px; color: #93a0b4; }
.tr-feedback { font-size: 12px; color: #34455d; line-height: 1.65; background: #f8faff; border-radius: 8px; padding: 7px 9px; }
.tr-suggestion { font-size: 12px; color: #8a5a12; line-height: 1.65; background: #fff8ec; border-radius: 8px; padding: 7px 9px; }
.tr-next { font-size: 12px; color: #5b6b83; line-height: 1.65; }
.tr-next b { color: #2f6bff; }
.tr-note { font-size: 11px; color: #93a0b4; }

@media (max-width: 1280px) {
  .se-grid { grid-template-columns: 1fr; }
  .se-side { position: static; }
  .se-config-grid { grid-template-columns: 1fr 1fr; }
}
@media (max-width: 900px) {
  .se-config-grid, .node-grid3 { grid-template-columns: 1fr; }
}
</style>
