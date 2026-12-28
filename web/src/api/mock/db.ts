import type { FrameworkNode, Rubric, RubricDim, Script, Task, PracticeSession } from '../types'
import { DEFAULT_CUSTOMER_TAGS, DEFAULT_SCRIPT_TAGS } from '@/data/constants'

export interface DBShape {
  version: number
  scripts: Script[]
  roles: any[]
  tasks: Task[]
  progress: Record<string, number>
  sessions: PracticeSession[]
  seq: { script: number; role: number; task: number; session: number }
}

const STORAGE_KEY = 'edu_demo_db_v1'
const DIM_NAMES = ['开场破冰', '促进成单', '异议处理', '传递价值', '了解需求']

function makeDims(): RubricDim[] {
  return DIM_NAMES.map((name, i) => ({
    id: `dim-${i + 1}`,
    name,
    initScore: 0,
    maxScore: 100,
    model: '叠加计分',
    rules: [
      {
        id: `rule-${i + 1}`,
        condition: '大模型自定义',
        prompt: `门店或展厅营销场景，请基于以下销售与客户的对话内容，请评估销售${name}时得多少分？满分100分；\n对话内容：{对话内容}，`,
      },
    ],
  }))
}

function makeRubric(name: string, roleWord: string): Rubric {
  return {
    name,
    template: '理财产品营销',
    overallPrompt: `作为一名${roleWord}人员，请评价在以上对话中的表现，包括整体表现、优秀表现和待提升项`,
    dims: makeDims(),
  }
}

function node(seq: number, title: string, desc: string, indicator: string): FrameworkNode {
  return { id: `n-${seq}`, seq, title, desc, indicator }
}

function seedRoles() {
  return [
    {
      id: 101,
      name: '赵女士',
      gender: '女',
      group: '未分组',
      avatar: 'zhao',
      voice: '知蓝_多情感',
      desc: '25岁，白领，乐观开朗，未婚未育',
      tags: ['风险敏感型', '收益敏感型'],
      customFields: [],
      builtin: true,
    },
    {
      id: 102,
      name: '刘先生',
      gender: '男',
      group: '未分组',
      avatar: 'liu',
      voice: '小刚',
      desc: '互联网行业小白，性格稳健，有礼貌，27岁，收入水平中等',
      tags: ['流动性敏感型', '中高购买力'],
      customFields: [],
      builtin: true,
    },
  ]
}

function seedScripts(): Script[] {
  const financeNodes = [
    node(
      1,
      '开场询问',
      '客户主动去说：“我想了解一下咱们的理财产品，你这有什么推荐的吗？”',
      '销售人员需要明确客户沟通的目的，例如了解客户的投资需求和目标。'
    ),
    node(
      2,
      '理财产品类型了解',
      '客户进一步追问：“你们这都有哪些类型的理财产品？稳健一点的和收益高一点的有什么区别？”',
      '销售人员能够清晰介绍产品类型，并结合客户需求进行初步匹配。'
    ),
    node(
      3,
      '风险等级确认',
      '客户表达对风险的关注：“这些产品的风险等级是怎么划分的？我这种承受能力一般的人适合哪一类？”',
      '销售人员准确说明风险等级，并完成风险承受能力评估与适当性匹配。'
    ),
    node(
      4,
      '短期与中长期产品对比',
      '客户询问期限和流动性：“短期和中长期的产品有什么区别？急用钱的话能不能取出来？”',
      '销售人员能围绕期限、流动性、收益与风险进行对比说明，不夸大收益。'
    ),
    node(
      5,
      '促成成交',
      '客户询问购买细节：“起购金额是多少？如果我觉得合适的话，要怎么买？”',
      '销售人员说明起购金额与购买流程，并合规促成，不承诺收益。'
    ),
  ]

  const insuranceNodes = [
    node(
      1,
      '了解保险需求',
      '客户主动询问：“你好，我想了解一下你们的保险产品，有什么推荐的吗？”',
      '销售人员能够主动了解客户的保障需求与家庭情况。'
    ),
    node(
      2,
      '险种区别说明',
      '客户追问：“医疗险和重疾险有什么区别？我这种情况更适合哪一种？”',
      '销售人员能用通俗语言说明不同险种的作用与差异。'
    ),
    node(
      3,
      '保额与保费沟通',
      '客户询问：“保额买多少比较合适？保费大概要多少？”',
      '销售人员能结合客户收入与预算给出合理的保额与保费建议。'
    ),
    node(
      4,
      '投保规则说明',
      '客户询问：“买的时候有什么需要特别注意的吗？比如健康告知或者等待期。”',
      '销售人员准确说明健康告知、等待期、免赔额等关键规则。'
    ),
    node(
      5,
      '促成成交',
      '客户询问：“起保金额和缴费方式是怎么样的？”',
      '销售人员说明缴费方式并推动下一步，尊重客户决策节奏。'
    ),
  ]

  return [
    {
      id: 2671,
      name: '金融理财产品营销',
      group: '未分组',
      agentType: '通用 / 线上客服',
      agentCategory: '通用',
      agentKey: 'online_cs',
      scene: {
        scene: '金融理财产品营销场景',
        yourRole: '你扮演对金融理财产品感兴趣的客户，用户扮演金融理财产品销售；',
        communication: '面对面',
        task: '你作为客户，想了解金融理财产品，你向销售询问理财产品种类，确认理财产品的风险等级，你向销售人员询问收益波动的理解和流动性需求匹配的产品，你询问产品的起购金额，最后你根据体验情况，决定是否购买产品。',
      },
      knowledgeFile: { name: '理财产品营销.xlsx', status: '已完成' },
      scriptTags: [...DEFAULT_SCRIPT_TAGS],
      customerTags: [...DEFAULT_CUSTOMER_TAGS],
      roleIds: [101, 102],
      framework: {
        theme:
          '金融理财产品营销场景，销售向客户介绍金融理财产品，客户需要了解产品的权益、优势、风险、交费期限和方式等信息，最终决定是否购买。',
        fileName: '理财产品营销.xlsx',
        nodes: financeNodes,
      },
      rubric: makeRubric('理财产品营销', '产品营销'),
      advanced: { followupStrategy: 'moderate', roleMemory: true, maxDurationMin: 30 },
      updatedAt: '2025-11-19 10:10:02',
      createdAt: '2025-11-19 10:10:02',
      creator: 'test',
    },
    {
      id: 2672,
      name: '金融保险客服',
      group: '未分组',
      agentType: '通用 / 线上客服',
      agentCategory: '通用',
      agentKey: 'online_cs',
      scene: {
        scene: '金融保险客服场景',
        yourRole: '你扮演对保险产品有需求的客户，用户扮演金融保险客服人员；',
        communication: '电话',
        task: '你作为客户，想了解保险产品的保障范围、保额与保费、健康告知和缴费方式，你根据客服的讲解和自身预算，最后决定是否进一步了解或投保。',
      },
      knowledgeFile: { name: '保险产品话术.xlsx', status: '已完成' },
      scriptTags: ['储蓄型保险', '低波稳健', '中长期财务规划需求'],
      customerTags: ['风险敏感型', '中高购买力', '中长期财务规划需求'],
      roleIds: [102, 101],
      framework: {
        theme:
          '金融保险客服场景，客户向客服咨询保险产品，客服需要了解客户保障需求并推荐合适险种，说明关键条款，最终推动客户进一步了解或投保。',
        fileName: '保险产品话术.xlsx',
        nodes: insuranceNodes,
      },
      rubric: makeRubric('保险客服能力', '保险营销'),
      advanced: { followupStrategy: 'moderate', roleMemory: true, maxDurationMin: 30 },
      updatedAt: '2025-09-12 10:18:36',
      createdAt: '2025-09-12 10:18:36',
      creator: 'test',
    },
  ]
}

