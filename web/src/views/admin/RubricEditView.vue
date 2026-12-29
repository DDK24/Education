<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { onBeforeRouteLeave } from 'vue-router'
import { useRoute, useRouter } from 'vue-router'
import {
  ChevronDown,
  ChevronLeft,
  Eye,
  Plus,
  RotateCcw,
  Tag,
  Trash2,
} from 'lucide-vue-next'
import RadarChart from '@/components/RadarChart.vue'
import { api } from '@/api'
import type { DimRule, Rubric, RubricDim } from '@/api/types'
import { toast, confirmDialog } from '@/composables/feedback'
import { confirmLeave } from '@/composables/useUnsavedGuard'
import { clone } from '@/utils/clone'

const ALL_TAGS = [
  '价格敏感',
  '风险厌恶',
  '犹豫观望',
  '决策果断',
  '注重收益',
  '关注合规',
  '有家庭责任',
  '年轻客群',
  '企业主',
  '已持有同类产品',
]

const route = useRoute()
const router = useRouter()
const scriptId = Number(route.params.id)

const rubric = ref<Rubric | null>(null)
const saving = ref(false)
const testText = ref('')
const testing = ref(false)
const nodeScore = ref(0)
const previewByName = ref<Record<string, number>>({})
const testRecords = ref<{ id: number; text: string; nodeScore: number; scores: { dim: string; score: number }[] }[]>([])
let recordId = 0
const tagPopover = ref<string | null>(null)
const savedSnapshot = ref('')

const dimLabels = computed(() => rubric.value?.dims.map((d) => d.name) || [])
const dirty = computed(() => !!savedSnapshot.value && !!rubric.value && JSON.stringify(rubric.value) !== savedSnapshot.value)
onBeforeRouteLeave(async () => {
  if (!dirty.value) return true
  return await confirmLeave(() => dirty.value, '能力雷达有未保存的修改，确定离开吗？')
})
const previewValues = computed(() => (rubric.value?.dims || []).map((d) => previewByName.value[d.name] ?? 0))

onMounted(async () => {
  try {
    const list = await api.listScripts()
    const script = list.find((s) => s.id === scriptId)
    if (!script) {
      toast('剧本不存在，无法编辑能力雷达', 'error')
      router.replace('/admin/scripts')
      return
    }
    rubric.value = clone(script.rubric)
    savedSnapshot.value = JSON.stringify(rubric.value)
  } catch (e: any) {
    toast(e.message || '加载失败', 'error')
  }
})

