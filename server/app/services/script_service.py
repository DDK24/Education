"""剧本服务：剧本 CRUD、复制、删除保护，以及角色绑定维护。"""
from __future__ import annotations

import copy
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from ..errors import ApiError
from ..models import Role, Script, ScriptRole, Task, now_str
from ..serializers import DEFAULT_ADVANCED, script_to_dict

DIM_NAMES = ["开场破冰", "促进成单", "异议处理", "传递价值", "了解需求"]


def default_scene(name: str) -> dict[str, Any]:
    return {
        "scene": f"{name}场景",
        "yourRole": "你扮演对练中的客户 / 对方角色，用户扮演业务人员；",
        "communication": "面对面",
        "task": "请在此补充本次对练的任务说明与客户目标。",
    }


def default_rubric(name: str) -> dict[str, Any]:
    return {
        "name": f"{name[:8]}能力雷达",
        "template": "理财产品营销",
        "overallPrompt": "作为一名产品营销人员，请评价在以上对话中的表现，包括整体表现、优秀表现和待提升项",
        "dims": [
            {
                "id": f"dim-{i + 1}",
                "name": dim,
                "initScore": 0,
                "maxScore": 100,
                "model": "叠加计分",
                "rules": [
                    {
                        "id": f"rule-{i + 1}",
                        "condition": "大模型自定义",
                        "prompt": f"请基于以下销售与客户的对话内容，评估销售在{dim}方面的表现，满分100分；\n对话内容：{{对话内容}}，",
                    }
                ],
            }
            for i, dim in enumerate(DIM_NAMES)
        ],
    }


def _role_ids(db: Session, script_id: int) -> list[int]:
    stmt = (
        select(ScriptRole.role_id)
        .where(ScriptRole.script_id == script_id)
        .order_by(ScriptRole.position, ScriptRole.role_id)
    )
    return list(db.scalars(stmt))


def _replace_roles(db: Session, script_id: int, role_ids: list[int]) -> None:
    db.execute(delete(ScriptRole).where(ScriptRole.script_id == script_id))
    for pos, rid in enumerate(role_ids):
        db.add(ScriptRole(script_id=script_id, role_id=int(rid), position=pos))


def to_dict(db: Session, script: Script) -> dict[str, Any]:
    return script_to_dict(script, _role_ids(db, script.id))


def get_script_row(db: Session, script_id: int) -> Script:
    script = db.get(Script, script_id)
    if not script:
        raise ApiError("剧本不存在或已被删除", 404)
    return script


def get_script(db: Session, script_id: int) -> dict[str, Any]:
    return to_dict(db, get_script_row(db, script_id))


def list_scripts(db: Session, keyword: str = "") -> list[dict[str, Any]]:
    kw = (keyword or "").strip()
    stmt = select(Script).order_by(Script.created_at.desc(), Script.id.desc())
    rows = db.scalars(stmt).all()
    return [to_dict(db, s) for s in rows if not kw or kw in s.name]


def create_script(db: Session, data: dict[str, Any]) -> dict[str, Any]:
    name = str(data.get("name") or "未命名剧本")[:100]
    now = now_str()
    script = Script(
        name=name,
        group_name=data.get("group") or "未分组",
        agent_category=data.get("agentCategory") or "通用",
        agent_key=data.get("agentKey") or "online_cs",
        agent_name=data.get("agentName") or "线上客服",
        scene=default_scene(name),
        knowledge_file=None,
        script_tags=[],
        customer_tags=[],
        framework={"theme": "", "fileName": "", "nodes": []},
        rubric=default_rubric(name),
        advanced=copy.deepcopy(DEFAULT_ADVANCED),
        creator="test",
        created_at=now,
        updated_at=now,
    )
    db.add(script)
    db.commit()
    db.refresh(script)
    return to_dict(db, script)


