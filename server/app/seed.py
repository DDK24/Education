"""种子数据：与前端 Mock 层（web/src/api/mock/db.ts）保持同一套演示数据。

用法（在 server 目录下）：
    python -m app.seed            # 空库时写入种子数据
    python -m app.seed --reset    # 清空全部业务数据并重新写入
"""
from __future__ import annotations

import argparse
import copy
from typing import Any

from sqlalchemy import delete, func, select, text
from sqlalchemy.orm import Session

from .database import Base, SessionLocal, engine, ensure_light_migrations
from .models import (
    AiCallLog,
    Course,
    DialogTurn,
    Evaluation,
    Group,
    KnowledgeAsset,
    SopScript,
    SopSession,
    LearnerProgress,
    PracticeSession,
    PushCampaign,
    Role,
    Script,
    ScriptRole,
    SessionFeedback,
    Task,
    User,
    now_str,
)
from .security import DEFAULT_PASSWORD, hash_password
from .serializers import script_to_dict

DIM_NAMES = ["开场破冰", "促进成单", "异议处理", "传递价值", "了解需求"]

DEFAULT_SCRIPT_TAGS = ["4:3:2:1配置比例", "低波稳健", "储蓄型保险", "现金管理类理财", "多元化投资策略"]
DEFAULT_CUSTOMER_TAGS = ["风险敏感型", "收益敏感型", "流动性敏感型", "中长期财务规划需求", "中高购买力"]

# 演示账号与初始口令（登录页可一键填入）：admin 为教学端，其余为学员
SCOPE_USERS: list[dict[str, Any]] = [
    {"id": 1, "name": "未分组", "username": None, "type": "机构", "role": "org", "group": "未分组", "joinedAt": "2025-08-27 09:43:12"},
    {"id": 2, "name": "培训", "username": None, "type": "机构", "role": "org", "group": "培训", "joinedAt": "2025-08-27 09:43:12"},
    {"id": 3, "name": "admin [admin]", "username": "admin", "type": "学员", "role": "teacher", "group": "未分组", "joinedAt": "2025-10-11 17:50:02"},
    {"id": 4, "name": "test [test]", "username": "test", "type": "学员", "role": "student", "group": "培训", "joinedAt": "2025-10-12 09:12:30"},
    {"id": 5, "name": "张小明 [zhangxm]", "username": "zhangxm", "type": "学员", "role": "student", "group": "培训", "joinedAt": "2025-10-18 14:22:08"},
    {"id": 6, "name": "李芳 [lifang]", "username": "lifang", "type": "学员", "role": "student", "group": "未分组", "joinedAt": "2025-10-21 16:40:51"},
]

DEFAULT_ADVANCED: dict[str, Any] = {
    "followupStrategy": "moderate",  # moderate 适度 / active 积极 / conservative 保守
    "roleMemory": True,
    "maxDurationMin": 30,
    "speechRate": "normal",  # slow 偏慢 / normal 标准 / fast 偏快
    "allowInterrupt": True,
    "autoEvaluate": True,
    "keepRecording": True,
    "autoFollowup": False,
}


def _make_dims() -> list[dict[str, Any]]:
    return [
        {
            "id": f"dim-{i + 1}",
            "name": name,
            "initScore": 0,
            "maxScore": 100,
            "model": "叠加计分",
            "rules": [
                {
                    "id": f"rule-{i + 1}",
                    "condition": "大模型自定义",
                    "prompt": f"门店或展厅营销场景，请基于以下销售与客户的对话内容，请评估销售{name}时得多少分？满分100分；\n对话内容：{{对话内容}}，",
                }
            ],
        }
        for i, name in enumerate(DIM_NAMES)
    ]


def _make_rubric(name: str, role_word: str) -> dict[str, Any]:
    return {
        "name": name,
        "template": "理财产品营销",
        "overallPrompt": f"作为一名{role_word}人员，请评价在以上对话中的表现，包括整体表现、优秀表现和待提升项",
        "dims": _make_dims(),
    }


def _node(seq: int, title: str, desc: str, indicator: str) -> dict[str, Any]:
    return {"id": f"n-{seq}", "seq": seq, "title": title, "desc": desc, "indicator": indicator}


