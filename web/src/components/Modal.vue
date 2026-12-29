<script setup lang="ts">
import { onMounted, onUnmounted } from 'vue'
import { X } from 'lucide-vue-next'

const props = withDefaults(
  defineProps<{
    modelValue: boolean
    title?: string
    width?: string
    closable?: boolean
    maskClosable?: boolean
    padding?: string
  }>(),
  { width: '620px', closable: true, maskClosable: true, padding: '24px 28px 22px' }
)
const emit = defineEmits<{ (e: 'update:modelValue', v: boolean): void }>()
function close() {
  emit('update:modelValue', false)
}
function onKey(e: KeyboardEvent) {
  if (e.key === 'Escape' && props.modelValue && props.closable) close()
}
onMounted(() => window.addEventListener('keydown', onKey))
onUnmounted(() => window.removeEventListener('keydown', onKey))
</script>

<template>
  <teleport to="body">
    <transition name="fade">
      <div v-if="modelValue" class="overlay" @mousedown.self="props.maskClosable && close()">
        <transition name="pop" appear>
          <div class="modal-box" :style="{ width }" @mousedown.stop>
            <slot name="header">
              <div class="modal-head">
                <span class="modal-title">{{ title }}</span>
                <button v-if="closable" class="modal-close" @click="close"><X :size="18" /></button>
              </div>
            </slot>
            <div class="modal-body" :style="{ padding }">
              <slot />
            </div>
            <div v-if="$slots.footer" class="modal-foot">
              <slot name="footer" />
            </div>
          </div>
        </transition>
      </div>
    </transition>
  </teleport>
</template>

<style scoped>
.modal-box {
  max-width: calc(100vw - 40px);
  max-height: calc(100vh - 48px);
  background: #fffdf9;
  border: 1px solid #e1dbcb;
  border-radius: 20px;
  box-shadow: 0 30px 80px rgba(23, 23, 28, 0.24);
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.modal-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 22px 26px 8px;
  flex: none;
}
.modal-title { font-size: 18px; font-weight: 700; color: var(--ink); }
.modal-close {
  width: 30px;
  height: 30px;
  border-radius: 9px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  color: #9b978d;
}
.modal-close:hover { background: #efeae0; color: var(--ink); }
.modal-body { overflow-y: auto; flex: 1; }
.modal-foot {
  flex: none;
  padding: 12px 26px 20px;
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}
</style>
