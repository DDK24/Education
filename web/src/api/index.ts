import { downloadBlob, request, requestBlob, streamTurn, uploadFile } from './client'
import type {
  AnalyticsOverview,
  AssetItem,
  AuditLogItem,
  AuthUser,
  ConfigStatus,
  CourseCategory,
  CourseItem,
  ComplianceLogItem,
  DashboardData,
  DemoAccounts,
  GroupInfo,
  DimScore,
  DocumentItem,
  Evaluation,
  OrgUserItem,
  PracticeSession,
  PushCampaign,
  PushPayload,
  ReportItem,
  RoleProfile,
  Rubric,
  Script,
  SopAnswerResult,
  SopScript,
  SopSessionDetail,
  SopSessionSummary,
  SopTestResponse,
  StudentHomeData,
  StudentProfile,
  StudentTaskDetail,
  StudentTaskItem,
  Task,
  TaskReport,
  Turn,
} from './types'

export const api = {
  /* 登录 */
  login: (username: string, password: string, portal?: string) =>
    request<{ token: string; user: AuthUser }>('POST', '/api/auth/login', { username, password, portal: portal || '' }),
  me: () => request<AuthUser>('GET', '/api/auth/me'),
  demoAccounts: () => request<DemoAccounts>('GET', '/api/auth/demo-accounts'),

  /* 首页 */
  getDashboard: (range: 'week' | 'month' | 'quarter' | 'year' = 'week') =>
    request<DashboardData>('GET', `/api/dashboard?range=${range}`),
  getStudentHome: (params: { type?: string; taskId?: number | null; roleId?: number | null } = {}) => {
    const q = new URLSearchParams()
    if (params.type) q.set('type', params.type)
    if (params.taskId) q.set('taskId', String(params.taskId))
    if (params.roleId) q.set('roleId', String(params.roleId))
    const qs = q.toString()
    return request<StudentHomeData>('GET', `/api/student/home${qs ? `?${qs}` : ''}`)
  },

  /* 角色 */
  listRoles: () => request<RoleProfile[]>('GET', '/api/roles'),
  createRole: (payload: Partial<RoleProfile>) => request<RoleProfile>('POST', '/api/roles', payload),

  /* 剧本 */
  listScripts: (keyword = '') => request<Script[]>('GET', `/api/scripts${keyword ? `?keyword=${encodeURIComponent(keyword)}` : ''}`),
  createScript: (payload: { name: string; group: string; agentCategory: string; agentKey: string; agentName: string }) =>
    request<Script>('POST', '/api/scripts', payload),
  updateScript: (id: number, payload: Partial<Script>) => request<Script>('PUT', `/api/scripts/${id}`, payload),
  deleteScript: (id: number) => request<{ ok: boolean }>('DELETE', `/api/scripts/${id}`),
  copyScript: (id: number) => request<Script>('POST', `/api/scripts/${id}/copy`),
  aiPolish: (text: string, mode: 'polish' | 'write' = 'polish') =>
    request<{ text: string }>('POST', '/api/scripts/ai/polish', { text, mode }),
  generateFramework: (
    scriptId: number,
    params: { nodeCount?: number; granularity?: string; includeIndicator?: boolean } = {},
  ) =>
    request<{ theme: string; nodes: any[] }>('POST', `/api/scripts/${scriptId}/ai/framework`, params),
  uploadKnowledge: (scriptId: number, file: File) => {
    const fd = new FormData()
    fd.append('file', file)
    return uploadFile<{ name: string; status: string; docId: number; chars: number }>(
      `/api/scripts/${scriptId}/upload`,
      fd,
    )
  },
  saveRubric: (scriptId: number, rubric: Rubric) => request<Rubric>('PUT', `/api/scripts/${scriptId}/rubric`, rubric),
  testRubric: (scriptId: number, text: string, rubric?: Rubric) =>
    request<{ scores: DimScore[]; nodeScore: number }>('POST', `/api/scripts/${scriptId}/rubric/test`, { text, rubric }),
  previewChat: (scriptId: number, roleId: number, messages: { role: string; content: string }[]) =>
    request<{ reply: string; roleName: string }>('POST', `/api/scripts/${scriptId}/preview`, { roleId, messages }),

  /* 任务 */
  listTasks: (keyword = '') => request<(Task & { progress?: any })[]>('GET', `/api/tasks${keyword ? `?keyword=${encodeURIComponent(keyword)}` : ''}`),
  getTask: (id: number) => request<Task & { progress?: any }>('GET', `/api/tasks/${id}`),
  createTask: (payload: Partial<Task>) => request<Task & { progress?: any }>('POST', '/api/tasks', payload),
  updateTask: (id: number, payload: Partial<Task>) => request<Task & { progress?: any }>('PUT', `/api/tasks/${id}`, payload),
  deleteTask: (id: number) => request<{ ok: boolean }>('DELETE', `/api/tasks/${id}`),
  copyTask: (id: number) => request<Task & { progress?: any }>('POST', `/api/tasks/${id}/copy`),
  listScopeUsers: () => request<{ id: number; name: string; type: string; joinedAt: string }[]>('GET', '/api/users/scope'),

  /* 学员端 */
  studentTasks: (keyword = '') => request<StudentTaskItem[]>('GET', `/api/student/tasks${keyword ? `?keyword=${encodeURIComponent(keyword)}` : ''}`),
  studentTaskDetail: (id: number) => request<StudentTaskDetail>('GET', `/api/student/tasks/${id}`),
  uploadRecording: (sessionId: string, blob: Blob) => {
    const fd = new FormData()
    const ext = blob.type.includes('ogg') ? 'ogg' : blob.type.includes('mp4') ? 'm4a' : 'webm'
    fd.append('file', blob, `recording.${ext}`)
    return uploadFile<{ url: string; key: string; size: number }>(`/api/sessions/${sessionId}/recording`, fd)
  },
  /* 语音转文字：上传录音片段，返回识别文本 */
  transcribeSpeech: (blob: Blob) => {
    const type = blob.type || ''
    const ext = type.includes('ogg') ? 'ogg' : type.includes('mp4') ? 'm4a' : type.includes('wav') ? 'wav' : type.includes('mpeg') ? 'mp3' : 'webm'
    const fd = new FormData()
    fd.append('file', blob, `speech.${ext}`)
    return uploadFile<{ text: string; audioUrl?: string }>('/api/asr/transcribe', fd)
  },
  startSession: (taskId: number, roleId?: number) =>
    request<PracticeSession>('POST', `/api/student/tasks/${taskId}/sessions`, { roleId }),
  getSession: (sessionId: string) =>
    request<{ session: PracticeSession; task: any; script: any; role: RoleProfile; progress: any; dialogue: any }>('GET', `/api/sessions/${sessionId}`),
  getSuggestion: (sessionId: string) => request<{ suggestion: string }>('GET', `/api/sessions/${sessionId}/suggestion`),
  pauseSession: (sessionId: string) => request<PracticeSession>('POST', `/api/sessions/${sessionId}/pause`),
  resumeSession: (sessionId: string) => request<PracticeSession>('POST', `/api/sessions/${sessionId}/resume`),
  interruptSession: (sessionId: string) => request<PracticeSession>('POST', `/api/sessions/${sessionId}/interrupt`),
  sendTurn: (sessionId: string, text: string, audioUrl?: string) =>
    request<{ session: PracticeSession; reply: Turn }>('POST', `/api/sessions/${sessionId}/turns`, { text, audioUrl: audioUrl || '' }),
  hangup: (sessionId: string) => request<{ status: string }>('POST', `/api/sessions/${sessionId}/hangup`),
  getEvaluation: (sessionId: string) =>
    request<{ status: 'analyzing' | 'done'; evaluation?: Evaluation }>('GET', `/api/sessions/${sessionId}/evaluation`),
  submitFeedback: (sessionId: string, payload: { rating: number; comment: string }) =>
    request<{ ok: boolean }>('POST', `/api/sessions/${sessionId}/feedback`, payload),
  listStudentReports: () => request<ReportItem[]>('GET', '/api/student/reports'),
  /* 语音合成：AI 回复转音频（返回 MP3 Blob） */
  synthesizeSpeech: (text: string, gender?: string, voice?: string) =>
    requestBlob('/api/tts/synthesize', { text, gender, voice }),
  listTtsVoices: () =>
    request<{ id: string; label: string; gender: string; default: boolean }[]>('GET', '/api/tts/voices'),

  /* 知识库文档 */
  listDocuments: (keyword = '') =>
    request<DocumentItem[]>('GET', `/api/documents${keyword ? `?keyword=${encodeURIComponent(keyword)}` : ''}`),
  getDocument: (id: number) => request<DocumentItem>('GET', `/api/documents/${id}`),
  deleteDocument: (id: number) => request<{ ok: boolean }>('DELETE', `/api/documents/${id}`),

  /* 任务报表与导出 */
  getTaskReport: (taskId: number) => request<TaskReport>('GET', `/api/tasks/${taskId}/report`),
  downloadTaskReport: (taskId: number) => downloadBlob(`/api/tasks/${taskId}/report/export`),

  /* 分组管理 */
  listGroups: (kind: 'script' | 'task') => request<GroupInfo[]>('GET', `/api/groups?kind=${kind}`),
  createGroup: (kind: 'script' | 'task', name: string) =>
    request<{ ok: boolean; group: string }>('POST', '/api/groups', { kind, name }),
  renameGroup: (kind: 'script' | 'task', oldName: string, newName: string) =>
    request<{ ok: boolean; group: string }>('PUT', '/api/groups', { kind, oldName, newName }),
  deleteGroup: (kind: 'script' | 'task', name: string) =>
    request<{ ok: boolean; moved: number }>('DELETE', '/api/groups', { kind, name }),
  moveScriptsBatch: (ids: number[], group: string) =>
    request<{ ok: boolean; updated: number; group: string }>('POST', '/api/scripts/batch-group', { ids, group }),
  moveTasksBatch: (ids: number[], group: string) =>
    request<{ ok: boolean; updated: number; group: string }>('POST', '/api/tasks/batch-group', { ids, group }),

  /* 图片上传：任务封面 / 角色头像 */
  uploadImage: (file: File) => {
    const fd = new FormData()
    fd.append('file', file)
    return uploadFile<{ url: string; key: string; size: number }>('/api/uploads/image', fd)
  },

  /* 合规与审计 */
  listComplianceLogs: (limit = 100) => request<ComplianceLogItem[]>('GET', `/api/compliance/logs?limit=${limit}`),
  listComplianceWords: () => request<{ words: string[]; count: number }>('GET', '/api/compliance/words'),
  listAuditLogs: (limit = 100) => request<AuditLogItem[]>('GET', `/api/audit/logs?limit=${limit}`),

  /* 配置中心 */
  getConfigStatus: () => request<ConfigStatus>('GET', '/api/config/status'),
  testAi: () =>
    request<{ ok: boolean; provider: string; model?: string; baseUrl?: string; latencyMs?: number; reply?: string; error?: string }>(
      'POST',
      '/api/ai/test',
    ),
  listUsers: () => request<OrgUserItem[]>('GET', '/api/users'),
  createUser: (payload: { name: string; username: string; password?: string; role: string; group?: string; department?: string; phone?: string }) =>
    request<OrgUserItem>('POST', '/api/users', payload),
  updateUser: (id: number, payload: Partial<{ name: string; username: string; role: string; group: string; department: string; phone: string; active: boolean }>) =>
    request<OrgUserItem>('PUT', `/api/users/${id}`, payload),
  toggleUser: (id: number) => request<OrgUserItem>('POST', `/api/users/${id}/toggle`),
  resetUserPassword: (id: number, password = '123456') =>
    request<{ ok: boolean }>('POST', `/api/users/${id}/reset-password`, { password }),
  deleteUser: (id: number) => request<{ ok: boolean }>('DELETE', `/api/users/${id}`),
  updateProfile: (payload: { name?: string; phone?: string; department?: string }) =>
    request<AuthUser>('PUT', '/api/auth/profile', payload),
  changePassword: (payload: { oldPassword: string; newPassword: string }) =>
    request<{ ok: boolean }>('POST', '/api/auth/password', payload),
  getScoringRules: () => request<any>('GET', '/api/config/scoring'),
  saveScoringRules: (value: any) => request<any>('PUT', '/api/config/scoring', { value }),
  getRolePermissions: () => request<{ roles: any[]; allPermissions: string[] }>('GET', '/api/config/permissions'),
  saveRolePermissions: (value: any) => request<any>('PUT', '/api/config/permissions', { value }),
  getDepartments: () => request<{ total: number; orgs: any[] }>('GET', '/api/config/departments'),
  addDepartment: (payload: { org: string; team?: string }) => request<{ ok: boolean }>('POST', '/api/config/departments', { value: payload }),

  /* 实时对练：SSE 流式发言 */
  streamTurn: (sessionId: string, text: string, onDelta: (delta: string) => void, audioUrl?: string) =>
    streamTurn(sessionId, text, onDelta, audioUrl),

  uploadAudioClip: (blob: Blob) => {
    const type = blob.type || ''
    const ext = type.includes('wav') ? 'wav' : type.includes('ogg') ? 'ogg' : type.includes('mp4') ? 'm4a' : type.includes('mpeg') ? 'mp3' : 'webm'
    const fd = new FormData()
    fd.append('file', blob, `clip.${ext}`)
    return uploadFile<{ url: string; key: string; size: number }>('/api/uploads/audio', fd)
  },

  /* 智能助手 */
  assistantChat: (message: string, history: { role: string; content: string }[]) =>
    request<{ reply: string; provider: string }>('POST', '/api/assistant/chat', { message, history }),

  /* 公开课（课程管理） */
  listCourses: (params: { keyword?: string; category?: string; courseType?: string; status?: string } = {}) => {
    const q = new URLSearchParams()
    if (params.keyword) q.set('keyword', params.keyword)
    if (params.category) q.set('category', params.category)
    if (params.courseType) q.set('courseType', params.courseType)
    if (params.status) q.set('status', params.status)
    const qs = q.toString()
    return request<CourseItem[]>('GET', `/api/courses${qs ? `?${qs}` : ''}`)
  },
  createCourse: (payload: Partial<CourseItem>) => request<CourseItem>('POST', '/api/courses', payload),
  updateCourse: (id: number, payload: Partial<CourseItem>) => request<CourseItem>('PUT', `/api/courses/${id}`, payload),
  deleteCourse: (id: number) => request<{ ok: boolean }>('DELETE', `/api/courses/${id}`),
  publishCourse: (id: number, publish: boolean) => request<CourseItem>('POST', `/api/courses/${id}/publish`, { publish }),
  listCourseCategories: () => request<CourseCategory[]>('GET', '/api/course-categories'),
  createCourseCategory: (payload: { name: string; sort?: number }) =>
    request<CourseCategory>('POST', '/api/course-categories', payload),
  updateCourseCategory: (id: number, payload: { name?: string; sort?: number }) =>
    request<CourseCategory>('PUT', `/api/course-categories/${id}`, payload),
  deleteCourseCategory: (id: number) => request<{ ok: boolean }>('DELETE', `/api/course-categories/${id}`),
  studentCourses: (keyword = '') =>
    request<CourseItem[]>('GET', `/api/student/courses${keyword ? `?keyword=${encodeURIComponent(keyword)}` : ''}`),
  studyCourse: (id: number) => request<CourseItem>('POST', `/api/student/courses/${id}/study`),

  /* 知识资产：素材库 / 试题库 / 案例库 */
  listAssets: (kind: 'material' | 'question' | 'case', keyword = '') =>
    request<AssetItem[]>('GET', `/api/assets?kind=${kind}${keyword ? `&keyword=${encodeURIComponent(keyword)}` : ''}`),
  createAsset: (payload: Partial<AssetItem> & { options?: any; tags?: any }) =>
    request<AssetItem>('POST', '/api/assets', payload),
  deleteAsset: (id: number) => request<{ ok: boolean }>('DELETE', `/api/assets/${id}`),
  studentCases: () => request<AssetItem[]>('GET', '/api/student/cases'),

  /* SOP 流程陪练 */
  listSopScripts: () => request<SopScript[]>('GET', '/api/sop-scripts'),
  getSopScript: (id: number) => request<SopScript>('GET', `/api/sop-scripts/${id}`),
  createSopScript: (payload: Partial<SopScript>) => request<SopScript>('POST', '/api/sop-scripts', payload),
  updateSopScript: (id: number, payload: Partial<SopScript>) => request<SopScript>('PUT', `/api/sop-scripts/${id}`, payload),
  deleteSopScript: (id: number) => request<{ ok: boolean }>('DELETE', `/api/sop-scripts/${id}`),
  testSop: (id: number, nodeId: string | null, text: string, mode = 'node', count = 1) =>
    request<SopTestResponse>('POST', `/api/sop-scripts/${id}/test`, { nodeId, text, mode, count }),
  listSopEnabled: () => request<SopScript[]>('GET', '/api/sop'),
  startSopSession: (sopId: number) => request<SopSessionDetail>('POST', `/api/sop/${sopId}/sessions`),
  getSopSession: (sid: string) => request<SopSessionDetail>('GET', `/api/sop/sessions/${sid}`),
  answerSopSession: (sid: string, text: string) =>
    request<SopSessionDetail & { result: SopAnswerResult; completed: boolean }>('POST', `/api/sop/sessions/${sid}/answer`, { text }),
  finishSopSession: (sid: string) => request<SopSessionDetail>('POST', `/api/sop/sessions/${sid}/finish`),
  listSopSessions: () => request<SopSessionSummary[]>('GET', '/api/sop/sessions'),

  /* 数据中心 */
  getAnalyticsOverview: (range: 'week' | 'month' | 'quarter' | '' = '') =>
    request<AnalyticsOverview>('GET', `/api/analytics/overview${range ? `?range=${range}` : ''}`),
  getStudentProfile: (userId: number) => request<StudentProfile>('GET', `/api/analytics/students/${userId}`),

  /* 智能运营 · 学习推送 */
  listPushes: () => request<PushCampaign[]>('GET', '/api/pushes'),
  createPush: (payload: PushPayload) => request<PushCampaign>('POST', '/api/pushes', payload),
  updatePush: (id: number, payload: PushPayload) => request<PushCampaign>('PATCH', `/api/pushes/${id}`, payload),
  deletePush: (id: number) => request<{ ok: boolean }>('DELETE', `/api/pushes/${id}`),
}