def _seed_roles() -> list[Role]:
    return [
        Role(
            id=101,
            name="赵女士",
            gender="女",
            group_name="未分组",
            avatar="zhao",
            voice="知蓝_多情感",
            description="25岁，白领，乐观开朗，未婚未育",
            tags=["乐观开朗", "未婚未育"],
            custom_fields=[],
            builtin=True,
        ),
        Role(
            id=102,
            name="刘先生",
            gender="男",
            group_name="未分组",
            avatar="liu",
            voice="小刚",
            description="32岁，私营业主，理性谨慎，已婚",
            tags=["理性谨慎", "已婚"],
            custom_fields=[],
            builtin=True,
        ),
    ]


def _seed_scripts() -> list[tuple[Script, list[int]]]:
    finance_nodes = [
        _node(
            1,
            "开场问候与自我介绍",
            "客户接听电话后说：“你好，我想了解一下咱们的理财产品，你这有什么推荐的吗？”",
            "销售人员能够礼貌开场、自我介绍并说明回访来意。",
        ),
        _node(
            2,
            "了解资金规划",
            "客户表示：“我手头有一笔闲钱，想先了解一下资金怎么规划比较合适。”",
            "销售人员能够通过提问了解客户的资金规模、使用期限与流动性需求。",
        ),
        _node(
            3,
            "介绍理财产品类型",
            "客户询问：“你们这都有哪些类型的理财产品？稳健一点的和收益高一点的有什么区别？”",
            "销售人员清晰介绍产品类型，并结合客户需求初步匹配。",
        ),
        _node(
            4,
            "说明风险与期限",
            "客户表达对风险的关注：“这些产品的风险等级是怎么划分的？期限是多久？”",
            "销售人员准确说明风险等级与产品期限，并完成风险承受能力评估。",
        ),
        _node(
            5,
            "回应收益与保本疑问",
            "客户追问：“收益大概能到多少？比银行定期高吗？保本吗？”",
            "销售人员合规说明收益与风险，不承诺保本保收益。",
        ),
        _node(
            6,
            "约定下一步沟通",
            "客户表示：“好的，我再考虑一下，后续怎么联系你？”",
            "销售人员约定下一步沟通时间与方式，并做好客户跟进记录。",
        ),
    ]
    insurance_nodes = [
        _node(
            1,
            "了解保险需求",
            "客户主动询问：“你好，我想了解一下你们的保险产品，有什么推荐的吗？”",
            "销售人员能够主动了解客户的保障需求与家庭情况。",
        ),
        _node(
            2,
            "险种区别说明",
            "客户追问：“医疗险和重疾险有什么区别？我这种情况更适合哪一种？”",
            "销售人员能用通俗语言说明不同险种的作用与差异。",
        ),
        _node(
            3,
            "保额与保费沟通",
            "客户询问：“保额买多少比较合适？保费大概要多少？”",
            "销售人员能结合客户收入与预算给出合理的保额与保费建议。",
        ),
        _node(
            4,
            "投保规则说明",
            "客户询问：“买的时候有什么需要特别注意的吗？比如健康告知或者等待期。”",
            "销售人员准确说明健康告知、等待期、免赔额等关键规则。",
        ),
        _node(
            5,
            "促成成交",
            "客户询问：“起保金额和缴费方式是怎么样的？”",
            "销售人员说明缴费方式并推动下一步，尊重客户决策节奏。",
        ),
    ]

    finance = Script(
        id=2671,
        name="金融理财产品营销",
        group_name="未分组",
        agent_category="通用",
        agent_key="online_cs",
        agent_name="线上客服",
        scene={
            "scene": "理财经理电话回访场景，大模型扮演有理财需求的客户，学员扮演理财客户经理。",
            "yourRole": "你扮演对金融理财产品感兴趣的客户，用户扮演金融理财产品销售；",
            "communication": "面对面",
            "task": "你作为客户，想了解金融理财产品，你向销售询问理财产品种类，确认理财产品的风险等级，你向销售人员询问收益波动的理解和流动性需求匹配的产品，你询问产品的起购金额，最后你根据体验情况，决定是否购买产品。",
        },
        knowledge_file={"name": "理财产品手册.docx", "status": "已完成"},
        script_tags=copy.deepcopy(DEFAULT_SCRIPT_TAGS),
        customer_tags=copy.deepcopy(DEFAULT_CUSTOMER_TAGS),
        framework={
            "theme": "理财经理回访场景：开场破冰 → 了解资金规划 → 介绍理财产品类型 → 说明风险与期限 → 回应收益与保本疑问 → 约定下一步沟通",
            "fileName": "理财产品手册.docx",
            "nodes": finance_nodes,
        },
        rubric=_make_rubric("理财产品营销", "产品营销"),
        advanced=copy.deepcopy(DEFAULT_ADVANCED),
        creator="test",
        created_at="2025-11-19 10:10:02",
        updated_at="2025-11-19 10:10:02",
    )
    insurance = Script(
        id=2672,
        name="金融保险客服",
        group_name="未分组",
        agent_category="通用",
        agent_key="online_cs",
        agent_name="线上客服",
        scene={
            "scene": "金融保险客服场景",
            "yourRole": "你扮演对保险产品有需求的客户，用户扮演金融保险客服人员；",
            "communication": "电话",
            "task": "你作为客户，想了解保险产品的保障范围、保额与保费、健康告知和缴费方式，你根据客服的讲解和自身预算，最后决定是否进一步了解或投保。",
        },
        knowledge_file={"name": "保险产品话术.xlsx", "status": "已完成"},
        script_tags=["储蓄型保险", "低波稳健", "中长期财务规划需求"],
        customer_tags=["风险敏感型", "中高购买力", "中长期财务规划需求"],
        framework={
            "theme": "金融保险客服场景，客户向客服咨询保险产品，客服需要了解客户保障需求并推荐合适险种，说明关键条款，最终推动客户进一步了解或投保。",
            "fileName": "保险产品话术.xlsx",
            "nodes": insurance_nodes,
        },
        rubric=_make_rubric("保险客服能力", "保险营销"),
        advanced=copy.deepcopy(DEFAULT_ADVANCED),
        creator="test",
        created_at="2025-09-12 10:18:36",
        updated_at="2025-09-12 10:18:36",
    )
    return [(finance, [101, 102]), (insurance, [102, 101])]