function addDim() {
  if (!rubric.value) return
  const n = rubric.value.dims.length + 1
  const dim: RubricDim = {
    id: `dim-${Date.now()}`,
    name: `新增能力指标${n}`,
    initScore: 0,
    maxScore: 100,
    model: '叠加计分',
    rules: [
      {
        id: `rule-${Date.now()}`,
        condition: '大模型自定义',
        prompt: '',
      },
    ],
  }
  rubric.value.dims.push(dim)
  toast('已新增一个一级能力指标')
}
async function removeDim(idx: number) {
  if (!rubric.value) return
  const dim = rubric.value.dims[idx]
  const ok = await confirmDialog({
    title: '删除能力指标',
    message: `确定删除能力指标「${dim.name || '未命名'}」及其 ${dim.rules.length} 条二级评分规则吗？`,
    okText: '删除',
    danger: true,
  })
  if (ok && rubric.value) rubric.value.dims.splice(idx, 1)
}
function addRule(dim: RubricDim) {
  dim.rules.push({ id: `rule-${Date.now()}`, condition: '大模型自定义', prompt: '' })
}
function removeRule(dim: RubricDim, idx: number) {
  dim.rules.splice(idx, 1)
}
async function save() {
  if (!rubric.value) return
  if (!rubric.value.name.trim()) {
    toast('请输入能力雷达名称', 'error')
    return
  }
  for (const d of rubric.value.dims) {
    if (!d.name.trim()) {
      toast('能力指标名称不能为空', 'error')
      return
    }
  }
  saving.value = true
  try {
    const res = await api.saveRubric(scriptId, clone(rubric.value))
    rubric.value = clone(res)
    savedSnapshot.value = JSON.stringify(rubric.value)
    toast('保存成功', 'success')
  } catch (e: any) {
    toast(e.message || '保存失败', 'error')
  } finally {
    saving.value = false
  }
}
async function goBack() {
  if (!(await confirmLeave(() => dirty.value, '能力雷达有未保存的修改，确定离开吗？'))) return
  if (route.query.from === 'ops') router.push('/admin/ops')
  else router.push({ path: '/admin/scripts', query: { edit: String(scriptId) } })
}
async function runTest() {
  if (testing.value || !rubric.value) return
  const text = testText.value.trim()
  if (!text) {
    toast('请输入测试文本', 'error')
    return
  }
  testing.value = true
  try {
    // 草稿测试：直接提交当前编辑中的能力雷达（无需先保存）
    const temp = await api.testRubric(scriptId, text, clone(rubric.value))
    const scores = temp.scores.length
      ? temp.scores.map((s, i) => ({
          dim: rubric.value!.dims[i]?.name || s.dim,
          score: Math.min(rubric.value!.dims[i]?.maxScore || 100, Math.round(s.score)),
        }))
      : rubric.value.dims.map((d) => ({ dim: d.name, score: 0 }))
    const avg = Math.round((scores.reduce((a, b) => a + b.score, 0) / Math.max(1, scores.length)) * 10) / 10
    nodeScore.value = avg
    const map: Record<string, number> = {}
    scores.forEach((s) => (map[s.dim] = s.score))
    previewByName.value = map
    testRecords.value.unshift({ id: ++recordId, text, nodeScore: avg, scores })
    testText.value = ''
  } catch (e: any) {
    toast(e.message || '测试失败，请重试', 'error')
  } finally {
    testing.value = false
  }
}
function clearTests() {
  testRecords.value = []
  previewByName.value = {}
  nodeScore.value = 0
}
function resetPreview() {
  previewByName.value = {}
  nodeScore.value = 0
  toast('已重置能力雷达预览')
}
function openTagPicker(dim: RubricDim) {
  if (!dim.rules.length) addRule(dim)
  const rule = dim.rules[0]
  rule.condition = '标签'
  tagPopover.value = tagPopover.value === rule.id ? null : rule.id
}
function toggleTag(rule: DimRule, tag: string) {
  const list = rule.tagIds ? [...rule.tagIds] : []
  const idx = list.indexOf(tag)
  if (idx >= 0) list.splice(idx, 1)
  else list.push(tag)
  rule.tagIds = list
}
function removeTag(rule: DimRule, tag: string) {
  rule.tagIds = (rule.tagIds || []).filter((t) => t !== tag)
}
</script>

