<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { Activity, AlertCircle, CheckCircle2, Cpu, Play, RefreshCw, ShieldCheck, Users, Volume2 } from 'lucide-vue-next'
import ComplianceView from './ComplianceView.vue'
import { api } from '@/api'
import type { ConfigStatus, GroupInfo, OrgUserItem } from '@/api/types'
import { toast } from '@/composables/feedback'
import { useQueryRef } from '@/composables/useQuerySync'

const tab = useQueryRef<'basic' | 'compliance' | 'org'>('tab', ['basic', 'compliance', 'org'], 'basic')

/* 基础配置 */
const loading = ref(true)
const status = ref<ConfigStatus | null>(null)
const testingAi = ref(false)
const aiTest = ref<{ ok: boolean; text: string } | null>(null)
const voices = ref<{ id: string; label: string; gender: string; default: boolean }[]>([])
const playingVoice = ref('')
const ttsMsg = ref('')
let audioEl: HTMLAudioElement | null = null

async function loadStatus() {
  loading.value = true
  try {
    status.value = await api.getConfigStatus()
  } catch (e: any) {
    toast(e.message || '加载配置状态失败', 'error')
  } finally {
    loading.value = false
  }
}
async function loadVoices() {
  try {
    voices.value = await api.listTtsVoices()
  } catch (e) {
    voices.value = []
  }
}
async function testAi() {
  if (testingAi.value) return
  testingAi.value = true
  aiTest.value = null
  try {
    const res = await api.testAi()
    aiTest.value = res.ok
      ? { ok: true, text: `连通正常${res.latencyMs ? ` · ${res.latencyMs}ms` : ''}${res.reply ? ` · 回复：${res.reply}` : ''}` }
      : { ok: false, text: res.error || '连通失败' }
  } catch (e: any) {
    aiTest.value = { ok: false, text: e.message || '连通测试失败' }
  } finally {
    testingAi.value = false
  }
}
async function playVoice(v: { id: string; label: string; gender: string }) {
  if (playingVoice.value) return
  playingVoice.value = v.id
  ttsMsg.value = ''
  try {
    const blob = await api.synthesizeSpeech('您好，欢迎参加本次智能陪练。', v.gender, v.id)
    if (audioEl) {
      audioEl.pause()
      audioEl = null
    }
    const url = URL.createObjectURL(blob)
    audioEl = new Audio(url)
    audioEl.onended = () => URL.revokeObjectURL(url)
    audioEl.onerror = () => URL.revokeObjectURL(url)
    await audioEl.play()
  } catch (e: any) {
    ttsMsg.value = e.message || '语音试听失败：当前环境语音合成不可用'
  } finally {
    playingVoice.value = ''
  }
}

/* 组织与账号 */
const orgLoading = ref(false)
const users = ref<OrgUserItem[]>([])
const taskGroups = ref<GroupInfo[]>([])
const scriptGroups = ref<GroupInfo[]>([])
const orgKeyword = ref('')
const filteredUsers = computed(() => {
  const kw = orgKeyword.value.trim().toLowerCase()
  if (!kw) return users.value
  return users.value.filter((u) => `${u.name} ${u.username} ${u.group} ${u.role}`.toLowerCase().includes(kw))
})
const roleCounts = computed(() => {
  const map: Record<string, number> = {}
  for (const u of users.value) map[u.role] = (map[u.role] || 0) + 1
  return map
})
const ROLE_LABEL: Record<string, string> = { teacher: '教师', admin: '管理员', student: '学员' }

async function loadOrg() {
  orgLoading.value = true
  try {
    const [u, tg, sg] = await Promise.all([
      api.listUsers(),
      api.listGroups('task').catch(() => []),
      api.listGroups('script').catch(() => []),
    ])
    users.value = u
    taskGroups.value = tg
    scriptGroups.value = sg
  } catch (e: any) {
    toast(e.message || '加载组织账号失败', 'error')
  } finally {
    orgLoading.value = false
  }
}

onMounted(async () => {
  await Promise.all([loadStatus(), loadVoices()])
  void loadOrg()
})
</script>

