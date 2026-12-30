"""演示引擎：未配置大模型时的确定性实现，行为与前端 Mock 层保持一致。

包含：
  - 两套对话脚本（金融理财 / 金融保险）与客户主动开场白
  - 预览调试回复生成
  - AI 润色 / 生成会话框架的演示结果
  - 能力节点评分、能力雷达、整份评价报告生成
  - 能力雷达测试打分

配置 LLM_API_KEY 后，对话、预览、润色、框架生成会优先调用大模型（见 llm_client.py / ai_service.py），
失败或未配置时回落到本模块，保证演示链路稳定。
"""
from __future__ import annotations

import math
import re
from datetime import datetime, timezone
from typing import Any

# --------------------------------------------------------------------------- #
# 对话脚本
# --------------------------------------------------------------------------- #
FINANCE_DIALOGUE: dict[str, Any] = {
    "opening": "你好，我想了解一下咱们的理财产品，你这有什么推荐的吗？",
    "closing": "好的，那我再考虑考虑，有需要再联系你，谢谢。",
    "stages": [
        {
            "title": "开场问候与自我介绍",
            "suggestion": "赵女士您好，我是理财客户经理小王，今天电话回访您，想了解一下您近期的资金规划情况，顺便看看有没有适合您的理财产品。",
            "aiReplyAfter": "你好，我想了解一下咱们的理财产品，你这有什么推荐的吗？",
        },
        {
            "title": "了解资金规划",
            "suggestion": "您平时手头大概有多少闲置资金可以考虑配置？这笔钱大概多久不用，是更看重随时能取用，还是可以接受放长一些争取更好的收益？",
            "aiReplyAfter": "我手头有一笔闲钱，想先了解一下资金怎么规划比较合适。",
        },
        {
            "title": "介绍理财产品类型",
            "suggestion": "我们提供多种理财产品，涵盖稳健型和收益型，适合不同需求。结合您年轻、风险承受力较好的情况，我推荐关注中等风险、收益潜力较高的产品，兼顾成长与稳定。",
            "aiReplyAfter": "听起来还不错，那你们这都有哪些类型的理财产品呀？稳健的和收益高的分别有什么区别？",
        },
        {
            "title": "说明风险与期限",
            "suggestion": "我们的产品按风险从低到高分为 R1 到 R5 五个等级，期限上也有不同安排。建议您先做个风险承受能力评估，再匹配适合您的风险等级和期限。",
            "aiReplyAfter": "这些产品的风险等级是怎么划分的？期限是多久？",
        },
        {
            "title": "回应收益与保本疑问",
            "suggestion": "现在理财产品都不承诺保本保收益，收益会随市场波动。我帮您如实说明风险等级和历史波动情况，再结合您的承受能力推荐合适的产品。",
            "aiReplyAfter": "收益大概能到多少？比银行定期高吗？保本吗？",
        },
        {
            "title": "约定下一步沟通",
            "suggestion": "今天先帮您整理一份资金规划建议，后续我把适合的产品资料发您。您看明天下午方便我再电话跟您详细沟通一下吗？",
            "aiReplyAfter": "好的，我再考虑一下，后续怎么联系你？",
        },
    ],
}

INSURANCE_DIALOGUE: dict[str, Any] = {
    "opening": "你好，我想了解一下你们的保险产品，有什么推荐的吗？",
    "closing": "好的，我先回去和家人商量一下，有需要再联系你。",
    "stages": [
        {
            "title": "了解保险需求",
            "suggestion": "配置保险一般先看保障需求。如果是家庭经济支柱，建议优先考虑寿险和重疾险；如果更关注医疗费用支出，可以补充百万医疗险。您可以先告诉我最担心的风险是什么，我再帮您做更合适的推荐。",
            "aiReplyAfter": "我比较担心万一生大病，医疗费用压力很大，那医疗险和重疾险有什么区别？",
        },
        {
            "title": "险种区别说明",
            "suggestion": "医疗险主要用于报销住院和门诊医疗费用，按实际支出报销；重疾险是在确诊合同约定的重大疾病后一次性给付保险金，可以弥补收入损失和康复费用。两者作用不同，通常是互补关系。",
            "aiReplyAfter": "那我这种情况，保额买多少比较合适？保费大概要多少？",
        },
        {
            "title": "保额与保费沟通",
            "suggestion": "重疾险保额一般建议覆盖 3 到 5 年的收入，常见在 30 万到 50 万之间；保费和年龄、保障期限、缴费年限有关。以您 27 岁的情况，可以先做一份基础保障方案，再根据预算逐步补充。",
            "aiReplyAfter": "买的时候有什么需要特别注意的吗？比如健康告知或者等待期。",
        },
        {
            "title": "投保规则说明",
            "suggestion": "投保前需要如实进行健康告知，保险公司会据此核保；产品通常有等待期，等待期内出险不承担赔付责任。另外要留意免赔额、赔付比例和续保条件，这些都会影响实际保障。",
            "aiReplyAfter": "明白了，那起保金额和缴费方式是怎么样的？",
        },
        {
            "title": "促成成交",
            "suggestion": "缴费方式可以选择趸交或分期缴费，分期一般按月或按年交。您可以根据预算选择合适的保障期限和缴费年限，我可以帮您做一份详细的保障计划书，方便您和家人一起对比。",
            "aiReplyAfter": "好的，我先回去和家人商量一下，有需要再联系你。",
        },
    ],
}


