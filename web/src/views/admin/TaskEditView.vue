<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import {
  Check,
  ChevronDown,
  ChevronLeft,
  Plus,
  X,
} from 'lucide-vue-next'
import Modal from '@/components/Modal.vue'
import Pagination from '@/components/Pagination.vue'
import CoverArt from '@/components/CoverArt.vue'
import { api } from '@/api'
import type { AssetItem, Script, Task } from '@/api/types'
import { TASK_GROUPS } from '@/data/constants'
import { toast } from '@/composables/feedback'
import { confirmLeave, useUnsavedGuard } from '@/composables/useUnsavedGuard'

const route = useRoute()
const router = useRouter()
const isNew = computed(() => !route.params.id)

const scripts = ref<Script[]>([])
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
const scopeKw = ref('')
const scopePage = ref(1)
const scopePageSize = ref(5)
const scopeChecked = ref<number[]>([])

const candidates = ref<{ id: number; name: string; type: string; joinedAt: string }[]>([])
const candChecked = ref<number[]>([])

const selectedScript = computed(() => scripts.value.find((s) => s.id === form.scriptId) || null)
const isUrlCover = computed(() => /^(\/|https?:\/\/|data:)/.test(form.cover || ''))
const filteredScope = computed(() =>
  form.scopeUsers.filter((u) => !scopeKw.value.trim() || u.name.includes(scopeKw.value.trim()))
)
const pagedScope = computed(() => {
  const start = (scopePage.value - 1) * scopePageSize.value
  return filteredScope.value.slice(start, start + scopePageSize.value)
})
const allScopeChecked = computed(
  () => pagedScope.value.length > 0 && pagedScope.value.every((u) => scopeChecked.value.includes(u.id))
)

