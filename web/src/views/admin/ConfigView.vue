<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { Check, Plus } from 'lucide-vue-next'
import Modal from '@/components/Modal.vue'
import { api } from '@/api'
import type { OrgDepartment, OrgUserItem, RolePermissionItem, ScoringRules } from '@/api/types'
import { toast, confirmDialog } from '@/composables/feedback'

const route = useRoute()
const router = useRouter()

type TabKey = 'org' | 'roles' | 'scoring'
const tabs: { key: TabKey; label: string }[] = [
  { key: 'org', label: '组织与成员' },
  { key: 'roles', label: '角色与权限' },
  { key: 'scoring', label: '评分规则' },
]
const initialTab = (): TabKey => {
  const q = String(route.query.tab || '')
  return q === 'roles' || q === 'scoring' ? q : 'org'
}
const tab = ref<TabKey>(initialTab())
watch(tab, (v) => router.replace({ path: route.path, query: v === 'org' ? {} : { tab: v } }))

/* ---------------- 组织与成员 ---------------- */
const loading = ref(true)
const users = ref<OrgUserItem[]>([])
const departments = ref<OrgDepartment[]>([])
const selectedDept = ref('')
const deptModal = ref(false)
const deptForm = reactive({ org: '', team: '' })

const roleLabelOf = (u: OrgUserItem) => {
  if (u.roleLabel) return u.roleLabel
  if (u.role === 'admin') return '教学管理员'
  if (u.role === 'teacher') return '培训师'
  return '学员'
}
const displayList = computed(() =>
  users.value.filter((u) => u.role !== 'org' && u.username).filter((u) => {
    if (!selectedDept.value) return true
    const dept = u.department || ''
    if (selectedDept.value.includes(' / ')) return dept === selectedDept.value
    return dept.startsWith(selectedDept.value)
  })
)
const deptTitle = computed(() => {
  if (!selectedDept.value) return '全部成员'
  return selectedDept.value.replace(' / ', ' · ')
})
const maskPhone = (p?: string) => {
  const raw = (p || '').replace(/\s/g, '')
  if (raw.length < 7) return raw || '—'
  return `${raw.slice(0, 3)}****${raw.slice(-4)}`
}
const initialOf = (u: OrgUserItem) => (u.name || u.username || '?').slice(0, 1).toUpperCase()
const avatarTone = (u: OrgUserItem, index: number) => {
  return u.role === 'admin' ? 'dark' : 'blue'
}

const creating = ref(false)
const editOpen = ref(false)
const editingUser = ref<OrgUserItem | null>(null)
const savingUser = ref(false)
const userForm = reactive({
  name: '',
  username: '',
  password: '123456',
  role: 'student',
  department: '',
  phone: '',
})

