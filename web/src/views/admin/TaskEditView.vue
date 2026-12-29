<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Check,
  ChevronDown,
  ChevronLeft,
  Minus,
  Plus,
  X,
} from 'lucide-vue-next'
import Modal from '@/components/Modal.vue'
import CoverArt from '@/components/CoverArt.vue'
import { api } from '@/api'
import type { AssetItem, RoleProfile, Script, Task } from '@/api/types'
import { TASK_GROUPS } from '@/data/constants'
import { toast } from '@/composables/feedback'
import { confirmLeave, useUnsavedGuard } from '@/composables/useUnsavedGuard'

const route = useRoute()
const router = useRouter()
const isNew = computed(() => !route.params.id)

const modeOptions: { value: Task['mode']; label: string; desc: string }[] = [
  { value: 'sentence', label: '一句话语音', desc: '单句短答，AI 快速回应' },
  { value: 'realtime', label: '实时语音', desc: '电话式完整对话，最贴近实战' },
  { value: 'text', label: '文本', desc: '文字聊天，适合安静复盘' },
]

const scripts = ref<Script[]>([])
const roles = ref<RoleProfile[]>([])
const loading = ref(true)
const saving = ref(false)
const scriptMenu = ref(false)
const coverModal = ref(false)
const userModal = ref(false)
const coverInput = ref<HTMLInputElement | null>(null)
const coverDataUrl = ref('')
const coverPicks = ['cover1', 'cover2', 'cover3']
const coverUploading = ref(false)
const coverTab = ref<'preset' | 'material'>('preset')
const materials = ref<AssetItem[]>([])
const materialsLoading = ref(false)
const savedSnapshot = ref('')
const groupOptions = ref<string[]>([...TASK_GROUPS])

const form = reactive({
  mode: 'realtime' as Task['mode'],
  name: '',
  scriptId: null as number | null,
  group: '未分组',
  cover: 'cover1',
  background: '',
  requiredTimes: 10,
  passScore: 60,
  endTime: '2099-12-30 23:59',
  nodeHint: true,
  speechHint: true,
  allowEvaluation: true,
  scopeUsers: [] as Task['scopeUsers'],
  defaultRoleId: 101,
})
const autoPush = ref(true)
const scopeChecked = ref<number[]>([])

const candidates = ref<{ id: number; name: string; type: string; joinedAt: string }[]>([])
const candChecked = ref<number[]>([])

const selectedScript = computed(() => scripts.value.find((s) => s.id === form.scriptId) || null)
const isUrlCover = computed(() => /^(\/|https?:\/\/|data:)/.test(form.cover || ''))
const roleName = computed(() => {
  const ids = [form.defaultRoleId, ...(selectedScript.value?.roleIds || [])]
  for (const id of ids) {
    const r = roles.value.find((x) => x.id === id)
    if (r) return r.name
  }
  return form.defaultRoleId === 101 ? '赵女士' : '—'
})
const coverSampleTitle = computed(() => {
  if (form.cover === 'cover2') return '保险客服回访'
  if (form.cover === 'cover3') return '通用场景对练'
  return '理财产品营销'
})
const coverSampleSub = computed(() => {
  if (form.cover === 'cover2') return '电话回访 · 服务演练'
  if (form.cover === 'cover3') return '多场景 · 自由对练'
  return '电话回访 · 实战对练'
})

onMounted(async () => {
  api
    .listRoles()
    .then((list) => {
      roles.value = list
    })
    .catch(() => {
      /* 角色加载失败时使用默认展示 */
    })
  try {
    scripts.value = await api.listScripts()
    try {
      const gs = await api.listGroups('task')
      groupOptions.value = Array.from(new Set([...TASK_GROUPS, ...gs.map((g) => g.name)]))
    } catch (e) {
      /* 分组加载失败时使用默认分组 */
    }
    if (!isNew.value) {
      const t = await api.getTask(Number(route.params.id))
      form.mode = t.mode
      form.name = t.name
      form.scriptId = t.scriptId
      form.group = t.group || '未分组'
      form.cover = t.cover || 'cover1'
      coverDataUrl.value = /^(\/|https?:\/\/|data:)/.test(t.cover || '') ? t.cover || '' : ''
      form.background = t.background || ''
      form.requiredTimes = t.requiredTimes
      form.passScore = t.passScore
      form.endTime = t.endTime
      form.nodeHint = t.nodeHint
      form.speechHint = t.speechHint
      form.allowEvaluation = t.allowEvaluation
      autoPush.value = t.autoPush ?? false
      form.scopeUsers = (t.scopeUsers || []).map((u) => ({ ...u }))
      form.defaultRoleId = t.defaultRoleId
    } else {
      const sid = Number(route.query.scriptId)
      if (sid && scripts.value.some((s) => s.id === sid)) {
        form.scriptId = sid
        const sc = scripts.value.find((s) => s.id === sid)
        if (sc) {
          form.name = sc.name
          form.background = `${sc.name}场景，针对特定产品，开展对客营销，大模型扮演有需求的客户，学员扮演业务人员；`
        }
      } else if (scripts.value.length) {
        form.scriptId = scripts.value[0].id
      }
      // 新建任务默认带出演示学员范围，便于直接保存
      form.scopeUsers = [
        { id: 1, name: '未分组', type: '机构', joinedAt: '2025-08-27 09:43:12' },
        { id: 2, name: '培训', type: '机构', joinedAt: '2025-08-27 09:43:12' },
        { id: 3, name: 'admin [admin]', type: '学员', joinedAt: '2025-10-11 17:50:02' },
      ]
    }
  } catch (e: any) {
    toast(e.message || '加载失败', 'error')
  } finally {
    loading.value = false
    savedSnapshot.value = snapshot()
  }
})

