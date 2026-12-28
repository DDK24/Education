"""知识库资产接口：素材库 / 试题库 / 案例库（教学端），学员端案例只读。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user, require_teacher
from ..models import User
from ..schemas import AssetPayload
from ..services import asset_service, audit_service

router = APIRouter(prefix="/api", tags=["知识库资产"])


@router.get("/assets")
def list_assets(
    kind: str = Query("material"),
    keyword: str = Query(""),
    db: Session = Depends(get_db),
    _: User = Depends(require_teacher),
) -> list[dict]:
    return asset_service.list_assets(db, kind, keyword)


@router.post("/assets")
def create_asset(payload: AssetPayload, db: Session = Depends(get_db), user: User = Depends(require_teacher)) -> dict:
    created = asset_service.create_asset(db, payload.model_dump())
    audit_service.log(db, user, f"新增{created['kindLabel']}", created["title"], f"id={created['id']}")
    return created


@router.delete("/assets/{asset_id}")
def delete_asset(asset_id: int, db: Session = Depends(get_db), user: User = Depends(require_teacher)) -> dict:
    result = asset_service.delete_asset(db, asset_id)
    audit_service.log(db, user, "删除知识资产", f"id={asset_id}")
    return result


@router.get("/student/cases")
def student_cases(db: Session = Depends(get_db), _: User = Depends(get_current_user)) -> list[dict]:
    return asset_service.list_assets(db, "case")