function openCreate() {
  editingUser.value = null
  Object.assign(userForm, {
    name: '',
    username: '',
    password: '123456',
    role: 'student',
    department: selectedDept.value || '金融事业部 / 理财团队',
    phone: '',
  })
  editOpen.value = true
}
function openEdit(u: OrgUserItem) {
  editingUser.value = u
  Object.assign(userForm, {
    name: u.name || '',
    username: u.username || '',
    password: '123456',
    role: u.role || 'student',
    department: u.department || '',
    phone: u.phone || '',
  })
  editOpen.value = true
}
async function saveUser() {
  if (savingUser.value) return
  if (!userForm.name.trim() || !userForm.username.trim()) {
    toast('请填写姓名与账号', 'info')
    return
  }
  if (!editingUser.value && userForm.password.length < 6) {
    toast('初始密码至少 6 位', 'info')
    return
  }
  savingUser.value = true
  try {
    if (editingUser.value) {
      await api.updateUser(editingUser.value.id, {
        name: userForm.name.trim(),
        username: userForm.username.trim(),
        role: userForm.role,
        department: userForm.department.trim(),
        phone: userForm.phone.trim(),
      })
      toast('成员信息已保存', 'success')
    } else {
      await api.createUser({
        name: userForm.name.trim(),
        username: userForm.username.trim(),
        password: userForm.password,
        role: userForm.role,
        department: userForm.department.trim(),
        phone: userForm.phone.trim(),
      })
      toast('成员已创建', 'success')
    }
    editOpen.value = false
    await loadUsers()
    await loadDepartments()
  } catch (e: any) {
    toast(e?.message || '保存失败', 'error')
  } finally {
    savingUser.value = false
  }
}
async function toggleUser(u: OrgUserItem) {
  try {
    await api.toggleUser(u.id)
    toast(u.active ? '账号已停用' : '账号已启用', 'success')
    await loadUsers()
  } catch (e: any) {
    toast(e?.message || '操作失败', 'error')
  }
}
async function resetPwd(u: OrgUserItem) {
  const ok = await confirmDialog({ title: '重置密码', message: `将账号「${u.username}」的密码重置为 123456，是否继续？`, okText: '重置' })
  if (!ok) return
  try {
    await api.resetUserPassword(u.id, '123456')
    toast('已重置为 123456', 'success')
  } catch (e: any) {
    toast(e?.message || '重置失败', 'error')
  }
}
function openDeptModal() {
  deptForm.org = ''
  deptForm.team = ''
  deptModal.value = true
}
async function saveDept() {
  if (!deptForm.org.trim()) {
    toast('请输入部门名称', 'info')
    return
  }
  try {
    await api.addDepartment({ org: deptForm.org.trim(), team: deptForm.team.trim() })
    toast('部门已创建', 'success')
    deptModal.value = false
    await loadDepartments()
  } catch (e: any) {
    toast(e?.message || '创建失败', 'error')
  }
}

async function loadUsers() {
  loading.value = true
  try {
    users.value = await api.listUsers()
  } catch (e: any) {
    toast(e?.message || '加载成员失败', 'error')
  } finally {
    loading.value = false
  }
}
async function loadDepartments() {
  try {
    const res = await api.getDepartments()
    departments.value = res.orgs || []
  } catch (e) {
    /* ignore */
  }
}

/* ---------------- 角色与权限 ---------------- */
const roles = ref<RolePermissionItem[]>([])
const allPermissions = ref<string[]>([])
const permOpen = ref(false)
const permRole = ref<RolePermissionItem | null>(null)
const permDraft = ref<string[]>([])
const savingPerm = ref(false)

function openPerm(r: RolePermissionItem) {
  permRole.value = r
  permDraft.value = [...r.permissions]
  permOpen.value = true
}
function togglePerm(p: string) {
  if (permDraft.value.includes(p)) permDraft.value = permDraft.value.filter((x) => x !== p)
  else permDraft.value.push(p)
}
async function savePerm() {
  if (!permRole.value || savingPerm.value) return
  savingPerm.value = true
  try {
    const map: Record<string, string[]> = {}
    for (const r of roles.value) map[r.key] = r.key === permRole.value.key ? permDraft.value : r.permissions
    await api.saveRolePermissions(map)
    permRole.value.permissions = [...permDraft.value]
    toast('权限已更新', 'success')
    permOpen.value = false
  } catch (e: any) {
    toast(e?.message || '保存失败', 'error')
  } finally {
    savingPerm.value = false
  }
}
async function loadPermissions() {
  try {
    const res = await api.getRolePermissions()
    roles.value = res.roles || []
    allPermissions.value = res.allPermissions || []
  } catch (e) {
    /* ignore */
  }
}

/* ---------------- 评分规则 ---------------- */
const scoring = ref<ScoringRules>({ passScore: 60, requiredTimes: 10, maxDurationMin: 30, autoEvaluate: true, autoBlock: true })
const scoringSaved = ref(false)
let scoringTimer: number | undefined
const durationOptions = [15, 30, 45, 60]

