"""学员端接口：首页、任务列表与详情、开始练习。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..models import User
from ..schemas import StartSessionRequest
from ..services import dashboard_service, practice_service

router = APIRouter(prefix="/api", tags=["学员端"])


@router.get("/student/home")
def student_home(
    type: str = Query("llm"),
    taskId: int | None = Query(None),
    roleId: int | None = Query(None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    return dashboard_service.get_student_home(db, user, type, taskId, roleId)


@router.get("/student/tasks")
def student_tasks(
    keyword: str = Query(""), db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> list[dict]:
    return dashboard_service.list_student_tasks(db, keyword, user)


@router.get("/student/reports")
def student_reports(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> list[dict]:
    return dashboard_service.list_student_reports(db, user=user)


@router.get("/student/tasks/{task_id}")
def student_task_detail(task_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    return dashboard_service.student_task_detail(db, task_id, user)


@router.post("/student/tasks/{task_id}/sessions")
def start_session(
    task_id: int,
    payload: StartSessionRequest | None = None,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    role_id = payload.roleId if payload else None
    user_id = payload.userId if payload else None
    return practice_service.start_session(db, task_id, role_id, user_id, user)