<template>
  <div class="rp page-pad">
    <div class="rp-head">
      <button class="rp-back" @click="goBack"><ChevronLeft :size="16" /> 返回</button>
      <div class="rp-title">编辑能力雷达</div>
      <span class="rp-head-space"></span>
    </div>

    <div v-if="rubric" class="rp-body">
      <div class="rp-main card">
        <div class="rp-topline">
          <div class="name-field">
            <label class="req">能力雷达名称</label>
            <input v-model="rubric.name" class="ipt name-ipt" maxlength="30" placeholder="请输入能力雷达名称" />
          </div>
          <div class="rp-actions">
            <button class="btn btn-primary" @click="addDim"><Plus :size="14" /> 能力指标</button>
            <button class="btn btn-primary" :disabled="saving" @click="save">
              <span v-if="saving" class="spinner" style="border-top-color: #fff; border-color: rgba(255, 255, 255, 0.4)" />
              保存
            </button>
          </div>
        </div>

        <div class="dim-list">
          <div v-for="(dim, di) in rubric.dims" :key="dim.id" class="dim-card">
            <div class="dim-fields">
              <div class="df grow">
                <label class="req">能力指标名称</label>
                <input v-model="dim.name" class="ipt" placeholder="请输入能力指标名称" />
              </div>
              <div class="df w72">
                <label class="req">初始分</label>
                <input v-model.number="dim.initScore" type="number" class="ipt" min="0" />
              </div>
              <div class="df w72">
                <label class="req">最高分</label>
                <input v-model.number="dim.maxScore" type="number" class="ipt" min="0" />
              </div>
              <div class="df w150">
                <label class="req">计分模型 <span class="help-dot" title="能力维度得分的基础合成方式">?</span></label>
                <div class="sel-wrap">
                  <select v-model="dim.model" class="sel">
                    <option>叠加计分</option>
                    <option>最大值计分</option>
                    <option>平均值计分</option>
                  </select>
                  <ChevronDown :size="14" class="sel-arrow" />
                </div>
              </div>
              <button class="icon-btn danger dim-del" title="删除指标" @click="removeDim(di)"><Trash2 :size="15" /></button>
            </div>

            <div class="dim-title">
              <span class="dim-num">{{ di + 1 }}.</span>
              <b>{{ dim.name || '未命名能力指标' }}</b>
            </div>

            <div v-for="(rule, ri) in dim.rules" :key="rule.id" class="rule-card">
              <div class="rule-row">
                <span class="when">当</span>
                <div class="sel-wrap cond">
                  <select v-model="rule.condition" class="sel">
                    <option>大模型自定义</option>
                    <option>标签</option>
                  </select>
                  <ChevronDown :size="14" class="sel-arrow" />
                </div>
                <div class="prompt-wrap">
                  <textarea
                    v-model="rule.prompt"
                    class="ta prompt-ta"
                    rows="4"
                    maxlength="1000"
                    placeholder="请输入评分提示词（满分100分），可引用 {对话内容}、{标签} 等变量"
                  ></textarea>
                  <div class="counter">{{ rule.prompt.length }}/1000</div>
                </div>
                <button v-if="dim.rules.length > 1" class="icon-btn danger rule-del" title="删除规则" @click="removeRule(dim, ri)">
                  <Trash2 :size="14" />
                </button>
              </div>
              <div v-if="rule.tagIds?.length" class="rule-tags">
                <span v-for="t in rule.tagIds" :key="t" class="rule-tag">
                  <Tag :size="11" /> {{ t }}
                  <button type="button" @click="removeTag(rule, t)">×</button>
                </span>
              </div>
              <div class="rule-after">执行后，返回得分结果；</div>
              <transition name="fade">
                <div v-if="tagPopover === rule.id" class="tag-pop">
                  <div class="tag-pop-title">选择客户 / 会话标签（条件为「标签」时生效）</div>
                  <div class="tag-pop-list">
                    <button
                      v-for="t in ALL_TAGS"
                      :key="t"
                      type="button"
                      class="tag-opt"
                      :class="{ on: rule.tagIds?.includes(t) }"
                      @click="toggleTag(rule, t)"
                    >
                      {{ t }}
                    </button>
                  </div>
                  <div class="tag-pop-foot">
                    <span>已选 {{ rule.tagIds?.length || 0 }} 个标签</span>
                    <button type="button" class="link" @click="tagPopover = null">完成</button>
                  </div>
                </div>
              </transition>
            </div>

            <div class="dim-foot">
              <button class="tag-link" @click="openTagPicker(dim)"><Tag :size="13" /> 标签</button>
              <button class="add-sub" @click="addRule(dim)"><Plus :size="14" /> 添加二级能力指标</button>
              <span class="dim-foot-space"></span>
            </div>
          </div>

          <button class="add-dim" @click="addDim"><Plus :size="15" /> 新增一级能力指标</button>
        </div>
      </div>

      <aside class="rp-side">
        <div class="side-card preview-card">
          <div class="sc-head">
            <span class="sc-title"><Eye :size="15" /> 能力雷达预览</span>
            <button class="link" @click="resetPreview"><RotateCcw :size="12" /> 重置</button>
          </div>
          <div class="node-score">节点能力得分 <b class="num">{{ nodeScore.toFixed(1) }}分</b></div>
          <div class="radar-wrap">
            <RadarChart :labels="dimLabels" :values="previewValues" :size="256" />
          </div>
        </div>

        <div class="side-card test-card">
          <div class="sc-head">
            <span class="sc-title">能力雷达测试</span>
            <button class="link plain" @click="clearTests">清空记录</button>
          </div>
          <div class="test-list">
            <template v-if="testRecords.length">
              <div v-for="rec in testRecords" :key="rec.id" class="test-record">
                <div class="tr-q">{{ rec.text }}</div>
                <div class="tr-res">
                  <span class="tr-score">{{ rec.nodeScore.toFixed(1) }}分</span>
                  <span class="tr-tags">
                    <span v-for="s in rec.scores" :key="s.dim">{{ s.dim }} {{ s.score }}</span>
                  </span>
                </div>
              </div>
            </template>
            <div v-else class="empty test-empty">
              <div class="empty-ico"><Eye :size="18" /></div>
              <span>暂无数据</span>
            </div>
          </div>
          <div class="test-input">
            <input
              v-model="testText"
              placeholder="请输入，并按Enter发送"
              maxlength="500"
              @keyup.enter="runTest"
            />
            <button class="btn btn-primary send-test" :disabled="testing" @click="runTest">
              <span v-if="testing" class="spinner" style="border-top-color: #fff; border-color: rgba(255, 255, 255, 0.4)" />
              发送
            </button>
          </div>
        </div>
      </aside>
    </div>

    <div v-else class="rp-loading"><span class="spinner" /> 正在加载能力雷达配置…</div>
  </div>
