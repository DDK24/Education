"""教学首页看板接口。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import require_teacher
from ..services import dashboard_service

router = APIRouter(prefix="/api", tags=["教学首页"], dependencies=[Depends(require_teacher)])


@router.get("/dashboard")
def dashboard(range: str = Query("week"), db: Session = Depends(get_db)) -> dict:
    return dashboard_service.get_dashboard(db, range)
