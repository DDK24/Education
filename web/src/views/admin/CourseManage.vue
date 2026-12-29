<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { ChevronDown, FileText, MoreHorizontal, Play, Plus, RefreshCw, Search, Trash2, Upload } from 'lucide-vue-next'
import Modal from '@/components/Modal.vue'
import { api } from '@/api'
import type { CourseCategory, CourseItem } from '@/api/types'
import { confirmDialog, toast } from '@/composables/feedback'
import { useQueryRef } from '@/composables/useQuerySync'

const FALLBACK_CATEGORIES = ['汽车行情', '金融', '保险', '政务反诈', '通用']
const COURSE_TYPES = ['视频', '文档', '图文', '音频']
const STATUSES = ['草稿', '已发布', '已下架']
const route = useRoute()

const activeTab = useQueryRef<'courses' | 'categories'>('ctab', ['courses', 'categories'], 'courses')
const courses = ref<CourseItem[]>([])
const categoryList = ref<CourseCategory[]>([])
const loading = ref(true)
const filters = reactive({ keyword: '', category: '', courseType: '', status: '' })
const selected = ref<number[]>([])
const batchOpen = ref(false)
const moreId = ref<number | null>(null)
const page = ref(1)
const PAGE_SIZE = 10

/* 分类管理 */
const catModalOpen = ref(false)
const editingCat = ref<CourseCategory | null>(null)
const catSaving = ref(false)
const catForm = reactive({ name: '', sort: 1 })

const modalOpen = ref(false)
const editing = ref<CourseItem | null>(null)
const saving = ref(false)
const form = reactive({
  title: '',
  category: '汽车行情',
  courseType: '视频',
  fileFormat: '视频',
  chapterCount: 1,
  audience: '所有人',
  status: '草稿' as CourseItem['status'],
  description: '',
  content: '',
})

const categories = computed(() => {
  const set = new Set<string>(categoryList.value.length ? categoryList.value.map((c) => c.name) : FALLBACK_CATEGORIES)
  courses.value.forEach((c) => c.category && set.add(c.category))
  return Array.from(set)
})
const filtered = computed(() =>
  courses.value.filter((c) => {
    const kw = filters.keyword.trim()
    const kwOk = !kw || c.title.includes(kw) || (c.description || '').includes(kw)
    const catOk = !filters.category || c.category === filters.category
    const typeOk = !filters.courseType || c.courseType === filters.courseType
    const stOk = !filters.status || c.status === filters.status
    return kwOk && catOk && typeOk && stOk
  })
)
const allChecked = computed(
  () => filtered.value.length > 0 && filtered.value.every((c) => selected.value.includes(c.id))
)
const totalPages = computed(() => Math.max(1, Math.ceil(filtered.value.length / PAGE_SIZE)))
const paged = computed(() => filtered.value.slice((page.value - 1) * PAGE_SIZE, page.value * PAGE_SIZE))
watch([() => filters.keyword, () => filters.category, () => filters.courseType, () => filters.status], () => {
  page.value = 1
  selected.value = []
  moreId.value = null
})
watch(totalPages, (n) => {
  if (page.value > n) page.value = n
})

async function load() {
  loading.value = true
  try {
    const [list, cats] = await Promise.all([api.listCourses(), api.listCourseCategories().catch(() => [])])
    courses.value = list
    categoryList.value = cats
  } catch (e: any) {
    toast(e.message || '加载公开课失败', 'error')
  } finally {
    loading.value = false
  }
}

async function loadCategories() {
  try {
    categoryList.value = await api.listCourseCategories()
  } catch (e: any) {
    toast(e.message || '加载分类失败', 'error')
  }
}