function seedTasks(): Task[] {
  const scopeUsers = [
    { id: 1, name: '未分组', type: '机构' as const, joinedAt: '2025-08-27 09:43:12' },
    { id: 2, name: '培训', type: '机构' as const, joinedAt: '2025-08-27 09:43:12' },
    { id: 3, name: 'admin [admin]', type: '学员' as const, joinedAt: '2025-10-11 17:50:02' },
  ]
  return [
    {
      id: 9001,
      name: '金融理财产品营销',
      scriptId: 2671,
      mode: 'realtime',
      status: '进行中',
      desc: '金融理财产品营销场景，针对特定产品，开展对客营销，大模型扮演有潜力的理财需求的客户，学员扮演金融理财产品的销售人员；',
      background:
        '金融理财产品营销场景，针对特定产品，开展对客营销，大模型扮演有潜力的理财需求的客户，学员扮演金融理财产品的销售人员；',
      cover: 'cover1',
      group: '未分组',
      requiredTimes: 10,
      passScore: 60,
      endTime: '2099-12-30 23:59',
      practicedCount: 46,
      nodeHint: true,
      speechHint: true,
      allowEvaluation: true,
      scopeUsers,
      defaultRoleId: 101,
      createdAt: '2025-11-19 10:20:00',
      updatedAt: '2025-11-19 10:20:00',
    },
    {
      id: 9002,
      name: '金融保险客服',
      scriptId: 2672,
      mode: 'realtime',
      status: '进行中',
      desc: '针对特定产品，开展对客营销，大模型扮演有投保潜力的客户，学员扮演金融保险客服人员；',
      background:
        '金融保险客服场景，针对特定保险产品开展对客服务，大模型扮演有投保需求的客户，学员扮演金融保险客服人员；',
      cover: 'cover2',
      group: '未分组',
      requiredTimes: 10,
      passScore: 60,
      endTime: '2099-12-30 23:59',
      practicedCount: 46,
      nodeHint: true,
      speechHint: false,
      allowEvaluation: true,
      scopeUsers: scopeUsers.slice(0, 2),
      defaultRoleId: 102,
      createdAt: '2025-09-12 10:30:00',
      updatedAt: '2025-09-12 10:30:00',
    },
  ]
}

function createSeed(): DBShape {
  return {
    version: 1,
    scripts: seedScripts(),
    roles: seedRoles(),
    tasks: seedTasks(),
    progress: { '9001': 39, '9002': 7 },
    sessions: [],
    seq: { script: 2673, role: 103, task: 9003, session: 1 },
  }
}

let cache: DBShape | null = null

export function getDB(): DBShape {
  if (cache) return cache
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (raw) {
      const parsed = JSON.parse(raw)
      if (parsed && parsed.version === 1 && Array.isArray(parsed.scripts)) {
        cache = parsed as DBShape
        return cache
      }
    }
  } catch (e) {
    /* ignore corrupted storage */
  }
  cache = createSeed()
  saveDB()
  return cache
}

export function saveDB() {
  if (!cache) return
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(cache))
  } catch (e) {
    /* storage may be full or unavailable */
  }
}

export function resetDB() {
  cache = createSeed()
  saveDB()
  return cache
}

export function nextSeq(key: keyof DBShape['seq']): number {
  const db = getDB()
  const val = db.seq[key]
  db.seq[key] = val + 1
  return val
}

export function clone<T>(v: T): T {
  return JSON.parse(JSON.stringify(v))
}
