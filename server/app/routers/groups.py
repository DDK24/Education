"""分组管理接口：剧本 / 任务分组的新建、重命名、删除与批量移动。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import require_teacher
from ..models import User
from ..schemas import GroupCreate, GroupDelete, GroupRename
from ..services import group_service

router = APIRouter(prefix="/api", tags=["分组"])


@router.get("/groups")
def list_groups(kind: str = Query("script"), db: Session = Depends(get_db), _: User = Depends(require_teacher)) -> list[dict]:
    return group_service.list_groups(db, kind)


@router.post("/groups")
def create_group(payload: GroupCreate, db: Session = Depends(get_db), _: User = Depends(require_teacher)) -> dict:
    return group_service.create_group(db, payload.kind, payload.name)


@router.put("/groups")
def rename_group(payload: GroupRename, db: Session = Depends(get_db), _: User = Depends(require_teacher)) -> dict:
    return group_service.rename_group(db, payload.kind, payload.oldName, payload.newName)


@router.delete("/groups")
def delete_group(payload: GroupDelete, db: Session = Depends(get_db), _: User = Depends(require_teacher)) -> dict:
    return group_service.delete_group(db, payload.kind, payload.name)
