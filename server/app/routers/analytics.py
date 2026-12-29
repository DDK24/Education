"""数据中心接口（教学端）：总览统计、学员画像。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import require_teacher
from ..services import analytics_service

router = APIRouter(prefix="/api/analytics", tags=["数据中心"], dependencies=[Depends(require_teacher)])


@router.get("/overview")
def analytics_overview(range_key: str = Query("", alias="range"), db: Session = Depends(get_db)) -> dict:
    return analytics_service.overview(db, range_key)


@router.get("/students/{user_id}")
def analytics_student_profile(user_id: int, db: Session = Depends(get_db)) -> dict:
    return analytics_service.student_profile(db, user_id)