def _seed_tasks(script_objs: dict[int, tuple[Script, list[int]]]) -> list[Task]:
    # 学员范围显式包含演示学员（test / 周天 / 林可 / 陈小满 / 张一鸣），确保学员端可见任务
    scope_users = [
        {"id": 4, "name": "test", "type": "学员", "joinedAt": "2025-10-12 09:12:30"},
        {"id": 5, "name": "周天", "type": "学员", "joinedAt": "2025-10-18 14:22:08"},
        {"id": 6, "name": "林可", "type": "学员", "joinedAt": "2025-10-21 16:40:51"},
        {"id": 7, "name": "陈小满", "type": "学员", "joinedAt": "2025-08-27 09:43:12"},
        {"id": 8, "name": "张一鸣", "type": "学员", "joinedAt": "2025-08-27 09:43:12"},
    ]

    def snapshot(script_id: int) -> dict[str, Any]:
        script, role_ids = script_objs[script_id]
        return script_to_dict(script, role_ids)

    return [
        Task(
            id=9001,
            name="金融理财产品营销",
            script_id=2671,
            mode="realtime",
            status="进行中",
            desc="金融理财产品营销场景，针对特定产品，开展对客营销，大模型扮演有潜力的理财需求的客户，学员扮演金融理财产品的销售人员；",
            background="金融理财产品营销场景，针对特定产品，开展对客营销，大模型扮演有潜力的理财需求的客户，学员扮演金融理财产品的销售人员；",
            cover="cover1",
            group_name="未分组",
            required_times=10,
            pass_score=60,
            end_time="2099-12-30 23:59",
            practiced_count=46,
            node_hint=True,
            speech_hint=True,
            allow_evaluation=True,
            scope_users=copy.deepcopy(scope_users),
            default_role_id=101,
            script_snapshot=snapshot(2671),
            created_at="2025-11-19 10:20:00",
            updated_at="2025-11-19 10:20:00",
        ),
        Task(
            id=9002,
            name="金融保险客服",
            script_id=2672,
            mode="realtime",
            status="进行中",
            desc="针对特定产品，开展对客营销，大模型扮演有投保潜力的客户，学员扮演金融保险客服人员；",
            background="金融保险客服场景，针对特定保险产品开展对客服务，大模型扮演有投保需求的客户，学员扮演金融保险客服人员；",
            cover="cover2",
            group_name="未分组",
            required_times=10,
            pass_score=60,
            end_time="2099-12-30 23:59",
            practiced_count=46,
            node_hint=True,
            speech_hint=False,
            allow_evaluation=True,
            scope_users=copy.deepcopy(scope_users),
            default_role_id=102,
            script_snapshot=snapshot(2672),
            created_at="2025-09-12 10:30:00",
            updated_at="2025-09-12 10:30:00",
        ),
    ]


