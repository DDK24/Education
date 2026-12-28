"""合规红线词校验与留痕：学员输入命中即拦截，AI 输出命中仅标记。"""
from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import settings
from ..errors import ApiError
from ..models import ComplianceLog, now_str


def words() -> list[str]:
    return list(settings.compliance_words)


def scan(text: str | None) -> list[str]:
    content = (text or "").lower()
    if not content.strip():
        return []
    hits: list[str] = []
    for word in settings.compliance_words:
        w = str(word or "").strip()
        if w and w.lower() in content and w not in hits:
            hits.append(w)
    return hits


def check_student(db: Session, text: str, session_id: str | None = None) -> list[str]:
    """学员话术红线校验：命中则写留痕并抛出 400 拦截。"""
    hits = scan(text)
    if not hits:
        return []
    db.add(
        ComplianceLog(
            session_id=session_id,
            source="student",
            action="blocked",
            matched=hits,
            text=(text or "")[:400],
            created_at=now_str(),
        )
    )
    db.commit()
    raise ApiError(f"话术包含合规红线词：{'、'.join(hits)}，请调整表述后再发送", 400)


def check_ai(db: Session, text: str, session_id: str | None = None) -> list[str]:
    """AI 输出红线扫描：命中只留痕（不打断对话），返回命中词。"""
    hits = scan(text)
    if not hits:
        return []
    db.add(
        ComplianceLog(
            session_id=session_id,
            source="ai",
            action="flagged",
            matched=hits,
            text=(text or "")[:400],
            created_at=now_str(),
        )
    )
    db.commit()
    return hits


def list_logs(db: Session, limit: int = 100) -> list[dict[str, Any]]:
    rows = db.scalars(
        select(ComplianceLog).order_by(ComplianceLog.id.desc()).limit(min(max(limit, 1), 500))
    ).all()
    return [
        {
            "id": r.id,
            "sessionId": r.session_id,
            "source": r.source,
            "action": r.action,
            "matched": list(r.matched or []),
            "text": r.text,
            "createdAt": r.created_at,
        }
        for r in rows
    ]
