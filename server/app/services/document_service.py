"""知识库文档服务：上传、解析（txt/md/csv/xlsx/docx/pdf）、列表、删除，以及给提示词用的资料摘录。"""
from __future__ import annotations

import io
import re
import uuid
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import DATA_DIR
from ..errors import ApiError
from ..models import KnowledgeDocument, Script, now_str
from . import script_service

UPLOAD_DIR = DATA_DIR / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

MAX_FILE_SIZE = 15 * 1024 * 1024
MAX_CONTENT_CHARS = 200_000
ALLOWED_EXTS = {".txt", ".md", ".csv", ".xlsx", ".docx", ".pdf"}


def _decode_text(data: bytes) -> str:
    for enc in ("utf-8-sig", "utf-8", "gb18030", "gbk"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def _parse_xlsx(data: bytes) -> str:
    from openpyxl import load_workbook

    wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    lines: list[str] = []
    try:
        for ws in wb.worksheets:
            lines.append(f"# {ws.title}")
            for row in ws.iter_rows(values_only=True):
                cells = [str(c).strip() for c in row if c is not None and str(c).strip()]
                if cells:
                    lines.append(" | ".join(cells))
    finally:
        wb.close()
    return "\n".join(lines)


def _parse_docx(data: bytes) -> str:
    import docx

    doc = docx.Document(io.BytesIO(data))
    parts = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                parts.append(" | ".join(cells))
    return "\n".join(parts)


def _parse_pdf(data: bytes) -> str:
    from pypdf import PdfReader

    reader = PdfReader(io.BytesIO(data))
    return "\n".join((page.extract_text() or "").strip() for page in reader.pages).strip()


def parse_document(filename: str, data: bytes) -> str:
    ext = Path(filename).suffix.lower()
    if ext in (".txt", ".md", ".csv"):
        text = _decode_text(data)
    elif ext == ".xlsx":
        text = _parse_xlsx(data)
    elif ext == ".docx":
        text = _parse_docx(data)
    elif ext == ".pdf":
        text = _parse_pdf(data)
    else:
        raise ApiError("仅支持 txt / md / csv / xlsx / docx / pdf 文件")
    text = re.sub(r"[ \t]+\n", "\n", text).strip()
    return text[:MAX_CONTENT_CHARS]


def _doc_dict(doc: KnowledgeDocument, script_name: str = "", with_content: bool = False) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": doc.id,
        "scriptId": doc.script_id,
        "scriptName": script_name,
        "filename": doc.filename,
        "ext": doc.ext,
        "size": doc.size,
        "chars": doc.chars,
        "status": doc.status,
        "createdAt": doc.created_at,
        "preview": (doc.content or "")[:140].replace("\n", " "),
    }
    if with_content:
        data["content"] = doc.content or ""
    return data


def _script_name(db: Session, script_id: int | None) -> str:
    if not script_id:
        return ""
    script = db.get(Script, script_id)
    return script.name if script else ""


async def save_upload(db: Session, script_id: int, filename: str, data: bytes) -> dict[str, Any]:
    script = script_service.get_script_row(db, script_id)
    name = (filename or "话术文档.txt").strip()
    ext = Path(name).suffix.lower()
    if ext not in ALLOWED_EXTS:
        raise ApiError("仅支持 txt / md / csv / xlsx / docx / pdf 文件")
    if not data:
        raise ApiError("文件内容为空")
    if len(data) > MAX_FILE_SIZE:
        raise ApiError("文件不能超过 15MB")

    stored_name = f"{uuid.uuid4().hex}{ext}"
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    (UPLOAD_DIR / stored_name).write_bytes(data)

    status = "已完成"
    content = ""
    if ext == ".xlsx":
        # 解析异常（文件损坏等）不阻断上传，标记解析失败并保留记录
        try:
            content = parse_document(name, data)
            if not content:
                status = "解析失败"
        except Exception:  # noqa: BLE001
            status = "解析失败"
    else:
        try:
            content = parse_document(name, data)
            if not content:
                status = "解析失败"
        except ApiError:
            raise
        except Exception:  # noqa: BLE001
            status = "解析失败"

    doc = KnowledgeDocument(
        script_id=script.id,
        filename=name,
        stored_path=stored_name,
        ext=ext,
        size=len(data),
        chars=len(content),
        status=status,
        content=content,
        created_at=now_str(),
    )
    db.add(doc)
    db.flush()
    script.knowledge_file = {"name": name, "status": status, "docId": doc.id, "chars": doc.chars}
    script.updated_at = now_str()
    db.commit()
    db.refresh(doc)
    return {"name": doc.filename, "status": doc.status, "docId": doc.id, "chars": doc.chars}


def list_documents(db: Session, keyword: str = "") -> list[dict[str, Any]]:
    kw = (keyword or "").strip()
    docs = db.scalars(select(KnowledgeDocument).order_by(KnowledgeDocument.id.desc())).all()
    names = {s.id: s.name for s in db.scalars(select(Script)).all()}
    result: list[dict[str, Any]] = []
    for doc in docs:
        sname = names.get(doc.script_id, "")
        if kw and kw not in doc.filename and kw not in sname and kw not in (doc.content or ""):
            continue
        result.append(_doc_dict(doc, sname))
    return result


def get_document(db: Session, doc_id: int) -> dict[str, Any]:
    doc = db.get(KnowledgeDocument, doc_id)
    if not doc:
        raise ApiError("文档不存在或已删除", 404)
    return _doc_dict(doc, _script_name(db, doc.script_id), with_content=True)


def delete_document(db: Session, doc_id: int) -> dict[str, bool]:
    doc = db.get(KnowledgeDocument, doc_id)
    if not doc:
        raise ApiError("文档不存在或已删除", 404)
    script = db.get(Script, doc.script_id) if doc.script_id else None
    if script and isinstance(script.knowledge_file, dict) and script.knowledge_file.get("docId") == doc.id:
        script.knowledge_file = None
        script.updated_at = now_str()
    stored = doc.stored_path
    db.delete(doc)
    db.commit()
    if stored:
        try:
            (UPLOAD_DIR / stored).unlink(missing_ok=True)
        except OSError:
            pass
    return {"ok": True}


def knowledge_excerpt(db: Session, script: dict[str, Any] | None, query: str = "", limit: int = 1200) -> str:
    """取剧本关联知识文档的摘录（按问题关键词定位上下文窗口），用于注入对话/预览/框架提示词。"""
    if not script:
        return ""
    doc: KnowledgeDocument | None = None
    kf = script.get("knowledgeFile") or {}
    doc_id = kf.get("docId") if isinstance(kf, dict) else None
    if doc_id:
        doc = db.get(KnowledgeDocument, int(doc_id))
    if doc is None and script.get("id"):
        doc = db.scalars(
            select(KnowledgeDocument)
            .where(KnowledgeDocument.script_id == int(script["id"]), KnowledgeDocument.status == "已完成")
            .order_by(KnowledgeDocument.id.desc())
        ).first()
    if doc is None or not doc.content:
        return ""

    content = doc.content
    if len(content) <= limit:
        return content

    q = (query or "").strip()
    if q:
        tokens = re.findall(r"[\u4e00-\u9fa5A-Za-z0-9]{2,}", q)[:8]
        best_pos = -1
        for tok in tokens:
            for piece in (tok[:4], tok[:2]):
                pos = content.find(piece)
                if pos >= 0:
                    best_pos = pos
                    break
            if best_pos >= 0:
                break
        if best_pos >= 0:
            start = max(0, best_pos - limit // 3)
            return content[start : start + limit]
    return content[:limit]
