"""智能助手接口：悬浮球问答。"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user
from ..schemas import AssistantRequest
from ..services import ai_service

router = APIRouter(prefix="/api", tags=["智能助手"], dependencies=[Depends(get_current_user)])


@router.post("/assistant/chat")
def assistant_chat(payload: AssistantRequest, db: Session = Depends(get_db)) -> dict:
    return ai_service.assistant_chat(db, payload.message, payload.history)
