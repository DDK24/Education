import type { AvatarOption } from '@/api/types'

export interface AgentCard {
  key: string
  name: string
  desc: string
  icon: 'trend' | 'headset' | 'chat'
  fullDesc: string
}

export interface AgentTab {
  key: string
  label: string
  cards: AgentCard[]
}

export const AGENT_TABS: AgentTab[] = [
  {
    key: '通用',
    label: '通用',
    cards: [
      {
        key: 'online_marketing',
        name: '线上营销',
        icon: 'trend',
        desc: '适用多行业在线营销场景，预设常见电商知识话术，在电销场景和客户模拟、对话推理等维...',
        fullDesc:
          '适用多行业在线营销场景，预设常见电商知识话术，在电销场景和客户模拟、对话推理等维度提供智能陪练。',
      },
      {
        key: 'online_cs',
        name: '线上客服',
        icon: 'headset',
        desc: '适用多行业电话客服、在线文本客服场景，支持实时提示话术，在客服场景模拟、对话流程控...',
        fullDesc:
          '适用多行业电话客服、在线文本客服场景，支持实时提示话术，在客服场景模拟、对话流程控制等环节提供陪练。',
      },
      {
        key: 'interview',
        name: '访谈对话',
        icon: 'chat',
        desc: '适用访谈等非营销、客服类对话场景，对话流程完全自由，AI话术随访谈进程、主题自然切换。',
        fullDesc: '适用访谈等非营销、客服类对话场景，对话流程完全自由，AI 话术随访谈进程、主题自然切换。',
      },
    ],
  },
  {
    key: '品牌零售',
    label: '品牌零售',
    cards: [
      {
        key: 'retail_guide',
        name: '门店导购',
        icon: 'trend',
        desc: '适用品牌门店接待与销售场景，模拟进店顾客咨询、比价与成交转化，提升导购应变能力。',
        fullDesc: '适用品牌门店接待与销售场景，模拟进店顾客咨询、比价与成交转化，提升导购接待与成交能力。',
      },
      {
        key: 'retail_member',
        name: '会员运营',
        icon: 'chat',
        desc: '面向会员回访、权益提醒与复购激活场景，训练运营人员的沟通与挽回话术。',
        fullDesc: '面向会员回访、权益提醒与复购激活场景，训练会员运营人员的沟通、关怀与挽回话术。',
      },
      {
        key: 'retail_after',
        name: '售后回访',
        icon: 'headset',
        desc: '模拟售后回访、退换货沟通场景，帮助客服与门店人员提升问题处理与满意度。',
        fullDesc: '模拟售后回访、退换货沟通场景，帮助客服与门店人员提升问题处理与客户满意度。',
      },
    ],
  },
  {
    key: '证券',
    label: '证券',
    cards: [
      {
        key: 'sec_advisor',
        name: '投资顾问',
        icon: 'trend',
        desc: '覆盖开户回访、风险测评、资产配置沟通等场景，训练投顾专业表达与合规意识。',
        fullDesc: '覆盖开户回访、风险测评、资产配置沟通等场景，训练投顾专业表达与合规意识。',
      },
      {
        key: 'sec_open',
        name: '开户回访',
        icon: 'headset',
        desc: '模拟新客开户回访流程，练习身份确认、风险揭示与资料核对的标准话术。',
        fullDesc: '模拟新客开户回访流程，练习身份确认、风险揭示与资料核对的标准话术。',
      },
    ],
  },
  {
    key: '教培',
    label: '教培',
    cards: [
      {
        key: 'edu_consult',
        name: '课程顾问',
        icon: 'headset',
        desc: '模拟家长咨询、试听邀约与课程规划沟通，训练顾问的需求挖掘与方案讲解能力。',
        fullDesc: '模拟家长咨询、试听邀约与课程规划沟通，训练顾问的需求挖掘与方案讲解能力。',
      },
      {
        key: 'edu_renew',
        name: '续费回访',
        icon: 'chat',
        desc: '覆盖学习反馈、续费沟通与流失挽回场景，提升班主任的服务与续费沟通能力。',
        fullDesc: '覆盖学习反馈、续费沟通与流失挽回场景，提升班主任的服务与续费沟通能力。',
      },
    ],
  },
  {
    key: '保险',
    label: '保险',
    cards: [
      {
        key: 'ins_plan',
        name: '保险规划',
        icon: 'trend',
        desc: '模拟家庭保障规划与产品解说场景，训练代理人需求分析与方案讲解能力。',
        fullDesc: '模拟家庭保障规划与产品解说场景，训练代理人需求分析与方案讲解能力。',
      },
      {
        key: 'ins_claim',
        name: '理赔服务',
        icon: 'headset',
        desc: '覆盖报案受理、资料补充与理赔进度沟通场景，提升理赔服务规范性与客户满意度。',
        fullDesc: '覆盖报案受理、资料补充与理赔进度沟通场景，提升理赔服务规范性与客户满意度。',
      },
    ],
  },
]

export const SCRIPT_TAGS = [
  '4:3:2:1配置比例',
  '低波稳健',
  '储蓄型保险',
  '现金管理类理财',
  '多元化投资策略',
  '中长期产品对比',
]

export const CUSTOMER_TAGS = [
  '风险敏感型',
  '收益敏感型',
  '流动性敏感型',
  '中长期财务规划需求',
  '中高购买力',
  '稳健型客户',
]

export const VOICES = ['小刚', '小云', '思琪', '知蓝_多情感', '小媛_温柔', '智楠_沉稳']

export const AVATAR_OPTIONS: AvatarOption[] = [
  { key: 'a01', label: '青年男性 · 白衬衫', scene: '电商', age: '青年', gender: '男性' },
  { key: 'a02', label: '青年女性 · 长发', scene: '电商', age: '青年', gender: '女性' },
  { key: 'a03', label: '老年男性 · 灰发', scene: '医疗', age: '老年', gender: '男性' },
  { key: 'a04', label: '老年男性 · 眼镜', scene: '海外', age: '老年', gender: '男性' },
  { key: 'a05', label: '青年男性 · 灰西装', scene: '保险', age: '青年', gender: '男性' },
  { key: 'a06', label: '中年男性 · 正装', scene: '汽车', age: '中年', gender: '男性' },
  { key: 'a07', label: '青年女性 · 微笑', scene: '保险', age: '青年', gender: '女性' },
  { key: 'a08', label: '青年男性 · 浅蓝衬衫', scene: '汽车', age: '青年', gender: '男性' },
  { key: 'a09', label: '老年男性 · 蓝衬衫', scene: '医疗', age: '老年', gender: '男性' },
  { key: 'a10', label: '中年男性 · 领带', scene: '汽车', age: '中年', gender: '男性' },
]

export const AVATAR_SCENES = ['全部场景', '汽车', '保险', '电商', '医疗', '海外']
export const AVATAR_AGES = ['全部年龄', '青年', '中年', '老年']
export const AVATAR_GENDERS = ['全部性别', '男性', '女性']

export const DEFAULT_SCRIPT_TAGS = SCRIPT_TAGS.slice(0, 5)
export const DEFAULT_CUSTOMER_TAGS = CUSTOMER_TAGS.slice(0, 5)

export const TASK_GROUPS = ['未分组', '新人培训', '旺季营销', '客服提升']
export const ROLE_GROUPS = ['未分组', '青年客户', '中老年客户', '高净值客户']