/* ---------------- 分类管理 ---------------- */
function openCreateCat() {
  editingCat.value = null
  catForm.name = ''
  catForm.sort = (categoryList.value.reduce((m, c) => Math.max(m, c.sort), 0) || 0) + 1
  catModalOpen.value = true
}
function openEditCat(c: CourseCategory) {
  editingCat.value = c
  catForm.name = c.name
  catForm.sort = c.sort
  catModalOpen.value = true
}
async function saveCat() {
  if (!catForm.name.trim()) {
    toast('请输入分类名称', 'error')
    return
  }
  if (catSaving.value) return
  catSaving.value = true
  try {
    const payload = { name: catForm.name.trim(), sort: Number(catForm.sort) || 0 }
    if (editingCat.value) {
      await api.updateCourseCategory(editingCat.value.id, payload)
      toast('分类已更新', 'success')
    } else {
      await api.createCourseCategory(payload)
      toast('分类已创建', 'success')
    }
    catModalOpen.value = false
    await Promise.all([loadCategories(), api.listCourses().then((list) => (courses.value = list))])
  } catch (e: any) {
    toast(e.message || '保存分类失败', 'error')
  } finally {
    catSaving.value = false
  }
}
async function removeCat(c: CourseCategory) {
  const ok = await confirmDialog({
    title: '删除课程分类',
    message: `确定删除分类「${c.name}」吗？该分类下仍有课程时无法删除。`,
    okText: '删除',
    danger: true,
  })
  if (!ok) return
  try {
    await api.deleteCourseCategory(c.id)
    toast('分类已删除', 'success')
    await loadCategories()
  } catch (e: any) {
    toast(e.message || '删除分类失败', 'error')
  }
}
function search() {
  selected.value = []
}
function resetFilters() {
  filters.keyword = ''
  filters.category = ''
  filters.courseType = ''
  filters.status = ''
  selected.value = []
}
function toggleSelect(id: number) {
  const i = selected.value.indexOf(id)
  if (i >= 0) selected.value.splice(i, 1)
  else selected.value.push(id)
}
function selectAll() {
  if (allChecked.value) selected.value = selected.value.filter((id) => !filtered.value.some((c) => c.id === id))
  else filtered.value.forEach((c) => !selected.value.includes(c.id) && selected.value.push(c.id))
}

function openCreate() {
  editing.value = null
  Object.assign(form, {
    title: '',
    category: '汽车行情',
    courseType: '视频',
    fileFormat: '视频',
    chapterCount: 1,
    audience: '所有人',
    status: '草稿',
    description: '',
    content: '',
  })
  modalOpen.value = true
}
function openEdit(c: CourseItem) {
  editing.value = c
  Object.assign(form, {
    title: c.title,
    category: c.category,
    courseType: c.courseType,
    fileFormat: c.fileFormat,
    chapterCount: c.chapterCount,
    audience: c.audience,
    status: c.status,
    description: c.description || '',
    content: c.content || '',
  })
  modalOpen.value = true
}
function onTypeChange() {
  form.fileFormat = form.courseType
}
async function save() {
  if (!form.title.trim()) {
    toast('请输入课程名称', 'error')
    return
  }
  if (saving.value) return
  saving.value = true
  try {
    const payload = {
      title: form.title.trim(),
      category: form.category,
      courseType: form.courseType,
      fileFormat: form.fileFormat,
      chapterCount: Number(form.chapterCount) || 1,
      audience: form.audience,
      status: form.status,
      description: form.description,
      content: form.content,
    }
    if (editing.value) {
      await api.updateCourse(editing.value.id, payload)
      toast('公开课已更新', 'success')
    } else {
      await api.createCourse(payload)
      toast('公开课已创建', 'success')
    }
    modalOpen.value = false
    await load()
  } catch (e: any) {
    toast(e.message || '保存失败', 'error')
  } finally {
    saving.value = false
  }
}
async function togglePublish(c: CourseItem) {
  const publish = c.status !== '已发布'
  try {
    await api.publishCourse(c.id, publish)
    toast(publish ? `「${c.title}」已发布，学员端可见` : `「${c.title}」已下架`, 'success')
    await load()
  } catch (e: any) {
    toast(e.message || '操作失败', 'error')
  }
}
async function removeOne(c: CourseItem) {
  const ok = await confirmDialog({
    title: '删除公开课',
    message: `确定删除公开课「${c.title}」吗？学员学习记录将一并移除，且不可恢复。`,
    okText: '删除',
    danger: true,
  })
  if (!ok) return
  try {
    await api.deleteCourse(c.id)
    selected.value = selected.value.filter((id) => id !== c.id)
    toast('公开课已删除', 'success')
    await load()
  } catch (e: any) {
    toast(e.message || '删除失败', 'error')
  }
}
async function batchPublish(publish: boolean) {
  batchOpen.value = false
  if (!selected.value.length) {
    toast('请先勾选要操作的公开课', 'error')
    return
  }
  let okCount = 0
  for (const id of [...selected.value]) {
    try {
      await api.publishCourse(id, publish)
      okCount++
    } catch (e) {
      /* 单个失败继续 */
    }
  }
  selected.value = []
  toast(`已${publish ? '发布' : '下架'} ${okCount} 门公开课`, 'success')
  await load()
}
async function batchDelete() {
  batchOpen.value = false
  if (!selected.value.length) {
    toast('请先勾选要删除的公开课', 'error')
    return
  }
  const ok = await confirmDialog({
    title: '批量删除公开课',
    message: `确定删除已选中的 ${selected.value.length} 门公开课吗？删除后不可恢复。`,
    okText: '删除',
    danger: true,
  })
  if (!ok) return
  for (const id of [...selected.value]) {
    try {
      await api.deleteCourse(id)
    } catch (e) {
      /* ignore */
    }
  }
  selected.value = []
  toast('批量删除完成', 'success')
  await load()
}