function snapshot() {
  return JSON.stringify({ form: { ...form, scopeUsers: form.scopeUsers.map((u) => ({ ...u })) }, autoPush: autoPush.value })
}
const dirty = computed(() => !!savedSnapshot.value && snapshot() !== savedSnapshot.value)
useUnsavedGuard(() => dirty.value)
async function onBack() {
  if (!(await confirmLeave(() => dirty.value))) return
  router.push('/admin/tasks')
}

function pickScript(s: Script) {
  form.scriptId = s.id
  if (s.roleIds?.length) form.defaultRoleId = s.roleIds[0]
  scriptMenu.value = false
}
function clearScript() {
  form.scriptId = null
}
function modeName(m: string) {
  return m === 'realtime' ? '实时语音' : m === 'sentence' ? '一句话语音' : '文本'
}
function stepTimes(delta: number) {
  const n = Number(form.requiredTimes) || 0
  form.requiredTimes = Math.min(999, Math.max(1, n + delta))
}
function stepScore(delta: number) {
  const n = Number(form.passScore) || 0
  form.passScore = Math.min(100, Math.max(0, n + delta))
}

/* 封面 */
function triggerCoverInput() {
  coverInput.value?.click()
}
async function onCoverPicked(e: Event) {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file) return
  if (!file.type.startsWith('image/')) {
    toast('请选择图片文件（png / jpg / webp / gif）', 'error')
    return
  }
  if (file.size > 5 * 1024 * 1024) {
    toast('图片不能超过 5MB', 'error')
    return
  }
  if (coverUploading.value) return
  coverUploading.value = true
  try {
    const res = await api.uploadImage(file)
    form.cover = res.url
    coverDataUrl.value = res.url
    coverModal.value = false
    toast('封面已上传', 'success')
  } catch (err: any) {
    toast(err.message || '封面上传失败', 'error')
  } finally {
    coverUploading.value = false
  }
}
function chooseCover(v: string) {
  form.cover = v
  coverDataUrl.value = ''
  coverModal.value = false
  toast('已选择封面', 'success')
}
async function openCoverModal(tab: 'preset' | 'material') {
  coverTab.value = tab
  coverModal.value = true
  if (tab === 'material' && !materials.value.length) {
    materialsLoading.value = true
    try {
      materials.value = await api.listAssets('material')
    } catch (e: any) {
      toast(e.message || '素材库加载失败', 'error')
    } finally {
      materialsLoading.value = false
    }
  }
}
function isImageAsset(a: AssetItem) {
  return /^(\/|https?:\/\/|data:)/.test(a.content || '')
}
function chooseMaterial(a: AssetItem) {
  if (!isImageAsset(a)) return
  form.cover = a.content
  coverDataUrl.value = a.content
  coverModal.value = false
  toast('已使用素材库图片作为封面', 'success')
}

/* 学员范围 */
function toggleScopeChecked(id: number) {
  const i = scopeChecked.value.indexOf(id)
  if (i >= 0) scopeChecked.value.splice(i, 1)
  else scopeChecked.value.push(id)
}
function removeScope(u: { id: number }) {
  const idx = form.scopeUsers.findIndex((x) => x.id === u.id)
  if (idx >= 0) form.scopeUsers.splice(idx, 1)
  scopeChecked.value = scopeChecked.value.filter((id) => id !== u.id)
}
function batchRemoveScope() {
  if (!scopeChecked.value.length) {
    toast('请先勾选要删除的用户', 'error')
    return
  }
  form.scopeUsers = form.scopeUsers.filter((u) => !scopeChecked.value.includes(u.id))
  scopeChecked.value = []
}
async function openUserModal() {
  userModal.value = true
  candChecked.value = []
  if (!candidates.value.length) {
    try {
      candidates.value = await api.listScopeUsers()
    } catch (e: any) {
      toast(e.message || '加载用户失败', 'error')
    }
  }
}
function toggleCand(id: number) {
  const i = candChecked.value.indexOf(id)
  if (i >= 0) candChecked.value.splice(i, 1)
  else candChecked.value.push(id)
}
function confirmUsers() {
  if (!candChecked.value.length) {
    toast('请选择要添加的用户或机构', 'error')
    return
  }
  const added: typeof form.scopeUsers = []
  for (const id of candChecked.value) {
    if (form.scopeUsers.some((u) => u.id === id)) continue
    const c = candidates.value.find((x) => x.id === id)
    if (c) {
      const item = { id: c.id, name: c.name, type: c.type as any, joinedAt: c.joinedAt }
      form.scopeUsers.push(item)
      added.push(item)
    }
  }
  userModal.value = false
  toast(added.length ? `已添加 ${added.length} 个对象到学员范围` : '所选对象已在学员范围中', 'success')
}

