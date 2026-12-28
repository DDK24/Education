import type {
  Evaluation,
  FrameworkNode,
  PracticeSession,
  RoleProfile,
  Rubric,
  Script,
  Task,
  TaskProgress,
  Turn,
} from '../types'
import { clone, getDB, saveDB, nextSeq } from './db'
import { buildEvaluation, getDialogueScript, mockRubricTest } from './dialogue'
import { ROLE_GROUPS } from '@/data/constants'

export class ApiError extends Error {
  status: number
  constructor(message: string, status = 400) {
    super(message)
    this.status = status
  }
}

const delay = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms))

function uid(prefix: string) {
  return `${prefix}-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`
}

function nowStr() {
  const d = new Date()
  const p = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`
}

function progressOf(task: Task): TaskProgress {
  const db = getDB()
  const count = db.progress[String(task.id)] ?? 0
  return {
    taskId: task.id,
    completedTimes: count,
    requiredTimes: task.requiredTimes,
    requirementStatus: count >= task.requiredTimes ? '已通过' : '待完成',
  }
}

function presentTask(task: Task) {
  return { ...clone(task), progress: progressOf(task) }
}

function normalizeSession(s: PracticeSession): PracticeSession {
  return clone(s)
}

function makeDefaultScene(name: string): Script['scene'] {
  return {
    scene: `${name}场景`,
    yourRole: '你扮演对练中的客户 / 对方角色，用户扮演业务人员；',
    communication: '面对面',
    task: '请在此补充本次对练的任务说明与客户目标。',
  }
}

function defaultRubric(name: string): Rubric {
  const dims = ['开场破冰', '促进成单', '异议处理', '传递价值', '了解需求']
  return {
    name: `${name.slice(0, 8)}能力雷达`,
    template: '理财产品营销',
    overallPrompt: '作为一名产品营销人员，请评价在以上对话中的表现，包括整体表现、优秀表现和待提升项',
    dims: dims.map((d, i) => ({
      id: `dim-${i + 1}`,
      name: d,
      initScore: 0,
      maxScore: 100,
      model: '叠加计分',
      rules: [
        {
          id: `rule-${i + 1}`,
          condition: '大模型自定义',
          prompt: `请基于以下销售与客户的对话内容，评估销售在${d}方面的表现，满分100分；\n对话内容：{对话内容}，`,
        },
      ],
    })),
  }
}

function findScript(id: number): Script {
  const db = getDB()
  const s = db.scripts.find((x) => x.id === id)
  if (!s) throw new ApiError('剧本不存在或已被删除', 404)
  return s
}

function findTask(id: number): Task {
  const db = getDB()
  const t = db.tasks.find((x) => x.id === id)
  if (!t) throw new ApiError('任务不存在或已被删除', 404)
  return t
}

function findRole(id: number): RoleProfile {
  const db = getDB()
  const r = db.roles.find((x: any) => x.id === id)
  if (!r) throw new ApiError('角色不存在', 404)
  return r
}

/* ------------------------------------------------------------------ */
/* 剧本 AI 辅助（演示模拟）                                             */
/* ------------------------------------------------------------------ */
const POLISHED_SCENE =
  '【场景】金融理财产品营销场景\n【你的角色】你扮演对金融理财产品感兴趣的客户，用户扮演金融理财产品销售；\n【沟通方式】面对面\n【任务】你作为客户，想了解金融理财产品，你向销售询问理财产品种类，确认理财产品的风险等级，你向销售人员询问收益波动的理解和流动性需求匹配的产品，你询问产品的起购金额，最后你根据体验情况，决定是否购买产品。'

function previewReply(script: Script, roleId: number, messages: { role: string; content: string }[]): string {
  const role = getDB().roles.find((r: any) => r.id === roleId) || getDB().roles[0]
  const assistantCount = messages.filter((m) => m.role === 'assistant').length
  const lastUser = [...messages].reverse().find((m) => m.role === 'user')?.content || ''
  const isZhao = role.avatar === 'zhao'
  const name = role?.name || '客户'
  if (script.id === 2672) {
    const lines = [
      '我比较担心万一生大病医疗费用压力很大，医疗险和重疾险有什么区别呀？',
      '那我这种情况，保额买多少比较合适？保费大概要多少？',
      '买的时候有什么需要特别注意的吗？比如健康告知或者等待期。',
      '明白了，那起保金额和缴费方式是怎么样的？',
      '好的，我先回去和家人商量一下，有需要再联系你。',
    ]
    return lines[Math.min(assistantCount, lines.length - 1)]
  }
  if (isZhao) {
    const lines = [
      '我想进一步了解一下，你们这边稳健型的产品收益大概在什么水平呀？',
      '那这些产品的风险等级是怎么划分的？我平时比较看重稳妥。',
      '短期和中长期的产品有什么区别？如果我急用钱能不能取出来？',
      '起购金额是多少呀？如果我觉得合适的话，购买流程麻烦吗？',
      '嗯，听你这么介绍我大概清楚了，那我回去再考虑一下，谢谢你。',
    ]
    return lines[Math.min(assistantCount, lines.length - 1)]
  }
  const lines = [
    '我对理财也比较关注，你们这边有哪些适合上班族的理财产品？',
    '这些产品的风险大不大？我不太能接受本金亏损。',
    '期限一般有多长？如果我中途急用钱怎么办？',
    '起购金额是多少？购买需要准备什么资料吗？',
    '好的，谢谢你的介绍，我先了解一下，有需要再联系你。',
  ]
  if (/你好|在吗/.test(lastUser) && assistantCount === 0) return `你好，我是${name}，想了解一下你们的产品。`
  return lines[Math.min(assistantCount, lines.length - 1)]
}

/* ------------------------------------------------------------------ */
/* 主路由                                                              */
/* ------------------------------------------------------------------ */
export async function mockRequest<T = any>(method: string, rawPath: string, body?: any): Promise<T> {
  const [path, queryStr] = rawPath.split('?')
  const query: Record<string, string> = {}
  if (queryStr) {
    for (const pair of queryStr.split('&')) {
      const [k, v] = pair.split('=')
      query[decodeURIComponent(k || '')] = decodeURIComponent(v || '')
    }
  }
  const db = getDB()
  const m = method.toUpperCase()
  const seg = path.split('/').filter(Boolean) // e.g. ['api','scripts','2671','ai','framework']
  const at = (i: number) => seg[i]

  /* ---------------- dashboard / student home ---------------- */
  if (m === 'GET' && path === '/api/dashboard') {
    await delay(120)
    const scripts = db.scripts
    const tasks = db.tasks
    const taskOverview = [
      { status: '未开始', value: 0, color: '#37c978' },
      { status: '进行中(2)', value: tasks.filter((t) => t.status === '进行中').length, color: '#4b8bff' },
      { status: '已结束', value: 0, color: '#f5b83d' },
      { status: '已暂停', value: 0, color: '#f58f4b' },
    ]
    return {
      totalUsers: 2,
      activeUsers: 1,
      activeRate: 50,
      totalLearningHours: 0,
      avgOnlineTime: 3,
      trainingSessions: 0,
      examCount: 0,
      newUsers: 0,
      resourceTotal: 3,
      resourceDetail: [
        { key: 'question', label: '试题库试题', value: '-' },
        { key: 'material', label: '素材库素材', value: 0 },
        { key: 'customer', label: '模拟客户库', value: 3 },
        { key: 'robot', label: '机器人', value: '-' },
        { key: 'case', label: '案例库', value: '-' },
      ],
      taskOverview,
      taskTotal: tasks.length,
      topScore: 72,
      mostPractice: 11,
      scripts: clone(scripts),
      tasks: clone(tasks),
    } as unknown as T
  }

  if (m === 'GET' && path === '/api/student/home') {
    await delay(100)
    return {
      completed: 1,
      total: db.tasks.length,
      completedTaskNames: ['金融保险客服'],
      ranking: [{ rank: 1, name: 'test(培训)', score: 72, avatarText: '练' }],
    } as unknown as T
  }

  /* ---------------- roles ---------------- */
  if (m === 'GET' && path === '/api/roles') {
    return clone(db.roles) as unknown as T
  }
  if (m === 'POST' && path === '/api/roles') {
    await delay(200)
    const role: RoleProfile = {
      id: nextSeq('role'),
      name: body.name,
      gender: body.gender || '未知',
      group: body.group || ROLE_GROUPS[0],
      avatar: body.avatar || 'a01',
      voice: body.voice || '小刚',
      desc: body.desc || '',
      tags: body.tags || [],
      customFields: body.customFields || [],
      builtin: false,
    }
    db.roles.push(role)
    saveDB()
    return clone(role) as unknown as T
  }

  /* ---------------- scripts ---------------- */
  if (m === 'GET' && path === '/api/scripts') {
    const kw = (query.keyword || '').trim()
    const list = db.scripts.filter((s) => !kw || s.name.includes(kw))
    return clone(list) as unknown as T
  }

  if (m === 'POST' && path === '/api/scripts') {
    await delay(220)
    const id = nextSeq('script')
    const agentCategory = body.agentCategory || '通用'
    const agentKey = body.agentKey || 'online_cs'
    const agentCard = body.agentName || '线上客服'
    const script: Script = {
      id,
      name: (body.name || '未命名剧本').slice(0, 100),
      group: body.group || '未分组',
      agentType: `${agentCategory} / ${agentCard}`,
      agentCategory,
      agentKey,
      scene: makeDefaultScene(body.name || '未命名剧本'),
      knowledgeFile: null,
      scriptTags: [],
      customerTags: [],
      roleIds: [],
      framework: { theme: '', fileName: '', nodes: [] },
      rubric: defaultRubric(body.name || '未命名剧本'),
      advanced: { followupStrategy: 'moderate', roleMemory: true, maxDurationMin: 30 },
      updatedAt: nowStr(),
      createdAt: nowStr(),
      creator: 'test',
    }
    db.scripts.unshift(script)
    saveDB()
    return clone(script) as unknown as T
  }

  if (m === 'PUT' && seg[1] === 'scripts' && seg.length === 3) {
    await delay(180)
    const script = findScript(Number(seg[2]))
    const patch = body || {}
    Object.assign(script, patch, { id: script.id, updatedAt: nowStr() })
    saveDB()
    return clone(script) as unknown as T
  }

  if (m === 'DELETE' && seg[1] === 'scripts' && seg.length === 3) {
    const id = Number(seg[2])
    const idx = db.scripts.findIndex((s) => s.id === id)
    if (idx < 0) throw new ApiError('剧本不存在', 404)
    const used = db.tasks.some((t) => t.scriptId === id && t.status === '进行中')
    if (used) throw new ApiError('该剧本已被进行中的任务引用，暂不可删除')
    db.scripts.splice(idx, 1)
    saveDB()
    return { ok: true } as unknown as T
  }

  if (m === 'POST' && seg[1] === 'scripts' && seg[3] === 'copy') {
    await delay(200)
    const src = findScript(Number(seg[2]))
    const copy: Script = clone(src)
    copy.id = nextSeq('script')
    copy.name = `${src.name}（副本）`
    copy.updatedAt = nowStr()
    copy.createdAt = nowStr()
    db.scripts.unshift(copy)
    saveDB()
    return clone(copy) as unknown as T
  }

  /* ---------------- script AI helpers ---------------- */
  if (m === 'POST' && path === '/api/scripts/ai/polish') {
    await delay(600)
    if (body?.mode === 'write') {
      return { text: POLISHED_SCENE } as unknown as T
    }
    const text: string = body?.text || ''
    const polished = text.trim().length > 20 ? text.trim().replace(/\s+/g, '') : POLISHED_SCENE
    return { text: polished } as unknown as T
  }

  if (m === 'POST' && seg[1] === 'scripts' && seg[3] === 'ai' && seg[4] === 'framework') {
    await delay(950)
    const script = findScript(Number(seg[2]))
    let nodes: FrameworkNode[]
    if (script.framework.nodes.length) {
      nodes = clone(script.framework.nodes).map((n, i) => ({ ...n, id: uid('n'), seq: i + 1 }))
    } else {
      nodes = [
        { id: uid('n'), seq: 1, title: '开场询问', desc: '客户主动询问：“你好，我想了解一下你们的产品，有什么推荐的吗？”', indicator: '业务人员需明确客户沟通目的，了解客户的基本需求与目标。' },
        { id: uid('n'), seq: 2, title: '需求了解', desc: '客户进一步说明自己的使用场景与关注点，询问有哪些适合的产品类型。', indicator: '能够围绕客户场景提问，准确识别客户需求并进行初步匹配。' },
        { id: uid('n'), seq: 3, title: '方案说明', desc: '客户对方案细节提出疑问，希望了解关键差异与注意事项。', indicator: '能够清晰说明产品差异、关键条款与风险提示，不夸大收益。' },
        { id: uid('n'), seq: 4, title: '异议处理', desc: '客户表达顾虑：“这个和别家比有什么优势？我再考虑考虑吧。”', indicator: '能够正面回应客户顾虑并给出合理建议，不强行推销。' },
        { id: uid('n'), seq: 5, title: '促成成交', desc: '客户询问办理流程与下一步安排。', indicator: '能够说明流程并合规促成，尊重客户决策。' },
      ]
    }
    const theme =
      script.framework.theme ||
      `${script.scene.scene || script.name}：业务人员向客户介绍产品，客户了解产品权益、优势、风险与办理方式后，最终决定是否购买。`
    return { theme, nodes } as unknown as T
  }

  if (m === 'POST' && seg[1] === 'scripts' && seg[3] === 'upload') {
    await delay(700)
    return { name: body?.name || '话术文档.xlsx', status: '已完成' } as unknown as T
  }

  if (m === 'PUT' && seg[1] === 'scripts' && seg[3] === 'rubric') {
    await delay(260)
    const script = findScript(Number(seg[2]))
    script.rubric = clone(body)
    script.updatedAt = nowStr()
    saveDB()
    return clone(script.rubric) as unknown as T
  }

  if (m === 'POST' && seg[1] === 'scripts' && seg[3] === 'rubric' && seg[4] === 'test') {
    await delay(650)
    const script = findScript(Number(seg[2]))
    const scores = mockRubricTest(script.rubric.dims)
    const nodeScore = Math.round((scores.reduce((a, b) => a + b.score, 0) / scores.length) * 10) / 10
    return { scores, nodeScore } as unknown as T
  }

  if (m === 'POST' && seg[1] === 'scripts' && seg[3] === 'preview') {
    await delay(650)
    const script = findScript(Number(seg[2]))
    const reply = previewReply(script, body?.roleId, body?.messages || [])
    return { reply, roleName: findRole(body?.roleId)?.name || '客户' } as unknown as T
  }

  /* ---------------- tasks ---------------- */
  if (m === 'GET' && path === '/api/tasks') {
    const kw = (query.keyword || '').trim()
    const list = db.tasks.filter((t) => !kw || t.name.includes(kw)).map(presentTask)
    return clone(list) as unknown as T
  }

  if (m === 'POST' && path === '/api/tasks') {
    await delay(300)
    const script = findScript(Number(body.scriptId))
    const id = nextSeq('task')
    const task: Task = {
      id,
      name: (body.name || '未命名任务').slice(0, 100),
      scriptId: script.id,
      mode: body.mode || 'realtime',
      status: '进行中',
      desc: (body.background || '').slice(0, 80) || `${script.name}场景，开展对客营销训练`,
      background: body.background || '',
      cover: body.cover || 'cover1',
      group: body.group || '未分组',
      requiredTimes: Number(body.requiredTimes) || 10,
      passScore: Number(body.passScore) || 60,
      endTime: body.endTime || '2099-12-30 23:59',
      practicedCount: 0,
      nodeHint: body.nodeHint ?? true,
      speechHint: body.speechHint ?? true,
      allowEvaluation: body.allowEvaluation ?? true,
      scopeUsers: body.scopeUsers || [],
      defaultRoleId: body.defaultRoleId || script.roleIds[0] || 101,
      createdAt: nowStr(),
      updatedAt: nowStr(),
    }
    db.tasks.unshift(task)
    db.progress[String(id)] = 0
    saveDB()
    return presentTask(task) as unknown as T
  }

  if (seg[1] === 'tasks' && seg.length === 3) {
    const task = findTask(Number(seg[2]))
    if (m === 'GET') return presentTask(task) as unknown as T
    if (m === 'PUT') {
      await delay(260)
      const patch = clone(body || {})
      delete patch.id
      delete patch.progress
      Object.assign(task, patch, { updatedAt: nowStr() })
      if (typeof patch.scriptId === 'number' && !db.progress[String(task.id)]) {
        db.progress[String(task.id)] = db.progress[String(task.id)] ?? 0
      }
      saveDB()
      return presentTask(task) as unknown as T
    }
    if (m === 'DELETE') {
      const idx = db.tasks.findIndex((t) => t.id === task.id)
      db.tasks.splice(idx, 1)
      saveDB()
      return { ok: true } as unknown as T
    }
  }

  if (m === 'POST' && seg[1] === 'tasks' && seg[3] === 'copy') {
    await delay(200)
    const src = findTask(Number(seg[2]))
    const copy: Task = clone(src)
    copy.id = nextSeq('task')
    copy.name = `${src.name}（副本）`
    copy.practicedCount = 0
    copy.createdAt = nowStr()
    copy.updatedAt = nowStr()
    db.tasks.unshift(copy)
    db.progress[String(copy.id)] = 0
    saveDB()
    return presentTask(copy) as unknown as T
  }

  /* ---------------- scope users ---------------- */
  if (m === 'GET' && path === '/api/users/scope') {
    return [
      { id: 1, name: '未分组', type: '机构', joinedAt: '2025-08-27 09:43:12' },
      { id: 2, name: '培训', type: '机构', joinedAt: '2025-08-27 09:43:12' },
      { id: 3, name: 'admin [admin]', type: '学员', joinedAt: '2025-10-11 17:50:02' },
      { id: 4, name: 'test [test]', type: '学员', joinedAt: '2025-10-12 09:12:30' },
      { id: 5, name: '张小明 [zhangxm]', type: '学员', joinedAt: '2025-10-18 14:22:08' },
      { id: 6, name: '李芳 [lifang]', type: '学员', joinedAt: '2025-10-21 16:40:51' },
    ] as unknown as T
  }

  /* ---------------- student tasks ---------------- */
  if (m === 'GET' && path === '/api/student/tasks') {
    const kw = (query.keyword || '').trim()
    const list = db.tasks
      .filter((t) => !kw || t.name.includes(kw))
      .map((t) => ({ ...presentTask(t), modeLabel: modeLabel(t.mode) }))
    return clone(list) as unknown as T
  }

  if (m === 'GET' && seg[1] === 'student' && seg[2] === 'tasks' && seg.length === 4) {
    const task = findTask(Number(seg[3]))
    const script = findScript(task.scriptId)
    const roles = script.roleIds
      .map((rid) => db.roles.find((r: any) => r.id === rid))
      .filter(Boolean)
    const progress = progressOf(task)
    const defaultRole = roles.find((r: any) => r.id === task.defaultRoleId) || roles[0]
    return {
      task: clone(task),
      script: { id: script.id, name: script.name, framework: clone(script.framework) },
      roles: clone(roles),
      defaultRoleId: defaultRole?.id || task.defaultRoleId,
      progress,
    } as unknown as T
  }

  /* ---------------- sessions ---------------- */
  if (m === 'POST' && seg[1] === 'student' && seg[2] === 'tasks' && seg[4] === 'sessions') {
    await delay(320)
    const task = findTask(Number(seg[3]))
    const script = findScript(task.scriptId)
    const role =
      db.roles.find((r: any) => r.id === Number(body?.roleId)) ||
      db.roles.find((r: any) => r.id === task.defaultRoleId) ||
      db.roles[0]
    const dialogue = getDialogueScript(script.id)
    const id = uid('s')
    const opening: Turn = {
      id: uid('t'),
      speaker: 'ai',
      text: dialogue.opening.replace('咱们的理财产品', role.avatar === 'liu' ? '你们的理财产品' : '咱们的理财产品'),
      at: Date.now(),
    }
    const session: PracticeSession = {
      id,
      taskId: task.id,
      scriptId: script.id,
      roleId: role.id,
      mode: task.mode,
      status: 'live',
      startedAt: Date.now(),
      elapsedBeforePause: 0,
      turns: [opening],
      stageIndex: 0,
    }
    db.sessions.push(session)
    saveDB()
    return normalizeSession(session) as unknown as T
  }

  if (seg[1] === 'sessions' && seg.length === 3 && m === 'GET') {
    const s = db.sessions.find((x) => x.id === seg[2])
    if (!s) throw new ApiError('练习会话不存在或已过期', 404)
    const task = findTask(s.taskId)
    const script = findScript(s.scriptId)
    const role = findRole(s.roleId)
    const dialogue = getDialogueScript(script.id)
    const roles = script.roleIds
      .map((rid) => db.roles.find((r: any) => r.id === rid))
      .filter(Boolean)
    return {
      session: clone(s),
      task: { id: task.id, name: task.name, mode: task.mode, requiredTimes: task.requiredTimes, passScore: task.passScore, nodeHint: task.nodeHint, speechHint: task.speechHint },
      script: { id: script.id, name: script.name, framework: clone(script.framework), rubric: clone(script.rubric) },
      role: clone(role),
      roles: clone(roles),
      progress: progressOf(task),
      dialogue: clone(dialogue),
    } as unknown as T
  }

  if (m === 'POST' && seg[1] === 'sessions' && seg[3] === 'pause') {
    const s = db.sessions.find((x) => x.id === seg[2])
    if (!s) throw new ApiError('会话不存在', 404)
    if (s.status === 'live') {
      s.elapsedBeforePause += Date.now() - s.startedAt
      s.status = 'paused'
      saveDB()
    }
    return clone(s) as unknown as T
  }

  if (m === 'POST' && seg[1] === 'sessions' && seg[3] === 'resume') {
    const s = db.sessions.find((x) => x.id === seg[2])
    if (!s) throw new ApiError('会话不存在', 404)
    if (s.status === 'paused') {
      s.startedAt = Date.now()
      s.status = 'live'
      saveDB()
    }
    return clone(s) as unknown as T
  }

  if (m === 'POST' && seg[1] === 'sessions' && seg[3] === 'interrupt') {
    const s = db.sessions.find((x) => x.id === seg[2])
    if (!s) throw new ApiError('会话不存在', 404)
    const lastAi = [...s.turns].reverse().find((t) => t.speaker === 'ai')
    if (lastAi) lastAi.interrupted = true
    saveDB()
    return clone(s) as unknown as T
  }

  if (m === 'POST' && seg[1] === 'sessions' && seg[3] === 'turns') {
    const s = db.sessions.find((x) => x.id === seg[2])
    if (!s) throw new ApiError('会话不存在', 404)
    if (s.status !== 'live') throw new ApiError('当前会话不在通话中')
    const text = String(body?.text || '').trim()
    if (!text) throw new ApiError('发言内容不能为空')
    const script = findScript(s.scriptId)
    const dialogue = getDialogueScript(script.id)
    const studentTurn: Turn = { id: uid('t'), speaker: 'student', text, at: Date.now() }
    s.turns.push(studentTurn)
    const stage = dialogue.stages[Math.min(s.stageIndex, dialogue.stages.length - 1)]
    await delay(850)
    const replyTurn: Turn = { id: uid('t'), speaker: 'ai', text: stage.aiReplyAfter, at: Date.now() }
    s.turns.push(replyTurn)
    s.stageIndex = Math.min(s.stageIndex + 1, dialogue.stages.length)
    saveDB()
    return { session: clone(s), reply: replyTurn } as unknown as T
  }

  if (m === 'POST' && seg[1] === 'sessions' && seg[3] === 'hangup') {
    const s = db.sessions.find((x) => x.id === seg[2])
    if (!s) throw new ApiError('会话不存在', 404)
    if (s.status === 'live') {
      s.elapsedBeforePause += Date.now() - s.startedAt
    } else if (s.status !== 'paused') {
      return { status: s.status } as unknown as T
    }
    s.status = 'evaluating'
    s.endedAt = Date.now()
    s.evaluatingSince = Date.now()
    saveDB()
    return { status: 'evaluating' } as unknown as T
  }

  if (m === 'GET' && seg[1] === 'sessions' && seg[3] === 'evaluation') {
    const s = db.sessions.find((x) => x.id === seg[2])
    if (!s) throw new ApiError('会话不存在', 404)
    if (s.status === 'reported' && s.evaluation) {
      return { status: 'done', evaluation: clone(s.evaluation) } as unknown as T
    }
    if (s.status !== 'evaluating') throw new ApiError('评价尚未开始')
    if (Date.now() - (s.evaluatingSince || Date.now()) < 1100) {
      return { status: 'analyzing' } as unknown as T
    }
    const task = findTask(s.taskId)
    const script = findScript(s.scriptId)
    const prev = db.progress[String(task.id)] ?? 0
    const next = prev + 1
    db.progress[String(task.id)] = next
    const requirementStatus = next >= task.requiredTimes ? '已通过' : '待完成'
    const evaluationRo: Evaluation = buildEvaluation(
      task,
      script,
      { completedTimes: next, requiredTimes: task.requiredTimes, requirementStatus },
      s.id
    )
    s.evaluation = evaluationRo
    s.status = 'reported'
    saveDB()
    return { status: 'done', evaluation: clone(evaluationRo) } as unknown as T
  }

  if (m === 'POST' && seg[1] === 'sessions' && seg[3] === 'feedback') {
    await delay(280)
    return { ok: true } as unknown as T
  }

  throw new ApiError(`接口不存在：${m} ${path}`, 404)
}

export function modeLabel(mode: string) {
  return mode === 'realtime' ? '实时语音' : mode === 'sentence' ? '一句话语音' : '文本'
}
