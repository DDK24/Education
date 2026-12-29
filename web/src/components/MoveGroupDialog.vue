<script setup lang="ts">
import { ref, watch } from 'vue'
import { ChevronDown } from 'lucide-vue-next'
import Modal from '@/components/Modal.vue'
import { api } from '@/api'
import type { GroupInfo } from '@/api/types'
import { toast } from '@/composables/feedback'

const props = defineProps<{ modelValue: boolean; kind: 'script' | 'task'; ids: number[] }>()
const emit = defineEmits<{
  (e: 'update:modelValue', v: boolean): void
  (e: 'moved', res: { updated: number; group: string }): void
}>()

const groups = ref<GroupInfo[]>([])
const target = ref('未分组')
const loading = ref(false)
const moving = ref(false)

watch(
  () => props.modelValue,
  async (open) => {
    if (!open) return
    target.value = '未分组'
    loading.value = true
    try {
      groups.value = await api.listGroups(props.kind)
      if (!groups.value.some((g) => g.name === '未分组')) groups.value.unshift({ name: '未分组', count: 0 })
    } catch (e: any) {
      groups.value = [{ name: '未分组', count: 0 }]
    } finally {
      loading.value = false
    }
  }
)

function close() {
  emit('update:modelValue', false)
}

async function confirm() {
  if (!props.ids.length || moving.value) return
  moving.value = true
  try {
    const res =
      props.kind === 'script'
        ? await api.moveScriptsBatch(props.ids, target.value)
        : await api.moveTasksBatch(props.ids, target.value)
    toast(`已将 ${res.updated} 个${props.kind === 'script' ? '剧本' : '任务'}移动到「${res.group}」`, 'success')
    emit('moved', { updated: res.updated, group: res.group })
    close()
  } catch (e: any) {
    toast(e.message || '移动失败', 'error')
  } finally {
    moving.value = false
  }
}
</script>

<template>
  <Modal :model-value="modelValue" title="批量移动分组" width="430px" @update:model-value="emit('update:modelValue', $event)">
    <div class="mg-body">
      <div class="mg-summary">
        已选择 <b>{{ ids.length }}</b> 个{{ kind === 'script' ? '剧本' : '任务' }}，移动到：
      </div>
      <div class="mg-select-wrap">
        <select v-model="target" class="mg-select" :disabled="loading || moving">
          <option v-for="g in groups" :key="g.name" :value="g.name">{{ g.name }}（{{ g.count }}）</option>
        </select>
        <ChevronDown :size="14" class="mg-arrow" />
      </div>
      <div class="mg-tip">如需新建分组，请先关闭此窗口，点击左侧分组栏的「＋」创建。</div>
    </div>
    <template #footer>
      <button class="pill-btn white" @click="close">取消</button>
      <button class="pill-btn" :disabled="moving || loading || !ids.length" @click="confirm">{{ moving ? '移动中…' : '确认移动' }}</button>
    </template>
  </Modal>
</template>

<style scoped>
.mg-body { padding: 6px 0 2px; }
.mg-summary { font-size: 13px; color: #2B2F36; margin-bottom: 10px; }
.mg-summary b { color: var(--blue); font-size: 15px; }
.mg-select-wrap { position: relative; }
.mg-select {
  width: 100%; height: 40px; border: 1px solid #EFEADF; border-radius: 10px; padding: 0 34px 0 12px;
  font-size: 13px; color: #2B2F36; background: #FAF8F3; appearance: none; outline: none;
}
.mg-select:focus { border-color: var(--blue); background: #fff; }
.mg-arrow { position: absolute; right: 12px; top: 13px; color: #9B978D; pointer-events: none; }
.mg-tip { margin-top: 9px; font-size: 11.5px; color: #9B978D; line-height: 1.6; }
</style>