<template>
  <div class="page-pad cfg">
    <div class="page-head">
      <div>
        <h1 class="page-title">配置中心</h1>
        <p class="page-sub">基础配置（模型 / 音色 / 限流）· 合规与审计 · 组织与账号</p>
      </div>
      <button v-if="tab === 'basic'" class="btn btn-soft" :disabled="loading" @click="loadStatus"><RefreshCw :size="14" /> 刷新</button>
    </div>

    <div class="seg-tabs cfg-tabs">
      <button class="seg" :class="{ active: tab === 'basic' }" @click="tab = 'basic'">基础配置</button>
      <button class="seg" :class="{ active: tab === 'compliance' }" @click="tab = 'compliance'">合规与审计</button>
      <button class="seg" :class="{ active: tab === 'org' }" @click="tab = 'org'">组织与账号</button>
    </div>

    <!-- 基础配置 -->
    <template v-if="tab === 'basic'">
      <div v-if="loading && !status" class="cfg-state">正在加载配置状态…</div>
      <div v-else-if="status" class="cfg-grid">
        <section class="card cfg-card">
          <div class="cfg-card-head">
            <span class="cfg-ico blue"><Cpu :size="18" /></span>
            <div>
              <h3>AI 模型状态</h3>
              <p>大模型对话与评价使用的基础模型配置</p>
            </div>
            <span class="tag" :class="status.ai.enabled ? 'green' : 'orange'">{{ status.ai.enabled ? '已启用' : '演示引擎' }}</span>
          </div>
          <div class="cfg-rows">
            <div class="cfg-row"><span>服务提供方</span><b>{{ status.ai.provider }}</b></div>
            <div class="cfg-row"><span>模型</span><b>{{ status.ai.model }}</b></div>
            <div class="cfg-row"><span>接口地址</span><b class="mono">{{ status.ai.baseUrl || '—' }}</b></div>
            <div class="cfg-row"><span>请求超时</span><b>{{ status.ai.timeoutSec }} 秒</b></div>
          </div>
          <div class="cfg-test-row">
            <button class="btn btn-primary btn-sm" :disabled="testingAi" @click="testAi">
              <Activity :size="14" /> {{ testingAi ? '测试中…' : '连通测试' }}
            </button>
            <span v-if="aiTest" class="cfg-test-res" :class="aiTest.ok ? 'ok' : 'fail'">
              <CheckCircle2 v-if="aiTest.ok" :size="14" />
              <AlertCircle v-else :size="14" />
              {{ aiTest.text }}
            </span>
          </div>
        </section>

        <section class="card cfg-card">
          <div class="cfg-card-head">
            <span class="cfg-ico purple"><Volume2 :size="18" /></span>
            <div>
              <h3>语音音色</h3>
              <p>AI 客户语音播报使用的音色（可试听）</p>
            </div>
            <span class="tag" :class="status.tts.enabled ? 'green' : 'orange'">{{ status.tts.enabled ? '已启用' : '未启用' }}</span>
          </div>
          <div class="voice-list">
            <div v-for="v in voices" :key="v.id" class="voice-item">
              <div class="voice-main">
                <b>{{ v.label }}</b>
                <span>{{ v.gender === 'male' ? '男声' : '女声' }} · {{ v.id }}</span>
                <span v-if="v.default" class="tag blue">默认</span>
              </div>
              <button class="btn btn-soft btn-sm" :disabled="playingVoice === v.id" @click="playVoice(v)">
                <Play :size="13" /> {{ playingVoice === v.id ? '合成中…' : '试听' }}
              </button>
            </div>
            <div v-if="!voices.length" class="cfg-empty">暂无可选音色</div>
          </div>
          <div v-if="ttsMsg" class="cfg-warn"><AlertCircle :size="13" /> {{ ttsMsg }}</div>
          <div class="cfg-hint">默认女声：{{ status.tts.femaleVoice }} · 默认男声：{{ status.tts.maleVoice }}</div>
        </section>

        <section class="card cfg-card">
          <div class="cfg-card-head">
            <span class="cfg-ico green"><ShieldCheck :size="18" /></span>
            <div>
              <h3>限流与安全</h3>
              <p>接口限流、文件上传上限与合规词库规模</p>
            </div>
          </div>
          <div class="cfg-rows">
            <div class="cfg-row"><span>接口限流</span><b>{{ status.limits.rateLimitPerMin }} 次 / 分钟</b></div>
            <div class="cfg-row"><span>登录限流</span><b>{{ status.limits.loginRateLimitPerMin }} 次 / 分钟</b></div>
            <div class="cfg-row"><span>图片上传上限</span><b>{{ status.limits.maxImageSizeMb }} MB</b></div>
            <div class="cfg-row"><span>文档上传上限</span><b>{{ status.limits.maxDocSizeMb }} MB</b></div>
            <div class="cfg-row"><span>合规词库</span><b>{{ status.compliance.wordCount }} 个红线词</b></div>
            <div class="cfg-row"><span>任务总数</span><b>{{ status.taskCount }} 个</b></div>
          </div>
        </section>

        <section class="card cfg-card">
          <div class="cfg-card-head">
            <span class="cfg-ico orange"><AlertCircle :size="18" /></span>
            <div>
              <h3>配置说明</h3>
              <p>当前配置中心为只读视图，在线编辑规划中</p>
            </div>
          </div>
          <p class="cfg-note">{{ status.hint }}</p>
          <div class="cfg-tags">
            <span class="tag gray">在线编辑配置 · 规划中</span>
            <span class="tag gray">多租户配置 · 规划中</span>
          </div>
        </section>
      </div>
    </template>

    <!-- 合规与审计（复用现有页面） -->
    <ComplianceView v-else-if="tab === 'compliance'" class="cfg-embed" />

    <!-- 组织与账号 -->
    <template v-else>
      <div class="org-summary">
        <div class="card org-stat"><b>{{ users.length }}</b><span>账号总数</span></div>
        <div class="card org-stat"><b>{{ roleCounts.student || 0 }}</b><span>学员</span></div>
        <div class="card org-stat"><b>{{ (roleCounts.teacher || 0) + (roleCounts.admin || 0) }}</b><span>教师 / 管理员</span></div>
        <div class="card org-stat"><b>{{ taskGroups.length }}</b><span>任务分组</span></div>
      </div>

      <div class="org-groups">
        <div class="org-group-row">
          <span class="org-group-label">任务分组</span>
          <div class="org-group-chips">
            <span v-for="g in taskGroups" :key="g.name" class="tag gray">{{ g.name }} · {{ g.count }}</span>
            <span v-if="!taskGroups.length" class="org-muted">暂无分组</span>
          </div>
        </div>
        <div class="org-group-row">
          <span class="org-group-label">剧本分组</span>
          <div class="org-group-chips">
            <span v-for="g in scriptGroups" :key="g.name" class="tag gray">{{ g.name }} · {{ g.count }}</span>
            <span v-if="!scriptGroups.length" class="org-muted">暂无分组</span>
          </div>
        </div>
      </div>

      <div class="card org-card">
        <div class="org-toolbar">
          <div class="org-title"><Users :size="16" /> 账号列表（只读）</div>
          <input v-model="orgKeyword" class="ipt org-search" placeholder="搜索姓名 / 账号 / 分组 / 角色" />
        </div>
        <div v-if="orgLoading" class="cfg-state">正在加载账号…</div>
        <div v-else class="table-wrap">
          <table class="table">
            <thead>
              <tr>
                <th>姓名</th>
                <th>账号</th>
                <th>角色</th>
                <th>类型</th>
                <th>分组</th>
                <th>加入时间</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="u in filteredUsers" :key="u.id">
                <td><b>{{ u.name }}</b></td>
                <td>{{ u.username || '—' }}</td>
                <td><span class="tag" :class="u.role === 'student' ? 'blue' : 'green'">{{ ROLE_LABEL[u.role] || u.role }}</span></td>
                <td>{{ u.type }}</td>
                <td>{{ u.group }}</td>
                <td class="muted">{{ (u.joinedAt || '').slice(0, 10) }}</td>
              </tr>
              <tr v-if="!filteredUsers.length">
                <td colspan="6" class="cfg-empty">没有匹配的账号</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div class="cfg-hint">组织与账号当前为只读展示；新增/编辑账号与组织架构维护规划中。</div>
      </div>
    </template>
  </div>
