<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import {
  Award,
  BookOpen,
  Briefcase,
  CheckCircle2,
  ClipboardList,
  FileText,
  GraduationCap,
  MessageSquareText,
  Play,
  PlayCircle,
  Target,
  Workflow,
} from 'lucide-vue-next'
import Modal from '@/components/Modal.vue'
import { api } from '@/api'
import type { AssetItem, CourseItem, ReportItem, SopScript, SopSessionSummary, StudentHomeData, StudentTaskItem } from '@/api/types'
import { toast } from '@/composables/feedback'
import { useQueryRef } from '@/composables/useQuerySync'
import { agentBadge, modeLabel, statusClass } from '@/utils/display'

type LTab = 'map' | 'courses' | 'practice' | 'exam' | 'cases'
const TAB: { key: LTab; label: string; icon: any }[] = [
  { key: 'map', label: '学习地图', icon: Target },
  { key: 'courses', label: '课程', icon: GraduationCap },
  { key: 'practice', label: '练习', icon: MessageSquareText },
  { key: 'exam', label: '考试', icon: Workflow },
  { key: 'cases', label: '案例', icon: Briefcase },
]

const router = useRouter()
const tab = useQueryRef<LTab>('tab', ['map', 'courses', 'practice', 'exam', 'cases'], 'map')
const loading = ref(true)
const courses = ref<CourseItem[]>([])
const cases = ref<AssetItem[]>([])
const sops = ref<SopScript[]>([])
const sopSessions = ref<SopSessionSummary[]>([])
const tasks = ref<StudentTaskItem[]>([])
const home = ref<StudentHomeData | null>(null)
const reports = ref<ReportItem[]>([])
const studyingId = ref<number | null>(null)
const startingSopId = ref<number | null>(null)
const detailCourse = ref<CourseItem | null>(null)
const courseOpen = ref(false)
const detailCase = ref<AssetItem | null>(null)
const caseOpen = ref(false)

const completedTasks = computed(() => home.value?.completed || 0)
const totalTasks = computed(() => home.value?.total || 0)
const sopPassed = computed(() => sopSessions.value.filter((s) => s.passed).length)
const mapSteps = computed(() => [
  {
    key: 'course',
    title: '课程学习',
    desc: '先学习业务与产品基础课程，为对练打好知识底子',
    metric: `${courses.value.length} 门已发布课程`,
    done: courses.value.length > 0 && courses.value.every((c) => c.learned),
    action: '去学习课程',
    icon: GraduationCap,
    go: () => (tab.value = 'courses'),
  },
  {
    key: 'task',
    title: '任务对练',
    desc: '与大模型客户实时语音 / 文本对练，完成通关要求',
    metric: `已完成 ${completedTasks.value} / ${totalTasks.value} 个任务`,
    done: totalTasks.value > 0 && completedTasks.value >= totalTasks.value,
    action: '去任务练习',
    icon: MessageSquareText,
    go: () => (tab.value = 'practice'),
  },
  {
    key: 'sop',
    title: 'SOP 流程考试',
    desc: '按标准业务流程逐题作答，系统实时评分与话术纠错',
    metric: `${sops.value.length} 个可用 SOP · 已通关 ${sopPassed.value} 次`,
    done: sopPassed.value > 0,
    action: '去考试',
    icon: Workflow,
    go: () => (tab.value = 'exam'),
  },
  {
    key: 'report',
    title: '能力报告与复盘',
    desc: '查看得分、话术评价、能力雷达与历史练习记录',
    metric: `${reports.value.length} 份练习报告`,
    done: reports.value.length > 0,
    action: '查看练习记录',
    icon: ClipboardList,
    go: () => router.push('/student/reports'),
  },
])

