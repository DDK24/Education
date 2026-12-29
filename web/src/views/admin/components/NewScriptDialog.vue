<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { ChevronDown, X } from 'lucide-vue-next'
import Modal from '@/components/Modal.vue'
import { api } from '@/api'
import type { Script } from '@/api/types'
import { AGENT_TABS } from '@/data/constants'
import { toast } from '@/composables/feedback'

const props = defineProps<{ modelValue: boolean; script?: Script | null }>()
const emit = defineEmits<{
  (e: 'update:modelValue', v: boolean): void
  (e: 'created', s: Script): void
  (e: 'updated', s: Script): void
}>()

const tab = ref('通用')
const saving = ref(false)
const form = reactive({ name: '', group: '未分组', agentKey: 'online_marketing' })

const agentOptions = computed(() =>
  AGENT_TABS.flatMap((t) =>
    t.cards.map((c) => ({
      value: `${t.key}|${c.key}`,
      label: `${t.label} / ${c.name}`,
      tab: t.key,
      cardKey: c.key,
    }))
  )
)

function resolveAgent(category?: string, key?: string) {
  const t = AGENT_TABS.find((x) => x.key === (category || '通用')) || AGENT_TABS[0]
  const card = t.cards.find((c) => c.key === key) || t.cards[0]
  return { tab: t.key, cardKey: card?.key || '' }
}

watch(
  () => props.modelValue,
  (v) => {
    if (!v) return
    const s = props.script
    if (s) {
      const agent = resolveAgent(s.agentCategory, s.agentKey)
      tab.value = agent.tab
      form.name = s.name
      form.group = s.group || '未分组'
      form.agentKey = agent.cardKey
    } else {
      const agent = resolveAgent('通用', 'online_marketing')
      tab.value = agent.tab
      form.name = ''
      form.group = '未分组'
      form.agentKey = agent.cardKey
    }
  }
)

const agentValue = computed({
  get: () => `${tab.value}|${form.agentKey}`,
  set: (v: string) => {
    const found = agentOptions.value.find((o) => o.value === v)
    if (found) {
      tab.value = found.tab
      form.agentKey = found.cardKey
    }
  },
})

const isEdit = computed(() => !!props.script)
const dlgTitle = computed(() => (isEdit.value ? '编辑剧本' : '新建剧本'))
const submitText = computed(() => (isEdit.value ? '保存' : '创建并配置'))

const currentTab = computed(() => AGENT_TABS.find((t) => t.key === tab.value) || AGENT_TABS[0])
const selectedCard = computed(() => currentTab.value.cards.find((c) => c.key === form.agentKey))

function close() {
  emit('update:modelValue', false)
}
async function confirm() {
  if (!form.name.trim()) {
    toast('请输入剧本名称', 'error')
    return
  }
  if (!selectedCard.value) {
    toast('请选择智能体', 'error')
    return
  }
  saving.value = true
  try {
    if (props.script) {
      const updated = await api.updateScript(props.script.id, {
        name: form.name.trim(),
        group: form.group,
        agentCategory: tab.value,
        agentKey: selectedCard.value.key,
        agentType: `${tab.value} / ${selectedCard.value.name}`,
      })
      toast('保存成功', 'success')
      emit('updated', updated)
    } else {
      const created = await api.createScript({
        name: form.name.trim(),
        group: form.group,
        agentCategory: tab.value,
        agentKey: selectedCard.value.key,
        agentName: selectedCard.value.name,
      })
      toast('新建成功', 'success')
      emit('created', created)
    }
    close()
  } catch (e: any) {
    toast(e.message || '操作失败', 'error')
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <Modal :model-value="modelValue" width="580px" padding="0" :mask-closable="false" @update:model-value="emit('update:modelValue', $event)">
    <template #header>
      <div class="m1-head">
        <div>
          <div class="m1-title">{{ dlgTitle }}</div>
          <div class="m1-sub">一个剧本 = 一套可复用的对练场景，建好后进入配置页继续完善</div>
        </div>
        <button class="m1-close" aria-label="关闭" @click="close"><X :size="16" /></button>
      </div>
    </template>

    <div class="m1-body">
      <div class="m1-fld">
        <label class="m1-label">所属智能体 <i>*</i></label>
        <div class="sel-wrap">
          <select v-model="agentValue" class="sel m1-control">
            <option v-for="o in agentOptions" :key="o.value" :value="o.value">{{ o.label }}</option>
          </select>
          <ChevronDown :size="14" class="sel-arrow" />
        </div>
      </div>

      <div class="m1-fld">
        <label class="m1-label">剧本名称 <i>*</i></label>
        <input
          v-model="form.name"
          class="ipt m1-control"
          maxlength="100"
          placeholder="例如：12 月理财新品电话回访"
        />
      </div>

      <div class="m1-fld">
        <label class="m1-label">剧本分组 <i>*</i></label>
        <div class="sel-wrap">
          <select v-model="form.group" class="sel m1-control">
            <option>未分组</option>
            <option>理财产品</option>
            <option>保险客服</option>
            <option>新人培训</option>
          </select>
          <ChevronDown :size="14" class="sel-arrow" />
        </div>
      </div>

      <div class="m1-tip">
        创建后会进入「场景设置」，可以继续配置 AI 客户角色、会话框架、能力雷达与高级设置，全部完成后再发布为会话任务。
      </div>
    </div>

    <div class="m1-foot">
      <button class="m1-btn ghost" @click="close">取消</button>
      <button class="m1-btn primary" :disabled="saving" @click="confirm">{{ submitText }}</button>
    </div>
  </Modal>
</template>

<style scoped>
.m1-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding: 24px 28px 0;
}
.m1-title { font-size: 17px; font-weight: 700; color: var(--ink); line-height: 1.35; }
.m1-sub { margin-top: 4px; font-size: 12px; color: var(--muted); line-height: 1.55; }
.m1-close {
  width: 28px; height: 28px; border-radius: 50%; background: #efeae0; color: #77736a;
  display: inline-flex; align-items: center; justify-content: center; flex: none;
  transition: background 0.15s, color 0.15s;
}
.m1-close:hover { background: #e6e0d2; color: var(--ink); }

.m1-body { padding: 22px 28px 38px; }
.m1-fld { margin-bottom: 6px; }
.m1-label {
  display: flex; align-items: center; gap: 3px; font-size: 12.5px; font-weight: 600;
  color: var(--ink-2); line-height: 17px; margin-bottom: 8px;
}
.m1-label i { font-style: normal; color: #de5327; }
.m1-control { height: 40px; }
.m1-tip {
  margin-top: 11px; padding: 16px; border-radius: 10px; background: var(--blue-soft);
  color: var(--blue); font-size: 12.5px; line-height: 1.75;
}

.m1-foot {
  margin: 0 28px; padding: 13px 0; border-top: 1px solid #eae5d9;
  display: flex; align-items: center; justify-content: flex-end; gap: 10px;
}
.m1-btn {
  height: 38px; padding: 0 16px; border-radius: 10px; font-size: 13.5px; font-weight: 700;
  display: inline-flex; align-items: center; justify-content: center; border: 1px solid transparent;
  transition: all 0.16s ease;
}
.m1-btn.primary { background: var(--blue); color: #fff; }
.m1-btn.primary:hover { background: #1149c9; }
.m1-btn.ghost { background: var(--surface); color: var(--ink-2); border-color: #d3ccba; }
.m1-btn.ghost:hover { color: var(--blue); border-color: var(--blue); }
.m1-btn[disabled] { opacity: 0.5; cursor: not-allowed; }
</style>
