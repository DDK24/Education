<script setup lang="ts">
import { computed, reactive, ref, watch } from 'vue'
import { Check, ChevronDown, ChevronUp, CirclePlus, Plus, Trash2, Upload, X } from 'lucide-vue-next'
import Modal from '@/components/Modal.vue'
import { api } from '@/api'
import type { RoleProfile } from '@/api/types'
import {
  AVATAR_AGES,
  AVATAR_GENDERS,
  AVATAR_OPTIONS,
  AVATAR_SCENES,
  CUSTOMER_TAGS,
  ROLE_GROUPS,
  VOICES,
} from '@/data/constants'
import { toast } from '@/composables/feedback'
import { avatarUrl } from '@/utils/assets'

const props = defineProps<{ modelValue: boolean }>()
const emit = defineEmits<{
  (e: 'update:modelValue', v: boolean): void
  (e: 'created', role: RoleProfile): void
}>()

const scene = ref('全部场景')
const age = ref('全部年龄')
const genderFilter = ref('全部性别')
const basicOpen = ref(true)
const saving = ref(false)
const tagOpen = ref(false)
const avatarInput = ref<HTMLInputElement | null>(null)
const avatarUploading = ref(false)

const form = reactive({
  name: '',
  avatar: 'a01',
  gender: '未知',
  group: '未分组',
  desc: '',
  voice: '',
  tags: [] as string[],
  customFields: [] as { key: string; value: string }[],
})

const isCustomAvatar = computed(() => /^(\/|https?:\/\/|data:)/.test(form.avatar || ''))
const filteredAvatars = computed(() =>
  AVATAR_OPTIONS.filter(
    (a) =>
      (scene.value === '全部场景' || a.scene === scene.value) &&
      (age.value === '全部年龄' || a.age === age.value) &&
      (genderFilter.value === '全部性别' || a.gender === genderFilter.value)
  )
)

watch(
  () => props.modelValue,
  (v) => {
    if (v) {
      scene.value = '全部场景'
      age.value = '全部年龄'
      genderFilter.value = '全部性别'
      tagOpen.value = false
      basicOpen.value = true
      form.name = ''
      form.avatar = 'a01'
      form.gender = '未知'
      form.group = '未分组'
      form.desc = ''
      form.voice = ''
      form.tags = []
      form.customFields = []
    }
  }
)