def _seed_courses() -> list[Course]:
    return [
        Course(
            id=1,
            title="D7DMH-前脸",
            category="汽车行情",
            course_type="视频",
            chapter_count=1,
            file_format="视频",
            audience="所有人",
            status="已发布",
            description="围绕 D7 DMH 前脸设计讲解车型卖点与客户沟通要点。",
            content="1. 前脸造型：封闭式格栅 + 分体式大灯，强调科技感与辨识度；\n2. 卖点提炼：低风阻造型、贯穿式灯带、品牌标识；\n3. 对客话术：先讲视觉感受，再落到风阻与续航表现。",
            learners=0,
            creator="admin",
            created_at="2026-11-20 10:12:00",
            updated_at="2026-11-20 10:12:00",
        ),
        Course(
            id=2,
            title="D7DMH-驱动",
            category="汽车行情",
            course_type="视频",
            chapter_count=1,
            file_format="视频",
            audience="所有人",
            status="草稿",
            description="D7 DMH 混动驱动系统结构与优势讲解（待发布）。",
            content="1. 混动系统构成；\n2. 纯电 / 混动模式切换逻辑；\n3. 客户常见问题：油耗、保养、电池质保。",
            learners=0,
            creator="admin",
            created_at="2026-11-21 14:30:00",
            updated_at="2026-11-21 14:30:00",
        ),
        Course(
            id=3,
            title="汽车术语合集",
            category="汽车行情",
            course_type="文档",
            chapter_count=1,
            file_format="文档",
            audience="所有人",
            status="已发布",
            description="汽车销售常用术语速查：轴距、扭矩、馈电油耗、L2 辅助驾驶等。",
            content="轴距：前后车轮中心之间的距离，影响车内空间；\n扭矩：发动机或电机输出的旋转力矩，影响加速感受；\n馈电油耗：混动车型电池电量低时的油耗表现；\nL2 辅助驾驶：具备自适应巡航与车道保持等组合辅助功能。",
            learners=1,
            creator="admin",
            created_at="2026-11-22 09:05:00",
            updated_at="2026-11-22 09:05:00",
        ),
        Course(
            id=4,
            title="保险基础知识入门",
            category="保险",
            course_type="文档",
            chapter_count=1,
            file_format="文档",
            audience="所有人",
            status="已发布",
            description="保险期间、保险金额、投保人、如实告知等基础概念，配合 SOP 对练学习。",
            content="保险期间：保险合同约定的有效保障期间；\n保险金额：保险公司承担赔付或给付责任的最高限额；\n投保人：与保险公司订立合同并支付保险费的人；\n如实告知：投保时需如实说明健康状况与既往病史。",
            learners=2,
            creator="admin",
            created_at="2026-11-23 11:20:00",
            updated_at="2026-11-23 11:20:00",
        ),
    ]


