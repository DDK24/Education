"""健康检查、范围用户、AI 连通性自测。"""
from __future__ import annotations

import time
from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import require_teacher
from ..models import Task, User
from ..services.llm_client import llm_client

router = APIRouter(tags=["公共"])


@router.get("/health")
def health(db: Session = Depends(get_db)) -> dict:
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:  # noqa: BLE001
        db_ok = False
    return {
        "status": "ok" if db_ok else "degraded",
        "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "database": "ok" if db_ok else "error",
        "ai": {
            "provider": settings.ai_provider,
            "model": settings.llm_model if settings.llm_enabled else "demo-engine",
            "baseUrl": settings.llm_base_url,
        },
    }


@router.post("/api/ai/test")
def ai_test(_: User = Depends(require_teacher)) -> dict:
    """AI 连通性自测：填好 .env 后访问一次即可确认火山引擎 Key/模型是否可用。"""
    if not llm_client.enabled:
        return {"ok": False, "provider": "demo", "error": "未配置 LLM_API_KEY（当前使用演示引擎）"}
    t0 = time.perf_counter()
    raw = llm_client.chat(
        [{"role": "user", "content": "请只回复四个字：连接成功"}], temperature=0, max_tokens=32
    )
    latency_ms = int((time.perf_counter() - t0) * 1000)
    if raw and raw.strip():
        return {
            "ok": True,
            "provider": "llm",
            "model": llm_client.model,
            "baseUrl": settings.llm_base_url,
            "latencyMs": latency_ms,
            "reply": raw.strip(),
        }
    return {
        "ok": False,
        "provider": "llm",
        "model": llm_client.model,
        "baseUrl": settings.llm_base_url,
        "latencyMs": latency_ms,
        "error": llm_client.last_error or "调用失败",
    }


@router.get("/api/users/scope")
def scope_users(db: Session = Depends(get_db), _: User = Depends(require_teacher)) -> list[dict]:
    rows = db.scalars(select(User).order_by(User.id)).all()
    return [{"id": u.id, "name": u.name, "type": u.type, "joinedAt": u.joined_at} for u in rows]


@router.get("/api/users")
def list_users(db: Session = Depends(get_db), _: User = Depends(require_teacher)) -> list[dict]:
    """配置中心 · 组织与账号（只读）：用户列表。"""
    rows = db.scalars(select(User).order_by(User.id)).all()
    return [
        {
            "id": u.id,
            "name": u.name,
            "username": u.username or "",
            "role": u.role,
            "type": u.type,
            "group": u.group_name or "未分组",
            "joinedAt": u.joined_at,
        }
        for u in rows
    ]


@router.get("/api/config/status")
def config_status(db: Session = Depends(get_db), _: User = Depends(require_teacher)) -> dict:
    """配置中心 · 基础配置（只读）：模型 / 音色 / 限流参数。"""
    base_url = settings.llm_base_url or ""
    masked = base_url if len(base_url) <= 18 else f"{base_url[:18]}***"
    task_count = int(db.scalar(select(func.count()).select_from(Task)) or 0)
    return {
        "ai": {
            "provider": settings.ai_provider,
            "model": settings.llm_model if settings.llm_enabled else "demo-engine",
            "baseUrl": masked,
            "enabled": settings.llm_enabled,
            "timeoutSec": settings.llm_timeout,
        },
        "tts": {
            "enabled": settings.tts_enabled,
            "femaleVoice": settings.tts_voice_female,
            "maleVoice": settings.tts_voice_male,
        },
        "limits": {
            "rateLimitPerMin": settings.rate_limit_per_min,
            "loginRateLimitPerMin": settings.login_rate_limit_per_min,
            "maxImageSizeMb": 5,
            "maxDocSizeMb": 15,
        },
        "compliance": {
            "wordCount": len(settings.compliance_words),
            "words": list(settings.compliance_words),
        },
        "taskCount": task_count,
        "editable": False,
        "hint": "配置来自 server/.env，修改后重启服务生效；在线编辑能力规划中。",
    }
