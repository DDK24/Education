<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { GitBranch, Plus, RefreshCw, Search, Trash2, Workflow } from 'lucide-vue-next'
import Modal from '@/components/Modal.vue'
import { api } from '@/api'
import type { SopScript } from '@/api/types'
import { confirmDialog, toast } from '@/composables/feedback'

const router = useRouter()
const scripts = ref<SopScript[]>([])
const loading = ref(true)
const modalOpen = ref(false)
const saving = ref(false)
const form = reactive({ name: '', scene: '通用业务场景', description: '', passScore: 60 })
const keyword = ref('')
const statusFilter = ref<'all' | '启用' | '草稿'>('all')
const page = ref(1)
const PAGE_SIZE = 6

const filtered = computed(() => {
  const kw = keyword.value.trim().toLowerCase()
  return scripts.value.filter((s) => {
    if (statusFilter.value !== 'all' && s.status !== statusFilter.value) return false
    if (kw && !`${s.name} ${s.scene} ${s.description || ''}`.toLowerCase().includes(kw)) return false
    return true
  })
})
const totalPages = computed(() => Math.max(1, Math.ceil(filtered.value.length / PAGE_SIZE)))
const paged = computed(() => filtered.value.slice((page.value - 1) * PAGE_SIZE, page.value * PAGE_SIZE))
watch([keyword, statusFilter], () => (page.value = 1))
watch(totalPages, (n) => {
  if (page.value > n) page.value = n
})

async function load() {
  loading.value = true
  try {
    scripts.value = await api.listSopScripts()
  } catch (e: any) {
    toast(e.message || '加载 SOP 剧本失败', 'error')
  } finally {
    loading.value = false
  }
}
onMounted(load)

function openCreate() {
  form.name = ''
  form.scene = '通用业务场景'
  form.description = ''
  form.passScore = 60
  modalOpen.value = true
}
async function create() {
  if (!form.name.trim()) {
    toast('请输入 SOP 剧本名称', 'error')
    return
  }
  if (saving.value) return
  saving.value = true
  try {
    const created = await api.createSopScript({
      name: form.name.trim(),
      scene: form.scene.trim() || '通用业务场景',
      description: form.description,
      status: '草稿',
      config: { passScore: Number(form.passScore) || 60, intro: '' },
    })
    toast('SOP 剧本已创建，进入流程编排', 'success')
    modalOpen.value = false
    router.push(`/admin/sop/${created.id}`)
  } catch (e: any) {
    toast(e.message || '创建失败', 'error')
  } finally {
    saving.value = false
  }
}
async function removeOne(s: SopScript) {
  const ok = await confirmDialog({
    title: '删除 SOP 剧本',
    message: `确定删除「${s.name}」吗？删除后该剧本无法继续练习，历史练习记录仍保留快照名称。`,
    okText: '删除',
    danger: true,
  })
  if (!ok) return
  try {
    await api.deleteSopScript(s.id)
    toast('已删除', 'success')
    await load()
  } catch (e: any) {
    toast(e.message || '删除失败', 'error')
  }
}
function fmtTime(s: string) {
  return (s || '').slice(0, 16)
}
</script>

