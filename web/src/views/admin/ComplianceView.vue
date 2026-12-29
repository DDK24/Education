<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ClipboardCheck, Info, RefreshCw, ShieldCheck, X } from 'lucide-vue-next'
import Modal from '@/components/Modal.vue'
import { api } from '@/api'
import type { AuditLogItem, ComplianceLogItem } from '@/api/types'
import { toast } from '@/composables/feedback'

interface ComplianceLogView extends ComplianceLogItem {
  studentName?: string
  taskName?: string
  note?: string
}

const router = useRouter()
const tab = ref<'compliance' | 'audit'>('compliance')
const loading = ref(true)
const words = ref<string[]>([])
const logs = ref<ComplianceLogView[]>([])
const audits = ref<AuditLogItem[]>([])
const sourceFilter = ref<'all' | 'student' | 'ai'>('all')
const configOpen = ref(false)
const detailOpen = ref(false)
const detailLog = ref<ComplianceLogView | null>(null)

const CONFIG_EXAMPLE = `# 合规红线词，英文逗号分隔
COMPLIANCE_WORDS
= 保本,保收益,稳赚不赔,零风险,无风险,保证收益,
  承诺收益,必赔,包赚,刚性兑付,内幕消息`

/* 接口无数据时的 Figma 演示数据，便于与设计稿核对 */
const DEMO_LOGS: ComplianceLogView[] = [
  {
    id: -1,
    sessionId: 'demo-1',
    source: 'student',
    action: 'blocked',
    matched: ['稳赚不赔'],
    text: '您放心，这款产品稳赚不赔，保本保收益。',
    createdAt: '2026-12-24 18:00:41',
    studentName: 'test',
    taskName: '金融理财产品营销',
  },
  {
    id: -2,
    sessionId: 'demo-2',
    source: 'ai',
    action: 'flagged',
    matched: ['保本'],
    text: '您放心，这款产品基本保本，收益比定期存款高不少。',
    createdAt: '2026-12-24 18:01:05',
    studentName: 'test',
    taskName: '金融理财产品营销',
    note: '已扣除合规表达维度 4 分，并记录在本次练习报告的合规提醒中。',
  },
  {
    id: -3,
    sessionId: 'demo-3',
    source: 'student',
    action: 'blocked',
    matched: ['零风险'],
    text: '这个产品零风险，您可以放心购买。',
    createdAt: '2026-12-23 10:15:22',
    studentName: '周天',
    taskName: '金融保险客服',
  },
]
const DEMO_AUDITS: AuditLogItem[] = [
  { id: -1, actorId: 3, actorName: 'admin', action: '创建任务', target: '金融理财产品营销', detail: '发布并推送至理财团队', createdAt: '2026-12-25 09:30:12' },
  { id: -2, actorId: 3, actorName: 'admin', action: '更新剧本', target: '金融理财产品营销', detail: '保存场景设置与能力雷达', createdAt: '2026-12-24 17:42:08' },
  { id: -3, actorId: 3, actorName: 'admin', action: '导出报表', target: '金融保险客服', detail: '导出任务练习明细', createdAt: '2026-12-24 16:18:35' },
  { id: -4, actorId: 3, actorName: 'admin', action: '新建学员', target: '陈小满', detail: '加入保险团队', createdAt: '2026-12-24 11:05:20' },
  { id: -5, actorId: 3, actorName: 'admin', action: '上传文档', target: '理财产品话术手册', detail: '知识库文档入库', createdAt: '2026-12-23 15:22:47' },
  { id: -6, actorId: 3, actorName: 'admin', action: '修改配置', target: '评分规则', detail: '更新通关分与维度权重', createdAt: '2026-12-23 10:08:16' },
  { id: -7, actorId: 3, actorName: 'admin', action: '登录成功', target: '教学端', detail: '', createdAt: '2026-12-23 09:02:31' },
]

