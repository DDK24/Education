"""任务服务：任务 CRUD、复制、进度读取，以及剧本快照的固化。"""
from __future__ import annotations

import copy
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from ..errors import ApiError
from ..models import LearnerProgress, Script, Task, now_str
from ..serializers import task_to_dict
from . import script_service


def get_task_row(db: Session, task_id: int) -> Task:
    task = db.get(Task, task_id)
    if not task:
        raise ApiError("任务不存在或已被删除", 404)
    return task


def completed_times(db: Session, task_id: int, user_id: int | None = None) -> int:
    if user_id is not None:
        row = db.get(LearnerProgress, (task_id, int(user_id)))
        return int(row.completed_times or 0) if row else 0
    total = db.scalar(select(func.coalesce(func.sum(LearnerProgress.completed_times), 0)).where(LearnerProgress.task_id == task_id))
    return int(total or 0)


def progress_of(db: Session, task: Task, user_id: int | None = None) -> dict[str, Any]:
    count = completed_times(db, task.id, user_id)
    return {
        "taskId": task.id,
        "completedTimes": count,
        "requiredTimes": task.required_times,
        "requirementStatus": "已通过" if count >= task.required_times else "待完成",
    }


def present(db: Session, task: Task, user_id: int | None = None) -> dict[str, Any]:
    return task_to_dict(task, completed_times(db, task.id, user_id))


def _snapshot(db: Session, script: Script) -> dict[str, Any]:
    """剧本快照：创建任务时固化，之后剧本再编辑不影响该任务与历史报告。"""
    return copy.deepcopy(script_service.to_dict(db, script))


def resolve_task_script(db: Session, task: Task) -> dict[str, Any]:
    """取任务绑定的剧本配置：优先使用最新剧本配置，剧本不存在时才回落到任务快照。"""
    script = db.get(Script, task.script_id)
    if script:
        return script_service.to_dict(db, script)
    if task.script_snapshot:
        return copy.deepcopy(task.script_snapshot)
    raise ApiError("任务绑定的剧本不存在或已被删除", 404)


def list_tasks(db: Session, keyword: str = "") -> list[dict[str, Any]]:
    kw = (keyword or "").strip()
    stmt = select(Task).order_by(Task.created_at.desc(), Task.id.desc())
    rows = db.scalars(stmt).all()
    return [present(db, t) for t in rows if not kw or kw in t.name]


def get_task(db: Session, task_id: int) -> dict[str, Any]:
    return present(db, get_task_row(db, task_id))


def _as_int(value: Any, default: int) -> int:
    try:
        n = int(value)
        return n if n else default
    except (TypeError, ValueError):
        return default


def create_task(db: Session, data: dict[str, Any]) -> dict[str, Any]:
    script_id = data.get("scriptId")
    if script_id in (None, ""):
        raise ApiError("请选择剧本")
    try:
        script_id = int(script_id)
    except (TypeError, ValueError) as exc:
        raise ApiError("剧本不存在或已被删除", 404) from exc
    script = script_service.get_script_row(db, script_id)
    snapshot = _snapshot(db, script)

    background = str(data.get("background") or "")
    default_role_id = data.get("defaultRoleId")
    if not default_role_id:
        role_ids = snapshot.get("roleIds") or []
        default_role_id = role_ids[0] if role_ids else 101

    now = now_str()
    task = Task(
        name=str(data.get("name") or "未命名任务")[:100],
        script_id=script.id,
        mode=data.get("mode") or "realtime",
        status="进行中",
        desc=background[:80] or f"{script.name}场景，开展对客营销训练",
        background=background,
        cover=data.get("cover") or "cover1",
        group_name=data.get("group") or "未分组",
        required_times=_as_int(data.get("requiredTimes"), 10),
        pass_score=_as_int(data.get("passScore"), 60),
        end_time=data.get("endTime") or "2099-12-30 23:59",
        practiced_count=0,
        node_hint=bool(data.get("nodeHint", True)),
        speech_hint=bool(data.get("speechHint", True)),
        allow_evaluation=bool(data.get("allowEvaluation", True)),
        auto_push=bool(data.get("autoPush", False)),
        scope_users=list(data.get("scopeUsers") or []),
        default_role_id=int(default_role_id),
        script_snapshot=snapshot,
        created_at=now,
        updated_at=now,
    )
    db.add(task)
    db.flush()
    db.commit()
    db.refresh(task)
    return present(db, task)


