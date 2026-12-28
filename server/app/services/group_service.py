"""分组服务：剧本 / 任务分组的新建、重命名、删除与批量移动。"""
from __future__ import annotations

from typing import Any

from sqlalchemy import delete, distinct, select
from sqlalchemy.orm import Session

from ..errors import ApiError
from ..models import Group, Script, Task, now_str

KINDS = ("script", "task")
DEFAULT_GROUP = "未分组"
MODEL_BY_KIND = {"script": Script, "task": Task}


def _check_kind(kind: str) -> str:
    if kind not in KINDS:
        raise ApiError("分组类型仅支持 script / task")
    return kind


def _clean_name(name: str, label: str = "分组名称") -> str:
    value = (name or "").strip()
    if not value:
        raise ApiError(f"请输入{label}")
    if len(value) > 30:
        raise ApiError(f"{label}不能超过 30 个字")
    return value


def _names_and_counts(db: Session, kind: str) -> list[dict[str, Any]]:
    model = MODEL_BY_KIND[kind]
    rows = db.execute(select(model.group_name, func_count()).group_by(model.group_name)).all()
    counts = {str(name or DEFAULT_GROUP): int(cnt or 0) for name, cnt in rows}
    stored = db.scalars(select(Group.name).where(Group.kind == kind).order_by(Group.id)).all()
    names: list[str] = []
    for n in [DEFAULT_GROUP, *stored, *counts.keys()]:
        if n not in names:
            names.append(n)
    ordered = [DEFAULT_GROUP] + [n for n in names if n != DEFAULT_GROUP]
    return [{"name": n, "count": counts.get(n, 0)} for n in ordered]


def func_count():
    from sqlalchemy import func

    return func.count()


def list_groups(db: Session, kind: str) -> list[dict[str, Any]]:
    return _names_and_counts(db, _check_kind(kind))


def _ensure_group(db: Session, kind: str, name: str) -> Group | None:
    if name == DEFAULT_GROUP:
        return None
    row = db.scalar(select(Group).where(Group.kind == kind, Group.name == name))
    if row:
        return row
    row = Group(kind=kind, name=name, created_at=now_str())
    db.add(row)
    db.flush()
    return row


def create_group(db: Session, kind: str, name: str) -> dict[str, Any]:
    kind = _check_kind(kind)
    clean = _clean_name(name)
    if clean == DEFAULT_GROUP:
        raise ApiError("「未分组」为内置分组，无需新建")
    exists = db.scalar(select(Group).where(Group.kind == kind, Group.name == clean))
    if exists:
        raise ApiError("分组已存在")
    db.add(Group(kind=kind, name=clean, created_at=now_str()))
    db.commit()
    return {"ok": True, "group": clean}


def rename_group(db: Session, kind: str, old_name: str, new_name: str) -> dict[str, Any]:
    kind = _check_kind(kind)
    old = _clean_name(old_name, "原分组名称")
    new = _clean_name(new_name, "新分组名称")
    if old == DEFAULT_GROUP:
        raise ApiError("内置分组「未分组」不可重命名")
    if old == new:
        return {"ok": True, "group": new}
    model = MODEL_BY_KIND[kind]
    if db.scalar(select(Group).where(Group.kind == kind, Group.name == new)):
        raise ApiError("目标分组已存在")
    group = db.scalar(select(Group).where(Group.kind == kind, Group.name == old))
    if group is None and not db.scalar(select(model.id).where(model.group_name == old).limit(1)):
        raise ApiError("分组不存在", 404)
    if group is not None:
        group.name = new
    for row in db.scalars(select(model).where(model.group_name == old)).all():
        row.group_name = new
    db.commit()
    return {"ok": True, "group": new}


def delete_group(db: Session, kind: str, name: str) -> dict[str, Any]:
    kind = _check_kind(kind)
    target = _clean_name(name)
    if target == DEFAULT_GROUP:
        raise ApiError("内置分组「未分组」不可删除")
    model = MODEL_BY_KIND[kind]
    group = db.scalar(select(Group).where(Group.kind == kind, Group.name == target))
    moved = 0
    for row in db.scalars(select(model).where(model.group_name == target)).all():
        row.group_name = DEFAULT_GROUP
        moved += 1
    if group is not None:
        db.delete(group)
    if group is None and not moved:
        raise ApiError("分组不存在", 404)
    db.commit()
    return {"ok": True, "moved": moved}


def batch_move(db: Session, kind: str, ids: list[Any], target_group: str) -> dict[str, Any]:
    kind = _check_kind(kind)
    target = _clean_name(target_group, "目标分组")
    id_list: list[int] = []
    for raw in ids or []:
        try:
            id_list.append(int(raw))
        except (TypeError, ValueError):
            continue
    if not id_list:
        raise ApiError("请先选择要移动的条目")
    _ensure_group(db, kind, target)
    model = MODEL_BY_KIND[kind]
    rows = db.scalars(select(model).where(model.id.in_(id_list))).all()
    for row in rows:
        row.group_name = target
        row.updated_at = now_str()
    db.commit()
    return {"ok": True, "updated": len(rows), "group": target}
