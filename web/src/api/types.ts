export interface DimRule {
  id: string
  condition: string
  prompt: string
  tagIds?: string[]
}

export interface RubricDim {
  id: string
  name: string
  initScore: number
  maxScore: number
  model: string
  rules: DimRule[]
}

export interface Rubric {
  name: string
  template: string
  overallPrompt: string
  dims: RubricDim[]
}

export interface FrameworkNode {
  id: string
  seq: number
  title: string
  desc: string
  indicator: string
  required?: boolean
  followupLimit?: number
  hint?: string
}

export interface Framework {
  theme: string
  fileName: string
  nodes: FrameworkNode[]
}

export interface ScriptScene {
  scene: string
  yourRole: string
  communication: string
  task: string
}

export interface ScriptAdvanced {
  followupStrategy: 'moderate' | 'active' | 'conservative'
  roleMemory: boolean
  maxDurationMin: number
  speechRate?: 'slow' | 'normal' | 'fast'
  allowInterrupt?: boolean
  autoEvaluate?: boolean
  keepRecording?: boolean
  autoFollowup?: boolean
}

export interface Script {
  id: number
  name: string
  group: string
  agentType: string
  agentCategory: string
  agentKey: string
  scene: ScriptScene
  knowledgeFile: { name: string; status: string; docId?: number; chars?: number } | null
  scriptTags: string[]
  customerTags: string[]
  roleIds: number[]
  framework: Framework
  rubric: Rubric
  advanced: ScriptAdvanced
  updatedAt: string
  createdAt: string
  creator: string
}

export interface RoleProfile {
  id: number
  name: string
  gender: string
  group: string
  avatar: string
  voice: string
  desc: string
  tags: string[]
  customFields?: { key: string; value: string }[]
  builtin?: boolean
}

export interface AvatarOption {
  key: string
  label: string
  scene: string
  age: string
  gender: string
}

export interface ScopeUser {
  id: number
  name: string
  type: '机构' | '学员'
  joinedAt: string
}

export interface Task {
  id: number
  name: string
  scriptId: number
  mode: 'realtime' | 'sentence' | 'text'
  status: '进行中' | '已结束' | '未开始' | '已暂停'
  desc: string
  background: string
  cover: string
  group: string
  requiredTimes: number
  passScore: number
  endTime: string
  practicedCount: number
  nodeHint: boolean
  speechHint: boolean
  allowEvaluation: boolean
  autoPush?: boolean
  scopeUsers: ScopeUser[]
  defaultRoleId: number
  progress?: TaskProgress
  createdAt: string
  updatedAt: string
}

export interface Turn {
  id: string
  speaker: 'ai' | 'student'
  text: string
  at: number
  interrupted?: boolean
  audioUrl?: string
}

export interface NodeEval {
  node: string
  score: number
  comment: string
}

export interface DimScore {
  dim: string
  score: number
}

export interface OverallReview {
  overall: string
  strengths: string[]
  improvements: string[]
}

export interface Evaluation {
  sessionId: string
  taskId: number
  totalScore: number
  fullScore: number
  passScore: number
  passResult: 'passed' | 'failed'
  resultText: string
  nodeEvals: NodeEval[]
  radar: DimScore[]
  overall: OverallReview
  completedTimes: number
  requiredTimes: number
  requirementStatus: '已通过' | '待完成'
  createdAt: string
}

export type SessionStatus = 'live' | 'paused' | 'evaluating' | 'reported' | 'ended'

export interface PracticeSession {
  id: string
  taskId: number
  scriptId: number
  roleId: number
  mode: string
  status: SessionStatus
  startedAt: number
  elapsedBeforePause: number
  pausedAt?: number
  endedAt?: number
  turns: Turn[]
  stageIndex: number
  evaluatingSince?: number
  evaluation?: Evaluation
}

export interface TaskProgress {
  taskId: number
  completedTimes: number
  requiredTimes?: number
  requirementStatus: '已通过' | '待完成'
}

