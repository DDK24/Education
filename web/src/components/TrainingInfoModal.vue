<script setup lang="ts">
import { computed } from 'vue'
import { BookOpen, Clock, Target, Users } from 'lucide-vue-next'
import Modal from '@/components/Modal.vue'
import { modeLabel } from '@/utils/display'
import type { RoleProfile, RoleStat, Task } from '@/api/types'

const props = defineProps<{
  modelValue: boolean
  task: Task | null
  progress?: { completedTimes: number; requiredTimes?: number; requirementStatus: string } | null
  roles?: RoleProfile[]
  roleStats?: RoleStat[]
}>()
const emit = defineEmits<{ (e: 'update:modelValue', v: boolean): void }>()

const open = computed({
  get: () => props.modelValue,
  set: (v: boolean) => emit('update:modelValue', v),
})
const p = computed(() => {
  const raw = props.progress
  return {
    completedTimes: raw?.completedTimes ?? 0,
    requiredTimes: raw?.requiredTimes ?? props.task?.requiredTimes ?? 0,
    requirementStatus: raw?.requirementStatus || '待完成',
  }
})
</script>

<template>
  <Modal v-model="open" title="培训信息" width="620px">
    <div v-if="task" class="ti">
      <div class="ti-hero">
        <div class="ti-hero-ico"><BookOpen :size="20" /></div>
        <div>
          <div class="ti-name">{{ task.name }}</div>
          <div class="ti-desc">{{ task.background || task.desc || '暂无业务背景说明' }}</div>
        </div>
      </div>

      <div class="ti-grid">
        <div class="ti-item">
          <span class="ti-label"><Target :size="13" /> 对练模式</span>
          <b>{{ modeLabel(task.mode) }}</b>
        </div>
        <div class="ti-item">
          <span class="ti-label"><Clock :size="13" /> 截止时间</span>
          <b>{{ task.endTime || '不限' }}</b>
        </div>
        <div class="ti-item">
          <span class="ti-label"><Users :size="13" /> 练习要求</span>
          <b>{{ task.requiredTimes }} 次</b>
        </div>
        <div class="ti-item">
          <span class="ti-label"><Target :size="13" /> 通关分</span>
          <b>{{ task.passScore }} 分</b>
        </div>
      </div>

      <div class="ti-row">
        <span class="ti-label">当前进度</span>
        <div class="ti-progress">
          <div class="ti-bar"><i :style="{ width: Math.min(100, (p.completedTimes / Math.max(1, p.requiredTimes)) * 100) + '%' }"></i></div>
          <span>{{ p.completedTimes }} / {{ p.requiredTimes }} 次 · {{ p.requirementStatus }}</span>
        </div>
      </div>

      <div class="ti-row">
        <span class="ti-label">学员评价</span>
        <b class="ti-val">{{ task.allowEvaluation ? '允许对练完成后评价' : '不开启学员评价' }}</b>
      </div>

      <div class="ti-row">
        <span class="ti-label">客户角色说明</span>
        <div v-if="roles && roles.length" class="ti-roles">
          <div v-for="r in roles" :key="r.id" class="ti-role">
            <div class="ti-role-head">
              <b>{{ r.name }}</b>
              <span>{{ r.gender }}</span>
              <em v-if="roleStats?.find((s) => s.roleId === r.id)?.practiced">已练习</em>
            </div>
            <p>{{ r.desc || '暂无客户描述' }}</p>
          </div>
        </div>
        <span v-else class="ti-muted">暂无客户角色说明</span>
      </div>
    </div>
    <template #footer>
      <button class="pill-btn" @click="open = false">我知道了</button>
    </template>
  </Modal>
</template>

<style scoped>
.ti { display: flex; flex-direction: column; gap: 14px; }
.ti-hero { display: flex; gap: 12px; align-items: flex-start; background: linear-gradient(120deg, #FAF8F3, #FAF8F3); border: 1px solid #E9EFFF; border-radius: 12px; padding: 13px 14px; }
.ti-hero-ico { width: 38px; height: 38px; border-radius: 11px; background: #fff; color: #1657E9; display: inline-flex; align-items: center; justify-content: center; flex: none; box-shadow: 0 4px 12px rgba(70, 110, 220, 0.12); }
.ti-name { font-size: 15px; font-weight: 700; color: #0F42BC; }
.ti-desc { margin-top: 4px; font-size: 12.5px; color: #77736A; line-height: 1.7; white-space: pre-wrap; }
.ti-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px; }
.ti-item { display: flex; flex-direction: column; gap: 4px; background: #FAF8F3; border: 1px solid #FAF8F3; border-radius: 10px; padding: 10px 12px; }
.ti-item b { font-size: 13.5px; color: #0F42BC; font-weight: 700; }
.ti-label { display: inline-flex; align-items: center; gap: 5px; font-size: 12px; color: #77736A; font-weight: 600; }
.ti-row { display: flex; flex-direction: column; gap: 6px; }
.ti-val { font-size: 13px; color: #2B2F36; }
.ti-progress { display: flex; align-items: center; gap: 10px; font-size: 12.5px; color: #2B2F36; }
.ti-bar { flex: 1; height: 7px; border-radius: 999px; background: #FAF8F3; overflow: hidden; }
.ti-bar i { display: block; height: 100%; border-radius: 999px; background: linear-gradient(90deg, #1657E9, #1657E9); }
.ti-roles { display: flex; flex-direction: column; gap: 8px; }
.ti-role { background: #FAF8F3; border: 1px solid #FAF8F3; border-radius: 9px; padding: 9px 11px; }
.ti-role-head { display: flex; align-items: center; gap: 8px; font-size: 12.5px; color: #77736A; }
.ti-role-head b { color: #0F42BC; font-size: 13px; }
.ti-role-head em { font-style: normal; font-size: 11px; color: #0E8A76; background: #E1F2ED; border-radius: 999px; padding: 1px 7px; }
.ti-role p { margin-top: 5px; font-size: 12.5px; color: #77736A; line-height: 1.7; }
.ti-muted { font-size: 12.5px; color: #9B978D; }
</style>
