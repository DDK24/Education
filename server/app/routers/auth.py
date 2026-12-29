"""登录与当前用户接口（轻量账号密码 + 签名 token）。"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user, user_to_dict
from ..errors import ApiError
from ..models import User
from ..schemas import LoginRequest
from ..security import DEFAULT_PASSWORD, create_token, verify_password
from ..services import audit_service

router = APIRouter(prefix="/api/auth", tags=["登录"])


@router.post("/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> dict:
    username = (payload.username or "").strip()
    password = payload.password or ""
    if not username or not password:
        raise ApiError("请输入账号和密码")
    user = db.scalar(select(User).where(User.username == username))
    if user is None or user.role == "org" or not verify_password(password, user.password_hash):
        audit_service.log(db, None, "登录失败", username, "账号或密码错误")
        raise ApiError("账号或密码错误", 401)
    if not bool(getattr(user, "is_active", True)):
        raise ApiError("账号已停用，请联系管理员", 403)
    portal = (payload.portal or "").strip().lower()
    if portal in ("teacher", "admin") and user.role not in ("teacher", "admin"):
        raise ApiError("该账号是学员账号，请切换到「学员端」登录", 403)
    if portal == "student" and user.role != "student":
        raise ApiError("该账号是教学端账号，请切换到「教学端」登录", 403)
    token = create_token(user.id, user.username or username, user.role)
    audit_service.log(db, user, "登录成功", "教学端" if user.role in ("teacher", "admin") else "学员端", "")
    return {"token": token, "user": user_to_dict(user)}


@router.get("/me")
def me(user: User = Depends(get_current_user)) -> dict:
    return user_to_dict(user)


@router.get("/demo-accounts")
def demo_accounts(db: Session = Depends(get_db)) -> dict:
    """登录页演示账号列表（仅用于演示环境快速切换身份，不含口令哈希）。"""
    rows = db.scalars(select(User).where(User.username.is_not(None)).order_by(User.id)).all()
    accounts = [
        {
            "username": u.username,
            "name": u.name,
            "role": u.role,
            "roleLabel": "教学端" if u.role in ("teacher", "admin") else "学员端",
            "group": u.group_name or "未分组",
        }
        for u in rows
        if u.role != "org" and u.password_hash
    ]
    return {"accounts": accounts, "defaultPassword": DEFAULT_PASSWORD}
