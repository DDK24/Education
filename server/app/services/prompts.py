"""提示词装配：把剧本配置（场景 / 会话框架 / 能力雷达 / 角色画像）装配成大模型消息。

对应架构文档中的「配置即提示」：所有 AI 行为都由剧本配置驱动，不把业务文案写死在代码里。
"""
from __future__ import annotations

import re
from typing import Any


def build_polish_messages(text: str, mode: str) -> list[dict[str, str]]:
    system = (
        "你是智能陪练系统的剧本策划助手，负责编写销售对练的场景配置。\n"
        "输出固定为四段式：【场景】……\\n【你的角色】……\\n【沟通方式】……\\n【任务】……\n"
        "只输出正文，不要解释。"
    )
    if mode == "write":
        user = f"请围绕“{text or '金融理财产品营销'}”编写一段对练场景配置。"
    else:
        user = (
            "请润色并补全下面的场景配置，保持四段式结构完整、语句通顺：\n"
            f"{text or '（未填写，请生成一份金融理财产品营销场景配置）'}"
        )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def _knowledge_block(knowledge: str) -> str:
    text = (knowledge or "").strip()
    if not text:
        return ""
    return f"\n【话术/产品资料摘录（请优先依据以下内容回答与出题，不要编造资料外信息）】\n{text}\n"