async function load() {
  loading.value = true
  const [c, ca, s, ss, h, r, t] = await Promise.allSettled([
    api.studentCourses(),
    api.studentCases(),
    api.listSopEnabled(),
    api.listSopSessions(),
    api.getStudentHome(),
    api.listStudentReports(),
    api.studentTasks(),
  ])
  if (c.status === 'fulfilled') courses.value = c.value
  if (ca.status === 'fulfilled') cases.value = ca.value
  if (s.status === 'fulfilled') sops.value = s.value
  if (ss.status === 'fulfilled') sopSessions.value = ss.value
  if (h.status === 'fulfilled') home.value = h.value
  if (r.status === 'fulfilled') reports.value = r.value
  if (t.status === 'fulfilled') tasks.value = t.value
  loading.value = false
}
onMounted(load)

async function study(c: CourseItem) {
  if (studyingId.value) return
  studyingId.value = c.id
  try {
    const res = await api.studyCourse(c.id)
    detailCourse.value = res
    courseOpen.value = true
    const idx = courses.value.findIndex((x) => x.id === c.id)
    if (idx >= 0) courses.value[idx] = { ...courses.value[idx], learners: res.learners, learned: true }
  } catch (e: any) {
    toast(e.message || '打开公开课失败', 'error')
  } finally {
    studyingId.value = null
  }
}
function openCase(c: AssetItem) {
  detailCase.value = c
  caseOpen.value = true
}

const activeSessions = computed(() => sopSessions.value.filter((s) => s.status === '进行中'))
function sessionOf(sopId: number): SopSessionSummary | undefined {
  return activeSessions.value.find((s) => s.sopId === sopId)
}
async function startSop(s: SopScript) {
  const active = sessionOf(s.id)
  if (active) {
    router.push(`/student/sop/practice/${active.id}`)
    return
  }
  if (startingSopId.value) return
  startingSopId.value = s.id
  try {
    const res = await api.startSopSession(s.id)
    router.push(`/student/sop/practice/${res.session.id}`)
  } catch (e: any) {
    toast(e.message || '开始考试失败', 'error')
  } finally {
    startingSopId.value = null
  }
}
function openSession(sess: SopSessionSummary) {
  router.push(`/student/sop/practice/${sess.id}`)
}
function typeIcon(c: CourseItem) {
  return c.courseType === '视频' ? PlayCircle : FileText
}
function sopStatusClass(status: string) {
  return status === '进行中' ? 'green' : status === '已完成' ? 'blue' : 'gray'
}
</script>