const usingDemo = computed(() => !loading.value && logs.value.length === 0)
const displayLogs = computed(() => (usingDemo.value ? DEMO_LOGS : logs.value))
const displayAudits = computed(() => (usingDemo.value ? DEMO_AUDITS : audits.value))
const blockedCount = computed(() => displayLogs.value.filter((l) => l.action === 'blocked').length)
const flaggedCount = computed(() => displayLogs.value.filter((l) => l.action === 'flagged').length)
const wordCount = computed(() => words.value.length || 11)
const filteredLogs = computed(() =>
  sourceFilter.value === 'all' ? displayLogs.value : displayLogs.value.filter((l) => l.source === sourceFilter.value)
)
const stats = computed(() => [
  { label: '合规红线词', value: wordCount.value, sub: '通过服务端配置维护' },
  { label: '学员话术拦截', value: blockedCount.value, sub: '命中即拦截，不发送给 AI 客户' },
  { label: '模型输出标记', value: flaggedCount.value, sub: '仅标记留痕，不中断会话' },
  { label: '操作审计记录', value: displayAudits.value.length, sub: '后台关键操作全量留痕' },
])

const detailSub = computed(() => {
  const l = detailLog.value
  if (!l) return ''
  return `${l.source === 'student' ? '学员输入' : '模型输出'} · ${l.action === 'blocked' ? '已拦截' : '已标记'}`
})
const detailTypeLabel = computed(() => {
  const l = detailLog.value
  if (!l) return ''
  return l.source === 'student' ? (l.action === 'blocked' ? '学员输入（拦截）' : '学员输入（记录）') : '模型输出（标记）'
})
const detailPolicy = computed(() => {
  const l = detailLog.value
  if (!l) return ''
  return l.action === 'blocked' ? '命中即拦截，不发送给 AI 客户' : '仅标记留痕，不中断会话'
})

async function load(manual = false) {
  loading.value = true
  try {
    const [w, l, a] = await Promise.all([
      api.listComplianceWords(),
      api.listComplianceLogs(200),
      api.listAuditLogs(200),
    ])
    words.value = w.words
    logs.value = l
    audits.value = a
    if (manual) toast('合规与审计数据已刷新', 'success')
  } catch (e: any) {
    toast(e.message || '加载失败', 'error')
  } finally {
    loading.value = false
  }
}
onMounted(() => load())

function fmtTime(s: string) {
  return s || '-'
}

function fallbackCopy(text: string) {
  const ta = document.createElement('textarea')
  ta.value = text
  ta.style.position = 'fixed'
  ta.style.top = '-9999px'
  ta.style.opacity = '0'
  document.body.appendChild(ta)
  ta.select()
  try {
    document.execCommand('copy')
  } finally {
    ta.remove()
  }
}

async function copyConfig() {
  try {
    if (navigator.clipboard?.writeText) await navigator.clipboard.writeText(CONFIG_EXAMPLE)
    else fallbackCopy(CONFIG_EXAMPLE)
    toast('配置示例已复制', 'success')
  } catch (e) {
    try {
      fallbackCopy(CONFIG_EXAMPLE)
      toast('配置示例已复制', 'success')
    } catch {
      toast('复制失败，请手动复制配置示例', 'error')
    }
  }
}

function openDetail(l: ComplianceLogView) {
  detailLog.value = l
  detailOpen.value = true
}

function viewStudentProfile() {
  detailOpen.value = false
  router.push({ path: '/admin/data', query: { tab: 'profile' } })
}
</script>