export interface DashboardData {
  totalUsers: number
  activeUsers: number
  activeRate: number
  totalLearningHours: number
  avgOnlineTime: number
  trainingSessions: number
  examCount: number
  newUsers: number
  compare?: { users: number | null; active: number | null; hours: number | null; training: number | null }
  quickCounts?: { training: number | null; courseTask: number; questionTask: number; publicCourse: number; question: number; material: number }
  resourceTotal: number
  resourceDetail: { key: string; label: string; value: number | string }[]
  taskOverview: { status: string; value: number; color: string }[]
  taskOverviewByType?: { key: string; label: string; count: number; enabled?: number; byStatus?: Record<string, number> }[]
  ranking?: {
    llm: { taskId: number; taskName: string; group: string; topScore: number; mostPractice: number; practiceCount: number }[]
    sop: { sopId: number; taskName: string; group: string; topScore: number; mostPractice: number; practiceCount: number }[]
  }
  taskTotal: number
  topScore: number
  mostPractice: number
  scripts: Script[]
  tasks: Task[]
}

export interface StudentHomeData {
  completed: number
  total: number
  completedTaskNames: string[]
  ranking: { rank: number; name: string; score: number; avatarText: string }[]
  tasks?: { id: number; name: string }[]
  filterTasks?: { id: number; name: string }[]
  filterRoles?: { id: number; name: string }[]
  rankingType?: string
}

export interface StudentTaskItem extends Task {
  modeLabel?: string
  agentKey?: string
  agentCategory?: string
  agentName?: string
  lastSessionId?: string
  lastScore?: number
  lastPassResult?: string
  lastAt?: string
}

export interface RoleStat {
  roleId: number
  roleName: string
  practicedTimes: number
  lastAt: string
  practiced: boolean
}

export interface StudentTaskDetail {
  task: Task
  script: any
  roles: RoleProfile[]
  defaultRoleId: number
  progress: TaskProgress & { taskId?: number }
  roleStats?: RoleStat[]
  completedRoleCount?: number
  totalRoleCount?: number
}

export interface ReportItem {
  sessionId: string
  taskId: number
  taskName: string
  roleName: string
  totalScore: number
  fullScore: number
  passScore: number
  passResult: 'passed' | 'failed'
  resultText: string
  completedTimes: number
  requiredTimes: number
  requirementStatus: '已通过' | '待完成'
  createdAt: string
  durationMs: number
}

export interface DialogueStage {
  title: string
  suggestion: string
  aiReplyAfter: string
}

export interface DialogueScript {
  opening: string
  closing: string
  stages: DialogueStage[]
}

export interface DocumentItem {
  id: number
  scriptId: number
  scriptName: string
  filename: string
  ext: string
  size: number
  chars: number
  status: string
  createdAt: string
  preview: string
  content?: string
}

export interface TaskReport {
  taskId: number
  taskName: string
  status: string
  mode: string
  requiredTimes: number
  passScore: number
  practicedCount: number
  completedTimes: number
  requirementStatus: string
  evaluationCount: number
  sessionCount: number
  avgScore: number
  maxScore: number
  minScore: number
  passRate: number
  distribution: { label: string; value: number }[]
  recent: {
    sessionId: string
    roleName: string
    totalScore: number
    passResult: 'passed' | 'failed'
    completedTimes: number
    requiredTimes: number
    requirementStatus: string
    durationMs: number
    createdAt: string
  }[]
}

export interface AuthUser {
  id: number
  name: string
  username: string
  role: 'teacher' | 'admin' | 'student' | 'org'
  type: string
  group: string
  roleLabel?: string
  phone?: string
  department?: string
  active?: boolean
}

export interface DemoAccounts {
  accounts: { username: string; name: string; role: string; roleLabel: string; group: string }[]
  defaultPassword: string
}

export interface GroupInfo {
  name: string
  count: number
}

export interface ComplianceLogItem {
  id: number
  sessionId: string | null
  source: 'student' | 'ai'
  action: 'blocked' | 'flagged'
  matched: string[]
  text: string
  createdAt: string
}