/* 保存 */
async function save() {
  if (!form.name.trim()) {
    toast('请输入任务名称', 'error')
    return
  }
  if (!form.scriptId) {
    toast('请选择会话剧本', 'error')
    return
  }
  if (!form.group) {
    toast('请选择任务分组', 'error')
    return
  }
  if (!form.scopeUsers.length && autoPush.value) {
    toast('请至少选择一个学员或机构', 'error')
    return
  }
  saving.value = true
  try {
    const payload: Partial<Task> = {
      name: form.name.trim(),
      scriptId: form.scriptId,
      mode: form.mode,
      group: form.group,
      cover: form.cover,
      background: form.background,
      desc: form.background.slice(0, 80),
      requiredTimes: Number(form.requiredTimes) || 10,
      passScore: Number(form.passScore) || 60,
      endTime: form.endTime,
      nodeHint: form.nodeHint,
      speechHint: form.speechHint,
      allowEvaluation: form.allowEvaluation,
      autoPush: autoPush.value,
      scopeUsers: form.scopeUsers,
      defaultRoleId: form.defaultRoleId,
    }
    if (isNew.value) {
      await api.createTask(payload)
      toast('新建成功', 'success')
    } else {
      await api.updateTask(Number(route.params.id), payload)
      toast('保存成功', 'success')
    }
    savedSnapshot.value = snapshot()
    router.push('/admin/tasks')
  } catch (e: any) {
    toast(e.message || '保存失败', 'error')
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="te page-pad">
    <div class="te-top">
      <div class="te-head">
        <button class="te-back" @click="onBack"><ChevronLeft :size="14" /> 返回会话任务</button>
        <h1 class="te-title">{{ isNew ? '新建会话任务' : '编辑会话任务' }}</h1>
        <p class="te-sub">保存后，任务会按学员范围推送到学员端；任务参数同时决定学员的练习要求与通过标准。</p>
      </div>
      <div class="te-actions">
        <button class="te-cancel" @click="onBack">取消</button>
        <button class="te-save" :disabled="saving" @click="save">
          <span v-if="saving" class="spinner" style="border-top-color: #fff; border-color: rgba(255, 255, 255, 0.4)" />
          {{ saving ? '保存中…' : '保存并发布' }}
        </button>
      </div>
    </div>

    <div v-if="loading" class="te-card te-loading"><span class="spinner" /> 正在加载任务配置…</div>

    <div v-else class="te-grid">
      <div class="te-col-main">
        <!-- 基础信息 -->
        <section class="te-card">
          <div class="card-head">
            <h2 class="card-title">基础信息</h2>
          </div>

          <div class="field">
            <label class="field-label req">对练模式</label>
            <div class="mode-grid">
              <label
                v-for="m in modeOptions"
                :key="m.value"
                class="mode-card"
                :class="{ active: form.mode === m.value }"
              >
                <input v-model="form.mode" type="radio" :value="m.value" class="mode-input" />
                <span class="mode-radio"><i v-if="form.mode === m.value"></i></span>
                <span class="mode-name">{{ m.label }}</span>
                <span class="mode-desc">{{ m.desc }}</span>
              </label>
            </div>
          </div>

          <div class="field-grid">
            <div class="field">
              <label class="field-label req">任务名称</label>
              <div class="name-wrap">
                <input v-model="form.name" class="ipt" maxlength="100" placeholder="例如：金融理财产品营销" />
                <span class="name-count">{{ form.name.length }}/100</span>
              </div>
            </div>

            <div class="field">
              <label class="field-label req">会话剧本</label>
              <div class="ss-wrap">
                <div class="ss-input" :class="{ open: scriptMenu }" @click="scriptMenu = !scriptMenu">
                  <span :class="{ ph: !selectedScript }">{{ selectedScript?.name || '选择会话剧本' }}</span>
                  <button v-if="selectedScript" class="ss-clear" @click.stop="clearScript"><X :size="13" /></button>
                  <ChevronDown v-else :size="14" class="ss-arrow" />
                </div>
                <transition name="pop">
                  <div v-if="scriptMenu" class="ss-menu">
                    <button
                      v-for="s in scripts"
                      :key="s.id"
                      class="ss-item"
                      :class="{ active: s.id === form.scriptId }"
                      @click="pickScript(s)"
                    >
                      {{ s.name }}
                    </button>
                    <div v-if="!scripts.length" class="ss-empty">暂无可选剧本，请先创建剧本</div>
                  </div>
                </transition>
              </div>
            </div>

            <div class="field">
              <label class="field-label req">任务分组</label>
              <div class="sel-wrap">
                <select v-model="form.group" class="sel">
                  <option v-for="g in groupOptions" :key="g">{{ g }}</option>
                </select>
                <ChevronDown :size="14" class="sel-arrow" />
              </div>
            </div>

            <div class="field">
              <label class="field-label">AI 客户角色</label>
              <div class="role-readonly">{{ roleName }}</div>
            </div>
          </div>

          <div class="field bg-field">
            <label class="field-label">业务背景</label>
            <textarea
              v-model="form.background"
              class="ta bg-ta"
              rows="3"
              maxlength="500"
              placeholder="用一段话说明这次对练的业务场景，学员在准备页也会看到这段说明"
            ></textarea>
          </div>
        </section>

        <!-- 任务封面 -->
        <section class="te-card">
          <div class="card-head">
            <h2 class="card-title">任务封面</h2>
            <span class="card-sub">学员端任务卡片与准备页展示</span>
          </div>
          <div class="cover-row">
            <div class="cover-preview">
              <img v-if="coverDataUrl || isUrlCover" :src="coverDataUrl || form.cover" alt="封面" />
              <div v-else class="cover-sample">
                <b>{{ coverSampleTitle }}</b>
                <small>{{ coverSampleSub }}</small>
              </div>
            </div>
            <div class="cover-side">
              <div class="cover-btns">
                <button class="cover-btn" title="选择预置封面" @click="openCoverModal('preset')">在线制图</button>
                <button class="cover-btn" @click="openCoverModal('material')">素材库选择</button>
                <button class="cover-btn" :disabled="coverUploading" @click="triggerCoverInput">
                  {{ coverUploading ? '上传中…' : '本地上传' }}
                </button>
              </div>
              <input ref="coverInput" type="file" accept="image/*" hidden @change="onCoverPicked" />
              <div class="cover-tip">建议尺寸 750 × 422，支持 JPG / PNG</div>
              <div class="cover-desc">封面会随任务一起出现在学员端的任务卡片、准备页与练习记录中。</div>
            </div>
          </div>
        </section>
      </div>

      <aside class="te-col-side">
        <!-- 任务设置 -->
        <section class="te-card">
          <div class="card-head">
            <h2 class="card-title">任务设置</h2>
          </div>

          <div class="step-grid">
            <div class="field">
              <label class="field-label">练习次数</label>
              <div class="stepper">
                <button class="step-btn" title="减少" @click="stepTimes(-1)"><Minus :size="14" /></button>
                <input v-model.number="form.requiredTimes" class="step-val" type="number" min="1" max="999" />
                <button class="step-btn" title="增加" @click="stepTimes(1)"><Plus :size="14" /></button>
              </div>
            </div>
            <div class="field">
              <label class="field-label">通关分</label>
              <div class="stepper">
                <button class="step-btn" title="减少" @click="stepScore(-1)"><Minus :size="14" /></button>
                <input v-model.number="form.passScore" class="step-val" type="number" min="0" max="100" />
                <button class="step-btn" title="增加" @click="stepScore(1)"><Plus :size="14" /></button>
              </div>
            </div>
          </div>

          <div class="field">
            <label class="field-label">结束时间</label>
            <div class="time-wrap">
              <input v-model="form.endTime" class="ipt time-ipt" placeholder="2099-12-30 23:59" />
              <ChevronDown :size="15" class="time-arrow" />
            </div>
          </div>

          <div class="switch-list">
            <div class="switch-row">
              <div class="switch-main">
                <b>会话节点提示</b>
                <small>对练页顶部显示当前应完成的会话节点</small>
              </div>
              <button
                class="switch"
                :class="{ on: form.nodeHint }"
                role="switch"
                :aria-checked="form.nodeHint"
                @click="form.nodeHint = !form.nodeHint"
              ><i></i></button>
            </div>
            <div class="switch-row">
              <div class="switch-main">
                <b>学员话术提示</b>
                <small>对练页显示「您可以说」参考话术</small>
              </div>
              <button
                class="switch"
                :class="{ on: form.speechHint }"
                role="switch"
                :aria-checked="form.speechHint"
                @click="form.speechHint = !form.speechHint"
              ><i></i></button>
            </div>
            <div class="switch-row">
              <div class="switch-main">
                <b>学员评价</b>
                <small>允许学员对练完成后对陪练进行评价</small>
              </div>
              <button
                class="switch"
                :class="{ on: form.allowEvaluation }"
                role="switch"
                :aria-checked="form.allowEvaluation"
                @click="form.allowEvaluation = !form.allowEvaluation"
              ><i></i></button>
            </div>
          </div>
        </section>

        <!-- 学员范围 -->
        <section class="te-card">
          <div class="card-head">
            <h2 class="card-title">学员范围</h2>
            <span class="scope-count">已选 {{ form.scopeUsers.length }} 人</span>
          </div>

          <label class="scope-auto">
            <span class="cbx" :class="{ on: autoPush }" @click.prevent="autoPush = !autoPush">
              <Check v-if="autoPush" :size="10" :stroke-width="3" />
            </span>
            <span>新增到机构、分组的员工将自动推送此任务</span>
          </label>

          <div v-if="form.scopeUsers.length" class="scope-chips">
            <span
              v-for="u in form.scopeUsers"
              :key="u.id"
              class="scope-chip"
              :class="{ checked: scopeChecked.includes(u.id) }"
            >
              <button class="chip-name" :title="u.type" @click="toggleScopeChecked(u.id)">{{ u.name }}</button>
              <button class="chip-x" title="移除" @click="removeScope(u)"><X :size="11" /></button>
            </span>
          </div>
          <div v-else class="scope-empty">还没有选择学员，任务保存后仅你自己可见。</div>

          <div class="scope-btns">
            <button class="btn btn-primary" @click="openUserModal">选择学员</button>
            <button class="btn btn-outline" @click="batchRemoveScope">批量删除</button>
          </div>
        </section>
      </aside>
    </div>

    <!-- 封面选择 -->
    <Modal v-model="coverModal" title="选择封面" width="720px" :padding="'8px 26px 22px'">
      <div class="cover-tabs">
        <button class="cover-tab" :class="{ active: coverTab === 'preset' }" @click="coverTab = 'preset'">预置封面</button>
        <button class="cover-tab" :class="{ active: coverTab === 'material' }" @click="openCoverModal('material')">素材库</button>
      </div>
      <template v-if="coverTab === 'preset'">
        <div class="cover-grid">
          <button
            v-for="c in coverPicks"
            :key="c"
            class="cover-opt"
            :class="{ active: form.cover === c && !coverDataUrl }"
            @click="chooseCover(c)"
          >
            <CoverArt :variant="c" />
            <span class="opt-label">{{ c === 'cover1' ? '默认 · 理财营销' : c === 'cover2' ? '专业 · 保险客服' : '简约 · 通用对练' }}</span>
            <span v-if="form.cover === c && !coverDataUrl" class="opt-check"><Check :size="12" /></span>
          </button>
        </div>
        <div class="cover-modal-tip">预置封面可直接使用；素材库可选素材中的图片链接作为封面；在线制图规划中，暂不可用。</div>
      </template>
      <template v-else>
        <div v-if="materialsLoading" class="mat-state">正在加载素材库…</div>
        <div v-else-if="!materials.length" class="mat-state">素材库暂无素材，可先在知识库「素材库」中新增</div>
        <div v-else class="mat-grid">
          <button
            v-for="a in materials"
            :key="a.id"
            class="mat-opt"
            :class="{ active: form.cover === a.content, disabled: !isImageAsset(a) }"
            :disabled="!isImageAsset(a)"
            :title="isImageAsset(a) ? a.title : '该素材不是图片链接，无法作为封面'"
            @click="chooseMaterial(a)"
          >
            <div class="mat-preview">
              <img v-if="isImageAsset(a)" :src="a.content" alt="素材" />
              <span v-else>{{ a.format }}</span>
            </div>
            <div class="mat-name">{{ a.title }}</div>
            <div class="mat-meta">{{ a.category || '未分类' }} · {{ isImageAsset(a) ? '图片链接' : '非图片素材' }}</div>
          </button>
        </div>
        <div class="cover-modal-tip">仅支持图片链接形式的素材作为封面；其他格式素材（文档 / 音频等）暂不可用作封面。</div>
      </template>
    </Modal>

    <!-- 选择用户 -->
    <Modal v-model="userModal" title="选择学员" width="560px" :padding="'8px 26px 18px'">
      <div class="user-list">
        <label v-for="c in candidates" :key="c.id" class="user-row">
          <button class="cbx-btn" @click.prevent="toggleCand(c.id)">
            <span class="cbx" :class="{ on: candChecked.includes(c.id) }"><Check v-if="candChecked.includes(c.id)" :size="10" :stroke-width="3" /></span>
          </button>
          <div class="user-main">
            <div class="user-name">{{ c.name }}</div>
            <div class="user-sub">{{ c.type }} · 加入时间 {{ c.joinedAt }}</div>
          </div>
          <span class="tag" :class="c.type === '机构' ? 'blue' : 'gray'">{{ c.type }}</span>
        </label>
      </div>
      <div class="user-foot">
        <button class="pill-btn white" @click="userModal = false">取消</button>
        <button class="pill-btn" @click="confirmUsers">确定（{{ candChecked.length }}）</button>
      </div>
    </Modal>
  </div>
</template>

<style scoped>
.te { min-height: calc(100vh - 80px); }

/* ---------- 页头 ---------- */
.te-top { display: flex; align-items: flex-start; justify-content: space-between; gap: 20px; margin-bottom: 18px; }
.te-head { min-width: 0; }
.te-back { display: inline-flex; align-items: center; gap: 1px; height: 24px; padding: 0; font-size: 12.5px; font-weight: 600; color: #77736a; }
.te-back:hover { color: #16181c; }
.te-title { margin-top: 6px; font-size: 24px; font-weight: 700; color: #16181c; line-height: 1.3; letter-spacing: 0.2px; }
.te-sub { margin-top: 6px; font-size: 12.5px; color: #77736a; line-height: 1.6; }
.te-actions { display: flex; align-items: center; gap: 10px; flex: none; padding-top: 22px; }
.te-cancel {
  height: 38px; min-width: 78px; padding: 0 18px; border-radius: 10px; border: 1px solid #d3ccba;
  background: #fffdf9; font-size: 13.5px; font-weight: 700; color: #2b2f36; transition: all 0.15s;
}
.te-cancel:hover { border-color: #1657e9; color: #1657e9; }
.te-save {
  height: 38px; min-width: 104px; padding: 0 18px; border-radius: 10px; background: #1657e9; color: #fff;
  font-size: 13.5px; font-weight: 700; display: inline-flex; align-items: center; justify-content: center; gap: 6px;
  transition: background 0.15s;
}
.te-save:hover { background: #1149c9; }
.te-save[disabled] { opacity: 0.6; cursor: not-allowed; }

/* ---------- 主体两栏 ---------- */
.te-grid { display: grid; grid-template-columns: minmax(0, 2fr) minmax(280px, 1fr); gap: 16px; align-items: start; }
.te-col-main, .te-col-side { display: flex; flex-direction: column; gap: 16px; min-width: 0; }
.te-card { background: #fffdf9; border: 1px solid #e1dbcb; border-radius: 16px; padding: 20px 22px 22px; }
.te-col-side .te-card { padding: 18px 18px 20px; }
.te-loading { display: flex; align-items: center; justify-content: center; gap: 8px; padding: 100px 0; color: #77736a; font-size: 13px; }

.card-head { display: flex; align-items: baseline; gap: 10px; margin-bottom: 14px; min-width: 0; }
.card-title { font-size: 15px; font-weight: 700; color: #16181c; line-height: 1.4; }
.card-sub { font-size: 12px; color: #9b978d; }

/* ---------- 表单字段 ---------- */
.field { display: flex; flex-direction: column; gap: 6px; min-width: 0; }
.field-label { font-size: 12.5px; font-weight: 600; color: #2b2f36; display: inline-flex; align-items: center; line-height: 1.4; }

.te .ipt,
.te .sel,
.te .ta { height: 38px; border: 1px solid #e1dbcb; border-radius: 8px; background: #faf8f3; font-size: 13.5px; color: #16181c; }
.te .ta { height: auto; padding: 10px 12px; line-height: 1.7; }
.te .ipt:hover,
.te .sel:hover,
.te .ta:hover { border-color: #bdb5a3; }
.te .ipt:focus,
.te .sel:focus,
.te .ta:focus { border-color: #1657e9; background: #fffdf9; box-shadow: 0 0 0 3px rgba(22, 87, 233, 0.1); }
.te .ipt::placeholder,
.te .ta::placeholder { color: #a8a294; }

/* 对练模式 */
.mode-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; }
.mode-card {
  position: relative; display: flex; flex-direction: column; gap: 3px; padding: 11px 32px 12px 12px;
  border: 1px solid #e1dbcb; border-radius: 10px; background: #fffdf9; cursor: pointer;
  transition: border-color 0.15s, background 0.15s, box-shadow 0.15s; min-width: 0;
}
.mode-card:hover { border-color: #b9c9ea; }
.mode-card:focus-within { box-shadow: 0 0 0 3px rgba(22, 87, 233, 0.12); }
.mode-card.active { border-color: #1657e9; background: #eef3ff; box-shadow: 0 0 0 1px #1657e9 inset; }
.mode-input { position: absolute; opacity: 0; pointer-events: none; }
.mode-radio {
  position: absolute; right: 11px; top: 13px; width: 15px; height: 15px; border-radius: 50%;
  border: 1.5px solid #c9c2b3; background: #fffdf9; display: inline-flex; align-items: center; justify-content: center;
}
.mode-card.active .mode-radio { border-color: #1657e9; background: #fff; }
.mode-radio i { width: 9px; height: 9px; border-radius: 50%; background: #1657e9; display: block; }
.mode-name { font-size: 13px; font-weight: 700; color: #16181c; line-height: 1.4; white-space: nowrap; }
.mode-desc { font-size: 11px; color: #77736a; line-height: 1.45; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }

.field-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 14px; margin-top: 14px; }
.bg-field { margin-top: 14px; }
.bg-ta { min-height: 66px; }

.name-wrap { position: relative; }
.name-ipt { padding-right: 58px; }
.name-count { position: absolute; right: 11px; top: 50%; transform: translateY(-50%); font-size: 11px; color: #9b978d; pointer-events: none; }

.ss-wrap { position: relative; }
.ss-input {
  height: 38px; border: 1px solid #e1dbcb; border-radius: 8px; padding: 0 32px 0 12px; display: flex; align-items: center;
  font-size: 13.5px; color: #16181c; cursor: pointer; background: #faf8f3; transition: all 0.15s; position: relative;
}
.ss-input:hover { border-color: #bdb5a3; }
.ss-input.open { border-color: #1657e9; background: #fffdf9; box-shadow: 0 0 0 3px rgba(22, 87, 233, 0.1); }
.ss-input .ph { color: #a8a294; }
.ss-input > span { flex: 1; min-width: 0; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.ss-clear { position: absolute; right: 9px; top: 50%; transform: translateY(-50%); color: #9b978d; display: inline-flex; padding: 2px; }
.ss-clear:hover { color: #2b2f36; }
.ss-arrow { position: absolute; right: 10px; top: 50%; transform: translateY(-50%); color: #9b978d; pointer-events: none; }
.ss-menu {
  position: absolute; left: 0; right: 0; top: 43px; background: #fffdf9; border-radius: 10px; padding: 6px;
  box-shadow: 0 12px 34px rgba(40, 62, 130, 0.16); border: 1px solid #eae5d9; z-index: 30;
  max-height: 240px; overflow-y: auto;
}
.ss-item { display: block; width: 100%; text-align: left; padding: 9px 12px; border-radius: 7px; font-size: 13px; color: #2b2f36; }
.ss-item:hover { background: #faf8f3; color: #1657e9; }
.ss-item.active { color: #0f42bc; font-weight: 700; background: #e9efff; }
.ss-empty { padding: 12px; font-size: 12.5px; color: #9b978d; }

.role-readonly {
  height: 38px; display: flex; align-items: center; padding: 0 12px; border: 1px solid #e1dbcb; border-radius: 8px;
  background: #faf8f3; color: #2b2f36; font-size: 13.5px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}

/* 任务封面 */
.cover-row { display: flex; align-items: flex-start; gap: 16px; }
.cover-preview { width: 152px; height: 86px; border-radius: 10px; overflow: hidden; flex: none; background: #1657e9; }
.cover-preview img { width: 100%; height: 100%; object-fit: cover; }
.cover-sample {
  width: 100%; height: 100%; padding: 11px 12px; display: flex; flex-direction: column; justify-content: space-between;
  background: linear-gradient(135deg, #2a68ee 0%, #1657e9 100%); color: #fff;
}
.cover-sample b { font-size: 14.5px; font-weight: 700; line-height: 1.3; letter-spacing: 0.2px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.cover-sample small { font-size: 9.5px; color: rgba(255, 255, 255, 0.82); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.cover-side { flex: 1; min-width: 0; }
.cover-btns { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.cover-btn {
  height: 32px; padding: 0 12px; border-radius: 8px; border: 1px solid #eae5d9; background: #f1ede3;
  font-size: 12px; font-weight: 600; color: #2b2f36; transition: all 0.15s; white-space: nowrap;
}
.cover-btn:hover { border-color: #1657e9; color: #1657e9; background: #fffdf9; }
.cover-btn[disabled] { opacity: 0.55; cursor: not-allowed; }
.cover-tip { margin-top: 10px; font-size: 11.5px; color: #77736a; }
.cover-desc { margin-top: 4px; font-size: 11.5px; color: #9b978d; line-height: 1.65; }

/* 任务设置 */
.step-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; margin-bottom: 14px; }
.stepper { display: flex; align-items: center; height: 38px; border: 1px solid #e1dbcb; border-radius: 8px; background: #faf8f3; overflow: hidden; }
.stepper:focus-within { border-color: #1657e9; background: #fffdf9; box-shadow: 0 0 0 3px rgba(22, 87, 233, 0.1); }
.step-btn { width: 32px; height: 100%; display: inline-flex; align-items: center; justify-content: center; color: #77736a; flex: none; }
.step-btn:hover { color: #1657e9; background: #f0ebe1; }
.step-val {
  flex: 1; width: 100%; min-width: 0; height: 100%; border: none; outline: none; background: transparent;
  text-align: center; font-size: 13.5px; font-weight: 700; color: #16181c; appearance: textfield; -moz-appearance: textfield;
}
.step-val::-webkit-outer-spin-button,
.step-val::-webkit-inner-spin-button { -webkit-appearance: none; margin: 0; }

.time-wrap { position: relative; }
.time-ipt { padding-right: 32px; cursor: pointer; }
.time-arrow { position: absolute; right: 10px; top: 50%; transform: translateY(-50%); color: #9b978d; pointer-events: none; }

.switch-list { margin-top: 8px; }
.switch-row { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 11px 0; border-top: 1px solid #eae5d9; }
.switch-row:last-child { padding-bottom: 0; }
.switch-main { display: flex; flex-direction: column; gap: 2px; min-width: 0; }
.switch-main b { font-size: 12.5px; font-weight: 700; color: #16181c; line-height: 1.4; }
.switch-main small { font-size: 10.5px; color: #9b978d; line-height: 1.45; }
.switch { width: 38px; height: 22px; border-radius: 999px; background: #cfc8b8; position: relative; transition: background 0.18s; flex: none; }
.switch i { position: absolute; top: 2px; left: 2px; width: 18px; height: 18px; border-radius: 50%; background: #fff; box-shadow: 0 2px 5px rgba(30, 50, 90, 0.2); transition: transform 0.18s; }
.switch.on { background: #1657e9; }
.switch.on i { transform: translateX(16px); }

/* 学员范围 */
.scope-count {
  margin-left: auto; padding: 2px 9px; border-radius: 999px; background: #e9efff; color: #0f42bc;
  font-size: 11px; font-weight: 700; line-height: 1.5; white-space: nowrap; flex: none;
}
.scope-auto { display: flex; align-items: flex-start; gap: 7px; font-size: 11.5px; color: #77736a; cursor: pointer; line-height: 1.5; }
.scope-auto .cbx { margin-top: 1px; }
.scope-chips { display: flex; flex-wrap: wrap; gap: 7px; margin-top: 12px; }
.scope-chip {
  display: inline-flex; align-items: center; gap: 1px; height: 26px; padding: 0 6px 0 10px; border-radius: 999px;
  background: #efeae0; border: 1px solid transparent; font-size: 12px; color: #2b2f36; max-width: 100%;
}
.scope-chip.checked { background: #e9efff; border-color: #9db9f5; color: #0f42bc; }
.chip-name { font-size: 12px; color: inherit; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 130px; }
.chip-x { width: 17px; height: 17px; display: inline-flex; align-items: center; justify-content: center; color: #9b978d; border-radius: 50%; flex: none; }
.chip-x:hover { color: #c0392b; background: rgba(192, 57, 43, 0.1); }
.scope-empty { margin-top: 12px; font-size: 11.5px; color: #9b978d; line-height: 1.6; }
.scope-btns { display: flex; align-items: center; gap: 9px; margin-top: 14px; }
.scope-btns .btn { height: 34px; padding: 0 14px; border-radius: 8px; font-size: 12.5px; }

.cbx-btn { padding: 2px; display: inline-flex; }
.cbx { width: 15px; height: 15px; border-radius: 4px; border: 1px solid #b5ae9d; background: #fffdf9; display: inline-flex; align-items: center; justify-content: center; color: #fff; flex: none; }
.cbx.on { background: #1657e9; border-color: #1657e9; }

/* ---------- 封面弹层 ---------- */
.cover-tabs { display: flex; gap: 6px; margin-bottom: 12px; }
.cover-tab { height: 30px; padding: 0 12px; border-radius: 8px; border: 1px solid #EFEADF; background: #fff; font-size: 12.5px; color: #2B2F36; cursor: pointer; }
.cover-tab.active { background: #E9EFFF; border-color: #5B8BF0; color: var(--blue); font-weight: 600; }
.mat-state { padding: 34px 0; text-align: center; font-size: 12.5px; color: #9B978D; }
.mat-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; max-height: 360px; overflow-y: auto; padding: 2px; }
.mat-opt { text-align: left; border: 2px solid transparent; border-radius: 11px; background: #FAF8F3; padding: 8px; cursor: pointer; transition: all 0.15s; }
.mat-opt:hover { border-color: #5B8BF0; }
.mat-opt.active { border-color: var(--blue); }
.mat-opt.disabled { opacity: 0.55; cursor: not-allowed; }
.mat-opt.disabled:hover { border-color: transparent; }
.mat-preview { height: 92px; border-radius: 8px; background: #E9EFFF; color: #1657E9; display: flex; align-items: center; justify-content: center; font-size: 12px; overflow: hidden; }
.mat-preview img { width: 100%; height: 100%; object-fit: cover; }
.mat-name { margin-top: 6px; font-size: 12.5px; font-weight: 600; color: #2B2F36; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.mat-meta { margin-top: 2px; font-size: 11px; color: #77736A; }
.cover-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; padding-top: 4px; }
.cover-opt { position: relative; border: 2px solid transparent; border-radius: 12px; overflow: hidden; background: #FAF8F3; padding: 0 0 10px; text-align: center; transition: all 0.15s; }
.cover-opt:hover { border-color: #5B8BF0; }
.cover-opt.active { border-color: var(--blue); box-shadow: 0 6px 18px rgba(22, 87, 233, 0.18); }
.cover-opt :deep(.cover-art) { aspect-ratio: 400 / 225; }
.opt-label { display: block; margin-top: 8px; font-size: 12.5px; color: #2B2F36; }
.opt-check { position: absolute; right: 8px; top: 8px; width: 20px; height: 20px; border-radius: 50%; background: var(--blue); color: #fff; display: flex; align-items: center; justify-content: center; }
.cover-modal-tip { font-size: 11.5px; color: #9B978D; margin-top: 14px; }

/* ---------- 选择学员弹层 ---------- */
.user-list { display: flex; flex-direction: column; gap: 4px; max-height: 380px; overflow-y: auto; }
.user-row { display: flex; align-items: center; gap: 10px; padding: 10px 10px; border-radius: 9px; cursor: pointer; }
.user-row:hover { background: #FAF8F3; }
.user-main { flex: 1; }
.user-name { font-size: 13.5px; color: #2B2F36; font-weight: 500; }
.user-sub { font-size: 11.5px; color: #9B978D; margin-top: 1px; }
.user-foot { display: flex; justify-content: flex-end; gap: 10px; margin-top: 14px; }
.user-foot .pill-btn { height: 34px; min-width: 92px; font-size: 13.5px; }

/* ---------- 响应式 ---------- */
@media (max-width: 1180px) {
  .te-grid { grid-template-columns: 1fr; }
}
@media (max-width: 720px) {
  .te-top { flex-wrap: wrap; }
  .te-actions { padding-top: 0; }
  .mode-grid { grid-template-columns: 1fr; }
  .field-grid { grid-template-columns: 1fr; }
  .cover-row { flex-direction: column; }
}
</style>
