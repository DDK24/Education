import type {
  DialogueScript,
  Evaluation,
  NodeEval,
  DimScore,
  Script,
  Task,
} from '../types'

const FINANCE_SCRIPT: DialogueScript = {
  opening: '你好，我想了解一下咱们的理财产品，你这有什么推荐的吗？',
  closing: '好的，那我再考虑考虑，有需要再联系你，谢谢。',
  stages: [
    {
      title: '介绍理财产品类型',
      suggestion:
        '我们提供多种理财产品，涵盖稳健型和收益型，适合不同需求。结合您年轻、风险承受力较好的情况，我推荐关注中等风险、收益潜力较高的产品，兼顾成长与稳定。',
      aiReplyAfter:
        '听起来还不错，那你们这都有哪些类型的理财产品呀？稳健的和收益高的分别有什么区别？',
    },
    {
      title: '风险等级确认',
      suggestion:
        '我们的产品按风险从低到高分为 R1 到 R5 五个等级。您这种情况，建议先做个风险承受能力评估，再匹配 R2 到 R3 等级的产品，这样更稳妥，也不会超出您的风险承受范围。',
      aiReplyAfter: '这些产品的风险等级是怎么划分的？像我这样承受能力一般的人适合哪一类？',
    },
    {
      title: '短期与中长期产品对比',
      suggestion:
        '短期产品流动性好、波动相对小，适合日常闲钱管理；中长期产品期限更长，收益弹性更大，但需要接受一定的净值波动。如果您急用钱，部分产品支持赎回，不过要留意到账时间和可能的赎回费用。',
      aiReplyAfter: '短期和中长期的产品有什么区别？如果我急用钱的话能不能提前取出来？',
    },
    {
      title: '产品对比与推荐',
      suggestion:
        '以您的情况，我建议可以拿出部分资金配置稳健型产品作为底仓，再搭配一部分中长期产品争取更好收益，这样兼顾流动性和收益潜力。起购金额一般是 1 万元，部分产品 1000 元起购。',
      aiReplyAfter: '那起购金额是多少？如果我觉得合适的话，要怎么购买呢？',
    },
    {
      title: '促成成交',
      suggestion:
        '购买流程很简单：先完成风险测评，然后在手机银行或柜面选择产品、确认风险揭示书后即可提交。您可以根据自己的资金安排先做个小额配置，体验一下产品的灵活性。',
      aiReplyAfter: '好的，那我再考虑考虑，有需要再联系你，谢谢。',
    },
  ],
}

const INSURANCE_SCRIPT: DialogueScript = {
  opening: '你好，我想了解一下你们的保险产品，有什么推荐的吗？',
  closing: '好的，我先回去和家人商量一下，有需要再联系你。',
  stages: [
    {
      title: '了解保险需求',
      suggestion:
        '配置保险一般先看保障需求。如果是家庭经济支柱，建议优先考虑寿险和重疾险；如果更关注医疗费用支出，可以补充百万医疗险。您可以先告诉我最担心的风险是什么，我再帮您做更合适的推荐。',
      aiReplyAfter: '我比较担心万一生大病，医疗费用压力很大，那医疗险和重疾险有什么区别？',
    },
    {
      title: '险种区别说明',
      suggestion:
        '医疗险主要用于报销住院和门诊医疗费用，按实际支出报销；重疾险是在确诊合同约定的重大疾病后一次性给付保险金，可以弥补收入损失和康复费用。两者作用不同，通常是互补关系。',
      aiReplyAfter: '那我这种情况，保额买多少比较合适？保费大概要多少？',
    },
    {
      title: '保额与保费沟通',
      suggestion:
        '重疾险保额一般建议覆盖 3 到 5 年的收入，常见在 30 万到 50 万之间；保费和年龄、保障期限、缴费年限有关。以您 27 岁的情况，可以先做一份基础保障方案，再根据预算逐步补充。',
      aiReplyAfter: '买的时候有什么需要特别注意的吗？比如健康告知或者等待期。',
    },
    {
      title: '投保规则说明',
      suggestion:
        '投保前需要如实进行健康告知，保险公司会据此核保；产品通常有等待期，等待期内出险不承担赔付责任。另外要留意免赔额、赔付比例和续保条件，这些都会影响实际保障。',
      aiReplyAfter: '明白了，那起保金额和缴费方式是怎么样的？',
    },
    {
      title: '促成成交',
      suggestion:
        '缴费方式可以选择趸交或分期缴费，分期一般按月或按年交。您可以根据预算选择合适的保障期限和缴费年限，我可以帮您做一份详细的保障计划书，方便您和家人一起对比。',
      aiReplyAfter: '好的，我先回去和家人商量一下，有需要再联系你。',
    },
  ],
}

export function getDialogueScript(scriptId: number): DialogueScript {
  return scriptId === 2672 ? INSURANCE_SCRIPT : FINANCE_SCRIPT
}

export function getStageTitle(scriptId: number, idx: number): string {
  const s = getDialogueScript(scriptId)
  return s.stages[Math.min(idx, s.stages.length - 1)]?.title || '自由对话'
}