def _seed_assets() -> list[KnowledgeAsset]:
    return [
        KnowledgeAsset(
            kind="material", title="理财产品一页通", category="金融", file_format="文档",
            content="稳健型理财：R2 风险等级，起购 1 万元，期限 90 天 / 180 天；\n收益型理财：R3 风险等级，净值波动，适合有一定风险承受能力的客户；\n购买前必须完成风险测评与风险揭示书签署。",
            options=[], answer="", tags=["理财", "话术资料"], created_at="2026-11-19 10:00:00",
        ),
        KnowledgeAsset(
            kind="material", title="异议处理话术卡（价格贵 / 收益低 / 风险高）", category="通用", file_format="话术卡",
            content="客户说贵：先认同，再拆解单位成本与权益，强调适配性而非单纯价格；\n客户说收益低：对比同类稳健产品，强调风险与收益匹配；\n客户说风险高：回到风险等级与适当性匹配，充分揭示风险，不承诺收益。",
            options=[], answer="", tags=["异议处理", "话术"], created_at="2026-11-19 10:05:00",
        ),
        KnowledgeAsset(
            kind="material", title="理赔流程说明视频脚本", category="保险", file_format="视频",
            content="开场：说明理赔报案方式；\n主体：门诊 / 住院资料清单 → 提交 → 审核 → 打款；\n结尾：提醒客户如实告知与等待期，避免理赔纠纷。",
            options=[], answer="", tags=["理赔", "视频脚本"], created_at="2026-11-19 10:10:00",
        ),
        KnowledgeAsset(
            kind="question", title="保险期间是指什么？", category="保险基础",
            content="保险期间是指（ ）。",
            options=["保险合同约定的有效保障期间", "投保人缴纳保费的期间", "保险公司营业时间", "保险金额的有效额度"],
            answer="A. 保险合同约定的有效保障期间", tags=["单选"], created_at="2026-11-19 10:20:00",
        ),
        KnowledgeAsset(
            kind="question", title="保险金额就是保险公司赔付的最高限额。", category="保险基础",
            content="判断：保险金额就是发生保险事故时保险公司赔付或给付的最高限额。",
            options=["正确", "错误"], answer="正确", tags=["判断"], created_at="2026-11-19 10:21:00",
        ),
        KnowledgeAsset(
            kind="question", title="投保人是指什么？", category="保险基础",
            content="投保人是指（ ）。",
            options=["被保险人本人以外的人", "与保险公司订立合同并支付保险费的人", "保险受益人", "保险代理人"],
            answer="B. 与保险公司订立合同并支付保险费的人", tags=["单选"], created_at="2026-11-19 10:22:00",
        ),
        KnowledgeAsset(
            kind="case", title="理财客户风险测评异议案例", category="金融",
            content="客户为 55 岁退休教师，风险测评结果为稳健型，坚持询问“有没有保本保收益的产品”。学员应先说明不承诺收益，再基于风险等级推荐 R2 稳健型产品，并完成适当性匹配与风险揭示。",
            options=[], answer="", tags=["理财", "合规"], created_at="2026-11-19 10:30:00",
        ),
        KnowledgeAsset(
            kind="case", title="新能源车险续保沟通案例", category="汽车",
            content="客户新能源车首年出险一次，担心次年保费上涨。学员应先共情，再解释保费浮动规则，并结合实际用车场景说明三者险与车损险的保障差异，尊重客户决策。",
            options=[], answer="", tags=["车险", "续保"], created_at="2026-11-19 10:32:00",
        ),
    ]


def _sop_node(nid: str, title: str, prompt: str, model: str, keywords: list[str], score: int, *, ntype: str = "question",
          max_attempts: int = 2, branches: list[dict] | None = None, next_id: str | None = None, hint: str = "") -> dict:
    return {
        "id": nid, "type": ntype, "title": title, "prompt": prompt, "modelAnswer": model,
        "keywords": keywords, "score": 0 if ntype == "jump" else score, "maxAttempts": max_attempts,
        "branches": branches or [], "nextId": next_id, "hint": hint,
    }


