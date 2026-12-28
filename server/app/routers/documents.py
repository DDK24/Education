"""知识库接口：文档列表、详情、删除（上传挂在 /api/scripts/{script_id}/upload；全部需要教学端账号）。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import require_teacher
from ..models import User
from ..services import audit_service, document_service

router = APIRouter(prefix="/api", tags=["知识库"], dependencies=[Depends(require_teacher)])


@router.get("/documents")
def list_documents(keyword: str = Query(""), db: Session = Depends(get_db)) -> list[dict]:
    return document_service.list_documents(db, keyword)


@router.get("/documents/{doc_id}")
def get_document(doc_id: int, db: Session = Depends(get_db)) -> dict:
    return document_service.get_document(db, doc_id)


@router.delete("/documents/{doc_id}")
def delete_document(doc_id: int, db: Session = Depends(get_db), user: User = Depends(require_teacher)) -> dict:
    doc = document_service.get_document(db, doc_id)
    result = document_service.delete_document(db, doc_id)
    audit_service.log(db, user, "删除知识文档", doc.get("filename", ""), f"docId={doc_id}")
    return result