</template>

<style scoped>
.cfg { display: flex; flex-direction: column; gap: 14px; }
.page-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 12px; }
.page-title { font-size: 21px; font-weight: 800; color: #1b2a44; margin: 0; }
.page-sub { margin: 5px 0 0; font-size: 12.5px; color: #8b99ad; }
.cfg-tabs { align-self: flex-start; }
.cfg-state { padding: 40px; text-align: center; font-size: 13px; color: #93a0b4; }
.cfg-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
.cfg-card { padding: 16px 17px; display: flex; flex-direction: column; gap: 12px; }
.cfg-card-head { display: flex; align-items: flex-start; gap: 10px; }
.cfg-card-head h3 { margin: 0; font-size: 14.5px; font-weight: 700; color: #1f2d44; }
.cfg-card-head p { margin: 3px 0 0; font-size: 11.5px; color: #8b99ad; }
.cfg-card-head > div { flex: 1; min-width: 0; }
.cfg-ico { width: 36px; height: 36px; border-radius: 10px; display: inline-flex; align-items: center; justify-content: center; flex: none; }
.cfg-ico.blue { background: #edf3ff; color: #3b74f5; }
.cfg-ico.purple { background: #f2efff; color: #7c63f0; }
.cfg-ico.green { background: #e9f9f0; color: #1f9d61; }
.cfg-ico.orange { background: #fff4e6; color: #d98a24; }
.cfg-rows { display: flex; flex-direction: column; gap: 8px; }
.cfg-row { display: flex; align-items: center; justify-content: space-between; gap: 10px; font-size: 12.5px; color: #7b8aa0; padding-bottom: 8px; border-bottom: 1px dashed #f0f3f9; }
.cfg-row:last-child { border-bottom: none; padding-bottom: 0; }
.cfg-row b { color: #2b3b53; font-weight: 600; }
.cfg-row b.mono { font-family: ui-monospace, Consolas, monospace; font-size: 12px; }
.cfg-test-row { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
.btn-sm { height: 32px; padding: 0 12px; font-size: 12.5px; display: inline-flex; align-items: center; gap: 5px; }
.cfg-test-res { display: inline-flex; align-items: center; gap: 4px; font-size: 12px; }
.cfg-test-res.ok { color: #159a5c; }
.cfg-test-res.fail { color: #d0523d; }
.voice-list { display: flex; flex-direction: column; gap: 8px; }
.voice-item { display: flex; align-items: center; justify-content: space-between; gap: 10px; background: #fafcff; border: 1px solid #eef2fa; border-radius: 10px; padding: 9px 11px; }
.voice-main { display: flex; flex-direction: column; gap: 2px; min-width: 0; }
.voice-main b { font-size: 13px; color: #2b3b53; }
.voice-main span { font-size: 11px; color: #8b99ad; }
.voice-main .tag { align-self: flex-start; }
.cfg-empty { font-size: 12.5px; color: #a3aebe; padding: 8px 0; }
.cfg-warn { display: flex; align-items: flex-start; gap: 5px; font-size: 12px; color: #d0523d; background: #fff4f1; border-radius: 8px; padding: 8px 10px; line-height: 1.6; }
.cfg-hint { font-size: 11.5px; color: #98a4b8; line-height: 1.65; }
.cfg-note { margin: 0; font-size: 12.5px; color: #5b6b83; line-height: 1.8; }
.cfg-tags { display: flex; gap: 7px; flex-wrap: wrap; }

.cfg-embed { padding: 0; }
.cfg-embed :deep(.compliance) { padding: 0; }

.org-summary { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; }
.org-stat { padding: 14px 16px; display: flex; flex-direction: column; gap: 4px; }
.org-stat b { font-size: 24px; font-weight: 800; color: #1b2a44; line-height: 1.1; }
.org-stat span { font-size: 12px; color: #8b99ad; }
.org-groups { display: flex; flex-direction: column; gap: 8px; background: #fff; border: 1px solid #eef2f9; border-radius: 12px; padding: 13px 16px; }
.org-group-row { display: flex; align-items: center; gap: 12px; }
.org-group-label { width: 72px; flex: none; font-size: 12.5px; color: #7b8aa0; font-weight: 600; }
.org-group-chips { display: flex; flex-wrap: wrap; gap: 6px; }
.org-muted { font-size: 12px; color: #a3aebe; }
.org-card { padding: 15px 16px; display: flex; flex-direction: column; gap: 11px; }
.org-toolbar { display: flex; align-items: center; justify-content: space-between; gap: 10px; flex-wrap: wrap; }
.org-title { display: flex; align-items: center; gap: 6px; font-size: 14px; font-weight: 700; color: #1f2d44; }
.org-search { width: 260px; height: 34px; font-size: 12.5px; }
.table-wrap { overflow-x: auto; }
.table { width: 100%; border-collapse: collapse; font-size: 12.5px; }
.table th { text-align: left; padding: 9px 10px; background: #fafcff; color: #8b99ad; font-weight: 600; white-space: nowrap; }
.table td { padding: 10px; border-top: 1px solid #f1f4f9; color: #46566e; }
.muted { color: #98a4b8; }

@media (max-width: 1000px) {
  .cfg-grid { grid-template-columns: 1fr; }
  .org-summary { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
</style>