<template>
  <div class="sop-list page-pad">
    <div class="page-head">
      <div class="page-title"><i class="title-bar"></i>SOP 陪练</div>
      <div class="head-actions">
        <button class="btn btn-soft" @click="load"><RefreshCw :size="14" /> 刷新</button>
        <button class="btn btn-primary" @click="openCreate"><Plus :size="15" /> 新建 SOP 剧本</button>
      </div>
    </div>

    <div class="sop-banner">
      <span class="sb-ico"><Workflow :size="18" /></span>
      <div>
        <b>SOP 流程编排与训练</b>
        <p>用节点 + 分支跳转编排标准业务流程，配置关键词评分规则，通过测试机器人快速校验剧本，发布后学员可按流程提示逐题对练并实时得分。</p>
      </div>
    </div>

    <div class="sop-toolbar">
      <div class="sop-search">
        <Search :size="14" />
        <input v-model="keyword" placeholder="搜索 SOP 名称 / 业务场景 / 说明" />
      </div>
      <div class="seg-tabs">
        <button class="seg" :class="{ active: statusFilter === 'all' }" @click="statusFilter = 'all'">全部</button>
        <button class="seg" :class="{ active: statusFilter === '启用' }" @click="statusFilter = '启用'">启用</button>
        <button class="seg" :class="{ active: statusFilter === '草稿' }" @click="statusFilter = '草稿'">草稿</button>
      </div>
      <span class="sop-count">共 {{ filtered.length }} 个 SOP</span>
    </div>

    <div v-if="loading" class="sop-state">正在加载 SOP 剧本…</div>
    <div v-else-if="!filtered.length" class="sop-state">{{ scripts.length ? '没有符合筛选条件的 SOP 剧本' : '暂无 SOP 剧本，点击右上角「新建 SOP 剧本」开始编排' }}</div>
    <div v-else class="sop-grid">
      <div v-for="s in paged" :key="s.id" class="card sop-card" @click="router.push(`/admin/sop/${s.id}`)">
        <div class="sc-head">
          <div class="sc-icon"><GitBranch :size="18" /></div>
          <div class="sc-title-wrap">
            <div class="sc-title">{{ s.name }}</div>
            <div class="sc-scene">{{ s.scene }}</div>
          </div>
          <span class="sc-status" :class="{ on: s.status === '启用' }">{{ s.status }}</span>
        </div>
        <p class="sc-desc">{{ s.description || '暂无描述' }}</p>
        <div class="sc-metrics">
          <div><b>{{ s.questionCount }}</b><span>对练节点</span></div>
          <div><b>{{ s.nodes.length }}</b><span>总节点（含跳转）</span></div>
          <div><b>{{ s.totalScore }}</b><span>满分</span></div>
          <div><b>{{ s.config?.passScore ?? 60 }}</b><span>通关分</span></div>
        </div>
        <div class="sc-foot">
          <span class="sc-time">更新于 {{ fmtTime(s.updatedAt) }}</span>
          <div class="sc-ops">
            <button class="link" @click.stop="router.push(`/admin/sop/${s.id}`)">编排与测试 →</button>
            <button class="icon-btn danger" title="删除" @click.stop="removeOne(s)"><Trash2 :size="14" /></button>
          </div>
        </div>
      </div>
    </div>

    <div v-if="!loading && filtered.length > PAGE_SIZE" class="sop-pager">
      <span class="sop-pager-total">第 {{ page }} / {{ totalPages }} 页</span>
      <button class="sop-pg" :class="{ disabled: page <= 1 }" @click="page > 1 && page--">‹</button>
      <button v-for="n in totalPages" :key="n" class="sop-pg" :class="{ active: page === n }" @click="page = n">{{ n }}</button>
      <button class="sop-pg" :class="{ disabled: page >= totalPages }" @click="page < totalPages && page++">›</button>
    </div>

    <Modal v-model="modalOpen" title="新建 SOP 剧本" width="480px">
      <div class="sop-form">
        <div class="sf-row">
          <label class="sf-label req">剧本名称</label>
          <input v-model="form.name" class="ipt sf-ipt" maxlength="100" placeholder="如：新能源汽车补贴政策咨询" @keyup.enter="create" />
        </div>
        <div class="sf-row">
          <label class="sf-label">业务场景</label>
          <input v-model="form.scene" class="ipt sf-ipt" maxlength="60" placeholder="如：政务 / 汽车 / 保险客服" />
        </div>
        <div class="sf-row">
          <label class="sf-label">剧本说明</label>
          <textarea v-model="form.description" class="ipt sf-ta" rows="3" maxlength="500" placeholder="说明适用场景与训练目标"></textarea>
        </div>
        <div class="sf-row">
          <label class="sf-label">通关分（满分按节点分值合计）</label>
          <input v-model.number="form.passScore" class="ipt sf-ipt short" type="number" min="0" max="100" /> 分
        </div>
      </div>
      <template #footer>
        <button class="pill-btn white" @click="modalOpen = false">取消</button>
        <button class="pill-btn" :disabled="saving" @click="create">{{ saving ? '创建中…' : '创建并编排' }}</button>
      </template>
    </Modal>
  </div>
</template>