async function loadScoring() {
  try {
    const res = await api.getScoringRules()
    scoring.value = { ...scoring.value, ...res }
  } catch (e) {
    /* ignore */
  }
}
function scheduleSaveScoring() {
  scoringSaved.value = false
  if (scoringTimer) window.clearTimeout(scoringTimer)
  scoringTimer = window.setTimeout(saveScoring, 450)
}
async function saveScoring() {
  try {
    const res = await api.saveScoringRules({ ...scoring.value })
    scoring.value = { ...scoring.value, ...res }
    scoringSaved.value = true
  } catch (e: any) {
    toast(e?.message || '评分规则保存失败', 'error')
  }
}
function stepScore(delta: number) {
  scoring.value.passScore = Math.max(0, Math.min(100, scoring.value.passScore + delta))
  scheduleSaveScoring()
}
function stepTimes(delta: number) {
  scoring.value.requiredTimes = Math.max(1, scoring.value.requiredTimes + delta)
  scheduleSaveScoring()
}

function refreshAll() {
  loadUsers()
  loadDepartments()
  loadPermissions()
  loadScoring()
}

onMounted(() => {
  if (initialTab() !== String(route.query.tab || 'org')) {
    /* 兼容旧链接：基础配置 / 合规与审计已封存，统一回到组织与成员 */
    router.replace({ path: route.path, query: {} })
  }
  refreshAll()
})
</script>