export interface AuditLogItem {
  id: number
  actorId: number | null
  actorName: string
  action: string
  target: string
  detail: string
  createdAt: string
}

/* ======================= 公开课 / 知识资产 ======================= */
export interface CourseItem {
  id: number
  title: string
  category: string
  courseType: string
  chapterCount: number
  fileFormat: string
  audience: string
  status: '草稿' | '已发布' | '已下架'
  description: string
  content: string
  learners: number
  learned?: boolean
  creator: string
  createdAt: string
  updatedAt: string
}

export interface AssetItem {
  id: number
  kind: 'material' | 'question' | 'case'
  kindLabel: string
  title: string
  category: string
  content: string
  options: string[]
  answer: string
  format: string
  tags: string[]
  createdAt: string
}

/* ======================= SOP 陪练 ======================= */
export interface SopBranch {
  keywords: string[]
  targetId: string
}

export interface SopNode {
  id: string
  type: 'question' | 'jump'
  title: string
  prompt: string
  modelAnswer: string
  keywords: string[]
  score: number
  maxAttempts: number
  branches: SopBranch[]
  nextId: string | null
  hint: string
}

export interface SopConfig {
  passScore: number
  intro: string
  examDurationMin?: number
  randomCount?: number
}

export interface SopScript {
  id: number
  name: string
  scene: string
  description: string
  status: '草稿' | '启用'
  config: SopConfig
  nodes: SopNode[]
  totalScore: number
  questionCount: number
  createdAt: string
  updatedAt: string
  creator?: string
}

export interface SopAnswerAnalysis {
  items: { keyword: string; hit: boolean; points: number; maxPoints: number }[]
  rules: { text: string; hit: boolean }[]
}

export interface SopTestResponse {
  node: any
  result: SopAnswerResult
  nextNodeId: string | null
  nextNodeTitle: string
  flowHint?: { id: string; title: string; score: number; index: number; current: boolean }[]
  answerAnalysis?: SopAnswerAnalysis
  mode?: string
  count?: number
}

export interface SopPublicNode {
  id: string
  title: string
  type: string
  prompt: string
  hint: string
  score: number
  maxAttempts: number
  index?: number
  total?: number
}

export interface SopOutlineNode {
  id: string
  title: string
  score: number
  index: number
}

export interface SopStepLog {
  nodeId: string
  nodeTitle: string
  prompt: string
  text: string
  score: number
  awarded: number
  maxScore: number
  matchedKeywords: string[]
  missingKeywords: string[]
  similarity: number
  passed: boolean
  forced: boolean
  feedback: string
  suggestion: string
  attempts: number
  elapsedMs: number
  speed: number
  speedHint: string
  at: string
  ts: number
}

export interface SopAnswerResult {
  nodeId: string
  nodeTitle: string
  score: number
  awarded: number
  maxScore: number
  matchedKeywords: string[]
  missingKeywords: string[]
  similarity: number
  passed: boolean
  forced: boolean
  feedback: string
  suggestion: string
  attempts: number
  maxAttempts: number
  speed: number
  speedHint: string
  nextNodeId: string | null
  completed: boolean
}

export interface SopSessionSummary {
  id: string
  sopId: number
  sopName: string
  studentName?: string
  status: '进行中' | '已完成'
  score: number
  totalScore: number
  passScore: number
  passed: boolean
  stepCount: number
  remainingSeconds?: number | null
  createdAt: string
  endedAt?: string | null
}

export interface SopSessionDetail {
  session: SopSessionSummary
  sop: {
    id: number
    name: string
    scene: string
    description: string
    config: SopConfig
    nodes: SopOutlineNode[]
  }
  current: SopPublicNode | null
  logs: SopStepLog[]
  result?: SopAnswerResult
  completed?: boolean
  summary?: { passed: boolean; comment: string; radar: DimScore[] }
}

