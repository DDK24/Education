<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { ChevronDown, ChevronLeft, ChevronRight } from 'lucide-vue-next'

const props = withDefaults(
  defineProps<{ total: number; page: number; pageSize?: number; pageSizes?: number[] }>(),
  { pageSize: 20, pageSizes: () => [5, 10, 20, 50] }
)
const emit = defineEmits<{
  (e: 'update:page', v: number): void
  (e: 'update:pageSize', v: number): void
}>()

const pages = computed(() => Math.max(1, Math.ceil(props.total / props.pageSize)))
const jump = ref('')
watch(
  () => props.total,
  () => {
    if (props.page > pages.value) emit('update:page', pages.value)
  }
)
const pageList = computed(() => {
  const total = pages.value
  const cur = props.page
  const list: number[] = []
  const start = Math.max(1, Math.min(cur - 2, total - 4))
  for (let i = start; i < start + 5 && i <= total; i++) list.push(i)
  return list
})
function go(p: number) {
  const n = Math.min(pages.value, Math.max(1, p))
  if (n !== props.page) emit('update:page', n)
}
function onJump() {
  const n = parseInt(jump.value, 10)
  if (!isNaN(n)) go(n)
  jump.value = ''
}
</script>

<template>
  <div class="pagination">
    <span class="pg-total">共 {{ total }} 条</span>
    <div class="pg-size">
      <select :value="pageSize" @change="emit('update:pageSize', Number(($event.target as HTMLSelectElement).value))">
        <option v-for="s in pageSizes" :key="s" :value="s">{{ s }}条/页</option>
      </select>
      <ChevronDown :size="12" class="pg-size-arrow" />
    </div>
    <button class="pg-num" :class="{ disabled: page <= 1 }" @click="go(page - 1)"><ChevronLeft :size="14" /></button>
    <button v-for="p in pageList" :key="p" class="pg-num" :class="{ active: p === page }" @click="go(p)">{{ p }}</button>
    <button class="pg-num" :class="{ disabled: page >= pages }" @click="go(page + 1)"><ChevronRight :size="14" /></button>
    <span class="pg-jump">前往 <input v-model="jump" @keyup.enter="onJump" @blur="onJump" /> 页</span>
  </div>
</template>

<style scoped>
.pg-size {
  position: relative;
  display: inline-flex;
  align-items: center;
  margin-right: 6px;
}
.pg-size select {
  appearance: none;
  height: 30px;
  border: 1px solid #e6ebf4;
  border-radius: 6px;
  background: #fff;
  padding: 0 24px 0 10px;
  color: var(--ink-2);
  cursor: pointer;
  outline: none;
}
.pg-size-arrow {
  position: absolute;
  right: 7px;
  color: #9aa6ba;
  pointer-events: none;
}
</style>