<template>
  <div class="lc page-pad">
    <div class="lc-head">
      <div>
        <div class="lc-title"><i class="title-bar"></i>学习中心</div>
        <div class="lc-sub">学 · 练 · 考 · 评一体化：课程学习、任务练习、SOP 考试与案例学习都在这里。</div>
      </div>
      <div class="lc-stats">
        <div class="lc-stat"><b>{{ courses.length }}</b><span>课程</span></div>
        <div class="lc-stat"><b>{{ tasks.length }}</b><span>练习任务</span></div>
        <div class="lc-stat"><b>{{ sops.length }}</b><span>SOP 考试</span></div>
        <div class="lc-stat"><b>{{ reports.length }}</b><span>练习报告</span></div>
      </div>
    </div>

    <div v-if="loading" class="lc-state">正在加载学习内容…</div>
    <div v-else class="lc-layout">
      <aside class="lc-nav">
        <button v-for="t in TAB" :key="t.key" class="lc-nav-item" :class="{ active: tab === t.key }" @click="tab = t.key">
          <component :is="t.icon" :size="16" /> {{ t.label }}
        </button>
      </aside>

      <section class="lc-body">
        <!-- 学习地图 -->
        <template v-if="tab === 'map'">
          <div class="lc-map">
            <div v-for="(s, i) in mapSteps" :key="s.key" class="map-step">
              <div class="map-index">{{ i + 1 }}</div>
              <div class="map-card" :class="{ done: s.done }">
                <div class="map-ico"><component :is="s.icon" :size="20" /></div>
                <div class="map-main">
                  <div class="map-title">{{ s.title }} <span v-if="s.done" class="map-done"><CheckCircle2 :size="13" /> 已达成</span></div>
                  <div class="map-desc">{{ s.desc }}</div>
                  <div class="map-metric">{{ s.metric }}</div>
                </div>
                <button class="map-btn" @click="s.go()">{{ s.action }} →</button>
              </div>
            </div>
          </div>
          <div class="lc-tip">
            <Award :size="14" /> 学习地图按「课程学习 → 任务练习 → SOP 流程考试 → 能力报告复盘」组织；完成对练与 SOP 后，教师可在数据中心查看你的能力画像。
          </div>
        </template>

        <!-- 课程 -->
        <template v-else-if="tab === 'courses'">
          <div v-if="!courses.length" class="lc-state">暂无可学习的公开课，等待管理员发布</div>
          <div v-else class="course-grid">
            <div v-for="c in courses" :key="c.id" class="course-card">
              <div class="cc-cover" :class="c.courseType === '视频' ? 'video' : 'doc'">
                <component :is="typeIcon(c)" :size="26" />
                <span class="cc-type">{{ c.courseType }}</span>
              </div>
              <div class="cc-body">
                <div class="cc-title">{{ c.title }}</div>
                <div class="cc-meta">
                  <span>{{ c.category }}</span><i>·</i><span>{{ c.chapterCount }} 课时</span><i>·</i><span>{{ c.learners }} 人已学</span>
                </div>
                <p class="cc-desc">{{ c.description || '暂无课程简介' }}</p>
                <div class="cc-foot">
                  <span v-if="c.learned" class="cc-learned"><CheckCircle2 :size="13" /> 已学习</span>
                  <span v-else class="cc-unlearned">未学习</span>
                  <button class="cc-btn" :disabled="studyingId === c.id" @click="study(c)">
                    <BookOpen :size="14" /> {{ studyingId === c.id ? '打开中…' : '开始学习' }}
                  </button>
                </div>
              </div>
            </div>
          </div>
        </template>

        <!-- 练习 -->
        <template v-else-if="tab === 'practice'">
          <div v-if="!tasks.length" class="lc-state">暂无可练习的任务，等待老师发布</div>
          <div v-else class="practice-list">
            <div v-for="t in tasks" :key="t.id" class="practice-item">
              <span class="pi-ico" :class="agentBadge(t.agentKey, t.agentCategory, t.agentName).tone">
                {{ agentBadge(t.agentKey, t.agentCategory, t.agentName).char }}
              </span>
              <div class="pi-main">
                <div class="pi-title">
                  {{ t.name }}
                  <span class="tag" :class="statusClass(t.status)">{{ t.status }}</span>
                  <span class="tag blue">{{ modeLabel(t.mode) }}</span>
                </div>
                <div class="pi-meta">
                  练习进度 {{ t.progress?.completedTimes || 0 }} / {{ t.requiredTimes }} 次 · 通关分 {{ t.passScore }} · {{ t.progress?.requirementStatus || '待完成' }}
                </div>
                <div class="pi-bar"><i :style="{ width: Math.min(100, ((t.progress?.completedTimes || 0) / Math.max(1, t.requiredTimes)) * 100) + '%' }"></i></div>
              </div>
              <button class="cc-btn" @click="router.push(`/student/tasks/${t.id}`)"><Play :size="14" /> 去练习</button>
            </div>
          </div>
        </template>

        <!-- 考试（SOP 考试） -->
        <template v-else-if="tab === 'exam'">
          <div class="exam-section-title">SOP 考试列表</div>
          <div v-if="!sops.length" class="lc-state">暂无已启用的 SOP 考试</div>
          <div v-else class="sop-cards">
            <div v-for="s in sops" :key="s.id" class="sop-item">
              <div class="si-ico"><Workflow :size="19" /></div>
              <div class="si-main">
                <div class="si-title">{{ s.name }}</div>
                <div class="si-meta">
                  {{ s.scene }} · {{ s.questionCount }} 个对练节点 · 满分 {{ s.totalScore }} · 通关 {{ s.config?.passScore ?? 60 }} 分
                  <template v-if="s.config?.examDurationMin"> · 限时 {{ s.config.examDurationMin }} 分钟</template>
                  <template v-if="s.config?.randomCount"> · 随机抽题 {{ s.config.randomCount }} 题</template>
                </div>
                <p class="si-desc">{{ s.description || '按流程提示逐题作答，实时评分与话术纠错' }}</p>
              </div>
              <button class="cc-btn" :disabled="startingSopId === s.id" @click="startSop(s)">
                {{ sessionOf(s.id) ? '继续考试' : startingSopId === s.id ? '进入中…' : '开始考试' }}
              </button>
            </div>
          </div>

          <div class="exam-section-title" style="margin-top: 18px">我的考试记录</div>
          <div v-if="!sopSessions.length" class="lc-state">暂无考试记录，选择一个 SOP 开始考试吧</div>
          <div v-else class="exam-table-wrap">
            <table class="exam-table">
              <thead>
                <tr>
                  <th>SOP 名称</th>
                  <th>状态</th>
                  <th>得分</th>
                  <th>结果</th>
                  <th>开始时间</th>
                  <th>操作</th>
                </tr>
              </thead>
              <tbody>
                <tr v-for="sess in sopSessions" :key="sess.id">
                  <td><b class="exam-name">{{ sess.sopName }}</b></td>
                  <td><span class="tag" :class="sopStatusClass(sess.status)">{{ sess.status }}</span></td>
                  <td><b class="exam-score">{{ sess.score }}</b> / {{ sess.totalScore }}</td>
                  <td>
                    <span v-if="sess.status === '已完成'" class="tag" :class="sess.passed ? 'green' : 'red'">{{ sess.passed ? '已通关' : '未通关' }}</span>
                    <span v-else class="exam-muted">—</span>
                  </td>
                  <td class="exam-muted">{{ (sess.createdAt || '').slice(0, 16) }}</td>
                  <td>
                    <button class="link-btn" @click="openSession(sess)">{{ sess.status === '进行中' ? '继续考试' : '查看结果' }}</button>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </template>

        <!-- 案例 -->
        <template v-else>
          <div v-if="!cases.length" class="lc-state">暂无案例内容</div>
          <div v-else class="case-grid">
            <button v-for="c in cases" :key="c.id" class="case-card" @click="openCase(c)">
              <div class="case-head"><span class="case-tag">{{ c.category || '通用' }}</span><span class="case-format">{{ c.format }}</span></div>
              <div class="case-title">{{ c.title }}</div>
              <div class="case-preview">{{ c.content }}</div>
              <div class="case-more">查看案例详情 →</div>
            </button>
          </div>
        </template>
      </section>
    </div>

    <!-- 公开课学习弹窗 -->
    <Modal v-model="courseOpen" :title="detailCourse?.title || '公开课学习'" width="680px">
      <div v-if="detailCourse" class="cd">
        <div class="cd-meta">
          <span class="cd-tag">{{ detailCourse.category }}</span>
          <span>{{ detailCourse.courseType }} · {{ detailCourse.chapterCount }} 课时 · {{ detailCourse.fileFormat }}</span>
          <span class="cd-learners">{{ detailCourse.learners }} 人已学习</span>
        </div>
        <p v-if="detailCourse.description" class="cd-desc">{{ detailCourse.description }}</p>
        <div class="cd-content">
          <div class="cd-label"><FileText :size="14" /> 课程大纲 / 内容</div>
          <pre class="cd-text">{{ detailCourse.content || '该课程暂未填写课程大纲内容。' }}</pre>
        </div>
        <div class="cd-tip">当前课程以文字大纲形式提供学习内容；真实视频/文档课件播放规划中，暂未开放。</div>
      </div>
      <template #footer>
        <button class="pill-btn" @click="courseOpen = false">完成学习</button>
      </template>
    </Modal>

    <!-- 案例详情弹窗 -->
    <Modal v-model="caseOpen" :title="detailCase?.title || '案例详情'" width="640px">
      <div v-if="detailCase" class="cd">
        <div class="cd-meta">
          <span class="cd-tag">{{ detailCase.category || '通用' }}</span>
          <span>{{ detailCase.format }} · {{ detailCase.kindLabel }}</span>
        </div>
        <pre class="cd-text">{{ detailCase.content }}</pre>
        <div v-if="detailCase.answer" class="cd-answer">参考答案：{{ detailCase.answer }}</div>
      </div>
      <template #footer>
        <button class="pill-btn" @click="caseOpen = false">关闭</button>
      </template>
    </Modal>
  </div>
