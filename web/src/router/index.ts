import { createRouter, createWebHistory } from 'vue-router'
import AppShell from '@/components/AppShell.vue'
import { homePathFor, isLoggedIn, isTeacher } from '@/stores/auth'

const router = createRouter({
  history: createWebHistory(),
  scrollBehavior: () => ({ top: 0 }),
  routes: [
    { path: '/', redirect: '/admin/home' },
    { path: '/login', name: 'login', component: () => import('@/views/LoginView.vue'), meta: { title: '登录', layout: 'blank' } },
    {
      path: '/admin',
      component: AppShell,
      props: { variant: 'admin' },
      meta: { layout: 'shell', variant: 'admin', roles: ['teacher'] },
      children: [
        { path: '', redirect: '/admin/home' },
        {
          path: 'home',
          name: 'admin-home',
          component: () => import('@/views/admin/AdminHome.vue'),
          meta: { title: '教学首页', activeMenu: 'home' },
        },
        { path: 'kb', redirect: '/admin/kb/docs' },
        {
          path: 'kb/:section(docs|material|question|course|case)',
          name: 'admin-kb',
          component: () => import('@/views/admin/KnowledgeView.vue'),
          meta: { title: '知识库', activeMenu: 'kb' },
        },
        {
          path: 'scripts',
          name: 'admin-scripts',
          component: () => import('@/views/admin/ScriptsView.vue'),
          meta: { title: '会话创建', activeMenu: 'practice' },
        },
        {
          path: 'rubrics/:id/edit',
          name: 'admin-rubric-edit',
          component: () => import('@/views/admin/RubricEditView.vue'),
          meta: { title: '编辑能力雷达', activeMenu: 'practice' },
        },
        {
          path: 'tasks',
          name: 'admin-tasks',
          component: () => import('@/views/admin/TasksView.vue'),
          meta: { title: '会话任务', activeMenu: 'practice' },
        },
        {
          path: 'tasks/new',
          name: 'admin-task-new',
          component: () => import('@/views/admin/TaskEditView.vue'),
          meta: { title: '新建任务', activeMenu: 'practice' },
        },
        {
          path: 'tasks/:id/edit',
          name: 'admin-task-edit',
          component: () => import('@/views/admin/TaskEditView.vue'),
          meta: { title: '编辑任务', activeMenu: 'practice' },
        },
        {
          path: 'sop',
          name: 'admin-sop',
          component: () => import('@/views/admin/SopView.vue'),
          meta: { title: 'SOP 陪练', activeMenu: 'sop' },
        },
        {
          path: 'sop/:id',
          name: 'admin-sop-edit',
          component: () => import('@/views/admin/SopEditorView.vue'),
          meta: { title: 'SOP 编排', activeMenu: 'sop' },
        },
        {
          path: 'ops',
          name: 'admin-ops',
          component: () => import('@/views/admin/OpsView.vue'),
          meta: { title: '智能运营', activeMenu: 'ops' },
        },
        {
          path: 'data',
          name: 'admin-data',
          component: () => import('@/views/admin/DataCenterView.vue'),
          meta: { title: '数据中心', activeMenu: 'data' },
        },
        {
          path: 'config',
          name: 'admin-config',
          component: () => import('@/views/admin/ConfigView.vue'),
          meta: { title: '配置中心', activeMenu: 'config' },
        },
        { path: 'compliance', redirect: '/admin/config?tab=compliance' },
      ],
    },
    {
      path: '/student',
      component: AppShell,
      props: { variant: 'student' },
      meta: { layout: 'shell', variant: 'student' },
      children: [
        { path: '', redirect: '/student/home' },
        {
          path: 'home',
          name: 'student-home',
          component: () => import('@/views/student/StudentHome.vue'),
          meta: { title: '学员首页', activeMenu: 'home' },
        },
        {
          path: 'learning',
          name: 'student-learning',
          component: () => import('@/views/student/LearningCenter.vue'),
          meta: { title: '学习中心', activeMenu: 'learning' },
        },
        { path: 'sop', redirect: '/student/learning?tab=exam' },
        {
          path: 'tasks',
          name: 'student-tasks',
          component: () => import('@/views/student/StudentTasks.vue'),
          meta: { title: '大模型陪练', activeMenu: 'practice' },
        },
        {
          path: 'reports',
          name: 'student-reports',
          component: () => import('@/views/student/StudentReports.vue'),
          meta: { title: '练习记录', activeMenu: 'reports' },
        },
      ],
    },
    // 沉浸式练习页：独立布局（不展示侧边栏与全局顶栏）
    {
      path: '/student/tasks/:id',
      name: 'student-prepare',
      component: () => import('@/views/student/StudentPrepare.vue'),
      meta: { title: '练习准备', layout: 'focus' },
    },
    {
      path: '/student/practice/:sessionId',
      name: 'student-practice',
      component: () => import('@/views/student/StudentPractice.vue'),
      meta: { title: '实时对练', layout: 'focus' },
    },
    {
      path: '/student/report/:sessionId',
      name: 'student-report',
      component: () => import('@/views/student/StudentReport.vue'),
      meta: { title: '练习报告', layout: 'focus' },
    },
    {
      path: '/student/sop/practice/:sessionId',
      name: 'student-sop-practice',
      component: () => import('@/views/student/SopPractice.vue'),
      meta: { title: 'SOP 考试', layout: 'focus' },
    },
    { path: '/:pathMatch(.*)*', name: 'not-found', component: () => import('@/views/NotFound.vue'), meta: { title: '页面不存在', layout: 'blank' } },
  ],
})

router.beforeEach((to) => {
  if (to.path === '/login') {
    return isLoggedIn() ? homePathFor() : true
  }
  if (!isLoggedIn()) {
    return { path: '/login', query: to.fullPath && to.fullPath !== '/' ? { redirect: to.fullPath } : {} }
  }
  if (to.path.startsWith('/admin') && !isTeacher.value) {
    return '/student/home'
  }
  return true
})

router.afterEach((to) => {
  const title = (to.meta?.title as string) || ''
  document.title = title ? `${title} · 智能陪练` : '智能陪练'
})

export default router