def dialogue_for(script_id: int, script_name: str = "") -> dict[str, Any]:
    """按剧本选择演示对话脚本：保险类剧本走保险话术，其余走金融理财话术。"""
    if script_id == 2672 or "保险" in (script_name or ""):
        return INSURANCE_DIALOGUE
    return FINANCE_DIALOGUE


# --------------------------------------------------------------------------- #
# 预览调试回复（与前端 mock 的 previewReply 一致）
# --------------------------------------------------------------------------- #
def preview_reply(
    script_id: int,
    role: dict[str, Any] | None,
    messages: list[dict[str, Any]],
) -> str:
    role = role or {"name": "客户", "avatar": "a01"}
    assistant_count = sum(1 for m in messages if m.get("role") == "assistant")
    last_user = next((m.get("content", "") for m in reversed(messages) if m.get("role") == "user"), "")
    name = role.get("name") or "客户"
    if script_id == 2672:
        lines = [
            "我比较担心万一生大病医疗费用压力很大，医疗险和重疾险有什么区别呀？",
            "那我这种情况，保额买多少比较合适？保费大概要多少？",
            "买的时候有什么需要特别注意的吗？比如健康告知或者等待期。",
            "明白了，那起保金额和缴费方式是怎么样的？",
            "好的，我先回去和家人商量一下，有需要再联系你。",
        ]
        return lines[min(assistant_count, len(lines) - 1)]
    if role.get("avatar") == "zhao":
        lines = [
            "我想进一步了解一下，你们这边稳健型的产品收益大概在什么水平呀？",
            "那这些产品的风险等级是怎么划分的？我平时比较看重稳妥。",
            "短期和中长期的产品有什么区别？如果我急用钱能不能取出来？",
            "起购金额是多少呀？如果我觉得合适的话，购买流程麻烦吗？",
            "嗯，听你这么介绍我大概清楚了，那我回去再考虑一下，谢谢你。",
        ]
        return lines[min(assistant_count, len(lines) - 1)]
    lines = [
        "我对理财也比较关注，你们这边有哪些适合上班族的理财产品？",
        "这些产品的风险大不大？我不太能接受本金亏损。",
        "期限一般有多长？如果我中途急用钱怎么办？",
        "起购金额是多少？购买需要准备什么资料吗？",
        "好的，谢谢你的介绍，我先了解一下，有需要再联系你。",
    ]
    if re.search(r"你好|在吗", last_user) and assistant_count == 0:
        return f"你好，我是{name}，想了解一下你们的产品。"
    return lines[min(assistant_count, len(lines) - 1)]


# --------------------------------------------------------------------------- #
# 润色 / 生成会话框架 的演示结果
# --------------------------------------------------------------------------- #
POLISHED_SCENE = (
    "【场景】金融理财产品营销场景\n"
    "【你的角色】你扮演对金融理财产品感兴趣的客户，用户扮演金融理财产品销售；\n"
    "【沟通方式】面对面\n"
    "【任务】你作为客户，想了解金融理财产品，你向销售询问理财产品种类，确认理财产品的风险等级，"
    "你向销售人员询问收益波动的理解和流动性需求匹配的产品，你询问产品的起购金额，最后你根据体验情况，决定是否购买产品。"
)


def polish(text: str, mode: str = "polish") -> str:
    if mode == "write":
        return POLISHED_SCENE
    raw = (text or "").strip()
    if len(raw) > 20:
        return re.sub(r"\s+", "", raw)
    return POLISHED_SCENE