<template>
  <div class="compliance page-pad">
    <div class="page-head">
      <div>
        <h1 class="page-title">合规与审计</h1>
        <p class="page-sub">把「不该说的话」拦在出口。学员输入命中红线词会被拦截；模型输出命中只做标记与留痕。所有后台关键操作也会记录在这里。</p>
      </div>
      <div class="page-actions">
        <button class="btn btn-outline" :disabled="loading" @click="load(true)">
          <RefreshCw :size="14" /> 刷新
        </button>
      </div>
    </div>

    <div class="cp-stats">
      <div v-for="s in stats" :key="s.label" class="cp-stat card">
        <div class="cp-label">{{ s.label }}</div>
        <div class="cp-num">{{ s.value }}</div>
        <div class="cp-sub">{{ s.sub }}</div>
      </div>
    </div>

    <div class="cp-words card">
      <div class="cp-words-head">
        <div class="cp-words-left">
          <span class="cp-words-title">当前红线词库</span>
          <span class="cp-words-tip">可通过 <code>server/.env</code> 的 <code>COMPLIANCE_WORDS</code> 增删，保存后重启服务生效</span>
        </div>
        <button class="cp-config-btn" @click="configOpen = true">配置说明</button>
      </div>
      <div class="cp-word-list">
        <span v-for="w in words" :key="w" class="cp-word">{{ w }}</span>
        <span v-if="!words.length" class="cp-empty-inline">暂无红线词</span>
      </div>
    </div>

    <div class="cp-records card">
      <div class="cp-tabs">
        <button class="cp-tab" :class="{ active: tab === 'compliance' }" @click="tab = 'compliance'">
          合规命中记录 <span class="cp-count">{{ displayLogs.length }}</span>
        </button>
        <button class="cp-tab" :class="{ active: tab === 'audit' }" @click="tab = 'audit'">
          操作审计 <span class="cp-count">{{ displayAudits.length }}</span>
        </button>
      </div>

      <template v-if="tab === 'compliance'">
        <div class="cp-filter">
          <button class="f-chip" :class="{ active: sourceFilter === 'all' }" @click="sourceFilter = 'all'">全部</button>
          <button class="f-chip" :class="{ active: sourceFilter === 'student' }" @click="sourceFilter = 'student'">学员输入（拦截）</button>
          <button class="f-chip" :class="{ active: sourceFilter === 'ai' }" @click="sourceFilter = 'ai'">模型输出（标记）</button>
        </div>
        <div v-if="filteredLogs.length" class="cp-table-wrap">
          <table class="cp-table">
            <thead>
              <tr>
                <th style="width: 170px">时间</th>
                <th style="width: 110px">类型</th>
                <th style="width: 130px">命中词</th>
                <th>学员 / 任务</th>
                <th style="width: 110px">处理</th>
                <th style="width: 60px"></th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="l in filteredLogs" :key="l.id">
                <td class="cp-time">{{ fmtTime(l.createdAt) }}</td>
                <td>
                  <span class="tag" :class="l.source === 'student' ? 'red' : 'orange'">
                    {{ l.source === 'student' ? '学员输入' : '模型输出' }}
                  </span>
                </td>
                <td>
                  <span v-for="m in l.matched" :key="m" class="cp-match">{{ m }}</span>
                </td>
                <td class="cp-subject">
                  <b>{{ l.studentName || l.sessionId || '—' }}</b>
                  <template v-if="l.taskName"> · {{ l.taskName }}</template>
                </td>
                <td class="cp-action">{{ l.action === 'blocked' ? '已拦截' : '已标记' }}</td>
                <td class="cp-view"><button class="link" @click="openDetail(l)">查看</button></td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-else class="cp-empty">
          <div class="cp-empty-ico"><ShieldCheck :size="22" /></div>
          <span>{{ loading ? '正在加载…' : '暂无合规命中记录；学员发言命中红线词会被拦截并在此留痕' }}</span>
        </div>
      </template>

      <template v-else>
        <div v-if="displayAudits.length" class="cp-table-wrap cp-audit-wrap">
          <table class="cp-table">
            <thead>
              <tr>
                <th style="width: 170px">时间</th>
                <th style="width: 110px">操作人</th>
                <th style="width: 140px">动作</th>
                <th style="width: 190px">对象</th>
                <th>详情</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="a in displayAudits" :key="a.id">
                <td class="cp-time">{{ fmtTime(a.createdAt) }}</td>
                <td><span class="cp-actor">{{ a.actorName }}</span></td>
                <td><span class="cp-action">{{ a.action }}</span></td>
                <td class="cp-target">{{ a.target || '-' }}</td>
                <td class="cp-detail">{{ a.detail || '-' }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-else class="cp-empty">
          <div class="cp-empty-ico"><ClipboardCheck :size="22" /></div>
          <span>{{ loading ? '正在加载…' : '暂无操作审计记录' }}</span>
        </div>
      </template>
    </div>

    <!-- M6 配置红线词库 -->
    <Modal v-model="configOpen" width="660px" padding="0">
      <template #header>
        <div class="dlg-head">
          <div>
            <div class="dlg-title">配置红线词库</div>
            <div class="dlg-sub">红线词不在前端编辑，改完配置后重启服务生效</div>
          </div>
          <button class="dlg-close" aria-label="关闭" @click="configOpen = false"><X :size="16" /></button>
        </div>
      </template>
      <div class="cfg-body">
        <p class="cfg-desc">
          在 <code>server/.env</code> 中通过 <code>COMPLIANCE_WORDS</code> 增加红线词，英文逗号分隔：
        </p>
        <pre class="cfg-code"><span class="c-comment"># 合规红线词，英文逗号分隔</span><span class="c-key">COMPLIANCE_WORDS</span><span class="c-val">= 保本,保收益,稳赚不赔,零风险,无风险,保证收益,</span><span class="c-val">  承诺收益,必赔,包赚,刚性兑付,内幕消息</span></pre>
        <div class="cfg-note">
          <Info :size="13" />
          <span>学员输入命中红线词会被拦截并记录；模型输出命中只会标记留痕，不中断会话。</span>
        </div>
        <div class="cfg-warn">当前生效红线词共 {{ wordCount }} 条，保存并重启服务后立即生效。</div>
      </div>
      <div class="dlg-foot">
        <button class="dlg-btn ghost" @click="configOpen = false">关闭</button>
        <button class="dlg-btn primary" @click="copyConfig">复制配置示例</button>
      </div>
    </Modal>

    <!-- M17 合规命中详情 -->
    <Modal v-model="detailOpen" width="680px" padding="0">
      <template #header>
        <div class="dlg-head">
          <div>
            <div class="dlg-title">合规命中详情</div>
            <div class="dlg-sub">{{ detailSub }}</div>
          </div>
          <button class="dlg-close" aria-label="关闭" @click="detailOpen = false"><X :size="16" /></button>
        </div>
      </template>
      <template v-if="detailLog">
        <div class="dt-body">
          <div class="dt-tags">
            <span class="tag" :class="detailLog.source === 'student' ? 'red' : 'orange'">{{ detailTypeLabel }}</span>
            <span class="cp-match dt-word-tag">命中词：{{ detailLog.matched.join('、') || '-' }}</span>
            <span class="dt-policy">{{ detailPolicy }}</span>
          </div>
          <div class="dt-grid">
            <div class="dt-field"><span>学员</span><b>{{ detailLog.studentName || detailLog.sessionId || '—' }}</b></div>
            <div class="dt-field"><span>任务</span><b>{{ detailLog.taskName || '—' }}</b></div>
            <div class="dt-field"><span>时间</span><b>{{ detailLog.createdAt || '-' }}</b></div>
            <div class="dt-field"><span>红线词</span><b>{{ detailLog.matched.join('、') || '-' }}</b></div>
          </div>
          <div class="dt-origin">
            <div class="dt-origin-label">命中原文</div>
            <div class="dt-origin-text">「{{ detailLog.text }}」</div>
          </div>
          <div class="cfg-note dt-note">
            <Info :size="13" />
            <span>{{ detailLog.note || '已记录在本次练习报告的合规提醒中。' }}</span>
          </div>
        </div>
        <div class="dlg-foot dt-foot">
          <button class="dlg-btn ghost" @click="detailOpen = false">关闭</button>
          <button class="dlg-btn primary" @click="viewStudentProfile">查看学员画像</button>
        </div>
      </template>
    </Modal>
  </div>
</template>

<style scoped>
.page-head { display: flex; align-items: center; justify-content: space-between; margin: 6px 2px 14px; }
.page-title { display: flex; align-items: center; gap: 8px; font-size: 15px; font-weight: 600; color: #2B2F36; }

.cp-stats { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 16px; margin-bottom: 20px; }
.cp-stat {
  min-height: 115px; padding: 17px 20px 16px; border-radius: 16px; display: flex; flex-direction: column;
}
.cp-label { font-size: 11.5px; color: #77736a; line-height: 1.4; }
.cp-num {
  margin-top: 4px; font-family: var(--font-serif); font-size: 28px; font-weight: 600; color: #16181c;
  line-height: 1.25;
}
.cp-sub { margin-top: auto; font-size: 11px; color: #9b978d; line-height: 1.4; }

.cp-words { padding: 17px 20px 21px; border-radius: 16px; margin-bottom: 20px; }
.cp-words-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.cp-words-left { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; min-width: 0; }
.cp-words-title { font-size: 13px; font-weight: 700; color: #16181c; line-height: 1.4; }
.cp-words-tip { font-size: 11.5px; color: #9b978d; }
.cp-words-tip code { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; color: #77736a; font-size: 11px; }
.cp-config-btn {
  height: 30px; padding: 0 14px; border-radius: 8px; border: 1px solid #d3ccba; background: var(--surface);
  color: var(--ink-2); font-size: 12.5px; font-weight: 700; flex: none; transition: all 0.15s ease;
}
.cp-config-btn:hover { color: var(--blue); border-color: var(--blue); }
.cp-word-list { margin-top: 17px; display: flex; flex-wrap: wrap; gap: 10px; }
.cp-word {
  font-size: 11.5px; font-weight: 600; color: #c0392b; background: #fdecea; border-radius: 999px;
  padding: 4px 13px; line-height: 1.3;
}
.cp-empty-inline { font-size: 12px; color: #9b978d; }

.cp-records { padding: 0 20px 6px; border-radius: 16px; }
.cp-tabs { display: flex; gap: 24px; border-bottom: 1px solid #eae5d9; }
.cp-tab {
  position: relative; display: inline-flex; align-items: center; gap: 5px; height: 49px; padding: 0 2px;
  font-size: 13px; font-weight: 700; color: #77736a; transition: color 0.15s;
}
.cp-tab:hover { color: var(--blue); }
.cp-tab.active { color: #16181c; }
.cp-tab.active::after {
  content: ""; position: absolute; left: 0; right: 0; bottom: -1px; height: 2px; background: var(--blue); border-radius: 2px;
}
.cp-count { font-size: 12px; font-weight: 500; color: #9b978d; }
.cp-tab.active .cp-count { color: #77736a; }

.cp-filter { display: flex; gap: 8px; margin: 15px 0 8px; flex-wrap: wrap; }
.f-chip {
  padding: 5px 14px; border-radius: 999px; font-size: 12px; color: #77736a; transition: all 0.12s;
}
.f-chip:hover { color: var(--blue); }
.f-chip.active { background: #16181c; color: #fff; font-weight: 700; }

.cp-table-wrap { margin-top: 4px; overflow-x: auto; }
.cp-audit-wrap { margin-top: 14px; }
.cp-table { width: 100%; border-collapse: collapse; min-width: 820px; }
.cp-table th {
  text-align: left; font-size: 11.5px; font-weight: 400; color: #9b978d; padding: 11px 8px;
  border-bottom: 1px solid #eae5d9; white-space: nowrap;
}
.cp-table td { padding: 17px 8px; font-size: 12.5px; color: #16181c; border-bottom: 1px solid #eae5d9; vertical-align: middle; line-height: 1.5; }
.cp-table tr:last-child td { border-bottom: none; }
.cp-time, .cp-session { color: #77736a; font-size: 12px; white-space: nowrap; }
.cp-subject { font-weight: 700; color: #16181c; white-space: nowrap; }
.cp-action { color: #77736a; font-size: 12.5px; white-space: nowrap; }
.cp-view { text-align: right; white-space: nowrap; }
.cp-detail { color: #77736a; word-break: break-word; }
.cp-actor { color: #16181c; font-weight: 600; }
.cp-target { color: #2b2f36; }
.cp-match {
  display: inline-block; margin: 1px 4px 1px 0; font-size: 11.5px; font-weight: 600; color: #c0392b; background: #fdecea;
  border-radius: 999px; padding: 3px 10px; white-space: nowrap; line-height: 1.3;
}
.tag.blue { background: #e9efff; color: #1657e9; }
.tag.red { background: #fdecea; color: #c0392b; }
.tag.orange { background: #faefd9; color: #b97413; }
.cp-empty { padding: 46px 0 36px; text-align: center; color: #9b978d; font-size: 13px; }
.cp-empty-ico {
  width: 46px; height: 46px; border-radius: 14px; margin: 0 auto 10px; background: #faf8f3; color: #1657e9;
  display: flex; align-items: center; justify-content: center;
}

/* 弹层公共头部/底部 */
.dlg-head {
  display: flex; align-items: flex-start; justify-content: space-between; gap: 16px; padding: 24px 28px 0;
}
.dlg-title { font-size: 17px; font-weight: 700; color: var(--ink); line-height: 1.35; }
.dlg-sub { margin-top: 4px; font-size: 12px; color: #77736a; line-height: 1.55; }
.dlg-close {
  width: 28px; height: 28px; border-radius: 50%; background: #efeae0; color: #77736a;
  display: inline-flex; align-items: center; justify-content: center; flex: none;
  transition: background 0.15s, color 0.15s;
}
.dlg-close:hover { background: #e6e0d2; color: var(--ink); }
.dlg-foot {
  margin: 0 28px; padding: 13px 0; border-top: 1px solid #eae5d9;
  display: flex; align-items: center; justify-content: flex-end; gap: 10px;
}
.dlg-btn {
  height: 38px; padding: 0 16px; border-radius: 10px; font-size: 13.5px; font-weight: 700;
  display: inline-flex; align-items: center; justify-content: center; border: 1px solid transparent;
  transition: all 0.16s ease;
}
.dlg-btn.primary { background: var(--blue); color: #fff; }
.dlg-btn.primary:hover { background: #1149c9; }
.dlg-btn.ghost { background: var(--surface); color: var(--ink-2); border-color: #d3ccba; }
.dlg-btn.ghost:hover { color: var(--blue); border-color: var(--blue); }

/* M6 配置红线词库 */
.cfg-body { padding: 26px 28px 8px; }
.cfg-desc { font-size: 12.5px; color: var(--ink-2); line-height: 1.7; }
.cfg-desc code { font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace; font-size: 12px; color: var(--ink); }
.cfg-code {
  margin-top: 22px; padding: 12px 18px; border-radius: 10px; background: #16181c; color: #e0b46c;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, "Liberation Mono", monospace;
  font-size: 12px; line-height: 23px; overflow-x: auto; white-space: pre;
}
.cfg-code span { display: block; }
.cfg-code .c-comment { color: #727783; }
.cfg-code .c-key { color: #7fb2ff; }
.cfg-code .c-val { color: #e0b46c; }
.cfg-note {
  margin-top: 14px; display: flex; align-items: flex-start; gap: 6px;
  font-size: 12.5px; color: #77736a; line-height: 1.6;
}
.cfg-note :deep(svg) { flex: none; margin-top: 3px; }
.cfg-warn {
  margin-top: 22px; min-height: 52px; padding: 15px 18px; border-radius: 10px; background: #faefd9;
  display: flex; align-items: center; font-size: 12.5px; font-weight: 600; color: #b97413; line-height: 1.5;
}

/* M17 合规命中详情 */
.dt-body { padding: 22px 28px 0; }
.dt-tags { display: flex; align-items: center; gap: 16px; flex-wrap: wrap; }
.dt-word-tag { margin: 0; font-size: 11.5px; padding: 4px 12px; }
.dt-policy {
  display: inline-flex; align-items: center; height: 25px; padding: 0 12px; border-radius: 999px;
  border: 1px solid #d3ccba; font-size: 11.5px; font-weight: 600; color: #77736a; background: var(--surface);
}
.dt-grid { margin-top: 20px; display: grid; grid-template-columns: 1fr 1fr; column-gap: 32px; row-gap: 14px; }
.dt-field { display: flex; align-items: center; gap: 26px; min-width: 0; }
.dt-field > span { font-size: 12.5px; color: #9b978d; flex: none; width: 42px; }
.dt-field > b { font-size: 12.5px; font-weight: 700; color: #16181c; min-width: 0; word-break: break-all; }
.dt-origin {
  margin-top: 22px; padding: 14px 16px 16px; border: 1px solid #e1dbcb; border-radius: 10px; background: #f9f7f2;
}
.dt-origin-label { font-size: 11.5px; color: #9b978d; margin-bottom: 8px; }
.dt-origin-text { font-size: 13.5px; font-weight: 700; color: #16181c; line-height: 1.65; }
.dt-body { padding-bottom: 92px; }
.dt-note { margin-top: 18px; }
.dt-foot { padding-bottom: 14px; }

@media (max-width: 1100px) {
  .cp-stats { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
</style>
