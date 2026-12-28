"""合规与审计接口：红线词库、合规命中记录、操作审计日志（教学端）。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import require_teacher
from ..models import User
from ..services import audit_service, compliance_service

router = APIRouter(prefix="/api", tags=["合规与审计"])


@router.get("/compliance/words")
def compliance_words(_: User = Depends(require_teacher)) -> dict:
    words = compliance_service.words()
    return {"words": words, "count": len(words)}


@router.get("/compliance/logs")
def compliance_logs(
    limit: int = Query(100),
    db: Session = Depends(get_db),
    _: User = Depends(require_teacher),
) -> list[dict]:
    return compliance_service.list_logs(db, limit)


@router.get("/audit/logs")
def audit_logs(
    limit: int = Query(100),
    db: Session = Depends(get_db),
    _: User = Depends(require_teacher),
) -> list[dict]:
    return audit_service.list_logs(db, limit)