def _seed_sops() -> list[SopScript]:
    subsidy_nodes = [
        _sop_node("n1", "确认补贴资格", "客户：我想申请新能源汽车购车补贴，需要满足什么条件？",
              "需要在政策执行期内购买新能源汽车，并在2022年7月到2023年1月期间完成申报，同时车辆要符合补贴车型目录。",
              ["政策执行期", "2022年7月", "2023年1月", "申报", "新能源汽车"], 20, next_id="n2", hint="先讲期限，再讲申报时间窗口"),
        _sop_node("n2", "判断是否异地购车", "", "", [], 0, ntype="jump",
              branches=[{"keywords": ["异地", "外地", "外省"], "targetId": "n3"}], next_id="n4"),
        _sop_node("n3", "异地购车材料说明", "客户：我是在外地买的车，能申请吗？",
              "异地购车可以申请，但需要提供购车发票、行驶证、身份证和本地居住证明等材料到窗口办理。",
              ["发票", "行驶证", "身份证", "居住证明"], 15, next_id="n4"),
        _sop_node("n4", "补贴额度计算", "客户：补贴金额怎么算？",
              "购车价格在30万元以内的补贴8000元，20万元以内的补贴6000元。",
              ["30万元", "8000元", "20万元", "6000元"], 20, next_id="n5", hint="按价格区间对应补贴金额"),
        _sop_node("n5", "申报流程与到账时间", "客户：材料准备好了要到哪里提交？多久能到账？",
              "到政务服务窗口或线上平台提交申请，审核通过后15个工作日内补贴打入银行卡。",
              ["政务", "线上", "15个工作日", "银行卡"], 15, next_id="n6"),
        _sop_node("n6", "重复享受说明", "客户：我名下已经有一辆新能源车，还能再领补贴吗？",
              "同一申请人名下只能享受一次新能源汽车购置补贴，已享受过的不能重复申请。",
              ["同一申请人", "只能享受一次", "不能重复"], 15, next_id=None),
    ]
    insurance_nodes = [
        _sop_node("n1", "保险期间", "客户：什么是保险期间？",
              "保险期间就是购买保险后，在保险合同约定的承保范围之内的有效保障时间。",
              ["保险合同", "承保", "有效", "期限"], 10, next_id="n2"),
        _sop_node("n2", "保险金额", "客户：什么是保险金额？",
              "保险金额就是被保险人投保的金额，也是发生保险事故时保险公司赔付的最高限额。",
              ["投保", "金额", "赔付", "最高限额"], 10, next_id="n3"),
        _sop_node("n3", "投保人", "客户：什么是投保人？",
              "投保人就是与保险公司订立保险合同并按约定支付保险费的人。",
              ["订立", "合同", "支付", "保险费"], 10, next_id="n4"),
        _sop_node("n4", "保单效力中止", "客户：如果保险合同效力中止了怎么办？",
              "保单效力中止后，投保人可以在两年内申请复效，补交保费后合同恢复效力。",
              ["两年", "复效", "补交"], 15, max_attempts=2, next_id="n5"),
        _sop_node("n5", "如实告知", "客户：买保险的时候需要注意什么？",
              "投保时要如实告知健康状况和既往病史，避免影响后续理赔。",
              ["如实告知", "健康", "既往病史"], 15, next_id=None),
    ]
    renew_nodes = [
        _sop_node("n1", "开场说明来意", "客户：喂，哪位？",
              "您好，我是保险公司客户经理，想和您确认一下车险续保的事宜，请问现在方便吗？",
              ["续保", "方便", "确认"], 10, next_id="n2"),
        _sop_node("n2", "说明续保方案", "客户：续保和去年有什么不一样？",
              "今年续保方案包含交强险、三者险和车损险，三者险保额建议根据用车场景调整到200万。",
              ["交强险", "三者险", "车损险"], 15, next_id=None),
    ]
    return [
        SopScript(
            id=1, name="新能源汽车补贴政策咨询", scene="政务 / 汽车",
            description="政策补贴资格、额度计算与申报流程的 SOP 标准话术，含异地购车分支跳转。",
            status="启用", config={"passScore": 60, "intro": "请按照标准流程解答客户关于新能源汽车补贴政策的问题。"},
            nodes=subsidy_nodes, creator="admin",
            created_at="2026-11-24 09:00:00", updated_at="2026-11-24 09:00:00",
        ),
        SopScript(
            id=2, name="保险基础知识问答", scene="保险客服",
            description="保险期间、保险金额、投保人、效力中止与如实告知的基础问答 SOP。",
            status="启用", config={"passScore": 60, "intro": "保险基本知识考试：按流程提示逐题作答，系统实时评分。"},
            nodes=insurance_nodes, creator="admin",
            created_at="2026-11-24 09:30:00", updated_at="2026-11-24 09:30:00",
        ),
        SopScript(
            id=3, name="车险续保回访（草稿）", scene="保险客服",
            description="车险续保回访话术草稿，可在 SOP 编辑器中继续完善。",
            status="草稿", config={"passScore": 60, "intro": ""},
            nodes=renew_nodes, creator="admin",
            created_at="2026-11-24 10:00:00", updated_at="2026-11-24 10:00:00",
        ),
    ]


