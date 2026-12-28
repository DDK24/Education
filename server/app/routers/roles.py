"""角色库接口。"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import require_teacher
from ..schemas import RoleCreate
from ..services import role_service

router = APIRouter(prefix="/api", tags=["角色库"], dependencies=[Depends(require_teacher)])


@router.get("/roles")
def list_roles(db: Session = Depends(get_db)) -> list[dict]:
    return role_service.list_roles(db)


@router.post("/roles")
def create_role(payload: RoleCreate, db: Session = Depends(get_db)) -> dict:
    return role_service.create_role(db, payload.model_dump())