function fmtDate(s: string) {
  return (s || '').slice(0, 16)
}
function statusClass(st: string) {
  return st === '已发布' ? 'pub' : st === '已下架' ? 'off' : 'draft'
}
const closeMore = () => (moreId.value = null)
onMounted(async () => {
  document.addEventListener('click', closeMore)
  await load()
  if (route.query.create === '1') {
    openCreate()
    window.history.replaceState(window.history.state, '', `${route.path}${route.query.ctab ? `?ctab=${route.query.ctab}` : ''}`)
  }
})
onBeforeUnmount(() => document.removeEventListener('click', closeMore))
</script>

<template>
  <div class="cm">
    <div class="cm-subtabs">
      <button class="cm-subtab" :class="{ active: activeTab === 'courses' }" @click="activeTab = 'courses'">
        课程管理 <span class="cm-subtab-num">{{ courses.length }}</span>
      </button>
      <button class="cm-subtab" :class="{ active: activeTab === 'categories' }" @click="activeTab = 'categories'">
        分类管理 <span class="cm-subtab-num">{{ categoryList.length }}</span>
      </button>
    </div>

    <!-- 分类管理 -->
    <template v-if="activeTab === 'categories'">
      <div class="cm-cat-bar">
        <div class="cm-cat-hint">分类用于课程归类与筛选；修改分类名称会同步更新引用该分类的课程。</div>
        <div class="cm-right">
          <button class="btn btn-primary btn-sm" @click="openCreateCat"><Plus :size="14" /> 新增分类</button>
          <button class="cm-refresh" title="刷新" @click="loadCategories"><RefreshCw :size="14" /></button>
        </div>
      </div>
      <div v-if="!categoryList.length" class="cm-state cm-empty">暂无分类，点击「新增分类」创建</div>
      <div v-else class="cm-table-wrap">
        <table class="cm-table cm-cat-table">
          <thead>
            <tr>
              <th style="width: 70px">排序</th>
              <th>分类名称</th>
              <th style="width: 120px">课程数</th>
              <th style="width: 180px">创建时间</th>
              <th style="width: 160px">操作</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="c in categoryList" :key="c.id">
              <td>{{ c.sort }}</td>
              <td><b class="cm-cat-name">{{ c.name }}</b></td>
              <td><b class="cm-learners">{{ c.courseCount }}</b> 门</td>
              <td class="cm-idx">{{ fmtDate(c.createdAt || '') || '—' }}</td>
              <td>
                <div class="cm-ops">
                  <button class="cm-op" @click="openEditCat(c)">编辑</button>
                  <button class="cm-op danger" @click="removeCat(c)">删除</button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
        <div class="cm-foot">共 {{ categoryList.length }} 个分类 · 分类下仍有课程时不可删除</div>
      </div>
    </template>

    <template v-else>
    <div class="cm-toolbar">
      <div class="cm-filters">
        <div class="cm-field">
          <span>课程名称</span>
          <input v-model="filters.keyword" class="ipt cm-ipt" placeholder="请输入课程名称" @keyup.enter="search" />
        </div>
        <div class="cm-field">
          <span>课程分类</span>
          <select v-model="filters.category" class="cm-sel">
            <option value="">请选择</option>
            <option v-for="c in categories" :key="c" :value="c">{{ c }}</option>
          </select>
        </div>
        <div class="cm-field">
          <span>课程类型</span>
          <select v-model="filters.courseType" class="cm-sel">
            <option value="">请选择</option>
            <option v-for="t in COURSE_TYPES" :key="t" :value="t">{{ t }}</option>
          </select>
        </div>
        <div class="cm-field">
          <span>状态</span>
          <select v-model="filters.status" class="cm-sel">
            <option value="">请选择</option>
            <option v-for="s in STATUSES" :key="s" :value="s">{{ s }}</option>
          </select>
        </div>
        <div class="cm-actions">
          <button class="btn btn-primary btn-sm" @click="search"><Search :size="13" /> 查询</button>
          <button class="btn btn-soft btn-sm" @click="resetFilters">重置</button>
        </div>
      </div>
      <div class="cm-right">
        <button class="btn btn-primary btn-sm" @click="openCreate"><Plus :size="14" /> 创建公开课</button>
        <div class="cm-batch">
          <button class="btn btn-soft btn-sm" @click="batchOpen = !batchOpen">
            批量操作 <ChevronDown :size="13" />
          </button>
          <transition name="fade">
            <div v-if="batchOpen" class="cm-batch-menu" @mouseleave="batchOpen = false">
              <button @click="batchPublish(true)">批量发布<span v-if="selected.length">（{{ selected.length }}）</span></button>
              <button @click="batchPublish(false)">批量下架</button>
              <button class="danger" @click="batchDelete">批量删除</button>
            </div>
          </transition>
        </div>
        <button class="cm-refresh" title="刷新" @click="load"><RefreshCw :size="14" /></button>
      </div>
    </div>

    <div v-if="loading" class="cm-state">正在加载公开课…</div>
    <div v-else-if="!filtered.length" class="cm-state cm-empty">
      暂无符合条件的公开课，点击右上角「创建公开课」新增
    </div>
    <div v-else class="cm-table-wrap">
      <table class="cm-table">
        <thead>
          <tr>
            <th style="width: 34px">
              <button class="cbx" :class="{ on: allChecked }" @click="selectAll">{{ allChecked ? '✓' : '' }}</button>
            </th>
            <th style="width: 46px">序号</th>
            <th>课程名称</th>
            <th style="width: 110px">课程分类</th>
            <th style="width: 90px">课程类型</th>
            <th style="width: 90px">课件个数</th>
            <th style="width: 90px">文件格式</th>
            <th style="width: 90px">参与学员</th>
            <th style="width: 90px">学习人数</th>
            <th style="width: 86px">状态</th>
            <th style="width: 170px">操作</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(c, idx) in paged" :key="c.id" :class="{ selected: selected.includes(c.id) }">
            <td>
              <button class="cbx" :class="{ on: selected.includes(c.id) }" @click="toggleSelect(c.id)">
                {{ selected.includes(c.id) ? '✓' : '' }}
              </button>
            </td>
            <td class="cm-idx">{{ (page - 1) * PAGE_SIZE + idx + 1 }}</td>
            <td>
              <div class="cm-name-cell">
                <div class="cm-thumb" :class="c.courseType === '视频' ? 'video' : 'doc'">
                  <Play v-if="c.courseType === '视频'" :size="16" />
                  <FileText v-else :size="16" />
                </div>
                <div class="cm-name-main">
                  <div class="cm-name">{{ c.title }}</div>
                  <div class="cm-desc">{{ c.description || '暂无简介' }}</div>
                  <div class="cm-meta">更新于 {{ fmtDate(c.updatedAt) }}</div>
                </div>
              </div>
            </td>
            <td>{{ c.category }}</td>
            <td>{{ c.courseType }}</td>
            <td>{{ c.chapterCount }}</td>
            <td>{{ c.fileFormat }}</td>
            <td>{{ c.audience }}</td>
            <td><b class="cm-learners">{{ c.learners }}</b></td>
            <td><span class="cm-status" :class="statusClass(c.status)">{{ c.status }}</span></td>
            <td>
              <div class="cm-ops">
                <button class="cm-op" @click="openEdit(c)">编辑</button>
                <button class="cm-op" @click="togglePublish(c)">{{ c.status === '已发布' ? '下架' : '发布' }}</button>
                <div class="cm-more">
                  <button class="cm-op cm-more-btn" @click.stop="moreId = moreId === c.id ? null : c.id">
                    更多 <MoreHorizontal :size="14" />
                  </button>
                  <transition name="fade">
                    <div v-if="moreId === c.id" class="cm-more-menu" @click.stop>
                      <button @click="openEdit(c); moreId = null">查看 / 编辑课程</button>
                      <button @click="togglePublish(c); moreId = null">{{ c.status === '已发布' ? '下架课程' : '发布课程' }}</button>
                      <button class="danger" @click="removeOne(c); moreId = null">删除课程</button>
                    </div>
                  </transition>
                </div>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
      <div class="cm-foot">共 {{ filtered.length }} 条 · 已发布 {{ filtered.filter((c) => c.status === '已发布').length }} 条 · 学员端仅展示「已发布」的公开课</div>
      <div v-if="filtered.length > PAGE_SIZE" class="cm-pager">
        <span class="pg-total">第 {{ page }} / {{ totalPages }} 页</span>
        <button class="pg-num" :class="{ disabled: page <= 1 }" @click="page > 1 && page--">‹</button>
        <button v-for="n in totalPages" :key="n" class="pg-num" :class="{ active: page === n }" @click="page = n">{{ n }}</button>
        <button class="pg-num" :class="{ disabled: page >= totalPages }" @click="page < totalPages && page++">›</button>
      </div>
    </div>
    </template>

    <Modal v-model="modalOpen" :title="editing ? '编辑公开课' : '创建公开课'" width="640px">
      <div class="cm-form">
        <div class="cm-form-row">
          <label class="cm-label req">课程名称</label>
          <input v-model="form.title" class="ipt cm-ipt wide" maxlength="100" placeholder="请输入课程名称" />
        </div>
        <div class="cm-form-grid">
          <div class="cm-form-col">
            <label class="cm-label">课程分类</label>
            <select v-model="form.category" class="cm-sel wide">
              <option v-for="c in categories" :key="c" :value="c">{{ c }}</option>
            </select>
          </div>
          <div class="cm-form-col">
            <label class="cm-label">课程类型</label>
            <select v-model="form.courseType" class="cm-sel wide" @change="onTypeChange">
              <option v-for="t in COURSE_TYPES" :key="t" :value="t">{{ t }}</option>
            </select>
          </div>
          <div class="cm-form-col">
            <label class="cm-label">文件格式</label>
            <select v-model="form.fileFormat" class="cm-sel wide">
              <option v-for="t in COURSE_TYPES" :key="t" :value="t">{{ t }}</option>
            </select>
          </div>
        </div>
        <div class="cm-form-grid">
          <div class="cm-form-col">
            <label class="cm-label">课件个数</label>
            <input v-model.number="form.chapterCount" class="ipt cm-ipt wide" type="number" min="1" max="999" />
          </div>
          <div class="cm-form-col">
            <label class="cm-label">参与学员</label>
            <select v-model="form.audience" class="cm-sel wide">
              <option value="所有人">所有人</option>
              <option value="指定学员" disabled>指定学员（规划中）</option>
            </select>
          </div>
          <div class="cm-form-col">
            <label class="cm-label">状态</label>
            <select v-model="form.status" class="cm-sel wide">
              <option v-for="s in STATUSES" :key="s" :value="s">{{ s }}</option>
            </select>
          </div>
        </div>
        <div class="cm-form-row">
          <label class="cm-label">课程简介</label>
          <textarea v-model="form.description" class="ipt cm-ta" rows="2" maxlength="500" placeholder="一句话介绍课程内容与适用人群"></textarea>
        </div>
        <div class="cm-form-row">
          <label class="cm-label">课程大纲 / 内容</label>
          <textarea v-model="form.content" class="ipt cm-ta" rows="5" maxlength="5000" placeholder="按章节填写课程要点，学员学习时会展示这里的内容"></textarea>
        </div>
        <div class="cm-tip">
          <Upload :size="13" /> 当前课程以文字大纲形式提供学习；「指定学员」授权与真实视频/文档课件上传规划中，暂未开放。
        </div>
      </div>
      <template #footer>
        <button class="pill-btn white" @click="modalOpen = false">取消</button>
        <button class="pill-btn" :disabled="saving" @click="save">{{ saving ? '保存中…' : '保存' }}</button>
      </template>
    </Modal>

    <Modal v-model="catModalOpen" :title="editingCat ? '编辑分类' : '新增分类'" width="420px">
      <div class="cm-form">
        <div class="cm-form-row">
          <label class="cm-label req">分类名称</label>
          <input v-model="catForm.name" class="ipt cm-ipt wide" maxlength="60" placeholder="请输入分类名称" />
        </div>
        <div class="cm-form-row">
          <label class="cm-label">排序（数字越小越靠前）</label>
          <input v-model.number="catForm.sort" class="ipt cm-ipt wide" type="number" min="1" />
        </div>
      </div>
      <template #footer>
        <button class="pill-btn white" @click="catModalOpen = false">取消</button>
        <button class="pill-btn" :disabled="catSaving" @click="saveCat">{{ catSaving ? '保存中…' : '保存' }}</button>
      </template>
    </Modal>
  </div>