def _seed_pushes() -> list[PushCampaign]:
    """A13 智能运营样张：3 条学习推送（2 进行中 / 1 已结束，累计触达 106、打开 77 → 73%）。"""
    return [
        PushCampaign(
            id=1,
            title="12月理财新品冲刺 · 每日一练",
            schedule="每日 09:00",
            target_org="金融事业部",
            target_team="理财团队",
            channels=["站内", "企微"],
            reach_count=42,
            open_count=31,
            status="进行中",
            content="每日一练：金融理财产品营销场景，重点练习风险等级确认与适当性匹配。",
            task_id=9001,
            created_at="2026-12-22 09:00:00",
            updated_at="2026-12-22 09:00:00",
        ),
        PushCampaign(
            id=2,
            title="保险客服合规话术强化周",
            schedule="12-22 至 12-28",
            target_org="金融事业部",
            target_team="保险团队",
            channels=["站内"],
            reach_count=38,
            open_count=24,
            status="进行中",
            content="保险客服话术强化：如实告知、等待期与免赔额说明，避免承诺收益。",
            task_id=9002,
            created_at="2026-12-22 09:00:00",
            updated_at="2026-12-22 09:00:00",
        ),
        PushCampaign(
            id=3,
            title="新人 30 天通关计划 · 第 2 阶段",
            schedule="12-15 起",
            target_org="零售业务部",
            target_team="门店团队",
            channels=["企微"],
            reach_count=26,
            open_count=22,
            status="已结束",
            content="新人通关计划第 2 阶段：完成门店基础对练任务并达标。",
            task_id=9001,
            created_at="2026-12-15 09:00:00",
            updated_at="2026-12-22 09:00:00",
        ),
    ]


def seed_all(db: Session) -> None:
    """写入完整演示数据（不提交事务，由调用方 commit）。"""
    for u in SCOPE_USERS:
        db.add(
            User(
                id=u["id"],
                name=u["name"],
                username=u["username"],
                type=u["type"],
                joined_at=u["joinedAt"],
                password_hash=hash_password(DEFAULT_PASSWORD) if u.get("username") else "",
                role=u.get("role", "student"),
                group_name=u.get("group", "未分组"),
            )
        )
    for kind in ("script", "task"):
        db.add(Group(kind=kind, name="未分组", created_at=now_str()))
    for course in _seed_courses():
        db.add(course)
    for asset in _seed_assets():
        db.add(asset)
    for sop in _seed_sops():
        db.add(sop)
    for push in _seed_pushes():
        db.add(push)

    for role in _seed_roles():
        db.add(role)
    db.flush()

    script_objs: dict[int, tuple[Script, list[int]]] = {}
    for script, role_ids in _seed_scripts():
        db.add(script)
        db.flush()
        for pos, rid in enumerate(role_ids):
            db.add(ScriptRole(script_id=script.id, role_id=rid, position=pos))
        script_objs[script.id] = (script, role_ids)

    for task in _seed_tasks(script_objs):
        db.add(task)
    for task_id, count in [(9001, 39), (9002, 7)]:
        db.add(LearnerProgress(task_id=task_id, completed_times=count, updated_at="2025-11-19 10:20:00"))


def ensure_seed(db: Session) -> bool:
    """空库时写入种子数据；已有数据则跳过。"""
    count = db.scalar(select(func.count()).select_from(Script)) or 0
    if count > 0:
        return False
    seed_all(db)
    db.commit()
    return True


def ensure_push_seed(db: Session) -> bool:
    """老库升级：学习推送表为空时补齐样张推送记录。"""
    count = db.scalar(select(func.count()).select_from(PushCampaign)) or 0
    if count > 0:
        return False
    for push in _seed_pushes():
        db.add(push)
    db.commit()
    return True


def reset_and_seed(db: Session) -> None:
    """清空全部业务表并重新写入种子数据。"""
    for table in reversed(Base.metadata.sorted_tables):
        db.execute(delete(table))
    if engine.dialect.name == "sqlite":
        try:
            db.execute(text("DELETE FROM sqlite_sequence"))
        except Exception:  # noqa: BLE001 - 表尚未自增过时 sqlite_sequence 可能不存在
            pass
    seed_all(db)
    db.commit()


def main() -> None:
    parser = argparse.ArgumentParser(description="智能陪练系统 Demo 后端：初始化 / 重置演示数据")
    parser.add_argument("--reset", action="store_true", help="清空全部业务数据并重新写入种子数据")
    args = parser.parse_args()

    Base.metadata.create_all(engine)
    ensure_light_migrations()
    with SessionLocal() as db:
        if args.reset:
            reset_and_seed(db)
            print("[seed] 已重置演示数据：2 个剧本、2 个任务、2 个角色、6 个范围用户、4 门公开课、8 条知识资产、3 个 SOP 剧本")
        elif ensure_seed(db):
            print("[seed] 已写入种子数据：2 个剧本、2 个任务、2 个角色、6 个范围用户、4 门公开课、8 条知识资产、3 个 SOP 剧本")
        else:
            print("[seed] 数据已存在，跳过（如需重置请加 --reset）")


if __name__ == "__main__":
    main()
