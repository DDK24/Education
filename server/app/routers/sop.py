"""SOP 流程陪练接口：剧本画布 CRUD、测试机器人、学员对练会话。"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user, is_teacher, require_teacher
from ..models import User
from ..schemas import SopAnswerRequest, SopScriptPayload, SopTestRequest
from ..services import audit_service, sop_service

router = APIRouter(prefix="/api", tags=["SOP 陪练"])


# ----------------------------- 教学端：剧本画布 ----------------------------- #
@router.get("/sop-scripts")
def list_sop_scripts(db: Session = Depends(get_db), _: User = Depends(require_teacher)) -> list[dict]:
    return sop_service.list_scripts(db)


@router.post("/sop-scripts")
def create_sop_script(payload: SopScriptPayload, db: Session = Depends(get_db), user: User = Depends(require_teacher)) -> dict:
    created = sop_service.create_script(db, payload.model_dump(exclude_unset=True), creator=user.username or "admin")
    audit_service.log(db, user, "新建SOP剧本", created["name"], f"id={created['id']}")
    return created


@router.get("/sop-scripts/{sop_id}")
def get_sop_script(sop_id: int, db: Session = Depends(get_db), _: User = Depends(require_teacher)) -> dict:
    return sop_service.get_script(db, sop_id)


@router.put("/sop-scripts/{sop_id}")
def update_sop_script(sop_id: int, payload: SopScriptPayload, db: Session = Depends(get_db), user: User = Depends(require_teacher)) -> dict:
    updated = sop_service.update_script(db, sop_id, payload.model_dump(exclude_unset=True))
    audit_service.log(db, user, "保存SOP剧本", updated["name"], f"id={sop_id} 节点={len(updated['nodes'])}")
    return updated


@router.delete("/sop-scripts/{sop_id}")
def delete_sop_script(sop_id: int, db: Session = Depends(get_db), user: User = Depends(require_teacher)) -> dict:
    row = sop_service.get_script(db, sop_id)
    result = sop_service.delete_script(db, sop_id)
    audit_service.log(db, user, "删除SOP剧本", row["name"], f"id={sop_id}")
    return result


@router.post("/sop-scripts/{sop_id}/test")
def test_sop_script(sop_id: int, payload: SopTestRequest, db: Session = Depends(get_db), _: User = Depends(require_teacher)) -> dict:
    return sop_service.test_script(db, sop_id, payload.nodeId, payload.text, payload.mode, payload.count)


# ----------------------------- 学员端 / 共用：对练会话 ----------------------------- #
@router.get("/sop")
def list_enabled_sop(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> list[dict]:
    return sop_service.list_scripts(db, only_enabled=not is_teacher(user))


@router.get("/sop/sessions")
def list_sop_sessions(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> list[dict]:
    return sop_service.list_sessions(db, user)


@router.post("/sop/{sop_id}/sessions")
def start_sop_session(sop_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    return sop_service.start_session(db, sop_id, user)


@router.get("/sop/sessions/{session_id}")
def get_sop_session(session_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    return sop_service.get_session(db, session_id, user)


@router.post("/sop/sessions/{session_id}/answer")
def answer_sop_session(session_id: str, payload: SopAnswerRequest, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    return sop_service.answer(db, session_id, payload.text, user)


@router.post("/sop/sessions/{session_id}/finish")
def finish_sop_session(session_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    return sop_service.finish_session(db, session_id, user)