onMounted(async () => {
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
  scriptMenu.value = false
}
function clearScript() {
  form.scriptId = null
}
function modeName(m: string) {
  return m === 'realtime' ? '实时语音' : m === 'sentence' ? '一句话语音' : '文本'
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
function toggleAllScope() {
  if (allScopeChecked.value) {
    scopeChecked.value = scopeChecked.value.filter((id) => !pagedScope.value.some((u) => u.id === id))
  } else {
    pagedScope.value.forEach((u) => !scopeChecked.value.includes(u.id) && scopeChecked.value.push(u.id))
  }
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
    <div class="te-head">
      <button class="te-back" @click="onBack"><ChevronLeft :size="16" /> 返回</button>
      <div class="te-title">{{ isNew ? '新建会话任务' : '编辑会话任务' }}</div>
      <button class="te-save" :disabled="saving" @click="save">
        <span v-if="saving" class="spinner" style="border-top-color: #fff; border-color: rgba(255, 255, 255, 0.4)" />
        保存
      </button>
    </div>

    <div class="te-card card">
      <div v-if="loading" class="te-loading"><span class="spinner" /> 正在加载任务配置…</div>
      <div v-else class="te-form">
        <!-- 对练模式 -->
        <div class="frow">
          <label class="flabel req">对练模式</label>
          <div class="radios">
            <label class="radio"><input v-model="form.mode" type="radio" value="sentence" /> 一句话语音</label>
            <label class="radio"><input v-model="form.mode" type="radio" value="realtime" /> 实时语音</label>
            <label class="radio" :class="{ muted: true }"><input v-model="form.mode" type="radio" value="text" /> 文本</label>
          </div>
        </div>

        <!-- 任务名称 -->
        <div class="frow">
          <label class="flabel req">任务名称</label>
          <div class="name-wrap">
            <input v-model="form.name" class="ipt name-ipt" maxlength="100" placeholder="请输入任务名称" />
            <span class="name-count">{{ form.name.length }}/100</span>
          </div>
        </div>

        <!-- 会话剧本 -->
        <div class="frow">
          <label class="flabel req">会话剧本</label>
          <div class="ss-wrap">
            <div class="ss-input" :class="{ open: scriptMenu }" @click="scriptMenu = !scriptMenu">
              <span :class="{ ph: !selectedScript }">{{ selectedScript?.name || '请选择会话剧本' }}</span>
              <button v-if="selectedScript" class="ss-clear" @click.stop="clearScript"><X :size="13" /></button>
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

        <!-- 任务分组 -->
        <div class="frow">
          <label class="flabel req">任务分组</label>
          <div class="sel-wrap group-sel">
            <select v-model="form.group" class="sel">
              <option v-for="g in groupOptions" :key="g">{{ g }}</option>
            </select>
            <ChevronDown :size="14" class="sel-arrow" />
          </div>
        </div>

        <!-- 封面 -->
        <div class="frow top">
          <label class="flabel">封面</label>
          <div class="cover-area">
            <div class="cover-preview">
              <img v-if="coverDataUrl || isUrlCover" :src="coverDataUrl || form.cover" alt="封面" />
              <CoverArt v-else :variant="form.cover" />
            </div>
            <div class="cover-btns">
              <button class="cover-btn" @click="openCoverModal('preset')">预置封面</button>
              <button class="cover-btn" @click="openCoverModal('material')">素材库选择</button>
              <button class="cover-btn" :disabled="coverUploading" @click="triggerCoverInput">
                {{ coverUploading ? '上传中…' : '本地上传' }}
              </button>
              <button class="cover-btn disabled" disabled title="在线制图规划中，暂不可用">在线制图</button>
            </div>
            <input ref="coverInput" type="file" accept="image/*" hidden @change="onCoverPicked" />
          </div>
        </div>
        <div class="cover-hint">建议尺寸：750px*422px</div>

        <!-- 业务背景 -->
        <div class="frow top">
          <label class="flabel">业务背景</label>
          <textarea
            v-model="form.background"
            class="ta bg-ta"
            rows="3"
            maxlength="500"
            placeholder="请描述任务业务背景与角色分工"
          ></textarea>
        </div>

        <div class="te-divider"></div>

        <!-- 任务设置（演练要求） -->
        <div class="frow top">
          <label class="flabel">任务设置</label>
          <div class="setting-grid">
            <label class="mini-field">
              <span>练习次数</span>
              <input v-model.number="form.requiredTimes" class="ipt" type="number" min="1" max="999" />
            </label>
            <label class="mini-field">
              <span>通关分</span>
              <input v-model.number="form.passScore" class="ipt" type="number" min="0" max="100" />
            </label>
            <label class="mini-field wide">
              <span>结束时间</span>
              <input v-model="form.endTime" class="ipt" placeholder="2099-12-30 23:59" />
            </label>
          </div>
        </div>

        <div class="frow">
          <label class="flabel">会话节点提示</label>
          <div class="radios">
            <label class="radio"><input v-model="form.nodeHint" type="radio" :value="true" /> 开启</label>
            <label class="radio"><input v-model="form.nodeHint" type="radio" :value="false" /> 关闭</label>
          </div>
        </div>
        <div class="frow">
          <label class="flabel">学员话术提示</label>
          <div class="radios">
            <label class="radio"><input v-model="form.speechHint" type="radio" :value="true" /> 开启</label>
            <label class="radio"><input v-model="form.speechHint" type="radio" :value="false" /> 关闭</label>
          </div>
        </div>

        <!-- 学员范围 -->
        <div class="frow top">
          <label class="flabel req">学员范围</label>
          <div class="scope-area">
            <label class="scope-auto">
              <span class="cbx" :class="{ on: autoPush }" @click.prevent="autoPush = !autoPush"><Check v-if="autoPush" :size="10" :stroke-width="3" /></span>
              <span>新增到机构、分组的员工将自动推送此任务</span>
              <span class="help-dot" title="开启后，后续加入所选机构或分组的新员工也会自动收到该任务">?</span>
            </label>
            <div class="scope-tools">
              <button class="btn btn-primary" @click="openUserModal"><Plus :size="14" /> 选择用户</button>
              <input v-model="scopeKw" class="ipt scope-kw" placeholder="支持名称模糊查询" />
              <button class="btn btn-outline" @click="batchRemoveScope">批量删除</button>
            </div>
            <div class="scope-table">
              <div class="st-tr st-th">
                <span class="st-c">
                  <button class="cbx-btn" @click="toggleAllScope">
                    <span class="cbx" :class="{ on: allScopeChecked }"><Check v-if="allScopeChecked" :size="10" :stroke-width="3" /></span>
                  </button>
                </span>
                <span>名称</span>
                <span>类型</span>
                <span>加入时间</span>
                <span>操作</span>
              </div>
              <div v-for="u in pagedScope" :key="u.id" class="st-tr">
                <span class="st-c">
                  <button class="cbx-btn" @click="toggleScopeChecked(u.id)">
                    <span class="cbx" :class="{ on: scopeChecked.includes(u.id) }"><Check v-if="scopeChecked.includes(u.id)" :size="10" :stroke-width="3" /></span>
                  </button>
                </span>
                <span class="st-name">{{ u.name }}</span>
                <span>{{ u.type }}</span>
                <span class="st-time">{{ u.joinedAt }}</span>
                <span><button class="link" @click="removeScope(u)">删除</button></span>
              </div>
              <div v-if="!pagedScope.length" class="st-empty">暂未选择学员范围，请点击「选择用户」添加</div>
            </div>
            <Pagination
              v-model:page="scopePage"
              v-model:page-size="scopePageSize"
              :total="filteredScope.length"
              :page-sizes="[5, 10, 20]"
            />
          </div>
        </div>

        <!-- 学员评价 -->
        <div class="frow evaluation-row">
          <label class="flabel">学员评价</label>
          <div class="eval-line">
            <button class="switch" :class="{ on: form.allowEvaluation }" @click="form.allowEvaluation = !form.allowEvaluation"><i></i></button>
            <span class="eval-text">允许学员对练完成后可以对陪练进行评价</span>
          </div>
        </div>
      </div>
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
    <Modal v-model="userModal" title="选择用户" width="560px" :padding="'8px 26px 18px'">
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
.te-head { display: flex; align-items: center; height: 46px; margin: 0 4px 8px; }
.te-back { display: inline-flex; align-items: center; gap: 2px; font-size: 13px; color: #44546b; }
.te-back:hover { color: var(--blue); }
.te-title { flex: 1; text-align: center; font-size: 16px; font-weight: 700; color: #1e2a3b; }
.te-save { height: 34px; min-width: 62px; padding: 0 18px; border-radius: 6px; background: var(--blue); color: #fff; font-size: 13.5px; font-weight: 500; display: inline-flex; align-items: center; justify-content: center; gap: 5px; box-shadow: 0 4px 12px rgba(47, 107, 255, 0.24); }
.te-save:hover { background: #2761f2; }
.te-card { padding: 26px 20px 30px; min-height: 700px; }
.te-loading { display: flex; align-items: center; justify-content: center; gap: 8px; padding: 100px 0; color: #7c8aa0; font-size: 13px; }
.te-form { max-width: 720px; margin: 0 auto; }
.frow { display: flex; align-items: center; gap: 16px; margin-bottom: 18px; }
.frow.top { align-items: flex-start; }
.flabel { width: 104px; flex: none; font-size: 13px; color: #43536b; line-height: 36px; white-space: nowrap; }
.frow.top .flabel { line-height: 22px; padding-top: 4px; }

.radios { display: flex; align-items: center; gap: 28px; }
.radio { display: inline-flex; align-items: center; gap: 6px; font-size: 13px; color: #3f5068; cursor: pointer; }
.radio input { width: 14px; height: 14px; accent-color: var(--blue); }
.radio.muted { color: #a4afc0; }
.name-wrap { position: relative; width: 440px; max-width: 100%; }
.name-ipt { padding-right: 62px; }
.name-count { position: absolute; right: 12px; top: 50%; transform: translateY(-50%); font-size: 11.5px; color: #a7b2c4; }
.ss-wrap { position: relative; width: 440px; max-width: 100%; }
.ss-input {
  height: 38px; border: 1px solid #e3e9f3; border-radius: 6px; padding: 0 34px 0 12px; display: flex; align-items: center;
  font-size: 13.5px; color: #2c3b52; cursor: pointer; background: #fff; transition: all 0.15s; position: relative;
}
.ss-input:hover { border-color: #cfdcf3; }
.ss-input.open { border-color: var(--blue); box-shadow: 0 0 0 3px rgba(47, 107, 255, 0.1); }
.ss-input .ph { color: #b3bdcc; }
.ss-clear { position: absolute; right: 10px; color: #a7b2c4; display: inline-flex; }
.ss-menu {
  position: absolute; left: 0; right: 0; top: 44px; background: #fff; border-radius: 8px; padding: 6px;
  box-shadow: 0 12px 34px rgba(40, 62, 130, 0.16); border: 1px solid #eef2fa; z-index: 30;
}
.ss-item { display: block; width: 100%; text-align: left; padding: 9px 12px; border-radius: 6px; font-size: 13.5px; color: #3c4d64; }
.ss-item:hover { background: #f5f8ff; color: var(--blue); }
.ss-item.active { color: var(--blue); font-weight: 600; background: #eef4ff; }
.ss-empty { padding: 12px; font-size: 12.5px; color: #98a4b7; }
.group-sel { width: 240px; }

.cover-area { display: flex; gap: 16px; align-items: flex-start; }
.cover-preview { width: 248px; height: 140px; border-radius: 8px; overflow: hidden; flex: none; box-shadow: 0 4px 14px rgba(70, 96, 160, 0.1); background: #eef4ff; }
.cover-preview img { width: 100%; height: 100%; object-fit: cover; }
.cover-btns { display: flex; flex-direction: column; gap: 9px; }
.cover-btn {
  width: 88px; height: 32px; border-radius: 6px; border: 1px solid #e4eaf3; background: #fff;
  font-size: 12.5px; color: #46566e; transition: all 0.15s;
}
.cover-btn:hover { border-color: var(--blue-line); color: var(--blue); background: #f8fbff; }
.cover-btn.disabled { opacity: 0.5; cursor: not-allowed; }
.cover-btn.disabled:hover { border-color: #e4eaf3; color: #46566e; background: #fff; }
.cover-tabs { display: flex; gap: 6px; margin-bottom: 12px; }
.cover-tab { height: 30px; padding: 0 12px; border-radius: 8px; border: 1px solid #e4eaf3; background: #fff; font-size: 12.5px; color: #55657c; cursor: pointer; }
.cover-tab.active { background: #edf3ff; border-color: #bcd3ff; color: var(--blue); font-weight: 600; }
.mat-state { padding: 34px 0; text-align: center; font-size: 12.5px; color: #93a0b4; }
.mat-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; max-height: 360px; overflow-y: auto; padding: 2px; }
.mat-opt { text-align: left; border: 2px solid transparent; border-radius: 11px; background: #f7faff; padding: 8px; cursor: pointer; transition: all 0.15s; }
.mat-opt:hover { border-color: #bcd3ff; }
.mat-opt.active { border-color: var(--blue); }
.mat-opt.disabled { opacity: 0.55; cursor: not-allowed; }
.mat-opt.disabled:hover { border-color: transparent; }
.mat-preview { height: 92px; border-radius: 8px; background: #eaf1ff; color: #5b7fd6; display: flex; align-items: center; justify-content: center; font-size: 12px; overflow: hidden; }
.mat-preview img { width: 100%; height: 100%; object-fit: cover; }
.mat-name { margin-top: 6px; font-size: 12.5px; font-weight: 600; color: #2b3b53; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.mat-meta { margin-top: 2px; font-size: 11px; color: #8b99ad; }
.cover-hint { font-size: 12px; color: #7e8da3; margin: -10px 0 18px 120px; }
.bg-ta { flex: 1; background: #fbfcff; min-height: 82px; }

.te-divider { height: 1px; background: #f0f3f9; margin: 20px 0 20px; }
.setting-grid { flex: 1; display: grid; grid-template-columns: 112px 112px 1fr; gap: 12px; }
.mini-field { display: flex; flex-direction: column; gap: 5px; }
.mini-field span { font-size: 12px; color: #8c99ad; }
.mini-field .ipt { height: 34px; }

.scope-area { flex: 1; min-width: 0; }
.scope-auto { display: inline-flex; align-items: center; gap: 6px; font-size: 12.5px; color: #586880; cursor: pointer; margin-bottom: 10px; }
.scope-tools { display: flex; align-items: center; gap: 10px; margin-bottom: 12px; }
.scope-kw { flex: 1; max-width: 240px; height: 34px; background: #f8fafe; }
.scope-tools .btn { height: 34px; border-radius: 6px; font-size: 13px; }
.scope-table { border-radius: 8px; overflow: hidden; background: #fafbfe; border: 1px solid #f0f3f9; }
.st-tr { display: grid; grid-template-columns: 42px 1.5fr 0.6fr 1.3fr 0.5fr; align-items: center; padding: 0 8px; min-height: 44px; font-size: 12.5px; color: #5c6c83; border-bottom: 1px solid #f1f4fa; }
.st-tr:last-child { border-bottom: none; }
.st-th { background: #f4f7fc; color: #7e8da3; font-size: 12px; min-height: 38px; }
.st-c { display: flex; justify-content: center; }
.st-name { color: #30425a; font-weight: 500; }
.st-time { color: #7f8da2; }
.st-empty { padding: 22px 0; text-align: center; color: #a1adbf; font-size: 12.5px; }
.scope-area :deep(.pagination) { padding-top: 10px; }

.cbx-btn { padding: 2px; display: inline-flex; }
.cbx { width: 14px; height: 14px; border-radius: 3px; border: 1px solid #cfd8e6; background: #fff; display: inline-flex; align-items: center; justify-content: center; color: #fff; flex: none; }
.cbx.on { background: var(--blue); border-color: var(--blue); }

.evaluation-row { margin-top: 8px; align-items: center; }
.eval-line { display: flex; align-items: center; gap: 10px; }
.eval-text { font-size: 13px; color: #4c5c73; }
.switch { width: 38px; height: 20px; border-radius: 999px; background: #d5dce8; position: relative; transition: background 0.18s; flex: none; }
.switch i { position: absolute; top: 2px; left: 2px; width: 16px; height: 16px; border-radius: 50%; background: #fff; box-shadow: 0 2px 5px rgba(30, 50, 90, 0.2); transition: transform 0.18s; }
.switch.on { background: var(--blue); }
.switch.on i { transform: translateX(18px); }

.cover-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; padding-top: 4px; }
.cover-opt { position: relative; border: 2px solid transparent; border-radius: 12px; overflow: hidden; background: #f6f9ff; padding: 0 0 10px; text-align: center; transition: all 0.15s; }
.cover-opt:hover { border-color: #bcd3ff; }
.cover-opt.active { border-color: var(--blue); box-shadow: 0 6px 18px rgba(47, 107, 255, 0.18); }
.cover-opt :deep(.cover-art) { aspect-ratio: 400 / 225; }
.opt-label { display: block; margin-top: 8px; font-size: 12.5px; color: #44546c; }
.opt-check { position: absolute; right: 8px; top: 8px; width: 20px; height: 20px; border-radius: 50%; background: var(--blue); color: #fff; display: flex; align-items: center; justify-content: center; }
.cover-modal-tip { font-size: 11.5px; color: #98a4b7; margin-top: 14px; }
.user-list { display: flex; flex-direction: column; gap: 4px; max-height: 380px; overflow-y: auto; }
.user-row { display: flex; align-items: center; gap: 10px; padding: 10px 10px; border-radius: 9px; cursor: pointer; }
.user-row:hover { background: #f7faff; }
.user-main { flex: 1; }
.user-name { font-size: 13.5px; color: #2c3c53; font-weight: 500; }
.user-sub { font-size: 11.5px; color: #95a1b4; margin-top: 1px; }
.user-foot { display: flex; justify-content: flex-end; gap: 10px; margin-top: 14px; }
.user-foot .pill-btn { height: 34px; min-width: 92px; font-size: 13.5px; }
</style>