<style scoped>
.page-head { display: flex; align-items: center; justify-content: space-between; margin: 6px 2px 14px; gap: 12px; flex-wrap: wrap; }
.page-title { display: flex; align-items: center; gap: 8px; font-size: 15px; font-weight: 600; color: #2B2F36; }
.title-bar { width: 3px; height: 15px; border-radius: 2px; background: var(--blue); display: inline-block; }
.head-actions { display: flex; gap: 8px; }
.head-actions .btn { height: 36px; padding: 0 16px; border-radius: 9px; font-size: 13px; display: inline-flex; align-items: center; gap: 5px; }
.sop-banner {
  display: flex; gap: 12px; align-items: flex-start; padding: 14px 18px; border-radius: 14px; margin-bottom: 16px;
  background: linear-gradient(120deg, #E9EFFF, #FAF8F3); border: 1px solid #E9EFFF;
}
.sb-ico { width: 38px; height: 38px; border-radius: 11px; background: #fff; color: #1657E9; display: inline-flex; align-items: center; justify-content: center; flex: none; box-shadow: 0 4px 12px rgba(70, 110, 220, 0.12); }
.sop-banner b { font-size: 14px; color: #0F42BC; }
.sop-banner p { margin-top: 4px; font-size: 12.5px; color: #77736A; line-height: 1.7; }
.sop-toolbar { display: flex; align-items: center; gap: 10px; margin-bottom: 14px; flex-wrap: wrap; }
.sop-search { display: flex; align-items: center; gap: 7px; height: 34px; padding: 0 11px; width: 300px; background: #fff; border: 1px solid #EFEADF; border-radius: 9px; color: #9B978D; }
.sop-search input { flex: 1; border: none; background: transparent; outline: none; font-size: 12.5px; color: #0F42BC; }
.sop-count { margin-left: auto; font-size: 12px; color: #77736A; }
.sop-pager { margin-top: 16px; display: flex; align-items: center; justify-content: flex-end; gap: 5px; }
.sop-pager-total { font-size: 12px; color: #9B978D; margin-right: 4px; }
.sop-pg { min-width: 28px; height: 28px; border-radius: 7px; border: 1px solid #EFEADF; background: #fff; color: #2B2F36; font-size: 12px; cursor: pointer; display: inline-flex; align-items: center; justify-content: center; }
.sop-pg.active { background: var(--blue); color: #fff; border-color: var(--blue); }
.sop-pg.disabled { opacity: 0.45; cursor: not-allowed; }
.sop-state { padding: 46px 0; text-align: center; font-size: 13px; color: #9B978D; }
.sop-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(360px, 1fr)); gap: 16px; }
.sop-card { padding: 18px 18px 14px; cursor: pointer; transition: all 0.16s; }
.sop-card:hover { transform: translateY(-2px); box-shadow: 0 16px 34px rgba(60, 100, 190, 0.12); border-color: #E9EFFF; }
.sc-head { display: flex; align-items: flex-start; gap: 11px; }
.sc-icon { width: 40px; height: 40px; border-radius: 11px; background: linear-gradient(140deg, #E9EFFF, #E9EFFF); color: #1657E9; display: inline-flex; align-items: center; justify-content: center; flex: none; }
.sc-title-wrap { flex: 1; min-width: 0; }
.sc-title { font-size: 15.5px; font-weight: 700; color: #0F42BC; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.sc-scene { margin-top: 3px; font-size: 12px; color: #77736A; }
.sc-status { font-size: 11.5px; padding: 2px 9px; border-radius: 999px; background: #FAEFD9; color: #DE5327; white-space: nowrap; }
.sc-status.on { background: #E1F2ED; color: #0E8A76; }
.sc-desc { margin-top: 10px; min-height: 40px; font-size: 12.5px; color: #77736A; line-height: 1.7; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.sc-metrics { display: grid; grid-template-columns: repeat(4, 1fr); gap: 8px; margin-top: 12px; background: #FAF8F3; border-radius: 10px; padding: 10px 8px; }
.sc-metrics > div { text-align: center; }
.sc-metrics b { display: block; font-size: 17px; color: #0F42BC; font-weight: 800; }
.sc-metrics span { font-size: 11px; color: #9B978D; }
.sc-foot { display: flex; align-items: center; justify-content: space-between; margin-top: 12px; padding-top: 10px; border-top: 1px dashed #FAF8F3; }
.sc-time { font-size: 11.5px; color: #9B978D; }
.sc-ops { display: flex; align-items: center; gap: 6px; }
.sc-ops .link { color: var(--blue); font-size: 12.5px; }
.sc-ops .icon-btn { color: #9B978D; width: 28px; height: 28px; border-radius: 7px; display: inline-flex; align-items: center; justify-content: center; }
.sc-ops .icon-btn.danger:hover { background: #FDECEA; color: #C0392B; }
.sop-form { display: flex; flex-direction: column; gap: 13px; }
.sf-row { display: flex; flex-direction: column; gap: 6px; font-size: 12.5px; color: #77736A; }
.sf-label { font-weight: 600; color: #2B2F36; }
.sf-label.req::before { content: '* '; color: #C0392B; }
.sf-ipt { height: 38px; border-radius: 9px; }
.sf-ipt.short { width: 96px; }
.sf-ta { height: auto; padding: 9px 11px; border-radius: 9px; resize: vertical; line-height: 1.7; }
</style>