function close() {
  emit('update:modelValue', false)
}
function toggleTag(t: string) {
  const i = form.tags.indexOf(t)
  if (i >= 0) form.tags.splice(i, 1)
  else form.tags.push(t)
}
function addField() {
  form.customFields.push({ key: '', value: '' })
}
function triggerAvatarUpload() {
  if (avatarUploading.value) return
  avatarInput.value?.click()
}
async function onAvatarPicked(e: Event) {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  input.value = ''
  if (!file) return
  if (!file.type.startsWith('image/')) {
    toast('请选择图片文件（png / jpg / webp / gif）', 'error')
    return
  }
  if (file.size > 5 * 1024 * 1024) {
    toast('图片不能超过 5MB', 'error')
    return
  }
  avatarUploading.value = true
  try {
    const res = await api.uploadImage(file)
    form.avatar = res.url
    toast('角色形象已上传，已设为当前形象', 'success')
  } catch (err: any) {
    toast(err.message || '形象上传失败', 'error')
  } finally {
    avatarUploading.value = false
  }
}
async function save() {
  if (!form.name.trim()) {
    toast('请输入角色名称', 'error')
    return
  }
  if (!form.voice) {
    toast('请选择配音', 'error')
    return
  }
  saving.value = true
  try {
    const role = await api.createRole({
      name: form.name.trim(),
      gender: form.gender,
      group: form.group,
      avatar: form.avatar,
      voice: form.voice,
      desc: form.desc.trim(),
      tags: [...form.tags],
      customFields: form.customFields.filter((f) => f.key || f.value),
    })
    toast('新建角色成功', 'success')
    emit('created', role)
    close()
  } catch (e: any) {
    toast(e.message || '保存失败', 'error')
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <Modal
    :model-value="modelValue"
    width="640px"
    :padding="'0 30px 20px'"
    :mask-closable="false"
    @update:model-value="emit('update:modelValue', $event)"
  >
    <template #header>
      <div class="dlg-head">
        <span class="dlg-title">新建角色</span>
        <button class="dlg-close" @click="close"><X :size="18" /></button>
      </div>
    </template>

    <div class="role-form">
      <div class="sec-line" @click="basicOpen = !basicOpen">
        <component :is="basicOpen ? ChevronDown : ChevronUp" :size="15" />
        <span>基本信息</span>
      </div>

      <template v-if="basicOpen">
        <div class="fld">
          <label class="req">角色名称</label>
          <input v-model="form.name" class="ipt" placeholder="请输入" maxlength="40" />
        </div>

        <div class="fld">
          <div class="fld-head">
            <label>角色形象</label>
            <button class="link" :disabled="avatarUploading" @click="triggerAvatarUpload">
              <Upload :size="13" /> {{ avatarUploading ? '上传中…' : '上传自定义形象' }}
            </button>
          </div>
          <input ref="avatarInput" type="file" accept="image/png,image/jpeg,image/webp,image/gif" hidden @change="onAvatarPicked" />
          <div class="filter-row">
            <button
              v-for="s in AVATAR_SCENES"
              :key="s"
              class="f-chip"
              :class="{ active: scene === s }"
              @click="scene = s"
            >
              {{ s }}
            </button>
          </div>
          <div class="filter-row between">
            <div class="f-group">
              <button
                v-for="a in AVATAR_AGES"
                :key="a"
                class="f-chip"
                :class="{ active: age === a }"
                @click="age = a"
              >
                {{ a }}
              </button>
            </div>
            <div class="f-group">
              <button
                v-for="g in AVATAR_GENDERS"
                :key="g"
                class="f-chip"
                :class="{ active: genderFilter === g }"
                @click="genderFilter = g"
              >
                {{ g }}
              </button>
            </div>
          </div>
          <div class="avatar-grid">
            <button
              v-if="isCustomAvatar"
              class="avatar-tile selected"
              title="已上传的自定义形象"
              @click="toast('当前使用已上传的自定义形象', 'info')"
            >
              <img :src="form.avatar" alt="自定义形象" />
              <span class="tile-check"><Check :size="12" /></span>
            </button>
            <button
              v-for="a in filteredAvatars"
              :key="a.key"
              class="avatar-tile"
              :class="{ selected: form.avatar === a.key }"
              @click="form.avatar = a.key"
            >
              <img :src="avatarUrl(a.key)" :alt="a.label" />
              <span v-if="form.avatar === a.key" class="tile-check"><Check :size="12" /></span>
            </button>
            <div v-if="!filteredAvatars.length" class="avatar-empty">暂无符合条件的形象</div>
          </div>
        </div>

        <div class="two-col">
          <div class="fld">
            <label>性别</label>
            <div class="sel-wrap">
              <select v-model="form.gender" class="sel">
                <option>未知</option>
                <option>男</option>
                <option>女</option>
              </select>
              <ChevronDown :size="14" class="sel-arrow" />
            </div>
          </div>
          <div class="fld">
            <label>分组</label>
            <div class="sel-wrap">
              <select v-model="form.group" class="sel">
                <option v-for="g in ROLE_GROUPS" :key="g">{{ g }}</option>
              </select>
              <ChevronDown :size="14" class="sel-arrow" />
            </div>
          </div>
        </div>

        <div class="fld">
          <label>描述</label>
          <textarea
            v-model="form.desc"
            class="ta"
            rows="3"
            maxlength="2000"
            placeholder="请输入虚拟角色的特征、需求、沟通风格等背景信息"
          ></textarea>
          <div class="counter">{{ form.desc.length }}/2000</div>
        </div>

        <div class="sec-line">
          <span class="collapse-ico"><ChevronDown :size="14" /></span>
          <span>个性发音 <span class="help-dot">?</span></span>
        </div>
        <div class="fld">
          <label class="req">选择配音</label>
          <div class="sel-wrap">
            <select v-model="form.voice" class="sel" :class="{ placeholder: !form.voice }">
              <option value="" disabled>请选择</option>
              <option v-for="v in VOICES" :key="v">{{ v }}</option>
            </select>
            <ChevronDown :size="14" class="sel-arrow" />
          </div>
        </div>

        <div class="sec-line between">
          <span><span class="collapse-ico"><ChevronDown :size="14" /></span>自定义字段 <span class="help-dot">?</span></span>
          <button class="link" @click="addField"><CirclePlus :size="13" />新建</button>
        </div>
        <div v-for="(f, i) in form.customFields" :key="i" class="cf-row">
          <input v-model="f.key" class="ipt" placeholder="字段名称" />
          <input v-model="f.value" class="ipt" placeholder="字段值" />
          <button class="icon-btn danger" @click="form.customFields.splice(i, 1)"><Trash2 :size="14" /></button>
        </div>

        <div class="sec-line">
          <span><span class="collapse-ico"><ChevronDown :size="14" /></span>客户标签</span>
        </div>
        <div class="tag-box" @click="tagOpen = !tagOpen">
          <div class="tag-values">
            <template v-if="form.tags.length">
              <span v-for="t in form.tags" :key="t" class="tag-pill">
                {{ t }}<button @click.stop="toggleTag(t)"><X :size="10" /></button>
              </span>
            </template>
            <span v-else class="placeholder-text">暂未添加标签</span>
          </div>
          <span class="link"><span class="dot-ring">+</span> 选择标签</span>
          <transition name="pop">
            <div v-if="tagOpen" class="tag-pop" @click.stop>
              <div class="tp-title">客户标签</div>
              <div class="tp-chips">
                <button
                  v-for="t in CUSTOMER_TAGS"
                  :key="t"
                  class="tp-chip"
                  :class="{ active: form.tags.includes(t) }"
                  @click="toggleTag(t)"
                >
                  {{ t }}
                </button>
              </div>
            </div>
          </transition>
        </div>
      </template>
    </div>

    <template #footer>
      <button class="pill-btn white" @click="close">取消</button>
      <button class="pill-btn" :disabled="saving" @click="save">保存</button>
    </template>
  </Modal>
</template>

<style scoped>
.dlg-head { display: flex; align-items: center; justify-content: space-between; padding: 20px 0 6px; }
.dlg-title { font-size: 17px; font-weight: 700; color: var(--ink); }
.dlg-close { width: 28px; height: 28px; border-radius: 8px; display: inline-flex; align-items: center; justify-content: center; color: #8e9bb0; }
.dlg-close:hover { background: #f2f5fb; }
.role-form { padding-top: 4px; }
.fld { margin-bottom: 14px; }
.fld > label { display: block; font-size: 13px; color: #46566e; margin-bottom: 7px; }
.fld-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 8px; }
.fld-head label { font-size: 13px; color: #46566e; }
.sec-line { display: flex; align-items: center; gap: 6px; font-size: 14px; font-weight: 600; color: #2d3d55; padding: 8px 0; margin-top: 4px; cursor: pointer; }
.sec-line.between { justify-content: space-between; cursor: default; margin-top: 8px; }
.sec-line.between > span { display: inline-flex; align-items: center; gap: 6px; cursor: pointer; }
.collapse-ico { display: inline-flex; color: #5a6a82; }
.filter-row { display: flex; align-items: center; gap: 6px; margin-bottom: 8px; flex-wrap: wrap; }
.filter-row.between { justify-content: space-between; gap: 18px; }
.f-group { display: flex; gap: 4px; flex-wrap: wrap; }
.f-chip { padding: 3px 10px; border-radius: 6px; font-size: 12.5px; color: #6a7890; transition: all 0.12s; }
.f-chip:hover { color: var(--blue); }
.f-chip.active { background: #e8f0ff; color: var(--blue); font-weight: 600; }
.avatar-grid {
  display: grid; grid-template-columns: repeat(7, 1fr); gap: 9px;
  max-height: 246px; overflow-y: auto; padding: 4px 2px 4px 0; margin-top: 4px;
}
.avatar-tile {
  position: relative; height: 100px; border-radius: 10px; overflow: hidden; background: #f1f4fa;
  border: 2px solid transparent; transition: all 0.14s; padding: 0;
}
.avatar-tile img { width: 100%; height: 100%; object-fit: cover; object-position: center top; }
.avatar-tile:hover { border-color: #bdd3ff; }
.avatar-tile.selected { border-color: var(--blue); box-shadow: 0 0 0 2px rgba(47, 107, 255, 0.16); }
.tile-check {
  position: absolute; right: 4px; bottom: 4px; width: 18px; height: 18px; border-radius: 50%;
  background: var(--blue); color: #fff; display: flex; align-items: center; justify-content: center;
}
.avatar-empty { grid-column: 1 / -1; text-align: center; color: #a4afc1; font-size: 12.5px; padding: 20px 0; }
.two-col { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
.ta { background: #f7f9fc; border-color: #edf1f8; }
.ta:focus { background: #fff; }
.sel.placeholder { color: #b1bccd; }
.cf-row { display: grid; grid-template-columns: 1fr 1fr 32px; gap: 8px; margin-bottom: 8px; align-items: center; }
.tag-box {
  position: relative; min-height: 40px; border: 1px solid #e6ebf4; border-radius: 8px; background: #f9fbfe;
  display: flex; align-items: center; justify-content: space-between; padding: 6px 12px; cursor: pointer; gap: 10px;
}
.tag-values { display: flex; flex-wrap: wrap; gap: 6px; flex: 1; }
.placeholder-text { color: #a7b2c4; font-size: 12.5px; }
.tag-pill {
  display: inline-flex; align-items: center; gap: 3px; background: #edf3ff; color: #3867d8;
  border-radius: 5px; padding: 2px 6px 2px 8px; font-size: 12px;
}
.tag-pill button { display: inline-flex; color: #6c8ee0; }
.dot-ring {
  display: inline-flex; width: 14px; height: 14px; border-radius: 50%; border: 1px solid #9bb0d6;
  align-items: center; justify-content: center; font-size: 11px; line-height: 1; color: #7f95bd;
}
.tag-pop {
  position: absolute; left: 0; bottom: calc(100% + 8px); width: 330px; background: #fff; border-radius: 12px;
  box-shadow: 0 16px 44px rgba(40, 62, 130, 0.18); border: 1px solid #eef2fa; padding: 12px 14px; z-index: 20; cursor: default;
}
.tp-title { font-size: 12.5px; font-weight: 700; color: #34445c; margin-bottom: 8px; }
.tp-chips { display: flex; flex-wrap: wrap; gap: 7px; }
.tp-chip { padding: 3px 9px; border-radius: 5px; background: #f3f6fc; color: #5d6d86; font-size: 12px; transition: all 0.12s; }
.tp-chip:hover { background: #e9f1ff; color: var(--blue); }
.tp-chip.active { background: #e4eeff; color: var(--blue); font-weight: 600; }
</style>