def update_script(db: Session, script_id: int, data: dict[str, Any]) -> dict[str, Any]:
    script = get_script_row(db, script_id)

    if data.get("name") is not None:
        script.name = str(data["name"])[:100]
    if data.get("group") is not None:
        script.group_name = str(data["group"])
    if data.get("agentCategory") is not None:
        script.agent_category = str(data["agentCategory"])
    if data.get("agentKey") is not None:
        script.agent_key = str(data["agentKey"])
    if data.get("agentName"):
        script.agent_name = str(data["agentName"])
    elif data.get("agentType") and " / " in str(data["agentType"]):
        category, agent_name = str(data["agentType"]).split(" / ", 1)
        if data.get("agentCategory") is None:
            script.agent_category = category
        script.agent_name = agent_name

    if isinstance(data.get("scene"), dict):
        script.scene = copy.deepcopy(data["scene"])
    if "knowledgeFile" in data:
        script.knowledge_file = copy.deepcopy(data["knowledgeFile"])
    if data.get("scriptTags") is not None:
        script.script_tags = list(data["scriptTags"])
    if data.get("customerTags") is not None:
        script.customer_tags = list(data["customerTags"])
    if isinstance(data.get("framework"), dict):
        script.framework = copy.deepcopy(data["framework"])
    if isinstance(data.get("rubric"), dict):
        script.rubric = copy.deepcopy(data["rubric"])
    if isinstance(data.get("advanced"), dict):
        merged = dict(DEFAULT_ADVANCED)
        merged.update(script.advanced or {})
        merged.update(data["advanced"])
        strategy = str(merged.get("followupStrategy") or "moderate")
        if strategy not in ("moderate", "active", "conservative"):
            strategy = "moderate"
        try:
            max_duration = int(merged.get("maxDurationMin") or 0)
        except (TypeError, ValueError):
            max_duration = 30
        merged["followupStrategy"] = strategy
        merged["roleMemory"] = bool(merged.get("roleMemory", True))
        merged["maxDurationMin"] = max(0, min(240, max_duration))
        speech_rate = str(merged.get("speechRate") or "normal")
        if speech_rate not in ("slow", "normal", "fast"):
            speech_rate = "normal"
        merged["speechRate"] = speech_rate
        merged["allowInterrupt"] = bool(merged.get("allowInterrupt", True))
        merged["autoEvaluate"] = bool(merged.get("autoEvaluate", True))
        merged["keepRecording"] = bool(merged.get("keepRecording", True))
        merged["autoFollowup"] = bool(merged.get("autoFollowup", False))
        script.advanced = merged
    if data.get("roleIds") is not None:
        _replace_roles(db, script.id, [int(x) for x in data["roleIds"]])

    script.updated_at = now_str()
    db.commit()
    db.refresh(script)
    return to_dict(db, script)


def delete_script(db: Session, script_id: int) -> dict[str, bool]:
    script = get_script_row(db, script_id)
    in_use = db.scalar(
        select(Task.id).where(Task.script_id == script_id, Task.status == "进行中").limit(1)
    )
    if in_use:
        raise ApiError("该剧本已被进行中的任务引用，暂不可删除")
    db.execute(delete(ScriptRole).where(ScriptRole.script_id == script_id))
    db.delete(script)
    db.commit()
    return {"ok": True}


def copy_script(db: Session, script_id: int) -> dict[str, Any]:
    src = get_script_row(db, script_id)
    role_ids = _role_ids(db, script_id)
    now = now_str()
    copy_row = Script(
        name=f"{src.name}（副本）",
        group_name=src.group_name,
        agent_category=src.agent_category,
        agent_key=src.agent_key,
        agent_name=src.agent_name,
        scene=copy.deepcopy(src.scene),
        knowledge_file=copy.deepcopy(src.knowledge_file),
        script_tags=copy.deepcopy(src.script_tags),
        customer_tags=copy.deepcopy(src.customer_tags),
        framework=copy.deepcopy(src.framework),
        rubric=copy.deepcopy(src.rubric),
        advanced=copy.deepcopy(src.advanced or DEFAULT_ADVANCED),
        creator=src.creator,
        created_at=now,
        updated_at=now,
    )
    db.add(copy_row)
    db.flush()
    _replace_roles(db, copy_row.id, role_ids)
    db.commit()
    db.refresh(copy_row)
    return to_dict(db, copy_row)


def update_rubric(db: Session, script_id: int, rubric: dict[str, Any]) -> dict[str, Any]:
    script = get_script_row(db, script_id)
    script.rubric = copy.deepcopy(rubric)
    script.updated_at = now_str()
    db.commit()
    db.refresh(script)
    return copy.deepcopy(script.rubric)


def role_ids_for(db: Session, script_id: int) -> list[int]:
    return _role_ids(db, script_id)


def roles_for_script(db: Session, script_id: int) -> list[Role]:
    ids = _role_ids(db, script_id)
    roles = {r.id: r for r in db.scalars(select(Role).where(Role.id.in_(ids))).all()} if ids else {}
    return [roles[i] for i in ids if i in roles]


def move_scripts_batch(db: Session, ids: list[int], group: str) -> dict[str, Any]:
    from . import group_service

    return group_service.batch_move(db, "script", ids, group)