def update_task(db: Session, task_id: int, data: dict[str, Any]) -> dict[str, Any]:
    task = get_task_row(db, task_id)

    if data.get("name") is not None:
        task.name = str(data["name"])[:100]
    if data.get("scriptId") is not None:
        new_script_id = int(data["scriptId"])
        if new_script_id != task.script_id or not task.script_snapshot:
            new_script = script_service.get_script_row(db, new_script_id)
            task.script_id = new_script.id
            task.script_snapshot = _snapshot(db, new_script)
    if data.get("mode") is not None:
        task.mode = str(data["mode"])
    if data.get("status") is not None:
        task.status = str(data["status"])
    if data.get("desc") is not None:
        task.desc = str(data["desc"])
    if data.get("background") is not None:
        task.background = str(data["background"])
    if data.get("cover") is not None:
        task.cover = str(data["cover"])
    if data.get("group") is not None:
        task.group_name = str(data["group"])
    if data.get("requiredTimes") is not None:
        task.required_times = _as_int(data["requiredTimes"], 10)
    if data.get("passScore") is not None:
        task.pass_score = _as_int(data["passScore"], 60)
    if data.get("endTime") is not None:
        task.end_time = str(data["endTime"])
    if data.get("nodeHint") is not None:
        task.node_hint = bool(data["nodeHint"])
    if data.get("speechHint") is not None:
        task.speech_hint = bool(data["speechHint"])
    if data.get("allowEvaluation") is not None:
        task.allow_evaluation = bool(data["allowEvaluation"])
    if data.get("autoPush") is not None:
        task.auto_push = bool(data["autoPush"])
    if data.get("scopeUsers") is not None:
        task.scope_users = list(data["scopeUsers"])
    if data.get("defaultRoleId") is not None:
        task.default_role_id = int(data["defaultRoleId"])

    task.updated_at = now_str()
    db.commit()
    db.refresh(task)
    return present(db, task)


def delete_task(db: Session, task_id: int) -> dict[str, bool]:
    task = get_task_row(db, task_id)
    db.execute(delete(LearnerProgress).where(LearnerProgress.task_id == task_id))
    db.delete(task)
    db.commit()
    return {"ok": True}


def copy_task(db: Session, task_id: int) -> dict[str, Any]:
    src = get_task_row(db, task_id)
    now = now_str()
    copy_row = Task(
        name=f"{src.name}（副本）",
        script_id=src.script_id,
        mode=src.mode,
        status=src.status,
        desc=src.desc,
        background=src.background,
        cover=src.cover,
        group_name=src.group_name,
        required_times=src.required_times,
        pass_score=src.pass_score,
        end_time=src.end_time,
        practiced_count=0,
        node_hint=src.node_hint,
        speech_hint=src.speech_hint,
        allow_evaluation=src.allow_evaluation,
        auto_push=bool(getattr(src, "auto_push", False)),
        scope_users=copy.deepcopy(src.scope_users),
        default_role_id=src.default_role_id,
        script_snapshot=copy.deepcopy(src.script_snapshot),
        created_at=now,
        updated_at=now,
    )
    db.add(copy_row)
    db.flush()
    db.commit()
    db.refresh(copy_row)
    return present(db, copy_row)


TEACHER_ROLES = ("teacher", "admin")


def task_visible_to(task: Task, user: Any = None) -> bool:
    """学员范围校验：教学端可见全部；学员需命中 scopeUsers（本人 id 或所属机构分组），空范围视为全员可见。"""
    if user is None:
        return True
    if getattr(user, "role", "student") in TEACHER_ROLES:
        return True
    if bool(getattr(task, "auto_push", False)):
        return True
    scope = task.scope_users or []
    if not scope:
        return True
    uid = getattr(user, "id", None)
    group = getattr(user, "group_name", None) or "未分组"
    for item in scope:
        if not isinstance(item, dict):
            continue
        try:
            if item.get("id") is not None and int(item["id"]) == int(uid):
                return True
        except (TypeError, ValueError):
            pass
        if item.get("type") in ("机构", "团队", "分组"):
            target = str(item.get("name") or "").strip()
            dept = str(getattr(user, "department", "") or "")
            dept_team = dept.split("/")[-1].strip() if dept else ""
            if target and target in (group, dept_team, dept):
                return True
    return False


def list_tasks_for_user(db: Session, user: Any, keyword: str = "") -> list[dict[str, Any]]:
    rows = db.scalars(select(Task).order_by(Task.created_at.desc(), Task.id.desc())).all()
    is_teacher = bool(user and getattr(user, "role", "student") in TEACHER_ROLES)
    uid = None if is_teacher else (int(user.id) if user is not None else None)
    return [
        present(db, row, uid)
        for row in rows
        if (not keyword or keyword in row.name) and task_visible_to(row, user)
    ]


def move_tasks_batch(db: Session, ids: list[int], group: str) -> dict[str, Any]:
    from . import group_service

    return group_service.batch_move(db, "task", ids, group)
