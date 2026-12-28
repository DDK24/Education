"""剧本与能力雷达接口（含 AI 辅助、文档解析、分组批量移动；全部需要教学端账号）。"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Body, Depends, File, Query, UploadFile
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import require_teacher
from ..models import User
from ..schemas import BatchGroupMove, PolishRequest, PreviewRequest, RubricTestRequest, ScriptCreate, ScriptUpdate
from ..services import ai_service, audit_service, document_service, evaluation_service, script_service

router = APIRouter(prefix="/api", tags=["剧本与能力雷达"], dependencies=[Depends(require_teacher)])


@router.get("/scripts")
def list_scripts(keyword: str = Query(""), db: Session = Depends(get_db)) -> list[dict]:
    return script_service.list_scripts(db, keyword)


@router.post("/scripts")
def create_script(payload: ScriptCreate, db: Session = Depends(get_db), user: User = Depends(require_teacher)) -> dict:
    created = script_service.create_script(db, payload.model_dump())
    audit_service.log(db, user, "新建剧本", created["name"], f"id={created['id']}")
    return created


@router.post("/scripts/batch-group")
def batch_move_scripts(payload: BatchGroupMove, db: Session = Depends(get_db), user: User = Depends(require_teacher)) -> dict:
    result = script_service.move_scripts_batch(db, payload.ids, payload.group)
    audit_service.log(db, user, "批量移动剧本分组", payload.group, f"更新 {result.get('updated', 0)} 个")
    return result


@router.post("/scripts/ai/polish")
def polish_scene(payload: PolishRequest, db: Session = Depends(get_db)) -> dict:
    return ai_service.polish(db, payload.text, payload.mode)


@router.put("/scripts/{script_id}")
def update_script(script_id: int, payload: ScriptUpdate, db: Session = Depends(get_db), user: User = Depends(require_teacher)) -> dict:
    updated = script_service.update_script(db, script_id, payload.model_dump(exclude_unset=True))
    audit_service.log(db, user, "编辑剧本", updated["name"], f"id={script_id}")
    return updated


@router.delete("/scripts/{script_id}")
def delete_script(script_id: int, db: Session = Depends(get_db), user: User = Depends(require_teacher)) -> dict:
    target = script_service.get_script_row(db, script_id)
    name = target.name
    result = script_service.delete_script(db, script_id)
    audit_service.log(db, user, "删除剧本", name, f"id={script_id}")
    return result


@router.post("/scripts/{script_id}/copy")
def copy_script(script_id: int, db: Session = Depends(get_db), user: User = Depends(require_teacher)) -> dict:
    copied = script_service.copy_script(db, script_id)
    audit_service.log(db, user, "复制剧本", copied["name"], f"源 id={script_id}")
    return copied


@router.post("/scripts/{script_id}/ai/framework")
def generate_framework(script_id: int, payload: dict[str, Any] = Body(default={}), db: Session = Depends(get_db)) -> dict:
    node_count = payload.get("nodeCount")
    granularity = str(payload.get("granularity") or "medium")
    include_indicator = bool(payload.get("includeIndicator", True))
    return ai_service.generate_framework(
        db,
        script_id,
        int(node_count) if node_count not in (None, "") else None,
        granularity,
        include_indicator,
    )


@router.post("/scripts/{script_id}/upload")
async def upload_knowledge(
    script_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(require_teacher),
) -> dict:
    data = await file.read()
    result = await document_service.save_upload(db, script_id, file.filename or "话术文档.txt", data)
    audit_service.log(db, user, "上传知识文档", result.get("name", ""), f"解析 {result.get('chars', 0)} 字，状态 {result.get('status', '')}")
    return result


@router.put("/scripts/{script_id}/rubric")
def save_rubric(script_id: int, rubric: dict[str, Any] = Body(...), db: Session = Depends(get_db)) -> dict:
    return script_service.update_rubric(db, script_id, rubric)


@router.post("/scripts/{script_id}/rubric/test")
def test_rubric(script_id: int, payload: RubricTestRequest, db: Session = Depends(get_db)) -> dict:
    script = script_service.get_script_row(db, script_id)
    draft_dims = (payload.rubric or {}).get("dims") if isinstance(payload.rubric, dict) else None
    dims = draft_dims if isinstance(draft_dims, list) and draft_dims else ((script.rubric or {}).get("dims") or [])
    return evaluation_service.rubric_test(db, dims, payload.text)


@router.post("/scripts/{script_id}/preview")
def preview_chat(script_id: int, payload: PreviewRequest, db: Session = Depends(get_db)) -> dict:
    return ai_service.preview_chat(
        db, script_id, payload.roleId, [m.model_dump() for m in payload.messages]
    )
