<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { Check, ChevronDown, Headphones, MessagesSquare, TrendingUp, X } from 'lucide-vue-next'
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

const ICON_MAP: Record<string, any> = { trend: TrendingUp, headset: Headphones, chat: MessagesSquare }

const tab = ref('通用')
const saving = ref(false)
const form = reactive({ name: '', group: '未分组', agentKey: '' })

watch(
  () => props.modelValue,
  (v) => {
    if (!v) return
    const s = props.script
    if (s) {
      tab.value = s.agentCategory || '通用'
      form.name = s.name
      form.group = s.group || '未分组'
      form.agentKey = s.agentKey || 'online_cs'
    } else {
      tab.value = '通用'
      form.name = ''
      form.group = '未分组'
      form.agentKey = 'online_cs'
    }
  }
)

const currentTab = computed(() => AGENT_TABS.find((t) => t.key === tab.value) || AGENT_TABS[0])
const selectedCard = computed(() => currentTab.value.cards.find((c) => c.key === form.agentKey))

function switchTab(key: string) {
  tab.value = key
  const t = AGENT_TABS.find((x) => x.key === key)
  if (t && !t.cards.some((c) => c.key === form.agentKey)) {
    form.agentKey = t.cards[0]?.key || ''
  }
}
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
  <Modal
    :model-value="modelValue"
    width="620px"
    :padding="'4px 26px 0'"
    :mask-closable="false"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <template #header>
      <div class="dlg-head">
        <span class="dlg-title">编辑剧本</span>
        <button class="dlg-close" @click="close"><X :size="18" /></button>
      </div>
    </template>

    <div class="form">
      <label class="req name-label">剧本名称</label>
      <div class="name-row">
        <div class="sel-wrap group-sel">
          <select v-model="form.group" class="sel">
            <option>未分组</option>
            <option>理财产品</option>
            <option>保险客服</option>
            <option>新人培训</option>
          </select>
          <ChevronDown :size="14" class="sel-arrow" />
        </div>
        <div class="name-input">
          <input v-model="form.name" maxlength="100" placeholder="请输入剧本名称" />
          <span class="name-count">{{ form.name.length }}/100</span>
        </div>
      </div>

      <div class="agent-label req">
        智能体 <span class="help-dot">?</span>
      </div>
      <div class="agent-tabs">
        <button
          v-for="t in AGENT_TABS"
          :key="t.key"
          class="agent-tab"
          :class="{ active: tab === t.key }"
          @click="switchTab(t.key)"
        >
          {{ t.label }}
        </button>
      </div>
      <div class="agent-grid">
        <button
          v-for="c in currentTab.cards"
          :key="c.key"
          class="agent-card"
          :class="{ selected: form.agentKey === c.key }"
          @click="form.agentKey = c.key"
        >
          <div class="ac-ico"><component :is="ICON_MAP[c.icon]" :size="17" /></div>
          <div class="ac-main">
            <div class="ac-name">{{ c.name }}</div>
            <div class="ac-desc">{{ c.desc }}</div>
          </div>
          <span v-if="form.agentKey === c.key" class="ac-check"><Check :size="13" /></span>
        </button>
      </div>
    </div>

    <template #footer>
      <button class="pill-btn white" @click="close">取消</button>
      <button class="pill-btn" :disabled="saving" @click="confirm">确定</button>
    </template>
  </Modal>
</template>

<style scoped>
.dlg-head { display: flex; align-items: center; justify-content: space-between; padding: 20px 0 12px; }
.dlg-title { font-size: 17px; font-weight: 700; color: var(--ink); }
.dlg-close { width: 28px; height: 28px; border-radius: 8px; display: inline-flex; align-items: center; justify-content: center; color: #8e9bb0; }
.dlg-close:hover { background: #f2f5fb; }
.form { padding: 4px 0 6px; }
.name-label { display: block; font-size: 13px; color: #46566e; margin-bottom: 8px; }
.name-row { display: flex; gap: 10px; margin-bottom: 18px; }
.group-sel { width: 112px; flex: none; }
.name-input {
  flex: 1; display: flex; align-items: center; border: 1px solid #e3e9f3; border-radius: 8px; padding: 0 12px;
  transition: border-color 0.15s, box-shadow 0.15s; background: #fff;
}
.name-input:focus-within { border-color: var(--blue); box-shadow: 0 0 0 3px rgba(47, 107, 255, 0.1); }
.name-input input { flex: 1; border: none; outline: none; height: 34px; font-size: 13.5px; background: transparent; }
.name-count { font-size: 11.5px; color: #a7b2c4; }
.agent-label { font-size: 13px; color: #46566e; margin-bottom: 8px; display: flex; align-items: center; gap: 5px; }
.agent-tabs { display: flex; align-items: center; gap: 22px; border-bottom: 1px solid #eef2f8; padding-bottom: 0; margin-bottom: 14px; }
.agent-tab { position: relative; padding: 6px 2px 9px; font-size: 13px; color: #6d7c93; }
.agent-tab:hover { color: var(--blue); }
.agent-tab.active { color: var(--blue); font-weight: 600; }
.agent-tab.active::after { content: ""; position: absolute; left: 0; right: 0; bottom: -1px; height: 2px; background: var(--blue); border-radius: 2px; }
.agent-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; padding-bottom: 6px; }
.agent-card {
  position: relative; display: flex; align-items: flex-start; gap: 10px; text-align: left; padding: 14px 14px 14px;
  border-radius: 12px; background: #f7f9fd; border: 1.5px solid transparent; transition: all 0.15s; min-height: 92px;
}
.agent-card:hover { background: #f2f6ff; }
.agent-card.selected { background: #f3f7ff; border-color: var(--blue); box-shadow: 0 4px 14px rgba(47, 107, 255, 0.1); }
.ac-ico {
  width: 30px; height: 30px; border-radius: 9px; background: #e7f0ff; color: var(--blue);
  display: flex; align-items: center; justify-content: center; flex: none; margin-top: 1px;
}
.ac-name { font-size: 13.5px; font-weight: 600; color: #27364d; margin-bottom: 4px; }
.ac-desc { font-size: 11.5px; color: #8b98ac; line-height: 1.6; display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; }
.ac-check {
  position: absolute; right: -2px; top: -2px; width: 20px; height: 20px; border-radius: 0 10px 0 10px;
  background: var(--blue); color: #fff; display: flex; align-items: center; justify-content: center;
}
</style>
