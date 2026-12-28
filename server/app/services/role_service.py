"""角色库服务：预置客户画像角色 + 新建角色。"""
from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..errors import ApiError
from ..models import Role
from ..serializers import role_to_dict

DEFAULT_ROLE_GROUP = "未分组"


def list_roles(db: Session) -> list[dict[str, Any]]:
    rows = db.scalars(select(Role).order_by(Role.id)).all()
    return [role_to_dict(r) for r in rows]


def get_role_row(db: Session, role_id: int) -> Role:
    role = db.get(Role, role_id)
    if not role:
        raise ApiError("角色不存在", 404)
    return role


def find_role_optional(db: Session, role_id: int | None) -> Role | None:
    if role_id is None:
        return None
    return db.get(Role, role_id)


def create_role(db: Session, data: dict[str, Any]) -> dict[str, Any]:
    name = str(data.get("name") or "").strip()
    if not name:
        raise ApiError("请输入角色名称")
    role = Role(
        name=name[:80],
        gender=data.get("gender") or "未知",
        group_name=data.get("group") or DEFAULT_ROLE_GROUP,
        avatar=data.get("avatar") or "a01",
        voice=data.get("voice") or "小刚",
        description=data.get("desc") or "",
        tags=list(data.get("tags") or []),
        custom_fields=list(data.get("customFields") or []),
        builtin=False,
    )
    db.add(role)
    db.commit()
    db.refresh(role)
    return role_to_dict(role)