<template>
  <div class="page-pad cfg">
    <div class="page-head">
      <div>
        <h1 class="page-title">配置中心</h1>
        <p class="page-sub">组织、角色与评分规则：谁可以进哪个班、能改什么、多少分算过，都在这里统一定义。</p>
      </div>
    </div>

    <div class="fig-tabs cfg-tabs">
      <button v-for="t in tabs" :key="t.key" class="fig-tab" :class="{ active: tab === t.key }" @click="tab = t.key">
        {{ t.label }}
      </button>
    </div>

    <!-- A15 组织与成员 -->
    <div v-if="tab === 'org'" class="org-layout">
      <aside class="card org-tree">
        <div class="ot-title">组织架构</div>
        <button class="ot-row main" :class="{ active: selectedDept === '' }" @click="selectedDept = ''">
          <span>全部成员</span>
          <em>{{ users.filter((u) => u.username && u.role !== 'org').length }}</em>
        </button>
        <div v-for="org in departments" :key="org.name" class="ot-group">
          <button class="ot-row" :class="{ active: selectedDept === org.name }" @click="selectedDept = org.name">
            <span>{{ org.name }}</span>
            <em>{{ org.count }}</em>
          </button>
          <button
            v-for="team in org.teams"
            :key="org.name + team.name"
            class="ot-row team"
            :class="{ active: selectedDept === `${org.name} / ${team.name}` }"
            @click="selectedDept = `${org.name} / ${team.name}`"
          >
            <span>{{ team.name }}</span>
            <em>{{ team.count }}</em>
          </button>
        </div>
        <button class="ot-add" @click="openDeptModal">＋ 新建部门</button>
      </aside>

      <section class="card members-card">
        <div class="mc-head">
          <h2>{{ deptTitle }} <small>{{ displayList.length }} 人</small></h2>
          <button class="btn btn-primary sm" @click="openCreate">＋ 新建成员</button>
        </div>
        <div class="mc-table-wrap">
          <table class="mc-table">
            <thead>
              <tr>
                <th>姓名</th>
                <th>角色</th>
                <th>部门</th>
                <th>手机号</th>
                <th>状态</th>
                <th>操作</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(u, i) in displayList" :key="u.id">
                <td>
                  <div class="mc-user">
                    <span class="mc-avatar" :class="avatarTone(u, i)">{{ initialOf(u) }}</span>
                    <b>{{ u.name }}</b>
                  </div>
                </td>
                <td>
                  <span class="role-chip" :class="{ admin: u.role !== 'student' }">{{ roleLabelOf(u) }}</span>
                </td>
                <td class="mc-dept">{{ (u.department || '未分配').replace(/ \/ /g, ' · ') }}</td>
                <td class="mc-phone">{{ maskPhone(u.phone) }}</td>
                <td>
                  <span class="state-pill" :class="{ off: !u.active }">{{ u.active ? '启用' : '停用' }}</span>
                </td>
                <td>
                  <div class="mc-ops">
                    <button class="link" @click="openEdit(u)">编辑</button>
                    <button v-if="u.active" class="mc-stop" @click="toggleUser(u)">停用</button>
                    <button v-else class="link" @click="toggleUser(u)">启用</button>
                  </div>
                </td>
              </tr>
              <tr v-if="!displayList.length">
                <td colspan="6">
                  <div class="empty">{{ loading ? '正在加载成员…' : '该部门暂无成员' }}</div>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </div>

    <!-- A16 角色与权限 -->
    <div v-else-if="tab === 'roles'" class="roles-grid">
      <section v-for="r in roles" :key="r.key" class="card role-card">
        <div class="rc-head">
          <h2>{{ r.label }}</h2>
          <span class="rc-count">{{ r.count }} 人</span>
        </div>
        <p class="rc-desc">{{ r.desc }}</p>
        <div class="rc-tags">
          <span v-for="p in r.permissions" :key="p" class="rc-tag">{{ p }}</span>
        </div>
        <div class="rc-line"></div>
        <button class="rc-btn" @click="openPerm(r)">编辑权限</button>
      </section>
    </div>

    <!-- A17 评分规则 -->
    <div v-else class="scoring-layout">
      <section class="card scoring-card">
        <div class="sc-head">
          <h2>评分规则</h2>
          <span>新建任务时的默认值，任务内仍可单独覆盖<span v-if="scoringSaved" class="saved-tip"> · 已保存</span></span>
        </div>

        <div class="sc-two">
          <div class="sc-field">
            <label>默认通关分</label>
            <div class="stepper">
              <button type="button" @click="stepScore(-5)">−</button>
              <input v-model.number="scoring.passScore" type="number" min="0" max="100" @change="scheduleSaveScoring" />
              <button type="button" @click="stepScore(5)">＋</button>
            </div>
            <small>单次评分达到该分数即视为通过</small>
          </div>
          <div class="sc-field">
            <label>默认练习次数</label>
            <div class="stepper">
              <button type="button" @click="stepTimes(-1)">−</button>
              <input v-model.number="scoring.requiredTimes" type="number" min="1" @change="scheduleSaveScoring" />
              <button type="button" @click="stepTimes(1)">＋</button>
            </div>
            <small>达到该次数后标记「已通过」，仍可继续练习</small>
          </div>
        </div>

        <div class="sc-select-field">
          <label>单次会话时长上限</label>
          <select v-model.number="scoring.maxDurationMin" @change="scheduleSaveScoring">
            <option v-for="m in durationOptions" :key="m" :value="m">{{ m }} 分钟{{ m === 30 ? '（推荐）' : '' }}</option>
          </select>
        </div>

        <div class="sc-switch-row">
          <div>
            <b>挂断后自动评分</b>
            <small>挂断后立即生成评价并累计练习次数</small>
          </div>
          <button class="switch" :class="{ on: scoring.autoEvaluate }" @click="scoring.autoEvaluate = !scoring.autoEvaluate; scheduleSaveScoring()">
            <i></i>
          </button>
        </div>
        <div class="sc-switch-row">
          <div>
            <b>合规命中自动拦截</b>
            <small>学员输入命中红线词时拦截并记录</small>
          </div>
          <button class="switch" :class="{ on: scoring.autoBlock }" @click="scoring.autoBlock = !scoring.autoBlock; scheduleSaveScoring()">
            <i></i>
          </button>
        </div>
      </section>

      <aside class="card score-tip">
        <h2>分值怎么算？</h2>
        <p>总分 100 分，按剧本的五个能力维度拆分：开场破冰 20、需求挖掘 20、方案讲解 25、异议处理 20、合规表达 15。命中合规红线会直接扣减「合规表达」维度得分。</p>
      </aside>
    </div>

    <!-- 新建/编辑成员 -->
    <Modal v-model="editOpen" :title="editingUser ? '编辑成员' : '新建成员'" width="520px" :padding="'4px 26px 22px'">
      <div class="m-form">
        <div class="m-two">
          <label class="m-field">
            <span class="req">姓名</span>
            <input v-model="userForm.name" class="ipt" placeholder="请输入姓名" />
          </label>
          <label class="m-field">
            <span class="req">账号</span>
            <input v-model="userForm.username" class="ipt" placeholder="登录账号，如 wangwu" />
          </label>
        </div>
        <div class="m-two">
          <label class="m-field">
            <span class="req">角色</span>
            <select v-model="userForm.role" class="ipt">
              <option value="student">学员</option>
              <option value="teacher">培训师</option>
              <option value="admin">教学管理员</option>
            </select>
          </label>
          <label class="m-field">
            <span>手机号</span>
            <input v-model="userForm.phone" class="ipt" placeholder="请输入手机号" />
          </label>
        </div>
        <label class="m-field">
          <span>部门</span>
          <input v-model="userForm.department" class="ipt" placeholder="如：金融事业部 / 理财团队" />
        </label>
        <label v-if="!editingUser" class="m-field">
          <span>初始密码</span>
          <input v-model="userForm.password" class="ipt" placeholder="默认 123456" />
        </label>
        <button v-if="editingUser && editingUser.role === 'student'" type="button" class="link" style="align-self: flex-start" @click="resetPwd(editingUser!)">
          重置登录密码为 123456
        </button>
      </div>
      <template #footer>
        <button class="pill-btn white" @click="editOpen = false">取消</button>
        <button class="pill-btn" :disabled="savingUser" @click="saveUser">{{ savingUser ? '保存中…' : '保存' }}</button>
      </template>
    </Modal>

    <!-- 新建部门 -->
    <Modal v-model="deptModal" title="新建部门" width="420px" :padding="'4px 26px 22px'">
      <div class="m-form">
        <label class="m-field">
          <span class="req">部门 / 事业部</span>
          <input v-model="deptForm.org" class="ipt" placeholder="如：金融事业部" />
        </label>
        <label class="m-field">
          <span>下属团队（选填）</span>
          <input v-model="deptForm.team" class="ipt" placeholder="如：理财团队" />
        </label>
      </div>
      <template #footer>
        <button class="pill-btn white" @click="deptModal = false">取消</button>
        <button class="pill-btn" @click="saveDept">创建</button>
      </template>
    </Modal>

    <!-- 编辑权限 -->
    <Modal v-model="permOpen" :title="`编辑权限 · ${permRole?.label || ''}`" width="460px" :padding="'4px 26px 22px'">
      <div class="perm-list">
        <button
          v-for="p in allPermissions"
          :key="p"
          class="perm-item"
          :class="{ on: permDraft.includes(p) }"
          @click="togglePerm(p)"
        >
          <span class="perm-box"><Check v-if="permDraft.includes(p)" :size="12" :stroke-width="3" /></span>
          <span>{{ p }}</span>
        </button>
      </div>
      <template #footer>
        <button class="pill-btn white" @click="permOpen = false">取消</button>
        <button class="pill-btn" :disabled="savingPerm" @click="savePerm">{{ savingPerm ? '保存中…' : '保存权限' }}</button>
      </template>
    </Modal>
  </div>
