<script setup lang="ts">
import { closeConfirm, confirmState } from '@/composables/feedback'
</script>

<template>
  <teleport to="body">
    <transition name="fade">
      <div v-if="confirmState.open" class="overlay confirm-overlay" @click.self="closeConfirm(false)">
        <div class="confirm-box">
          <div class="confirm-title">{{ confirmState.title }}</div>
          <div class="confirm-msg">{{ confirmState.message }}</div>
          <div class="confirm-actions">
            <button class="pill-btn white" @click="closeConfirm(false)">{{ confirmState.cancelText }}</button>
            <button class="pill-btn" :class="{ danger: confirmState.danger }" @click="closeConfirm(true)">
              {{ confirmState.okText }}
            </button>
          </div>
        </div>
      </div>
    </transition>
  </teleport>
</template>

<style scoped>
.confirm-overlay { z-index: 2500; }
.confirm-box {
  width: 380px;
  background: #fff;
  border-radius: 16px;
  padding: 24px 24px 20px;
  box-shadow: 0 24px 60px rgba(30, 48, 100, 0.22);
}
.confirm-title { font-size: 16px; font-weight: 700; color: var(--ink); }
.confirm-msg { margin-top: 10px; font-size: 13.5px; color: var(--ink-2); line-height: 1.7; }
.confirm-actions { display: flex; justify-content: flex-end; gap: 10px; margin-top: 22px; }
.pill-btn { min-width: 86px; padding: 0 20px; height: 34px; font-size: 13.5px; }
.pill-btn.danger { background: linear-gradient(135deg, #ff8a8a, #f25555); box-shadow: 0 6px 16px rgba(242, 85, 85, 0.25); }
</style>