def default_framework_nodes() -> list[dict[str, Any]]:
    return [
        {
            "seq": 1,
            "title": "开场询问",
            "desc": "客户主动询问：“你好，我想了解一下你们的产品，有什么推荐的吗？”",
            "indicator": "业务人员需明确客户沟通目的，了解客户的基本需求与目标。",
        },
        {
            "seq": 2,
            "title": "需求了解",
            "desc": "客户进一步说明自己的使用场景与关注点，询问有哪些适合的产品类型。",
            "indicator": "能够围绕客户场景提问，准确识别客户需求并进行初步匹配。",
        },
        {
            "seq": 3,
            "title": "方案说明",
            "desc": "客户对方案细节提出疑问，希望了解关键差异与注意事项。",
            "indicator": "能够清晰说明产品差异、关键条款与风险提示，不夸大收益。",
        },
        {
            "seq": 4,
            "title": "异议处理",
            "desc": "客户表达顾虑：“这个和别家比有什么优势？我再考虑考虑吧。”",
            "indicator": "能够正面回应客户顾虑并给出合理建议，不强行推销。",
        },
        {
            "seq": 5,
            "title": "促成成交",
            "desc": "客户询问办理流程与下一步安排。",
            "indicator": "能够说明流程并合规促成，尊重客户决策。",
        },
    ]


# --------------------------------------------------------------------------- #
# 能力节点评分 / 能力雷达 / 评价报告
# --------------------------------------------------------------------------- #
FINANCE_NODE_EVALS: dict[str, dict[str, Any]] = {
    "开场询问": {
        "score": 65,
        "comment": "销售在回应中初步体现了对客户情况的考虑，比如提到客户年轻、风险承受力较好，说明有一定的客户画像意识。但在对话中没有主动询问客户的具体投资目标、资金用途或风险偏好，错失了深入了解客户需求的机会，沟通目的还不够明确。",
    },
    "理财产品类型了解": {
        "score": 65,
        "comment": "销售提到了短期理财流动性好的特点，并举例了备用金管理的例子，说明对短期理财的适用场景有一定理解。但没有进一步展开中长期理财的特点，也没有明确区分现金管理类、短期和中长期产品的差异，内容不够完整。",
    },
    "风险等级确认": {
        "score": 0,
        "comment": "销售话术中并没有提及不同风险等级产品的风险程度，也没有说明低风险产品的本金保障与收益浮动特征，未完成客户风险承受能力评估与适当性匹配，容易引发合规风险。",
    },
    "短期与中长期产品对比": {
        "score": 48,
        "comment": "销售能提到短期产品流动性好的特点，但对中长期产品的期限、收益与流动性差异说明不足，也未提示提前支取可能面临的损失，对比不够充分。",
    },
    "促成成交": {
        "score": 0,
        "comment": "未说明起购金额与购买流程，也未在了解客户需求的基础上进行合规促成，未体现适当性管理要求，收尾环节缺失。",
    },
}

INSURANCE_NODE_EVALS: dict[str, dict[str, Any]] = {
    "了解保险需求": {
        "score": 82,
        "comment": "能主动询问客户最关心的风险，并从家庭责任与医疗支出角度切入，需求挖掘比较自然，客户愿意继续交流。",
    },
    "险种区别说明": {
        "score": 75,
        "comment": "能区分医疗险报销与重疾险给付的基本差异，表述通俗；但对免赔额、等待期等关键条款提及较少。",
    },
    "保额与保费沟通": {
        "score": 70,
        "comment": "给出了保额与收入挂钩的建议，并考虑了客户年龄与预算；但缺少具体方案测算，说服力一般。",
    },
    "投保规则说明": {
        "score": 68,
        "comment": "提醒了健康告知和等待期，但未进一步说明核保结论的几种可能及对投保的影响。",
    },
    "促成成交": {
        "score": 65,
        "comment": "能用保障计划书推进下一步，但未明确缴费方式与预算区间，也未确认客户决策时间。",
    },
}

FINANCE_RADAR = [
    {"dim": "开场破冰", "score": 55},
    {"dim": "促进成单", "score": 35},
    {"dim": "异议处理", "score": 30},
    {"dim": "传递价值", "score": 50},
    {"dim": "了解需求", "score": 45},
]

