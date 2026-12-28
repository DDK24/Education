"""操作审计：登录、创建、删除、导出、上传等关键动作留痕。"""
from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import AuditLog, now_str


def log(db: Session, actor: Any, action: str, target: str = "", detail: str = "") -> None:
    actor_id = getattr(actor, "id", None) if actor is not None else None
    actor_name = ""
    if actor is not None:
        actor_name = getattr(actor, "username", None) or getattr(actor, "name", "") or ""
    db.add(
        AuditLog(
            actor_id=int(actor_id) if actor_id is not None else None,
            actor_name=str(actor_name)[:80],
            action=action[:60],
            target=str(target or "")[:120],
            detail=str(detail or "")[:500],
            created_at=now_str(),
        )
    )
    db.commit()


def list_logs(db: Session, limit: int = 100) -> list[dict[str, Any]]:
    rows = db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(min(max(limit, 1), 500))).all()
    return [
        {
            "id": r.id,
            "actorId": r.actor_id,
            "actorName": r.actor_name or "匿名",
            "action": r.action,
            "target": r.target,
            "detail": r.detail,
            "createdAt": r.created_at,
        }
        for r in rows
    ]
