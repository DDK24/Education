<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { AlertTriangle, ClipboardCheck, RefreshCw, ScrollText, ShieldAlert, ShieldCheck } from 'lucide-vue-next'
import { api } from '@/api'
import type { AuditLogItem, ComplianceLogItem } from '@/api/types'
import { toast } from '@/composables/feedback'

const tab = ref<'compliance' | 'audit'>('compliance')
const loading = ref(true)
const words = ref<string[]>([])
const logs = ref<ComplianceLogItem[]>([])
const audits = ref<AuditLogItem[]>([])
const sourceFilter = ref<'all' | 'student' | 'ai'>('all')

const blockedCount = computed(() => logs.value.filter((l) => l.action === 'blocked').length)
const flaggedCount = computed(() => logs.value.filter((l) => l.action === 'flagged').length)
const filteredLogs = computed(() =>
  sourceFilter.value === 'all' ? logs.value : logs.value.filter((l) => l.source === sourceFilter.value)
)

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
</script>

<template>
  <div class="compliance page-pad">
    <div class="page-head">
      <div class="page-title"><i class="title-bar"></i>合规与审计</div>
      <button class="btn btn-soft btn-refresh" :disabled="loading" @click="load(true)">
        <RefreshCw :size="14" /> 刷新
      </button>
    </div>

    <div class="cp-stats">
      <div class="cp-stat card">
        <span class="cp-ico blue"><ShieldCheck :size="19" /></span>
        <div>
          <div class="cp-num">{{ words.length }}</div>
          <div class="cp-label">合规红线词</div>
        </div>
      </div>
      <div class="cp-stat card">
        <span class="cp-ico red"><ShieldAlert :size="19" /></span>
        <div>
          <div class="cp-num">{{ blockedCount }}</div>
          <div class="cp-label">学员话术拦截</div>
        </div>
      </div>
      <div class="cp-stat card">
        <span class="cp-ico orange"><AlertTriangle :size="19" /></span>
        <div>
          <div class="cp-num">{{ flaggedCount }}</div>
          <div class="cp-label">模型输出标记</div>
        </div>
      </div>
      <div class="cp-stat card">
        <span class="cp-ico green"><ScrollText :size="19" /></span>
        <div>
          <div class="cp-num">{{ audits.length }}</div>
          <div class="cp-label">操作审计记录</div>
        </div>
      </div>
    </div>

    <div class="card cp-card">
      <div class="cp-words">
        <div class="cp-words-head">
          <span class="cp-words-title"><ShieldCheck :size="14" /> 当前红线词库</span>
          <span class="cp-words-tip">可通过 <code>server/.env</code> 的 <code>COMPLIANCE_WORDS</code> 增删，逗号分隔；保存后重启服务生效</span>
        </div>
        <div class="cp-word-list">
          <span v-for="w in words" :key="w" class="cp-word">{{ w }}</span>
          <span v-if="!words.length" class="cp-empty-inline">暂无红线词</span>
        </div>
      </div>

      <div class="cp-tabs">
        <button class="cp-tab" :class="{ active: tab === 'compliance' }" @click="tab = 'compliance'">
          <ShieldAlert :size="14" /> 合规命中记录
          <span class="cp-count">{{ logs.length }}</span>
        </button>
        <button class="cp-tab" :class="{ active: tab === 'audit' }" @click="tab = 'audit'">
          <ClipboardCheck :size="14" /> 操作审计
          <span class="cp-count">{{ audits.length }}</span>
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
                <th style="width: 150px">时间</th>
                <th style="width: 80px">来源</th>
                <th style="width: 88px">处理</th>
                <th style="width: 190px">命中红线词</th>
                <th>话术内容</th>
                <th style="width: 150px">会话</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="l in filteredLogs" :key="l.id">
                <td class="cp-time">{{ fmtTime(l.createdAt) }}</td>
                <td>
                  <span class="tag" :class="l.source === 'student' ? 'blue' : 'orange'">
                    {{ l.source === 'student' ? '学员输入' : '模型输出' }}
                  </span>
                </td>
                <td>
                  <span class="tag" :class="l.action === 'blocked' ? 'red' : 'orange'">
                    {{ l.action === 'blocked' ? '已拦截' : '已标记' }}
                  </span>
                </td>
                <td>
                  <span v-for="m in l.matched" :key="m" class="cp-match">{{ m }}</span>
                </td>
                <td class="cp-text">{{ l.text }}</td>
                <td class="cp-session">{{ l.sessionId || '-' }}</td>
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
        <div v-if="audits.length" class="cp-table-wrap">
          <table class="cp-table">
            <thead>
              <tr>
                <th style="width: 150px">时间</th>
                <th style="width: 110px">操作人</th>
                <th style="width: 150px">动作</th>
                <th style="width: 190px">对象</th>
                <th>详情</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="a in audits" :key="a.id">
                <td class="cp-time">{{ fmtTime(a.createdAt) }}</td>
                <td><span class="cp-actor">{{ a.actorName }}</span></td>
                <td><span class="tag blue">{{ a.action }}</span></td>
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
  </div>
</template>

