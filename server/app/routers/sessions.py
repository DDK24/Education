"""实时练习会话接口：会话查询、暂停/继续/打断/发言（同步与 SSE 流式）、挂断、评价报告、学员反馈。"""
from __future__ import annotations

import json

from fastapi import APIRouter, BackgroundTasks, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from ..database import SessionLocal, get_db
from ..deps import require_session_access
from ..errors import ApiError
from ..models import PracticeSession
from ..schemas import FeedbackRequest, TurnRequest
from ..services import ai_service, practice_service

router = APIRouter(prefix="/api", tags=["练习会话"])


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.get("/sessions/{session_id}")
def get_session(session_id: str, db: Session = Depends(get_db), _s: PracticeSession = Depends(require_session_access)) -> dict:
    return practice_service.get_session(db, session_id)


@router.get("/sessions/{session_id}/suggestion")
def session_suggestion(session_id: str, db: Session = Depends(get_db), _s: PracticeSession = Depends(require_session_access)) -> dict:
    return practice_service.suggestion_for_session(db, session_id)


@router.post("/sessions/{session_id}/pause")
def pause_session(session_id: str, db: Session = Depends(get_db), _s: PracticeSession = Depends(require_session_access)) -> dict:
    return practice_service.pause_session(db, session_id)


@router.post("/sessions/{session_id}/resume")
def resume_session(session_id: str, db: Session = Depends(get_db), _s: PracticeSession = Depends(require_session_access)) -> dict:
    return practice_service.resume_session(db, session_id)


@router.post("/sessions/{session_id}/interrupt")
def interrupt_session(session_id: str, db: Session = Depends(get_db), _s: PracticeSession = Depends(require_session_access)) -> dict:
    return practice_service.interrupt_session(db, session_id)


@router.post("/sessions/{session_id}/turns")
def send_turn(
    session_id: str,
    payload: TurnRequest,
    db: Session = Depends(get_db),
    _s: PracticeSession = Depends(require_session_access),
) -> dict:
    return practice_service.send_turn(db, session_id, payload.text, payload.audioUrl)


@router.post("/sessions/{session_id}/turns/stream")
def stream_turn(
    session_id: str,
    payload: TurnRequest,
    db: Session = Depends(get_db),
    _s: PracticeSession = Depends(require_session_access),
):
    """SSE 流式发言：先校验（会话状态 / 红线词）再流式返回 AI 客户回复。

    事件：`delta`（增量文本 {"text": "..."}）→ `done`（{"session", "reply"}）；异常时 `error`（{"message"}）。
    """
    prep = practice_service.prepare_stream(db, session_id, payload.text, payload.audioUrl)

    def generate():
        with SessionLocal() as sdb:
            session = sdb.get(PracticeSession, prep["session_id"])
            if session is None:
                yield _sse("error", {"message": "练习会话不存在或已过期"})
                return
            meta: dict = {}
            try:
                for chunk in ai_service.iter_live_chunks(sdb, session, prep["history"], meta):
                    yield _sse("delta", {"text": chunk})
                done = practice_service.complete_stream(sdb, prep, meta.get("text") or "", meta)
                yield _sse("done", done)
            except ApiError as exc:
                yield _sse("error", {"message": exc.message, "code": exc.status})
            except Exception:  # noqa: BLE001 - 流式过程中出错时给出可读提示，前端会回落
                yield _sse("error", {"message": "回复生成失败，请重试"})

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no", "Connection": "keep-alive"},
    )


@router.post("/sessions/{session_id}/hangup")
def hangup(
    session_id: str,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    _s: PracticeSession = Depends(require_session_access),
) -> dict:
    result = practice_service.hangup(db, session_id)
    if result.get("status") == "evaluating":
        # 挂断后异步生成评价报告；前端轮询 GET /evaluation 展示「分析中 → 报告」
        background.add_task(practice_service.run_evaluation_worker, session_id)
    return result


@router.get("/sessions/{session_id}/evaluation")
def get_evaluation(session_id: str, db: Session = Depends(get_db), _s: PracticeSession = Depends(require_session_access)) -> dict:
    return practice_service.get_evaluation(db, session_id)


@router.post("/sessions/{session_id}/feedback")
def submit_feedback(
    session_id: str,
    payload: FeedbackRequest,
    db: Session = Depends(get_db),
    _s: PracticeSession = Depends(require_session_access),
) -> dict:
    return practice_service.submit_feedback(db, session_id, payload.rating, payload.comment)
