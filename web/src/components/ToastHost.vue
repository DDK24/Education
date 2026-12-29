<script setup lang="ts">
import { CheckCircle2, Info, XCircle } from 'lucide-vue-next'
import { toasts } from '@/composables/feedback'
</script>

<template>
  <teleport to="body">
    <transition-group name="toast" tag="div" class="toast-host">
      <div v-for="t in toasts" :key="t.id" class="toast" :class="t.type">
        <CheckCircle2 v-if="t.type === 'success'" :size="15" />
        <XCircle v-else-if="t.type === 'error'" :size="15" />
        <Info v-else :size="15" />
        <span>{{ t.text }}</span>
      </div>
    </transition-group>
  </teleport>
</template>

<style scoped>
.toast-host {
  position: fixed;
  top: 26px;
  left: 50%;
  transform: translateX(-50%);
  z-index: 3000;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 8px;
  pointer-events: none;
}
.toast {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 9px 16px;
  border-radius: 10px;
  background: #fff;
  color: var(--ink);
  font-size: 13px;
  box-shadow: 0 8px 28px rgba(40, 66, 130, 0.16);
  border: 1px solid #E9EFFF;
}
.toast.success { color: #0E8A76; border-color: #E1F2ED; background: #E1F2ED; }
.toast.error { color: #C0392B; border-color: #FDECEA; background: #FDECEA; }
.toast.info { color: #1657E9; border-color: #E9EFFF; background: #FAF8F3; }
.toast-enter-active, .toast-leave-active { transition: all 0.22s ease; }
.toast-enter-from, .toast-leave-to { opacity: 0; transform: translateY(-8px); }
</style>