<style scoped>
.page-head { display: flex; align-items: center; justify-content: space-between; margin: 6px 2px 14px; }
.page-title { display: flex; align-items: center; gap: 8px; font-size: 15px; font-weight: 600; color: #2c3b52; }
.title-bar { width: 3px; height: 15px; border-radius: 2px; background: var(--blue); display: inline-block; }
.btn-refresh { height: 34px; display: inline-flex; align-items: center; gap: 5px; border-radius: 8px; }

.cp-stats { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 14px; margin-bottom: 14px; }
.cp-stat { display: flex; align-items: center; gap: 13px; padding: 16px 18px; }
.cp-ico { width: 42px; height: 42px; border-radius: 12px; display: inline-flex; align-items: center; justify-content: center; flex: none; }
.cp-ico.blue { background: #eaf2ff; color: #2f6bff; }
.cp-ico.red { background: #ffeceb; color: #e2554a; }
.cp-ico.orange { background: #fff4e5; color: #e08a24; }
.cp-ico.green { background: #e9f8ef; color: #1e9c5b; }
.cp-num { font-size: 22px; font-weight: 800; color: #1f2d44; line-height: 1.15; }
.cp-label { margin-top: 3px; font-size: 12px; color: #8493a9; }

.cp-card { padding: 18px 22px 20px; }
.cp-words { background: #f8faff; border: 1px solid #eef2fa; border-radius: 12px; padding: 13px 16px; }
.cp-words-head { display: flex; align-items: center; justify-content: space-between; gap: 12px; flex-wrap: wrap; }
.cp-words-title { display: inline-flex; align-items: center; gap: 6px; font-size: 13px; font-weight: 700; color: #34455e; }
.cp-words-tip { font-size: 11.5px; color: #93a0b4; }
.cp-words-tip code { background: #eef3fc; padding: 1px 5px; border-radius: 4px; color: #52709f; font-size: 11px; }
.cp-word-list { margin-top: 10px; display: flex; flex-wrap: wrap; gap: 7px; }
.cp-word { font-size: 12px; color: #d04a3f; background: #fff0ee; border: 1px solid #ffe0dc; border-radius: 6px; padding: 2px 9px; }
.cp-empty-inline { font-size: 12px; color: #a2aec0; }

.cp-tabs { display: flex; gap: 6px; margin-top: 16px; border-bottom: 1px solid #eef2f8; }
.cp-tab {
  display: inline-flex; align-items: center; gap: 5px; height: 38px; padding: 0 14px; font-size: 13px; color: #66768e;
  border-bottom: 2px solid transparent; margin-bottom: -1px; transition: all 0.15s;
}
.cp-tab:hover { color: var(--blue); }
.cp-tab.active { color: var(--blue); font-weight: 700; border-bottom-color: var(--blue); }
.cp-count { font-size: 11px; background: #eef3fc; color: #5d78a6; border-radius: 999px; padding: 0 6px; line-height: 17px; }
.cp-tab.active .cp-count { background: #e4eeff; color: var(--blue); }

.cp-filter { display: flex; gap: 6px; margin: 12px 0 4px; flex-wrap: wrap; }
.f-chip { padding: 4px 11px; border-radius: 6px; font-size: 12px; color: #6a7890; transition: all 0.12s; }
.f-chip:hover { color: var(--blue); }
.f-chip.active { background: #e8f0ff; color: var(--blue); font-weight: 600; }

.cp-table-wrap { margin-top: 8px; overflow-x: auto; }
.cp-table { width: 100%; border-collapse: collapse; min-width: 820px; }
.cp-table th {
  text-align: left; font-size: 12px; font-weight: 600; color: #8794a9; padding: 9px 10px; background: #f8faff;
  border-bottom: 1px solid #eef2f9; white-space: nowrap;
}
.cp-table td { padding: 10px; font-size: 12.5px; color: #36465e; border-bottom: 1px dashed #eef2f9; vertical-align: top; line-height: 1.6; }
.cp-table tr:last-child td { border-bottom: none; }
.cp-time, .cp-session { color: #8b98ad; font-size: 12px; white-space: nowrap; }
.cp-text { max-width: 360px; word-break: break-word; }
.cp-detail { color: #6b7a91; word-break: break-word; }
.cp-actor { color: #36465e; font-weight: 500; }
.cp-match {
  display: inline-block; margin: 1px 4px 1px 0; font-size: 11.5px; color: #d04a3f; background: #fff0ee;
  border-radius: 4px; padding: 1px 6px; white-space: nowrap;
}
.cp-empty { padding: 46px 0 36px; text-align: center; color: #9aa7ba; font-size: 13px; }
.cp-empty-ico {
  width: 46px; height: 46px; border-radius: 14px; margin: 0 auto 10px; background: #f1f5fc; color: #7b93bd;
  display: flex; align-items: center; justify-content: center;
}
.tag { display: inline-block; font-size: 11.5px; padding: 1px 8px; border-radius: 5px; white-space: nowrap; }
.tag.blue { background: #eaf2ff; color: #2f6bff; }
.tag.red { background: #ffeceb; color: #dc4b40; }
.tag.orange { background: #fff3e3; color: #d9851f; }

@media (max-width: 1100px) {
  .cp-stats { grid-template-columns: repeat(2, minmax(0, 1fr)); }
}
</style>
