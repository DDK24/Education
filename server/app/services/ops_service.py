"""智能运营服务：学习推送（列表 / 新建 / 编辑 / 删除）与统计口径。"""
from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..errors import ApiError
from ..models import PushCampaign, User, now_str

PUSH_STATUSES = ("进行中", "已结束")


def _team_of(user: User) -> str:
    dept = (getattr(user, "department", "") or "").strip()
    if dept:
        parts = [p.strip() for p in dept.replace("/", " / ").split("/") if p.strip()]
        if parts:
            return parts[-1]
    return (user.group_name or "未分组").strip() or "未分组"


def _channels_of(raw: Any) -> list[str]:
    if isinstance(raw, str):
        text = raw.replace("+", ",").replace("＋", ",").replace("、", ",")
        return [c.strip() for c in text.split(",") if c.strip()]
    if isinstance(raw, list):
        return [str(c).strip() for c in raw if str(c).strip()]
    return []


def push_to_dict(row: PushCampaign) -> dict[str, Any]:
    channels = _channels_of(row.channels)
    reach = int(row.reach_count or 0)
    opened = int(row.open_count or 0)
    return {
        "id": row.id,
        "title": row.title,
        "schedule": row.schedule or "",
        "targetOrg": row.target_org or "",
        "targetTeam": row.target_team or "",
        "channels": channels,
        "channelText": " + ".join(channels) if channels else "站内",
        "reach": reach,
        "opened": opened,
        "openRate": round(opened / reach * 100) if reach else 0,
        "status": row.status or "进行中",
        "content": row.content or "",
        "taskId": row.task_id,
        "createdAt": row.created_at or "",
        "updatedAt": row.updated_at or "",
    }


def list_pushes(db: Session) -> list[dict[str, Any]]:
    rows = db.scalars(select(PushCampaign).order_by(PushCampaign.id.asc())).all()
    return [push_to_dict(r) for r in rows]


def _reach_for_target(db: Session, org: str, team: str) -> int:
    users = db.scalars(select(User)).all()
    students = [u for u in users if (getattr(u, "role", "") or "") == "student"]
    if not team:
        return len(students) if not org else 0
    return sum(1 for u in students if _team_of(u) == team)


def _apply_target(payload: dict[str, Any], row: PushCampaign) -> None:
    if payload.get("target") is not None:
        raw = str(payload["target"] or "").strip()
        parts = [p.strip() for p in raw.replace("/", " / ").split("/") if p.strip()]
        if parts:
            row.target_org = parts[0]
            row.target_team = parts[-1]
    if payload.get("targetOrg") is not None:
        row.target_org = str(payload["targetOrg"] or "").strip()
    if payload.get("targetTeam") is not None:
        row.target_team = str(payload["targetTeam"] or "").strip()


def create_push(db: Session, payload: dict[str, Any]) -> dict[str, Any]:
    title = str(payload.get("title") or "").strip()
    if not title:
        raise ApiError("请填写推送主题", 400)
    status = str(payload.get("status") or "进行中").strip()
    if status not in PUSH_STATUSES:
        raise ApiError("推送状态不合法", 400)
    row = PushCampaign(
        title=title[:160],
        schedule=str(payload.get("schedule") or "").strip()[:80],
        channels=_channels_of(payload.get("channels")) or ["站内"],
        status=status,
        content=str(payload.get("content") or ""),
        task_id=payload.get("taskId") or None,
        created_at=now_str(),
        updated_at=now_str(),
    )
    _apply_target(payload, row)
    if payload.get("reach") is not None:
        row.reach_count = max(0, int(payload["reach"]))
    else:
        row.reach_count = _reach_for_target(db, row.target_org, row.target_team)
    row.open_count = max(0, int(payload["opened"])) if payload.get("opened") is not None else 0
    db.add(row)
    db.commit()
    db.refresh(row)
    return push_to_dict(row)


def update_push(db: Session, push_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    row = db.get(PushCampaign, push_id)
    if not row:
        raise ApiError("推送记录不存在", 404)
    if payload.get("title") is not None:
        title = str(payload.get("title") or "").strip()
        if not title:
            raise ApiError("请填写推送主题", 400)
        row.title = title[:160]
    if payload.get("schedule") is not None:
        row.schedule = str(payload.get("schedule") or "").strip()[:80]
    if payload.get("channels") is not None:
        row.channels = _channels_of(payload.get("channels")) or ["站内"]
    if payload.get("status") is not None:
        status = str(payload.get("status") or "").strip()
        if status not in PUSH_STATUSES:
            raise ApiError("推送状态不合法", 400)
        row.status = status
    if payload.get("content") is not None:
        row.content = str(payload.get("content") or "")
    if payload.get("taskId") is not None:
        row.task_id = payload.get("taskId") or None
    if any(k in payload for k in ("target", "targetOrg", "targetTeam")):
        _apply_target(payload, row)
    if payload.get("reach") is not None:
        row.reach_count = max(0, int(payload["reach"]))
    if payload.get("opened") is not None:
        row.open_count = max(0, int(payload["opened"]))
    row.updated_at = now_str()
    db.commit()
    db.refresh(row)
    return push_to_dict(row)


def delete_push(db: Session, push_id: int) -> dict[str, Any]:
    row = db.get(PushCampaign, push_id)
    if not row:
        raise ApiError("推送记录不存在", 404)
    db.delete(row)
    db.commit()
    return {"ok": True}
