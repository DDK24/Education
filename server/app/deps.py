"""鉴权依赖：解析 Bearer token、加载当前用户，并校验教学端 / 会话访问权限。"""
from __future__ import annotations

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from .database import get_db
from .errors import ApiError
from .models import PracticeSession, User
from .security import decode_token

TEACHER_ROLES = ("teacher", "admin")


def _extract_token(request: Request) -> str | None:
    raw = request.headers.get("authorization") or request.headers.get("Authorization") or ""
    if raw.lower().startswith("bearer "):
        return raw[7:].strip()
    # 导出下载等无法带 Header 的场景支持 query token
    token = request.query_params.get("token")
    return token.strip() if token else None


def get_current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token = _extract_token(request)
    payload = decode_token(token)
    if not payload:
        raise ApiError("请先登录", 401)
    user = db.get(User, int(payload.get("uid") or 0))
    if not user:
        raise ApiError("登录已失效，请重新登录", 401)
    return user


def get_optional_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    payload = decode_token(_extract_token(request))
    if not payload:
        return None
    return db.get(User, int(payload.get("uid") or 0))


def require_teacher(user: User = Depends(get_current_user)) -> User:
    if user.role not in TEACHER_ROLES:
        raise ApiError("仅教学端账号可执行该操作", 403)
    return user


def is_teacher(user: User | None) -> bool:
    return bool(user and user.role in TEACHER_ROLES)


def user_to_dict(user: User) -> dict:
    return {
        "id": user.id,
        "name": user.name,
        "username": user.username or "",
        "role": user.role,
        "type": user.type,
        "group": user.group_name or "未分组",
    }


def require_session_access(
    session_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> PracticeSession:
    """校验会话归属：学员只能访问自己的会话，教学端可查看全部。"""
    session = db.get(PracticeSession, session_id)
    if not session:
        raise ApiError("练习会话不存在或已过期", 404)
    if not is_teacher(user) and int(session.user_id or 0) != user.id:
        raise ApiError("无权访问他人的练习会话", 403)
    return session