</template>

<style scoped>
.cm-subtabs { display: flex; gap: 6px; margin-bottom: 14px; border-bottom: 1px solid #FAF8F3; }
.cm-subtab { display: inline-flex; align-items: center; gap: 6px; height: 38px; padding: 0 14px; border: none; background: transparent; font-size: 13.5px; color: #77736A; border-bottom: 2px solid transparent; margin-bottom: -1px; cursor: pointer; }
.cm-subtab:hover { color: var(--blue); }
.cm-subtab.active { color: var(--blue); font-weight: 700; border-bottom-color: var(--blue); }
.cm-subtab-num { font-size: 11px; background: #FAF8F3; color: #77736A; border-radius: 999px; padding: 0 6px; line-height: 17px; }
.cm-subtab.active .cm-subtab-num { background: #E9EFFF; color: var(--blue); }
.cm-cat-bar { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 12px; }
.cm-cat-hint { font-size: 12px; color: #77736A; }
.cm-cat-table { min-width: 620px; }
.cm-cat-name { color: #0F42BC; font-size: 13px; }
.cm-more { position: relative; }
.cm-more-btn { display: inline-flex; align-items: center; gap: 2px; }
.cm-more-menu { position: absolute; right: 0; top: 24px; min-width: 132px; background: #fff; border-radius: 10px; padding: 6px; box-shadow: 0 12px 34px rgba(40, 62, 130, 0.16); border: 1px solid #FAF8F3; z-index: 40; }
.cm-more-menu button { display: block; width: 100%; text-align: left; padding: 7px 10px; border-radius: 7px; border: none; background: transparent; font-size: 12.5px; color: #2B2F36; cursor: pointer; }
.cm-more-menu button:hover { background: #FAF8F3; color: var(--blue); }
.cm-more-menu button.danger { color: #C0392B; }
.cm-more-menu button.danger:hover { background: #FDECEA; }
.cm-pager { display: flex; align-items: center; justify-content: flex-end; gap: 5px; padding: 10px 14px; border-top: 1px solid #FAF8F3; }
.cm-pager .pg-total { font-size: 12px; color: #9B978D; margin-right: 4px; }
.cm-pager .pg-num { min-width: 28px; height: 28px; border-radius: 7px; border: 1px solid #EFEADF; background: #fff; color: #2B2F36; font-size: 12px; cursor: pointer; display: inline-flex; align-items: center; justify-content: center; }
.cm-pager .pg-num.active { background: var(--blue); color: #fff; border-color: var(--blue); }
.cm-pager .pg-num.disabled { opacity: 0.45; cursor: not-allowed; }
.cm-toolbar { display: flex; flex-direction: column; gap: 12px; margin-bottom: 12px; }
.cm-filters { display: flex; flex-wrap: wrap; gap: 10px 14px; align-items: flex-end; }
.cm-field { display: flex; align-items: center; gap: 7px; font-size: 12.5px; color: #77736A; }
.cm-ipt { height: 34px; width: 180px; border-radius: 8px; }
.cm-ipt.wide { width: 100%; }
.cm-sel {
  height: 34px; min-width: 120px; padding: 0 10px; border-radius: 8px; border: 1px solid #EFEADF;
  background: #FAF8F3; font-size: 12.5px; color: #2B2F36; outline: none;
}
.cm-sel:focus { border-color: var(--blue); background: #fff; }
.cm-sel.wide { width: 100%; height: 38px; }
.cm-actions { display: flex; gap: 8px; }
.cm-right { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.btn-sm { height: 34px; padding: 0 14px; font-size: 12.5px; border-radius: 8px; display: inline-flex; align-items: center; gap: 4px; }
.cm-batch { position: relative; }
.cm-batch-menu {
  position: absolute; right: 0; top: 40px; min-width: 140px; background: #fff; border-radius: 10px; padding: 6px;
  box-shadow: 0 12px 34px rgba(40, 62, 130, 0.16); border: 1px solid #FAF8F3; z-index: 30;
}
.cm-batch-menu button { display: block; width: 100%; text-align: left; padding: 8px 10px; border-radius: 7px; font-size: 12.5px; color: #2B2F36; }
.cm-batch-menu button:hover { background: #FAF8F3; color: var(--blue); }
.cm-batch-menu button.danger:hover { background: #FDECEA; color: #C0392B; }
.cm-refresh { width: 34px; height: 34px; border-radius: 8px; border: 1px solid #EFEADF; background: #fff; color: #77736A; display: inline-flex; align-items: center; justify-content: center; }
.cm-refresh:hover { color: var(--blue); border-color: var(--blue-line); }

.cm-state { padding: 46px 0; text-align: center; color: #9B978D; font-size: 13px; }
.cm-table-wrap { background: #fff; border: 1px solid #FAF8F3; border-radius: 12px; overflow-x: auto; }
.cm-table { width: 100%; min-width: 1040px; border-collapse: collapse; }
.cm-table th { background: #FAF8F3; font-size: 12px; font-weight: 600; color: #77736A; text-align: left; padding: 11px 10px; white-space: nowrap; border-bottom: 1px solid #FAF8F3; }
.cm-table td { padding: 12px 10px; font-size: 12.5px; color: #2B2F36; border-bottom: 1px solid #FAF8F3; vertical-align: middle; }
.cm-table tr:last-child td { border-bottom: none; }
.cm-table tr.selected td { background: #FAF8F3; }
.cm-idx { color: #9B978D; }
.cbx { width: 16px; height: 16px; border-radius: 4px; border: 1px solid #C7D8FB; background: #fff; color: #fff; font-size: 11px; line-height: 1; display: inline-flex; align-items: center; justify-content: center; }
.cbx.on { background: var(--blue); border-color: var(--blue); }
.cm-name-cell { display: flex; align-items: center; gap: 10px; min-width: 0; }
.cm-thumb { width: 54px; height: 38px; border-radius: 8px; flex: none; display: flex; align-items: center; justify-content: center; color: #fff; }
.cm-thumb.video { background: linear-gradient(135deg, #1657E9, #1657E9); }
.cm-thumb.doc { background: linear-gradient(135deg, #5B8BF0, #1657E9); }
.cm-name-main { min-width: 0; }
.cm-name { font-size: 13.5px; font-weight: 700; color: #0F42BC; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 260px; }
.cm-desc { margin-top: 2px; font-size: 11.5px; color: #77736A; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; max-width: 280px; }
.cm-meta { margin-top: 2px; font-size: 11px; color: #9B978D; }
.cm-learners { color: #1657E9; }
.cm-status { display: inline-block; font-size: 11px; padding: 2px 8px; border-radius: 999px; white-space: nowrap; }
.cm-status.pub { background: #E1F2ED; color: #0E8A76; }
.cm-status.off { background: #FAF8F3; color: #77736A; }
.cm-status.draft { background: #FAEFD9; color: #DE5327; }
.cm-ops { display: flex; gap: 10px; }
.cm-op { border: none; background: transparent; color: #1657E9; font-size: 12.5px; padding: 2px 0; cursor: pointer; }
.cm-op:hover { text-decoration: underline; }
.cm-op.danger { color: #C0392B; }
.cm-foot { padding: 10px 14px; font-size: 11.5px; color: #9B978D; border-top: 1px solid #FAF8F3; background: #FAF8F3; border-radius: 0 0 12px 12px; }
.cm-form { display: flex; flex-direction: column; gap: 13px; }
.cm-form-row { display: flex; flex-direction: column; gap: 6px; }
.cm-form-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; }
.cm-form-col { display: flex; flex-direction: column; gap: 6px; }
.cm-label { font-size: 12.5px; color: #2B2F36; font-weight: 600; }
.cm-label.req::before { content: '* '; color: #C0392B; }
.cm-ta { height: auto; padding: 9px 11px; resize: vertical; line-height: 1.7; border-radius: 9px; }
.cm-tip { display: flex; gap: 6px; align-items: flex-start; font-size: 11.5px; color: #77736A; line-height: 1.7; background: #FAF8F3; border-radius: 8px; padding: 9px 11px; }
@media (max-width: 1100px) {
  .cm-form-grid { grid-template-columns: 1fr; }
}
</style>