/* ======================= 智能运营 · 学习推送 ======================= */
export interface PushCampaign {
  id: number
  title: string
  schedule: string
  targetOrg: string
  targetTeam: string
  channels: string[]
  channelText: string
  reach: number
  opened: number
  openRate: number
  status: '进行中' | '已结束'
  content: string
  taskId?: number | null
  createdAt: string
  updatedAt: string
}

export interface PushPayload {
  title?: string
  schedule?: string
  targetOrg?: string
  targetTeam?: string
  target?: string
  channels?: string[] | string
  status?: '进行中' | '已结束'
  content?: string
  taskId?: number | null
  reach?: number
  opened?: number
}

/* ======================= 数据中心 ======================= */
export interface AnalyticsSummary {
  totalSessions: number
  sessionComparePct: number | null
  participants: number
  studentTotal: number
  coverageRate: number
  avgScore: number
  passScore: number
  passGap: number
  passRate: number
  totalHours: number
}

export interface AnalyticsTrendPoint {
  label: string
  value: number
}

export interface AnalyticsTaskCompletionItem {
  key: string
  taskId?: number
  name: string
  learners: number
  avgScore: number
  percent: number
  tone: 'blue' | 'green' | 'orange' | 'purple'
}

export interface AnalyticsTaskDetail {
  taskId: number
  taskName: string
  mode: string
  modeLabel: string
  learners: number
  avgScore: number
  maxScore: number
  passRate: number
  avgDurationSec: number
}

export interface AnalyticsTeamRank {
  team: string
  avgScore: number
  studentCount: number
  practiceCount: number
}

export interface AnalyticsOverview {
  generatedAt: string
  tasks: any[]
  scripts: any[]
  students: any[]
  groups: any[]
  records: any[]
  sop: {
    scriptCount: number
    enabledCount: number
    sessionCount: number
    completedCount: number
    avgScore: number
    passRate: number
    recent: any[]
  }
  summary?: AnalyticsSummary
  trend?: { max: number; points: AnalyticsTrendPoint[] }
  taskCompletion?: { items: AnalyticsTaskCompletionItem[]; reachRate: number; reachTone?: string }
  taskDetail?: AnalyticsTaskDetail[]
  teamRanking?: AnalyticsTeamRank[]
}

export interface StudentProfile {
  student: { userId: number; name: string; username: string; group: string; type: string }
  summary: {
    practiceCount: number
    avgScore: number
    maxScore: number
    passedCount: number
    passRate: number
    completedTasks: number
    level: string
  }
  radar: { dim: string; score: number }[]
  strongDims: string[]
  weakDims: string[]
  trend: { date: string; score: number; taskName: string; dims?: Record<string, number> }[]
  trendDims?: string[]
  tasks: { taskId: number; taskName: string; count: number; avgScore: number }[]
}

/* ======================= 课程分类 / 配置中心 ======================= */
export interface CourseCategory {
  id: number
  name: string
  sort: number
  courseCount: number
  createdAt?: string
}

export interface ConfigStatus {
  ai: { provider: string; model: string; baseUrl: string; enabled: boolean; timeoutSec: number }
  tts: { enabled: boolean; femaleVoice: string; maleVoice: string }
  limits: { rateLimitPerMin: number; loginRateLimitPerMin: number; maxImageSizeMb: number; maxDocSizeMb: number }
  compliance: { wordCount: number; words: string[] }
  taskCount: number
  editable: boolean
  hint: string
}

export interface OrgUserItem {
  id: number
  name: string
  username: string
  role: string
  roleLabel?: string
  type: string
  group: string
  joinedAt: string
  phone?: string
  department?: string
  org?: string
  status?: string
  active?: boolean
}

export interface OrgDepartment {
  name: string
  count: number
  teams: { name: string; count: number }[]
}

export interface RolePermissionItem {
  key: string
  label: string
  desc: string
  count: number
  permissions: string[]
}

export interface ScoringRules {
  passScore: number
  requiredTimes: number
  maxDurationMin: number
  autoEvaluate: boolean
  autoBlock: boolean
}
