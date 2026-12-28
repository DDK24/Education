"""知识库资产服务：素材库 / 试题库 / 案例库（基础 CRUD）。"""
from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..errors import ApiError
from ..models import KnowledgeAsset, now_str

KINDS = ("material", "question", "case")
KIND_LABELS = {"material": "素材", "question": "试题", "case": "案例", "docs": "文档"}


def asset_to_dict(a: KnowledgeAsset) -> dict[str, Any]:
    return {
        "id": a.id,
        "kind": a.kind,
        "kindLabel": KIND_LABELS.get(a.kind, a.kind),
        "title": a.title,
        "category": a.category,
        "content": a.content,
        "options": list(a.options or []),
        "answer": a.answer,
        "format": a.file_format,
        "tags": list(a.tags or []),
        "createdAt": a.created_at,
    }


def list_assets(db: Session, kind: str, keyword: str = "") -> list[dict[str, Any]]:
    if kind not in KINDS:
        raise ApiError("资产类型仅支持 material / question / case")
    kw = (keyword or "").strip()
    rows = db.scalars(
        select(KnowledgeAsset).where(KnowledgeAsset.kind == kind).order_by(KnowledgeAsset.id.desc())
    ).all()
    return [
        asset_to_dict(a)
        for a in rows
        if not kw or kw in a.title or kw in a.category or kw in (a.content or "") or kw in (a.answer or "")
    ]


def create_asset(db: Session, data: dict[str, Any]) -> dict[str, Any]:
    kind = str(data.get("kind") or "").strip()
    if kind not in KINDS:
        raise ApiError("资产类型仅支持 material / question / case")
    title = str(data.get("title") or "").strip()
    if not title:
        raise ApiError("请输入标题")
    content = str(data.get("content") or "").strip()
    options_raw = data.get("options") or []
    options: list[str] = []
    if isinstance(options_raw, str):
        options = [x.strip() for x in options_raw.replace("，", "\n").split("\n") if x.strip()]
    elif isinstance(options_raw, list):
        options = [str(x).strip() for x in options_raw if str(x).strip()]
    if kind == "question" and not content:
        raise ApiError("请输入题干内容")
    tags = data.get("tags") or []
    if isinstance(tags, str):
        tags = [x.strip() for x in tags.replace("，", ",").split(",") if x.strip()]
    row = KnowledgeAsset(
        kind=kind,
        title=title[:160],
        category=(str(data.get("category") or "通用").strip() or "通用")[:60],
        content=content[:20000],
        options=options[:12],
        answer=str(data.get("answer") or "").strip()[:4000],
        file_format=(str(data.get("format") or ("文档" if kind != "material" else "文档")).strip() or "文档")[:20],
        tags=tags if isinstance(tags, list) else [],
        created_at=now_str(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return asset_to_dict(row)


def delete_asset(db: Session, asset_id: int) -> dict[str, bool]:
    row = db.get(KnowledgeAsset, asset_id)
    if not row:
        raise ApiError("内容不存在或已删除", 404)
    db.delete(row)
    db.commit()
    return {"ok": True}