</template>

<style scoped>
.cfg { display: flex; flex-direction: column; }
.cfg-tabs { margin-bottom: 18px; align-self: flex-start; }

/* A15 */
.org-layout { display: grid; grid-template-columns: 208px minmax(0, 1fr); gap: 18px; align-items: start; }
.org-tree { padding: 16px 12px 14px; }
.ot-title { font-size: 12px; color: #9b978d; padding: 2px 12px 10px; }
.ot-row {
  width: 100%;
  min-height: 34px;
  padding: 0 12px;
  border-radius: 9px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 13px;
  color: #2b2f36;
  text-align: left;
}
.ot-row span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ot-row em { font-style: normal; font-size: 11.5px; color: #9b978d; flex: none; }
.ot-row:hover { background: #f9f7f2; }
.ot-row.active { background: #e9efff; color: #1657e9; font-weight: 700; }
.ot-row.active em { color: #1657e9; }
.ot-row.team { padding-left: 28px; font-size: 12.5px; color: #77736a; }
.ot-group { margin-top: 2px; }
.ot-add { margin-top: 10px; padding: 8px 12px; font-size: 12px; font-weight: 700; color: #1657e9; }
.ot-add:hover { color: #0f42bc; }

.members-card { padding: 16px 22px 8px; overflow: hidden; }
.mc-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 10px; }
.mc-head h2 { font-size: 14.5px; font-weight: 700; color: #16181c; display: flex; align-items: baseline; gap: 8px; }
.mc-head h2 small { font-size: 11.5px; font-weight: 500; color: #9b978d; }
.btn.sm { height: 34px; padding: 0 14px; font-size: 12.5px; border-radius: 9px; }
.mc-table-wrap { overflow-x: auto; }
.mc-table { width: 100%; border-collapse: collapse; min-width: 760px; }
.mc-table th { text-align: left; padding: 10px 10px; font-size: 11.5px; font-weight: 500; color: #9b978d; border-bottom: 1px solid #eae5d9; white-space: nowrap; }
.mc-table td { padding: 13px 10px; border-bottom: 1px solid #eae5d9; font-size: 12.5px; color: #2b2f36; vertical-align: middle; }
.mc-table tbody tr:last-child td { border-bottom: 1px solid #eae5d9; }
.mc-user { display: flex; align-items: center; gap: 10px; }
.mc-avatar { width: 32px; height: 32px; border-radius: 50%; display: inline-flex; align-items: center; justify-content: center; font-size: 12.5px; font-weight: 700; flex: none; background: #e9efff; color: #1657e9; }
.mc-avatar.dark { background: #16181c; color: #f4f1ea; }
.mc-avatar.green { background: #e1f2ed; color: #0e8a76; }
.mc-avatar.amber { background: #faefd9; color: #b97413; }
.mc-user b { font-size: 13px; font-weight: 700; color: #16181c; }
.role-chip { display: inline-flex; padding: 3px 10px; border-radius: 11px; font-size: 11px; font-weight: 500; background: transparent; color: #2b2f36; white-space: nowrap; }
.role-chip.admin { background: #16181c; color: #f4f1ea; font-weight: 700; }
.mc-stop { font-size: 12.5px; color: #2b2f36; font-weight: 400; background: transparent; padding: 0; }
.mc-stop:hover { color: #c0392b; }
.mc-dept { color: #77736a; white-space: nowrap; }
.mc-phone { color: #77736a; white-space: nowrap; }
.state-pill { display: inline-flex; padding: 3px 11px; border-radius: 11px; font-size: 11px; font-weight: 700; background: #e1f2ed; color: #0e8a76; }
.state-pill.off { background: #efeae0; color: #9b978d; }
.mc-ops { display: flex; align-items: center; gap: 10px; white-space: nowrap; }
.mc-ops .link { font-size: 12.5px; }

/* A16 */
.roles-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 18px; align-items: start; }
.role-card { padding: 22px 22px 18px; display: flex; flex-direction: column; min-height: 200px; }
.rc-head { display: flex; align-items: center; justify-content: space-between; gap: 10px; }
.rc-head h2 { font-size: 16px; font-weight: 700; color: #16181c; }
.rc-count { padding: 3px 10px; border-radius: 11px; background: #eae5d9; color: #77736a; font-size: 11px; font-weight: 700; }
.rc-desc { margin-top: 6px; font-size: 12px; color: #77736a; }
.rc-tags { margin-top: 16px; display: flex; flex-wrap: wrap; gap: 6px; }
.rc-tag { padding: 4px 10px; border-radius: 11px; background: #eae5d9; color: #2b2f36; font-size: 11.5px; font-weight: 600; }
.rc-line { margin: 20px 0 14px; height: 1px; background: #eae5d9; }
.rc-btn { height: 38px; border-radius: 10px; background: #eae5d9; color: #2b2f36; font-size: 13px; font-weight: 700; }
.rc-btn:hover { background: #e0d9c9; }

/* A17 */
.scoring-layout { display: grid; grid-template-columns: minmax(0, 1fr) 300px; gap: 18px; align-items: start; }
.scoring-card { padding: 22px 24px 18px; }
.sc-head { display: flex; align-items: baseline; gap: 12px; padding-bottom: 16px; border-bottom: 1px solid #eae5d9; }
.sc-head h2 { font-size: 15px; font-weight: 700; color: #16181c; flex: none; }
.sc-head span { font-size: 11.5px; color: #9b978d; }
.saved-tip { color: #0e8a76; font-weight: 600; }
.sc-two { display: grid; grid-template-columns: 1fr 1fr; gap: 28px; padding: 20px 0 6px; }
.sc-field { display: flex; flex-direction: column; gap: 8px; }
.sc-field label, .sc-select-field label { font-size: 12px; font-weight: 700; color: #16181c; }
.sc-field small { font-size: 11px; color: #9b978d; }
.stepper {
  width: 152px;
  height: 42px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  border: 1px solid #d3ccba;
  border-radius: 10px;
  background: #f9f7f2;
  padding: 0 4px;
}
.stepper button { width: 32px; height: 32px; border-radius: 8px; color: #77736a; font-size: 17px; display: inline-flex; align-items: center; justify-content: center; }
.stepper button:hover { background: #efeae0; color: #16181c; }
.stepper input { width: 64px; border: none; outline: none; background: transparent; text-align: center; font-size: 15px; font-weight: 700; color: #16181c; -moz-appearance: textfield; }
.stepper input::-webkit-outer-spin-button, .stepper input::-webkit-inner-spin-button { -webkit-appearance: none; margin: 0; }
.sc-select-field { display: flex; flex-direction: column; gap: 8px; padding: 16px 0 18px; border-top: 1px solid #eae5d9; }
.sc-select-field select {
  height: 42px; padding: 0 12px; border-radius: 10px; border: 1px solid #d3ccba; background: #f9f7f2;
  font-size: 13px; color: #16181c; outline: none; max-width: 100%;
}
.sc-switch-row { display: flex; align-items: center; justify-content: space-between; gap: 16px; padding: 14px 0; border-top: 1px solid #eae5d9; }
.sc-switch-row b { display: block; font-size: 12.5px; font-weight: 700; color: #16181c; }
.sc-switch-row small { display: block; margin-top: 3px; font-size: 11px; color: #9b978d; }
.switch { width: 38px; height: 22px; border-radius: 11px; background: #d8d1c2; position: relative; flex: none; transition: background 0.15s; }
.switch i { position: absolute; left: 3px; top: 3px; width: 16px; height: 16px; border-radius: 50%; background: #fff; transition: transform 0.15s; }
.switch.on { background: #1657e9; }
.switch.on i { transform: translateX(16px); }
.score-tip { padding: 20px 22px; }
.score-tip h2 { font-size: 14px; font-weight: 700; color: #16181c; margin-bottom: 12px; }
.score-tip p { font-size: 12px; line-height: 1.9; color: #77736a; }

/* 弹层表单 */
.m-form { display: flex; flex-direction: column; gap: 14px; }
.m-two { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.m-field { display: flex; flex-direction: column; gap: 6px; }
.m-field > span { font-size: 12px; font-weight: 600; color: #2b2f36; }
.perm-list { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
.perm-item { display: flex; align-items: center; gap: 8px; height: 38px; padding: 0 12px; border: 1px solid #eae5d9; border-radius: 9px; font-size: 12.5px; color: #2b2f36; text-align: left; }
.perm-item:hover { border-color: #d3ccba; }
.perm-item.on { border-color: #1657e9; background: #f4f7ff; color: #1657e9; font-weight: 600; }
.perm-box { width: 15px; height: 15px; border-radius: 4px; border: 1px solid #c9c2b3; display: inline-flex; align-items: center; justify-content: center; color: #fff; flex: none; }
.perm-item.on .perm-box { background: #1657e9; border-color: #1657e9; }

@media (max-width: 1100px) {
  .roles-grid { grid-template-columns: 1fr; }
  .scoring-layout { grid-template-columns: 1fr; }
}
@media (max-width: 860px) {
  .org-layout { grid-template-columns: 1fr; }
  .sc-two { grid-template-columns: 1fr; gap: 18px; }
}
</style>
