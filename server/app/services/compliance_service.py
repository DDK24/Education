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


NEGATION_PREFIX = (
    "不承诺",
    "不保证",
    "不是",
    "并非",
    "不得",
    "不能",
    "禁止",
    "严禁",
    "不含",
    "杜绝",
    "避免",
    "不",
    "非",
    "无",
)
PUNCT = "，。；！？、,.!?;:"


def _has_unnegated_occurrence(content: str, word: str) -> bool:
    """判断红线词是否存在未被否定的出现，例如“不是保本产品 / 不承诺保本”属于合规说明。"""
    start = 0
    w = word.lower()
    while True:
        idx = content.find(w, start)
        if idx < 0:
            return False
        prefix = content[max(0, idx - 18) : idx]
        # 只看同一分句内的否定表达：“不跟您打包票说保本 / 不是保本产品 / 不承诺保本”均属合规说明
        cut = max((prefix.rfind(p) for p in PUNCT), default=-1)
        clause = prefix[cut + 1 :] if cut >= 0 else prefix
        if not any(neg in clause for neg in NEGATION_PREFIX):
            return True
        start = idx + len(w)


def scan(text: str | None) -> list[str]:
    content = (text or "").lower()
    if not content.strip():
        return []
    hits: list[str] = []
    for word in settings.compliance_words:
        w = str(word or "").strip()
        if w and w not in hits and _has_unnegated_occurrence(content, w):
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