</template>

<style scoped>
.rp { min-height: calc(100vh - 80px); }
.rp-head { display: flex; align-items: center; height: 46px; margin: 0 4px 8px; }
.rp-back { display: inline-flex; align-items: center; gap: 2px; font-size: 13px; color: #2B2F36; }
.rp-back:hover { color: var(--blue); }
.rp-title { flex: 1; text-align: center; font-size: 16px; font-weight: 700; color: #0F42BC; }
.rp-head-space { width: 56px; }
.rp-body { display: flex; gap: 18px; align-items: flex-start; }
.rp-main { flex: 1; min-width: 0; padding: 22px 26px 26px; min-height: 760px; }
.rule-card { position: relative; }
.rule-tags { display: flex; flex-wrap: wrap; gap: 5px; margin-top: 6px; }
.rule-tag { display: inline-flex; align-items: center; gap: 3px; font-size: 11px; background: #E9EFFF; color: #1657E9; border-radius: 999px; padding: 2px 5px 2px 8px; }
.rule-tag button { border: none; background: transparent; color: #1657E9; cursor: pointer; font-size: 12px; line-height: 1; padding: 0 2px; }
.tag-pop { position: absolute; left: 52px; top: calc(100% - 8px); z-index: 30; width: 330px; background: #fff; border-radius: 12px; padding: 12px; box-shadow: 0 14px 38px rgba(40, 62, 130, 0.18); border: 1px solid #FAF8F3; }
.tag-pop-title { font-size: 12px; font-weight: 700; color: #2B2F36; margin-bottom: 8px; }
.tag-pop-list { display: flex; flex-wrap: wrap; gap: 6px; }
.tag-opt { height: 26px; padding: 0 10px; border-radius: 999px; border: 1px solid #EFEADF; background: #fff; font-size: 11.5px; color: #2B2F36; cursor: pointer; }
.tag-opt:hover { border-color: #5B8BF0; color: #1657E9; }
.tag-opt.on { background: #E9EFFF; border-color: #1657E9; color: #1657E9; font-weight: 600; }
.tag-pop-foot { display: flex; align-items: center; justify-content: space-between; margin-top: 10px; padding-top: 8px; border-top: 1px dashed #FAF8F3; font-size: 11.5px; color: #77736A; }
.rp-topline { display: flex; align-items: flex-end; justify-content: space-between; gap: 18px; margin-bottom: 18px; }
.name-field { display: flex; align-items: center; gap: 10px; }
.name-field label { font-size: 13px; color: #2B2F36; white-space: nowrap; }
.name-ipt { width: 220px; background: #FAF8F3; border-color: #FAF8F3; }
.rp-actions { display: flex; gap: 10px; }
.rp-actions .btn { height: 34px; border-radius: 6px; padding: 0 16px; }

.dim-list { display: flex; flex-direction: column; gap: 16px; }
.dim-card {
  border: 1px solid #FAF8F3; border-radius: 12px; background: #FAF8F3; padding: 16px 18px 4px;
  box-shadow: 0 4px 14px rgba(70, 96, 160, 0.035);
}
.dim-fields { display: flex; align-items: flex-end; gap: 10px; flex-wrap: wrap; }
.df { display: flex; flex-direction: column; gap: 5px; }
.df label { font-size: 12.5px; color: #2B2F36; display: flex; align-items: center; gap: 4px; }
.df .ipt { height: 34px; background: #fff; }
.df.grow { flex: 1; min-width: 150px; }
.df.w72 { width: 76px; flex: none; }
.df.w150 { width: 148px; flex: none; }
.dim-del { margin-bottom: 4px; }
.dim-title { display: flex; align-items: center; gap: 6px; margin: 14px 0 8px; font-size: 14.5px; color: #0F42BC; }
.dim-num { font-weight: 700; }
.rule-card {
  border-radius: 10px; background: #FAF8F3; border: 1px solid #FAF8F3; padding: 12px 14px 8px; margin-bottom: 10px;
}
.rule-row { display: flex; align-items: flex-start; gap: 10px; }
.when { font-size: 13.5px; color: #2B2F36; padding-top: 8px; flex: none; font-weight: 600; }
.cond { width: 134px; flex: none; }
.cond .sel { height: 34px; background: #fff; font-size: 13px; }
.prompt-wrap { flex: 1; min-width: 0; }
.prompt-ta { background: #fff; border-color: #EFEADF; font-size: 13px; line-height: 1.75; }
.rule-del { margin-top: 4px; }
.rule-after { font-size: 12.5px; color: #2B2F36; padding: 8px 0 2px 34px; }
.dim-foot { display: flex; align-items: center; gap: 16px; padding: 6px 0 8px; }
.tag-link { display: inline-flex; align-items: center; gap: 4px; font-size: 12.5px; color: #1657E9; }
.tag-link:hover { color: var(--blue); }
.add-sub {
  flex: 1; display: inline-flex; align-items: center; justify-content: center; gap: 5px; height: 34px;
  color: #1657E9; font-size: 13px; border-radius: 8px;
}
.add-sub:hover { background: #E9EFFF; color: var(--blue); }
.dim-foot-space { width: 30px; }
.add-dim {
  width: 100%; height: 40px; border: 1px dashed #C7D8FB; border-radius: 10px; color: #1657E9; font-size: 13px;
  display: flex; align-items: center; justify-content: center; gap: 5px; background: #FAF8F3; margin-bottom: 8px;
}
.add-dim:hover { border-color: var(--blue); color: var(--blue); background: #FAF8F3; }

.rp-side { width: 386px; flex: none; display: flex; flex-direction: column; gap: 16px; position: sticky; top: 8px; }
.side-card { background: #fff; border-radius: 16px; box-shadow: var(--shadow); border: 1px solid rgba(255, 255, 255, 0.9); padding: 16px 18px; }
.sc-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 12px; }
.sc-title { display: inline-flex; align-items: center; gap: 6px; font-size: 15px; font-weight: 700; color: #0F42BC; }
.node-score { font-size: 12.5px; color: #77736A; padding: 2px 2px 0; }
.node-score b { color: #77736A; font-weight: 600; margin-left: 4px; font-size: 13px; }
.radar-wrap { display: flex; justify-content: center; padding: 6px 0 2px; }

.test-card { display: flex; flex-direction: column; min-height: 348px; }
.test-list { flex: 1; overflow-y: auto; max-height: 280px; min-height: 168px; margin-bottom: 10px; }
.test-empty { padding: 44px 0 30px; }
.test-record { padding: 9px 10px; border-radius: 8px; background: #FAF8F3; margin-bottom: 8px; }
.tr-q { font-size: 12px; color: #2B2F36; line-height: 1.6; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.tr-res { display: flex; flex-direction: column; align-items: flex-start; gap: 5px; margin-top: 6px; }
.tr-score { font-size: 13px; font-weight: 700; color: var(--blue); white-space: nowrap; }
.tr-tags { display: flex; flex-wrap: wrap; gap: 4px; font-size: 11px; color: #77736A; line-height: 1.5; }
.tr-tags span { background: #FAF8F3; border-radius: 4px; padding: 1px 5px; white-space: nowrap; }
.test-input { display: flex; align-items: center; gap: 8px; border: 1px solid #EFEADF; border-radius: 10px; padding: 5px 6px 5px 12px; background: #FAF8F3; }
.test-input input { flex: 1; border: none; outline: none; font-size: 12.5px; background: transparent; min-width: 0; }
.test-input input::placeholder { color: #9B978D; }
.send-test { height: 30px; padding: 0 14px; border-radius: 6px; font-size: 12.5px; }
.rp-loading { display: flex; align-items: center; justify-content: center; gap: 8px; padding: 80px 0; color: #77736A; font-size: 13px; }

/* Figma 对齐：剧本编辑页头 */
.rp-head { height: auto; margin: 0 0 18px; gap: 12px; align-items: center; }
.rp-back { height: 34px; padding: 0 10px 0 4px; border-radius: 9px; color: #77736a; font-weight: 600; }
.rp-back:hover { background: #eae5d9; color: #16181c; }
.rp-title { text-align: left; font-size: 24px; font-weight: 700; color: #16181c; }
.rp-head-space { display: none; }
.rp-main { padding: 26px 28px 28px; border-radius: 16px; }
</style>
