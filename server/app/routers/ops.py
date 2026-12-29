"""智能运营接口（教学端）：学习推送列表、新建、编辑、删除。"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import require_teacher
from ..models import User
from ..schemas import PushPayload
from ..services import audit_service, ops_service

router = APIRouter(prefix="/api/pushes", tags=["智能运营"], dependencies=[Depends(require_teacher)])


@router.get("")
def list_pushes(db: Session = Depends(get_db)) -> list[dict]:
    return ops_service.list_pushes(db)


@router.post("")
def create_push(payload: PushPayload, db: Session = Depends(get_db), user: User = Depends(require_teacher)) -> dict:
    created = ops_service.create_push(db, payload.model_dump(exclude_unset=True))
    target = " / ".join(x for x in (created.get("targetOrg"), created.get("targetTeam")) if x)
    audit_service.log(db, user, "新建学习推送", created["title"], f"id={created['id']} 对象={target or '全部'} 渠道={created['channelText']}")
    return created


@router.patch("/{push_id}")
def update_push(push_id: int, payload: PushPayload, db: Session = Depends(get_db), user: User = Depends(require_teacher)) -> dict:
    updated = ops_service.update_push(db, push_id, payload.model_dump(exclude_unset=True))
    audit_service.log(db, user, "编辑学习推送", updated["title"], f"id={push_id} 状态={updated['status']}")
    return updated


@router.delete("/{push_id}")
def delete_push(push_id: int, db: Session = Depends(get_db), user: User = Depends(require_teacher)) -> dict:
    existing = ops_service.list_pushes(db)
    title = next((p["title"] for p in existing if p["id"] == push_id), f"id={push_id}")
    result = ops_service.delete_push(db, push_id)
    audit_service.log(db, user, "删除学习推送", title, f"id={push_id}")
    return result