</template>

<style scoped>
.lc-head { display: flex; justify-content: space-between; align-items: flex-end; gap: 16px; margin: 4px 2px 16px; flex-wrap: wrap; }
.lc-title { display: flex; align-items: center; gap: 8px; font-size: 16px; font-weight: 700; color: #1f2d44; }
.title-bar { width: 3px; height: 15px; border-radius: 2px; background: var(--blue); display: inline-block; }
.lc-sub { margin-top: 5px; font-size: 12.5px; color: #8493a9; }
.lc-stats { display: flex; gap: 10px; }
.lc-stat { background: #fff; border: 1px solid #edf1f8; border-radius: 10px; padding: 7px 14px; text-align: center; min-width: 78px; }
.lc-stat b { display: block; font-size: 18px; font-weight: 800; color: #25447f; line-height: 1.2; }
.lc-stat span { font-size: 11px; color: #8b99ad; }
.lc-state { padding: 40px 0; text-align: center; color: #93a0b4; font-size: 13px; }
.lc-layout { display: grid; grid-template-columns: 172px minmax(0, 1fr); gap: 16px; align-items: start; }
.lc-nav { background: #fff; border: 1px solid #edf1f8; border-radius: 13px; padding: 8px; display: flex; flex-direction: column; gap: 3px; position: sticky; top: 6px; }
.lc-nav-item { display: flex; align-items: center; gap: 8px; height: 40px; padding: 0 12px; border-radius: 9px; border: none; background: transparent; font-size: 13.5px; color: #475970; cursor: pointer; text-align: left; }
.lc-nav-item:hover { background: #f5f9ff; color: var(--blue); }
.lc-nav-item.active { background: linear-gradient(95deg, #4b8bff, #2f6bff); color: #fff; font-weight: 600; box-shadow: 0 6px 14px rgba(47, 107, 255, 0.24); }
.lc-body { min-width: 0; }

.lc-map { display: flex; flex-direction: column; gap: 0; }
.map-step { display: flex; gap: 12px; position: relative; }
.map-index { width: 30px; height: 30px; border-radius: 50%; background: #eef4ff; color: #2f6bff; font-size: 13px; font-weight: 800; display: inline-flex; align-items: center; justify-content: center; flex: none; margin-top: 16px; z-index: 1; }
.map-step::before { content: ''; position: absolute; left: 14.5px; top: 46px; bottom: -16px; width: 1px; background: #dbe6f7; }
.map-step:last-child::before { display: none; }
.map-card { flex: 1; display: flex; align-items: center; gap: 14px; background: #fff; border: 1px solid #edf1f8; border-radius: 13px; padding: 16px 18px; margin-bottom: 14px; }
.map-card.done { border-color: #c9e9d8; background: linear-gradient(100deg, #f6fdf9, #fff); }
.map-ico { width: 42px; height: 42px; border-radius: 12px; background: #eef4ff; color: #2f6bff; display: inline-flex; align-items: center; justify-content: center; flex: none; }
.map-card.done .map-ico { background: #e8f8ef; color: #159a5c; }
.map-main { flex: 1; min-width: 0; }
.map-title { font-size: 14.5px; font-weight: 700; color: #1f2d44; display: flex; align-items: center; gap: 8px; }
.map-done { display: inline-flex; align-items: center; gap: 3px; font-size: 11px; font-weight: 600; color: #159a5c; background: #e8f8ef; border-radius: 999px; padding: 1px 8px; }
.map-desc { margin-top: 4px; font-size: 12.5px; color: #6b7c93; }
.map-metric { margin-top: 5px; font-size: 12px; color: #2f6bff; font-weight: 600; }
.map-btn { flex: none; height: 34px; padding: 0 14px; border-radius: 9px; border: 1px solid #cfe0ff; background: #f2f7ff; color: #2f6bff; font-size: 12.5px; cursor: pointer; white-space: nowrap; }
.map-btn:hover { background: #e6f0ff; }
.lc-tip { display: flex; align-items: flex-start; gap: 6px; margin-top: 2px; font-size: 12px; color: #7b8aa0; background: #f8faff; border: 1px solid #eef3fb; border-radius: 9px; padding: 10px 12px; line-height: 1.7; }

.course-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(290px, 1fr)); gap: 16px; }
.course-card { background: #fff; border: 1px solid #edf1f8; border-radius: 14px; overflow: hidden; display: flex; flex-direction: column; transition: all 0.16s; }
.course-card:hover { transform: translateY(-2px); box-shadow: 0 14px 30px rgba(60, 100, 190, 0.1); }
.cc-cover { height: 106px; display: flex; align-items: center; justify-content: center; color: #fff; position: relative; }
.cc-cover.video { background: linear-gradient(135deg, #6fa2ff, #3c6ff2); }
.cc-cover.doc { background: linear-gradient(135deg, #8ec5ff, #5b8def); }
.cc-type { position: absolute; right: 10px; top: 10px; font-size: 10.5px; background: rgba(255, 255, 255, 0.24); border-radius: 999px; padding: 2px 8px; }
.cc-body { padding: 13px 15px 14px; display: flex; flex-direction: column; flex: 1; }
.cc-title { font-size: 15px; font-weight: 700; color: #1f2d44; }
.cc-meta { margin-top: 5px; font-size: 11.5px; color: #8b99ad; display: flex; gap: 5px; flex-wrap: wrap; }
.cc-meta i { font-style: normal; color: #c3ccd9; }
.cc-desc { margin-top: 8px; font-size: 12.5px; color: #687890; line-height: 1.7; flex: 1; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.cc-foot { margin-top: 12px; display: flex; align-items: center; justify-content: space-between; }
.cc-learned { display: inline-flex; align-items: center; gap: 3px; font-size: 11.5px; color: #159a5c; }
.cc-unlearned { font-size: 11.5px; color: #a3aebe; }
.cc-btn { height: 34px; padding: 0 14px; border-radius: 9px; border: none; background: linear-gradient(135deg, #5b93ff, #2f6bff); color: #fff; font-size: 12.5px; font-weight: 600; display: inline-flex; align-items: center; gap: 5px; cursor: pointer; box-shadow: 0 6px 14px rgba(47, 107, 255, 0.22); white-space: nowrap; }
.cc-btn:hover { filter: brightness(1.04); }
.cc-btn:disabled { opacity: 0.65; cursor: not-allowed; }

.practice-list { display: flex; flex-direction: column; gap: 12px; }
.practice-item { display: flex; align-items: center; gap: 13px; background: #fff; border: 1px solid #edf1f8; border-radius: 13px; padding: 14px 16px; }
.pi-ico { width: 42px; height: 42px; border-radius: 12px; display: inline-flex; align-items: center; justify-content: center; font-size: 17px; font-weight: 800; flex: none; }
.pi-ico.blue { background: #edf3ff; color: #3b74f5; }
.pi-ico.orange { background: #fff4e6; color: #d98a24; }
.pi-ico.green { background: #e9f9f0; color: #1f9d61; }
.pi-ico.purple { background: #f2efff; color: #7c63f0; }
.pi-ico.red { background: #fff0ee; color: #e0573f; }
.pi-main { flex: 1; min-width: 0; }
.pi-title { display: flex; align-items: center; gap: 7px; font-size: 14px; font-weight: 700; color: #1f2d44; flex-wrap: wrap; }
.pi-meta { margin-top: 5px; font-size: 12px; color: #8b99ad; }
.pi-bar { margin-top: 7px; height: 6px; border-radius: 999px; background: #eef2f9; overflow: hidden; max-width: 360px; }
.pi-bar i { display: block; height: 100%; border-radius: 999px; background: linear-gradient(90deg, #6aa0ff, #2f6bff); }

.exam-section-title { font-size: 13.5px; font-weight: 700; color: #2b3b53; margin-bottom: 10px; }
.sop-cards { display: flex; flex-direction: column; gap: 12px; }
.sop-item { display: flex; align-items: center; gap: 14px; background: #fff; border: 1px solid #edf1f8; border-radius: 13px; padding: 15px 17px; }
.si-ico { width: 42px; height: 42px; border-radius: 12px; background: linear-gradient(140deg, #e8f1ff, #ece8ff); color: #3b6ff2; display: inline-flex; align-items: center; justify-content: center; flex: none; }
.si-main { flex: 1; min-width: 0; }
.si-title { font-size: 14.5px; font-weight: 700; color: #1f2d44; }
.si-meta { margin-top: 3px; font-size: 11.5px; color: #8b99ad; line-height: 1.6; }
.si-desc { margin-top: 4px; font-size: 12.5px; color: #687890; line-height: 1.6; }
.exam-table-wrap { background: #fff; border: 1px solid #edf1f8; border-radius: 13px; overflow-x: auto; }
.exam-table { width: 100%; border-collapse: collapse; font-size: 12.5px; min-width: 640px; }
.exam-table th { text-align: left; padding: 10px 12px; background: #fafcff; color: #8b99ad; font-weight: 600; white-space: nowrap; }
.exam-table td { padding: 11px 12px; border-top: 1px solid #f1f4f9; color: #46566e; }
.exam-name { color: #1f2d44; }
.exam-score { color: #2f6bff; font-size: 14px; }
.exam-muted { color: #98a4b8; white-space: nowrap; }
.link-btn { border: none; background: transparent; color: #2f6bff; font-size: 12.5px; cursor: pointer; padding: 0; }
.link-btn:hover { text-decoration: underline; }

.case-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(300px, 1fr)); gap: 14px; }
.case-card { text-align: left; background: #fff; border: 1px solid #edf1f8; border-radius: 13px; padding: 14px 16px 12px; cursor: pointer; transition: all 0.16s; display: flex; flex-direction: column; }
.case-card:hover { transform: translateY(-2px); box-shadow: 0 12px 26px rgba(60, 100, 190, 0.1); border-color: #d9e6fb; }
.case-head { display: flex; align-items: center; gap: 6px; }
.case-tag { font-size: 11px; color: #2f6bff; background: #ebf2ff; border-radius: 5px; padding: 2px 8px; }
.case-format { font-size: 11px; color: #8493a9; background: #f3f6fb; border-radius: 5px; padding: 2px 7px; }
.case-title { margin-top: 9px; font-size: 14px; font-weight: 700; color: #1f2d44; line-height: 1.5; }
.case-preview { margin-top: 6px; font-size: 12.5px; color: #63748d; line-height: 1.7; display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; flex: 1; }
.case-more { margin-top: 10px; font-size: 12px; color: #2f6bff; font-weight: 600; }

.cd { display: flex; flex-direction: column; gap: 10px; }
.cd-meta { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; font-size: 12px; color: #7b8aa0; }
.cd-tag { font-size: 11px; color: #2f6bff; background: #ebf2ff; border-radius: 5px; padding: 2px 8px; }
.cd-learners { margin-left: auto; color: #2f6bff; font-weight: 600; }
.cd-desc { font-size: 13px; color: #4d5f79; line-height: 1.7; }
.cd-label { display: flex; align-items: center; gap: 5px; font-size: 12.5px; font-weight: 700; color: #34455d; margin-bottom: 6px; }
.cd-content { background: #f8faff; border: 1px solid #eef3fb; border-radius: 10px; padding: 11px 13px; }
.cd-text { margin: 0; font-family: inherit; font-size: 12.5px; line-height: 1.85; color: #34455d; white-space: pre-wrap; word-break: break-word; max-height: 42vh; overflow-y: auto; }
.cd-answer { font-size: 12.5px; color: #159a5c; background: #effaf4; border-radius: 8px; padding: 8px 11px; }
.cd-tip { font-size: 11.5px; color: #93a0b4; line-height: 1.65; }

@media (max-width: 1024px) {
  .lc-layout { grid-template-columns: 1fr; }
  .lc-nav { flex-direction: row; flex-wrap: wrap; position: static; }
  .lc-stats { flex-wrap: wrap; }
}
</style>