const FINANCE_NODE_EVALS: Record<string, { score: number; comment: string }> = {
  开场询问: {
    score: 65,
    comment:
      '销售在回应中初步体现了对客户情况的考虑，比如提到客户年轻、风险承受力较好，说明有一定的客户画像意识。但在对话中没有主动询问客户的具体投资目标、资金用途或风险偏好，错失了深入了解客户需求的机会，沟通目的还不够明确。',
  },
  理财产品类型了解: {
    score: 65,
    comment:
      '销售提到了短期理财流动性好的特点，并举例了备用金管理的例子，说明对短期理财的适用场景有一定理解。但没有进一步展开中长期理财的特点，也没有明确区分现金管理类、短期和中长期产品的差异，内容不够完整。',
  },
  风险等级确认: {
    score: 0,
    comment:
      '销售话术中并没有提及不同风险等级产品的风险程度，也没有说明低风险产品的本金保障与收益浮动特征，未完成客户风险承受能力评估与适当性匹配，容易引发合规风险。',
  },
  '短期与中长期产品对比': {
    score: 48,
    comment:
      '销售能提到短期产品流动性好的特点，但对中长期产品的期限、收益与流动性差异说明不足，也未提示提前支取可能面临的损失，对比不够充分。',
  },
  促成成交: {
    score: 0,
    comment:
      '未说明起购金额与购买流程，也未在了解客户需求的基础上进行合规促成，未体现适当性管理要求，收尾环节缺失。',
  },
}

const INSURANCE_NODE_EVALS: Record<string, { score: number; comment: string }> = {
  了解保险需求: {
    score: 82,
    comment: '能主动询问客户最关心的风险，并从家庭责任与医疗支出角度切入，需求挖掘比较自然，客户愿意继续交流。',
  },
  险种区别说明: {
    score: 75,
    comment: '能区分医疗险报销与重疾险给付的基本差异，表述通俗；但对免赔额、等待期等关键条款提及较少。',
  },
  保额与保费沟通: {
    score: 70,
    comment: '给出了保额与收入挂钩的建议，并考虑了客户年龄与预算；但缺少具体方案测算，说服力一般。',
  },
  投保规则说明: {
    score: 68,
    comment: '提醒了健康告知和等待期，但未进一步说明核保结论的几种可能及对投保的影响。',
  },
  促成成交: {
    score: 65,
    comment: '能用保障计划书推进下一步，但未明确缴费方式与预算区间，也未确认客户决策时间。',
  },
}

const FINANCE_RADAR: DimScore[] = [
  { dim: '开场破冰', score: 55 },
  { dim: '促进成单', score: 35 },
  { dim: '异议处理', score: 30 },
  { dim: '传递价值', score: 50 },
  { dim: '了解需求', score: 45 },
]

const INSURANCE_RADAR: DimScore[] = [
  { dim: '开场破冰', score: 78 },
  { dim: '促进成单', score: 69 },
  { dim: '异议处理', score: 68 },
  { dim: '传递价值', score: 75 },
  { dim: '了解需求', score: 70 },
]

export function buildEvaluation(
  task: Task,
  script: Script,
  progress: { completedTimes: number; requiredTimes: number; requirementStatus: '已通过' | '待完成' },
  sessionId: string
): Evaluation {
  const isInsurance = script.id === 2672
  const nodeMap = isInsurance ? INSURANCE_NODE_EVALS : FINANCE_NODE_EVALS
  const nodeEvals: NodeEval[] = script.framework.nodes.map((n) => {
    const hit = nodeMap[n.title]
    return { node: n.title, score: hit ? hit.score : 50, comment: hit ? hit.comment : '整体表现中规中矩，建议结合节点评价指标进一步优化。' }
  })
  const radar = (isInsurance ? INSURANCE_RADAR : FINANCE_RADAR).map((r) => ({ ...r }))
  const totalScore = Math.round(radar.reduce((a, b) => a + b.score, 0) / radar.length)
  const passScore = task.passScore || 60
  const passed = totalScore >= passScore
  const overall = isInsurance
    ? {
        overall:
          '整体表现较好，能够围绕客户的保障需求展开提问与说明，节奏平稳、表达清楚，基本完成了从需求了解、险种对比到促成下一步的完整链路，但在条款细节和方案量化上还有提升空间。',
        strengths: [
          '开场自然，以客户最担心的风险切入，能较快建立信任；',
          '能用通俗语言区分医疗险与重疾险，客户理解成本低；',
          '主动提出制作保障计划书，推动客户进入下一步决策。',
        ],
        improvements: [
          '补充免赔额、等待期、续保条件等关键条款说明，减少后续理解偏差；',
          '结合客户收入与预算给出具体保额区间和保费测算，增强说服力；',
          '收尾时确认客户决策时间与下一步动作，提高转化确定性。',
        ],
      }
    : {
        overall:
          '整体来看，销售能够围绕客户提出的理财产品问题作出回应，态度友好，但在需求挖掘、风险等级说明和产品对比方面深度不足，沟通节奏偏被动，未能有效建立专业信任。',
        strengths: [
          '能够回应客户关于理财产品类型的提问，提及稳健型与收益型产品的差异；',
          '在交流中保持礼貌，能用较简洁的语言解释产品特点。',
        ],
        improvements: [
          '开场阶段未主动确认客户的投资目标、期限偏好与风险承受能力，建议先问清需求再推荐；',
          '风险等级与适当性匹配说明缺失，必须完整揭示产品风险，避免只强调收益；',
          '未说明起购金额与购买流程，也未完成合规促成，建议按标准流程收尾。',
        ],
      }
  return {
    sessionId,
    taskId: task.id,
    totalScore,
    fullScore: 100,
    passScore,
    passResult: passed ? 'passed' : 'failed',
    resultText: passed ? '恭喜您，已通过本次练习' : '很遗憾，您未通过练习',
    nodeEvals,
    radar,
    overall,
    completedTimes: progress.completedTimes,
    requiredTimes: progress.requiredTimes,
    requirementStatus: progress.requirementStatus,
    createdAt: new Date().toISOString(),
  }
}

/** 能力雷达测试：根据输入文本生成演示评分 */
export function mockRubricTest(dims: { name: string }[]): DimScore[] {
  const base = [78, 72, 66, 74, 70]
  return dims.map((d, i) => ({ dim: d.name, score: base[i % base.length] }))
}