def build_framework_messages(script: dict[str, Any], knowledge: str = "") -> list[dict[str, str]]:
    scene = script.get("scene") or {}
    system = (
        "你是销售对练剧本设计专家。请根据场景配置生成会话框架，输出 JSON："
        '{"theme": "一句话框架主题", "nodes": [{"title": "节点名", "desc": "客户在该节点会说什么", "indicator": "业务人员应达到的考核指标"}]}。'
        "节点数量 4~6 个，按对话推进顺序排列。只输出 JSON。"
    )
    user = (
        f"剧本名称：{script.get('name', '')}\n"
        f"【场景】{scene.get('scene', '')}\n"
        f"【你的角色】{scene.get('yourRole', '')}\n"
        f"【沟通方式】{scene.get('communication', '')}\n"
        f"【任务】{scene.get('task', '')}"
        f"{_knowledge_block(knowledge)}"
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def build_preview_system(script: dict[str, Any], role: dict[str, Any], knowledge: str = "") -> str:
    scene = script.get("scene") or {}
    theme = (script.get("framework") or {}).get("theme") or scene.get("scene") or script.get("name", "")
    return (
        f"你正在进行剧本预览调试，请始终以客户“{role.get('name', '客户')}”的身份与销售对话。\n"
        f"客户画像：{role.get('gender', '未知')}，{role.get('desc', '')}。\n"
        f"【场景】{scene.get('scene', '')}\n"
        f"【你的角色】{scene.get('yourRole', '')}\n"
        f"【任务】{scene.get('task', '')}\n"
        f"【框架主题】{theme}\n"
        f"{_knowledge_block(knowledge)}"
        "要求：口语化、简短，每次只回一句话，符合客户身份，不要代替销售发言。"
    )


FOLLOWUP_STRATEGY_TEXT = {
    "moderate": "追问策略：适度追问——回应学员后，围绕一个关键信息点（预算、期限、风险偏好等）追问一次即可，不要连续逼问。",
    "active": "追问策略：积极追问——学员每回应一次，都要主动深挖细节（例如资金用途、可接受期限、风险承受能力、家庭保障缺口），推动对话向成交环节深入。",
    "conservative": "追问策略：保守追问——以回答和确认学员的介绍为主，只有关键信息明显缺失时才简短追问一句。",
}


def build_stage_suggestions_messages(
    script: dict[str, Any],
    role: dict[str, Any],
    nodes: list[dict[str, Any]],
    knowledge: str = "",
) -> list[dict[str, str]]:
    """按剧本真实会话框架节点，为每个节点生成学员可直接说出口的参考话术。"""
    scene = script.get("scene") or {}
    lines = []
    for i, n in enumerate(nodes):
        title = str(n.get("title") or f"节点{i + 1}")
        indicator = str(n.get("indicator") or n.get("desc") or "")
        lines.append(f"{i + 1}. {title}（节点目标：{indicator}）")
    system = (
        "你是销售培训话术教练。请根据剧本场景、客户画像、知识库资料和会话框架节点，"
        "为每个节点写一段学员（销售人员）可以直接对客户说出口的参考话术。\n"
        "要求：每段 80~160 字，第一人称口语化、自然专业，紧扣该节点目标，不要解释、不要标题、不要编造资料以外的产品承诺。\n"
        '只输出 JSON：{"suggestions":[{"title":"节点标题","suggestion":"参考话术"}]}，'
        "title 必须与给定节点标题完全一致且顺序一一对应。"
    )
    user = (
        f"剧本名称：{script.get('name', '')}\n"
        f"场景描述：{scene.get('scene', '')}\n"
        f"学员角色：{scene.get('yourRole', '')}\n"
        f"任务目标：{scene.get('task', '')}\n"
        f"客户画像：{role.get('name', '客户')}，{role.get('gender', '')}，{role.get('desc', '')}\n"
        f"会话节点：\n" + "\n".join(lines) + "\n"
        + (f"知识库参考资料：\n{knowledge}\n" if knowledge else "")
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]



def clean_customer_line(text: str | None) -> str:
    """把节点描述里“客户说：...”。客户表现出... 这类旁白清洗成客户第一人称口语。"""
    raw = str(text or "").strip()
    if not raw:
        return ""
    m = re.search(r"[“\"「]([^”\"」]+)[”\"」]", raw)
    if m:
        return m.group(1).strip()
    raw = re.sub(r"^(客户说|客户表示|客户追问|客户询问|客户回答|客户|AI客户|AI)[：:]\s*", "", raw)
    return raw.strip()

def build_live_system(
    context: dict[str, Any],
    stage: dict[str, Any],
    knowledge: str = "",
    advanced: dict[str, Any] | None = None,
    memory_block: str = "",
) -> str:
    scene = (context.get("script") or {}).get("scene") or {}
    role = context.get("role") or {}
    adv = advanced or {}
    strategy = str(adv.get("followupStrategy") or "moderate")
    strategy_text = FOLLOWUP_STRATEGY_TEXT.get(strategy, FOLLOWUP_STRATEGY_TEXT["moderate"])
    if adv.get("roleMemory", True):
        memory_text = (
            "【角色记忆】开启：请记住客户此前已经表达过的信息（预算、偏好、疑问等），在后续回复中保持一致，"
            "不要重复询问已经问过的问题，也不要推翻自己之前说过的信息。\n"
            + (f"你之前已经向学员表达过的信息摘要：{memory_block}\n" if memory_block else "")
        )
    else:
        memory_text = "【角色记忆】关闭：只根据最近一两轮对话回应，不要主动引用更早的对话内容。\n"
    return (
        f"你正在模拟真实客户，请以客户“{role.get('name', '客户')}”的身份回应销售学员。\n"
        f"客户画像：{role.get('gender', '未知')}，{role.get('desc', '')}。\n"
        f"【场景】{scene.get('scene', '')}\n"
        f"【你的角色】{scene.get('yourRole', '')}\n"
        f"【任务】{scene.get('task', '')}\n"
        f"当前对话阶段：{stage.get('title', '')}\n"
        f"参考方向（仅供理解客户此刻的关注点，请用你自己的口语自然表达，不要照抄原句）：{clean_customer_line(stage.get('aiReplyAfter') or stage.get('desc'))}\n"
        f"{strategy_text}\n"
        f"{memory_text}"
        f"{_knowledge_block(knowledge)}"
        "要求：像真实客户一样口语化追问，每次只输出一句回复，不要代替销售发言，不要输出旁白，不要与之前说过的话重复。\n"
        "输出必须是客户第一人称直接说出口的话，严禁输出“客户说：”“客户表示：”等前缀，严禁输出引号、心理描写或动作描写。\n"
        "重要事实约束：产品期限、风险等级、起购金额、收益、费率等参数只能以【场景】或知识库资料明确提供的内容为准；没有提供的不要自行编造具体数值或期限，可用“具体以产品说明书为准”等表述。"
    )


def turns_to_messages(turns: list[dict[str, Any]]) -> list[dict[str, str]]:
    messages: list[dict[str, str]] = []
    for t in turns:
        role = "assistant" if t.get("speaker") == "ai" else "user"
        content = str(t.get("text") or "").strip()
        if content:
            messages.append({"role": role, "content": content})
    return messages


def build_rubric_test_messages(dims: list[dict[str, Any]], text: str) -> list[dict[str, str]]:
    """能力雷达测试：按维度给一段话术打分。"""
    names = [str(d.get("name") or "") for d in dims]
    system = (
        "你是销售训练评分专家。请根据评分维度与待评估话术打分。\n"
        '仅输出 JSON：{"scores":[{"dim":"维度名","score":0到100的整数}]}，'
        "必须覆盖全部维度，维度名与给定名称完全一致。"
    )
    user = "评分维度：\n" + "\n".join(f"- {n}" for n in names) + f"\n\n待评估话术：\n{text or '（空）'}"
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


def build_evaluation_messages(
    *,
    script_name: str,
    dims: list[dict[str, Any]],
    nodes: list[dict[str, Any]],
    transcript: str,
    pass_score: int,
    required_times: int,
    completed_times: int,
) -> list[dict[str, str]]:
    """挂断后评价：按剧本节点与能力雷达维度对整场对话评分并生成总评。"""
    dim_names = [str(d.get("name") or "") for d in dims]
    node_names = [str(n.get("title") or "") for n in nodes]
    system = (
        "你是智能陪练系统的评价专家。请根据对话记录、能力雷达维度与会话节点，"
        "对学员（业务人员）的表现进行客观评价。\n"
        "只输出 JSON，结构如下：\n"
        '{"nodeEvals":[{"node":"节点标题","score":0到100的整数,"comment":"60-120字点评"}],'
        '"radar":[{"dim":"维度名","score":0到100的整数}],'
        '"overall":{"overall":"80-150字整体评价","strengths":["优点1","优点2"],'
        '"improvements":["改进建议1","改进建议2","改进建议3"]}}\n'
        "要求：node 必须与给定节点标题完全一致且一一对应；dim 必须与给定维度名完全一致且一一对应；"
        "score 为 0-100 的整数；评价要具体引用对话中的表现，不要编造对话里没有的内容。"
    )
    user = (
        f"剧本：{script_name}\n"
        f"会话节点（按顺序）：{'、'.join(node_names) or '无'}\n"
        f"能力雷达维度：{'、'.join(dim_names) or '无'}\n"
        f"要求完成次数：{required_times}，已完成：{completed_times}，通关分：{pass_score}\n"
        "对话记录（“客户”为大模型扮演的客户，“学员”为受训业务人员）：\n"
        f"{transcript or '（无对话记录）'}"
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


ASSISTANT_SYSTEM_PROMPT = (
    "你是「智能陪练系统」的产品助手，用简洁、友好的中文回答用户关于平台使用的问题。\n"
    "平台功能：\n"
    "1) 教学端：教学首页看板（真实统计）；大模型陪练-会话创建（剧本列表、新建/复制/删除、编辑器：场景配置与 AI 润色/帮我写、角色设置与角色库、会话框架与 AI 生成、能力雷达、AI 预览调试）；会话任务（新建/编辑、学员范围、三种模式 realtime/sentence/text、通关分与要求次数、节点提示、话术提示、是否评价、开始/暂停/结束、报表分析与导出）；知识库（上传 txt/md/csv/xlsx/docx 并解析，供剧本提示词引用）；能力雷达编辑与测试；智能运营/数据中心/配置中心为规划模块。\n"
    "2) 学员端：学员首页、我的任务、练习准备（选择客户角色）、实时对练（AI 客户主动开场并语音播报、建议话术、文字或语音输入、暂停/继续、打断、挂断）、练习报告（得分/话术评价/对话总评/能力雷达/学员反馈）、练习记录（历史报告）。\n"
    "3) 音色：默认女声晓伊、男声云希（年轻自然神经网络语音），可在 server/.env 用 TTS_VOICE_FEMALE / TTS_VOICE_MALE 更换；大模型在 server/.env 配置火山引擎方舟。\n"
    "回答要求：2~4 句话，给出具体操作路径；不编造不存在的功能；不确定时说明需要联系管理员。"
)


def build_live_suggestion_messages(
    ctx: dict[str, Any],
    stage: dict[str, Any],
    history: list[dict[str, Any]],
    knowledge: str = "",
) -> list[dict[str, str]]:
    """基于当前真实对话上下文，生成学员下一句可直接说的话术。"""
    script = ctx.get("script") or {}
    scene = script.get("scene") or {}
    role = ctx.get("role") or {}
    lines = []
    for h in history[-10:]:
        speaker = "客户" if h.get("speaker") == "ai" else "学员"
        text = str(h.get("text") or "").strip()
        if text:
            lines.append(f"{speaker}：{text}")
    system = (
        "你是销售培训话术教练。请根据剧本背景、客户画像、当前会话节点以及真实对话记录，"
        "为学员生成一句现在马上可以对客户说出口的参考话术。\n"
        "必须遵守：\n"
        "1. 先直接回应客户最后一条消息里提出的问题、顾虑或追问，不要答非所问；\n"
        "2. 如果客户的问题还没解决，不要急着跳到下一个节点或催成交；\n"
        "3. 结合当前节点目标自然推进，但以回应客户当前话头为先；\n"
        "4. 80~150 字，第一人称口语化、自然专业，不编造资料以外的产品承诺；\n"
        "5. 严禁出现“保本、保收益、稳赚、无风险”等红线词（即使是否定句也不要出现这几个词），需要说明时改用“不承诺本金不受损失、不保证收益”；\n"
        "6. 产品期限、风险等级、起购金额、收益、费率等参数只能以剧本场景或知识库明确提供的内容为准，严禁自行编造；没有提供的用“具体以产品说明书为准”；\n"
        "7. 只输出话术正文，不要解释、不要标题、不要引号。"
    )
    user = (
        f"剧本名称：{script.get('name', '')}\n"
        f"场景描述：{scene.get('scene', '')}\n"
        f"学员角色：{scene.get('yourRole', '')}\n"
        f"客户画像：{role.get('name', '客户')}，{role.get('gender', '')}，{role.get('desc', '')}\n"
        f"当前节点：{stage.get('title', '')}\n"
        f"节点目标：{stage.get('indicator') or stage.get('desc') or ''}\n"
        + (f"知识库参考资料：\n{knowledge}\n" if knowledge else "")
        + "最近真实对话：\n" + ("\n".join(lines) if lines else "（会话刚开始）")
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]
