"""任务管理接口（教学端）：列表、新建、更新、删除、复制、报表与导出、分组批量移动。"""
from __future__ import annotations

from urllib.parse import quote

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import require_teacher
from ..models import User
from ..schemas import BatchGroupMove, TaskPayload
from ..services import audit_service, dashboard_service, report_export, task_service

router = APIRouter(prefix="/api", tags=["任务"], dependencies=[Depends(require_teacher)])


@router.get("/tasks")
def list_tasks(keyword: str = Query(""), db: Session = Depends(get_db)) -> list[dict]:
    return task_service.list_tasks(db, keyword)


@router.post("/tasks")
def create_task(payload: TaskPayload, db: Session = Depends(get_db), user: User = Depends(require_teacher)) -> dict:
    created = task_service.create_task(db, payload.model_dump(exclude_unset=True))
    audit_service.log(db, user, "新建任务", created["name"], f"id={created['id']} 剧本={created['scriptId']}")
    return created


@router.post("/tasks/batch-group")
def batch_move_tasks(payload: BatchGroupMove, db: Session = Depends(get_db), user: User = Depends(require_teacher)) -> dict:
    result = task_service.move_tasks_batch(db, payload.ids, payload.group)
    audit_service.log(db, user, "批量移动任务分组", payload.group, f"更新 {result.get('updated', 0)} 个")
    return result


@router.get("/tasks/{task_id}")
def get_task(task_id: int, db: Session = Depends(get_db)) -> dict:
    return task_service.get_task(db, task_id)


@router.put("/tasks/{task_id}")
def update_task(task_id: int, payload: TaskPayload, db: Session = Depends(get_db), user: User = Depends(require_teacher)) -> dict:
    before = task_service.get_task_row(db, task_id)
    old_status = before.status
    updated = task_service.update_task(db, task_id, payload.model_dump(exclude_unset=True))
    action = "变更任务状态" if updated["status"] != old_status else "编辑任务"
    detail = f"id={task_id}" + (f" 状态 {old_status} → {updated['status']}" if action == "变更任务状态" else "")
    audit_service.log(db, user, action, updated["name"], detail)
    return updated


@router.delete("/tasks/{task_id}")
def delete_task(task_id: int, db: Session = Depends(get_db), user: User = Depends(require_teacher)) -> dict:
    row = task_service.get_task_row(db, task_id)
    name = row.name
    result = task_service.delete_task(db, task_id)
    audit_service.log(db, user, "删除任务", name, f"id={task_id}")
    return result


@router.post("/tasks/{task_id}/copy")
def copy_task(task_id: int, db: Session = Depends(get_db), user: User = Depends(require_teacher)) -> dict:
    copied = task_service.copy_task(db, task_id)
    audit_service.log(db, user, "复制任务", copied["name"], f"源 id={task_id}")
    return copied


@router.get("/tasks/{task_id}/report")
def task_report(task_id: int, db: Session = Depends(get_db)) -> dict:
    return dashboard_service.task_report(db, task_id)


@router.get("/tasks/{task_id}/report/export")
def export_task_report(task_id: int, db: Session = Depends(get_db), user: User = Depends(require_teacher)) -> Response:
    row = task_service.get_task_row(db, task_id)
    content, filename = report_export.export_task_report(db, task_id)
    audit_service.log(db, user, "导出任务报表", row.name, f"id={task_id}")
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f"attachment; filename=task-report-{task_id}.xlsx; filename*=UTF-8''{quote(filename)}"
        },
    )