INSURANCE_RADAR = [
    {"dim": "开场破冰", "score": 78},
    {"dim": "促进成单", "score": 69},
    {"dim": "异议处理", "score": 68},
    {"dim": "传递价值", "score": 75},
    {"dim": "了解需求", "score": 70},
]

FINANCE_OVERALL = {
    "overall": "整体来看，销售能够围绕客户提出的理财产品问题作出回应，态度友好，但在需求挖掘、风险等级说明和产品对比方面深度不足，沟通节奏偏被动，未能有效建立专业信任。",
    "strengths": [
        "能够回应客户关于理财产品类型的提问，提及稳健型与收益型产品的差异；",
        "在交流中保持礼貌，能用较简洁的语言解释产品特点。",
    ],
    "improvements": [
        "开场阶段未主动确认客户的投资目标、期限偏好与风险承受能力，建议先问清需求再推荐；",
        "风险等级与适当性匹配说明缺失，必须完整揭示产品风险，避免只强调收益；",
        "未说明起购金额与购买流程，也未完成合规促成，建议按标准流程收尾。",
    ],
}

INSURANCE_OVERALL = {
    "overall": "整体表现较好，能够围绕客户的保障需求展开提问与说明，节奏平稳、表达清楚，基本完成了从需求了解、险种对比到促成下一步的完整链路，但在条款细节和方案量化上还有提升空间。",
    "strengths": [
        "开场自然，以客户最担心的风险切入，能较快建立信任；",
        "能用通俗语言区分医疗险与重疾险，客户理解成本低；",
        "主动提出制作保障计划书，推动客户进入下一步决策。",
    ],
    "improvements": [
        "补充免赔额、等待期、续保条件等关键条款说明，减少后续理解偏差；",
        "结合客户收入与预算给出具体保额区间和保费测算，增强说服力；",
        "收尾时确认客户决策时间与下一步动作，提高转化确定性。",
    ],
}


def js_round(x: float) -> int:
    """与 JavaScript Math.round 保持一致（四舍五入，.5 向上）。"""
    return math.floor(x + 0.5)


def iso_now() -> str:
    now = datetime.now(timezone.utc)
    return now.strftime("%Y-%m-%dT%H:%M:%S.") + f"{now.microsecond // 1000:03d}Z"


def build_evaluation(
    task: dict[str, Any],
    script: dict[str, Any],
    progress: dict[str, Any],
    session_id: str,
) -> dict[str, Any]:
    """生成评价报告。

    task: {id, passScore}；script: {id, framework: {nodes: [{title}]}}；
    progress: {completedTimes, requiredTimes, requirementStatus}
    """
    is_insurance = script.get("id") == 2672 or "保险" in (script.get("name") or "")
    node_map = INSURANCE_NODE_EVALS if is_insurance else FINANCE_NODE_EVALS
    nodes = (script.get("framework") or {}).get("nodes") or []
    node_evals = []
    for n in nodes:
        hit = node_map.get(n.get("title", ""))
        node_evals.append(
            {
                "node": n.get("title", ""),
                "score": hit["score"] if hit else 50,
                "comment": hit["comment"] if hit else "整体表现中规中矩，建议结合节点评价指标进一步优化。",
            }
        )
    radar = [dict(r) for r in (INSURANCE_RADAR if is_insurance else FINANCE_RADAR)]
    total_score = js_round(sum(r["score"] for r in radar) / len(radar))
    pass_score = task.get("passScore") or 60
    passed = total_score >= pass_score
    overall = dict(INSURANCE_OVERALL if is_insurance else FINANCE_OVERALL)
    return {
        "sessionId": session_id,
        "taskId": task.get("id"),
        "totalScore": total_score,
        "fullScore": 100,
        "passScore": pass_score,
        "passResult": "passed" if passed else "failed",
        "resultText": "恭喜您，已通过本次练习" if passed else "很遗憾，您未通过练习",
        "nodeEvals": node_evals,
        "radar": radar,
        "overall": overall,
        "completedTimes": progress["completedTimes"],
        "requiredTimes": progress["requiredTimes"],
        "requirementStatus": progress["requirementStatus"],
        "createdAt": iso_now(),
    }


def rubric_test(dims: list[dict[str, Any]]) -> list[dict[str, Any]]:
    base = [78, 72, 66, 74, 70]
    return [{"dim": d.get("name", ""), "score": base[i % len(base)]} for i, d in enumerate(dims)]
