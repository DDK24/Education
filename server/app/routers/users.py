"""账号、组织、权限与评分规则管理接口（配置中心 / 账号弹层）。"""
from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import get_current_user, require_teacher, role_label, user_to_dict
from ..errors import ApiError
from ..models import AppSetting, User
from ..schemas import _Flexible
from ..security import DEFAULT_PASSWORD, hash_password, verify_password


class UserCreate(_Flexible):
    name: str = ""
    username: str = ""
    password: str = ""
    role: str = "student"
    group: str = ""
    department: str = ""
    phone: str = ""


class UserUpdate(_Flexible):
    name: str | None = None
    username: str | None = None
    role: str | None = None
    group: str | None = None
    department: str | None = None
    phone: str | None = None
    active: bool | None = None


class UserPassword(_Flexible):
    password: str = ""


class ProfileUpdate(_Flexible):
    name: str | None = None
    phone: str | None = None
    department: str | None = None


class PasswordChange(_Flexible):
    oldPassword: str = ""
    newPassword: str = ""


class SettingPayload(_Flexible):
    value: dict = {}


router = APIRouter(prefix="/api", tags=["账号与配置"])

ROLE_ORDER = {"admin": 0, "teacher": 1, "student": 2}
DEFAULT_SCORING = {
    "passScore": 60,
    "requiredTimes": 10,
    "maxDurationMin": 30,
    "autoEvaluate": True,
    "autoBlock": True,
}
DEFAULT_PERMISSIONS = {
    "admin": ["知识库", "剧本配置", "会话任务", "合规与审计", "数据中心", "配置中心"],
    "teacher": ["知识库", "剧本配置", "会话任务", "数据中心"],
    "student": ["学员首页", "大模型陪练", "练习记录"],
}


def _get_setting(db: Session, key: str, default: dict) -> dict:
    row = db.get(AppSetting, key)
    if not row or not isinstance(row.value, dict):
        return dict(default)
    return {**default, **row.value}


def _save_setting(db: Session, key: str, value: dict) -> dict:
    row = db.get(AppSetting, key)
    if row is None:
        row = AppSetting(key=key, value=value)
        db.add(row)
    else:
        row.value = value
    db.commit()
    return value


def _user_item(u: User, task_count: int | None = None) -> dict:
    d = user_to_dict(u)
    d["status"] = "启用" if d.get("active") else "停用"
    d["org"] = (u.department or "").split("/")[0].strip() or "未分配机构"
    return d


def _normalize_dept(value: str | None) -> str:
    return " / ".join(p.strip() for p in (value or "").split("/") if p.strip())


@router.get("/users")
def list_users(db: Session = Depends(get_db), _: User = Depends(require_teacher)) -> list[dict]:
    rows = db.scalars(select(User).order_by(User.id)).all()
    rows = sorted(rows, key=lambda u: (ROLE_ORDER.get(u.role, 9), u.id))
    return [_user_item(u) for u in rows]


@router.post("/users")
def create_user(payload: UserCreate, db: Session = Depends(get_db), _: User = Depends(require_teacher)) -> dict:
    username = (payload.username or "").strip()
    name = (payload.name or "").strip() or username
    if not username:
        raise ApiError("请输入账号")
    if not name:
        raise ApiError("请输入姓名")
    if db.scalar(select(User).where(User.username == username)):
        raise ApiError("该账号已存在，请更换账号名")
    role = payload.role if payload.role in ("admin", "teacher", "student") else "student"
    dept = _normalize_dept(payload.department)
    group = (payload.group or "").strip() or (dept.split("/")[-1].strip() if dept else "未分组")
    pwd = payload.password or DEFAULT_PASSWORD
    if len(pwd) < 6:
        raise ApiError("密码至少 6 位")
    user = User(
        name=name,
        username=username,
        password_hash=hash_password(pwd),
        role=role,
        type="学员" if role == "student" else "教学",
        group_name=group,
        department=dept,
        phone=(payload.phone or "").strip(),
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return _user_item(user)


@router.put("/users/{user_id}")
def update_user(user_id: int, payload: UserUpdate, db: Session = Depends(get_db), _: User = Depends(require_teacher)) -> dict:
    user = db.get(User, user_id)
    if not user:
        raise ApiError("账号不存在", 404)
    if payload.username is not None and payload.username.strip() and payload.username.strip() != user.username:
        exists = db.scalar(select(User).where(User.username == payload.username.strip(), User.id != user_id))
        if exists:
            raise ApiError("该账号名已被使用")
        user.username = payload.username.strip()
    if payload.name is not None and payload.name.strip():
        user.name = payload.name.strip()
    if payload.role in ("admin", "teacher", "student"):
        user.role = payload.role
        user.type = "学员" if payload.role == "student" else "教学"
    if payload.department is not None:
        user.department = _normalize_dept(payload.department)
    if payload.group is not None:
        user.group_name = payload.group.strip() or "未分组"
    if payload.phone is not None:
        user.phone = payload.phone.strip()
    if payload.active is not None:
        user.is_active = bool(payload.active)
    db.commit()
    db.refresh(user)
    return _user_item(user)


@router.post("/users/{user_id}/toggle")
def toggle_user(user_id: int, db: Session = Depends(get_db), me: User = Depends(require_teacher)) -> dict:
    user = db.get(User, user_id)
    if not user:
        raise ApiError("账号不存在", 404)
    if user.id == me.id:
        raise ApiError("不能停用当前登录账号")
    user.is_active = not bool(user.is_active)
    db.commit()
    db.refresh(user)
    return _user_item(user)


@router.post("/users/{user_id}/reset-password")
def reset_user_password(user_id: int, payload: UserPassword, db: Session = Depends(get_db), _: User = Depends(require_teacher)) -> dict:
    user = db.get(User, user_id)
    if not user:
        raise ApiError("账号不存在", 404)
    pwd = (payload.password or DEFAULT_PASSWORD).strip()
    if len(pwd) < 6:
        raise ApiError("密码至少 6 位")
    user.password_hash = hash_password(pwd)
    db.commit()
    return {"ok": True}


@router.delete("/users/{user_id}")
def delete_user(user_id: int, db: Session = Depends(get_db), me: User = Depends(require_teacher)) -> dict:
    user = db.get(User, user_id)
    if not user:
        raise ApiError("账号不存在", 404)
    if user.id == me.id:
        raise ApiError("不能删除当前登录账号")
    user.is_active = False
    user.password_hash = ""
    db.commit()
    return {"ok": True}


# ----------------------------- 个人资料 / 修改密码 ----------------------------- #
@router.put("/auth/profile")
def update_profile(payload: ProfileUpdate, db: Session = Depends(get_db), me: User = Depends(get_current_user)) -> dict:
    if payload.name is not None and payload.name.strip():
        me.name = payload.name.strip()
    if payload.phone is not None:
        me.phone = payload.phone.strip()
    if payload.department is not None and payload.department.strip():
        me.department = _normalize_dept(payload.department)
    db.commit()
    db.refresh(me)
    return user_to_dict(me)


@router.post("/auth/password")
def change_password(payload: PasswordChange, db: Session = Depends(get_db), me: User = Depends(get_current_user)) -> dict:
    if not verify_password(payload.oldPassword, me.password_hash):
        raise ApiError("原密码不正确")
    if len(payload.newPassword or "") < 6:
        raise ApiError("新密码至少 6 位")
    me.password_hash = hash_password(payload.newPassword)
    db.commit()
    return {"ok": True}


# ----------------------------- 评分规则 / 权限 / 组织架构 ----------------------------- #
@router.get("/config/scoring")
def get_scoring(db: Session = Depends(get_db), _: User = Depends(require_teacher)) -> dict:
    return _get_setting(db, "scoring_rules", DEFAULT_SCORING)


@router.put("/config/scoring")
def save_scoring(payload: SettingPayload, db: Session = Depends(get_db), _: User = Depends(require_teacher)) -> dict:
    base = _get_setting(db, "scoring_rules", DEFAULT_SCORING)
    value = {**base, **(payload.value or {})}
    try:
        value["passScore"] = max(0, min(100, int(value.get("passScore", 60))))
        value["requiredTimes"] = max(1, int(value.get("requiredTimes", 10)))
        value["maxDurationMin"] = max(0, int(value.get("maxDurationMin", 30)))
    except (TypeError, ValueError):
        raise ApiError("评分规则数值不合法")
    value["autoEvaluate"] = bool(value.get("autoEvaluate", True))
    value["autoBlock"] = bool(value.get("autoBlock", True))
    return _save_setting(db, "scoring_rules", value)


@router.get("/config/permissions")
def get_permissions(db: Session = Depends(get_db), _: User = Depends(require_teacher)) -> dict:
    saved = _get_setting(db, "role_permissions", DEFAULT_PERMISSIONS)
    rows = db.scalars(select(User)).all()
    counts = {"admin": 0, "teacher": 0, "student": 0}
    for u in rows:
        if u.role in counts and u.username:
            counts[u.role] += 1
    meta = {
        "admin": {"label": "教学管理员", "desc": "拥有教学端全部权限"},
        "teacher": {"label": "培训师", "desc": "负责内容配置与任务发布"},
        "student": {"label": "学员", "desc": "仅可进入学员端对练"},
    }
    roles = []
    for key in ("admin", "teacher", "student"):
        perms = saved.get(key) if isinstance(saved.get(key), list) else DEFAULT_PERMISSIONS[key]
        roles.append({"key": key, "label": meta[key]["label"], "desc": meta[key]["desc"], "count": counts[key], "permissions": perms})
    return {"roles": roles, "allPermissions": ["知识库", "剧本配置", "会话任务", "合规与审计", "智能运营", "数据中心", "配置中心", "学员首页", "大模型陪练", "练习记录"]}


@router.put("/config/permissions")
def save_permissions(payload: SettingPayload, db: Session = Depends(get_db), _: User = Depends(require_teacher)) -> dict:
    saved = _get_setting(db, "role_permissions", DEFAULT_PERMISSIONS)
    incoming = payload.value or {}
    for key in ("admin", "teacher", "student"):
        if key in incoming and isinstance(incoming[key], list):
            saved[key] = [str(x) for x in incoming[key]]
    return _save_setting(db, "role_permissions", saved)


@router.get("/config/departments")
def get_departments(db: Session = Depends(get_db), _: User = Depends(require_teacher)) -> dict:
    rows = db.scalars(select(User)).all()
    tree: dict[str, dict[str, int]] = {}
    for u in rows:
        if not u.username:
            continue
        dept = (u.department or "未分配机构").strip()
        parts = [p.strip() for p in dept.split("/") if p.strip()]
        if not parts:
            parts = ["未分配机构"]
        org = parts[0]
        team = parts[1] if len(parts) > 1 else ""
        tree.setdefault(org, {})
        tree[org][team] = tree[org].get(team, 0) + 1
    extra = _get_setting(db, "departments", {"orgs": [], "teams": {}})
    for org in extra.get("orgs", []):
        tree.setdefault(org, {})
    for org, teams in (extra.get("teams") or {}).items():
        tree.setdefault(org, {})
        for team in teams:
            tree[org].setdefault(team, 0)
    result = []
    for org, teams in tree.items():
        team_list = [{"name": t, "count": c} for t, c in teams.items() if t]
        result.append({"name": org, "count": sum(teams.values()), "teams": team_list})
    total = len([u for u in rows if u.username])
    return {"total": total, "orgs": result}


@router.post("/config/departments")
def add_department(payload: SettingPayload, db: Session = Depends(get_db), _: User = Depends(require_teacher)) -> dict:
    value = payload.value or {}
    org = str(value.get("org") or "").strip()
    team = str(value.get("team") or "").strip()
    if not org:
        raise ApiError("请输入部门名称")
    extra = _get_setting(db, "departments", {"orgs": [], "teams": {}})
    orgs = list(extra.get("orgs") or [])
    teams = dict(extra.get("teams") or {})
    if team:
        teams.setdefault(org, [])
        if team not in teams[org]:
            teams[org].append(team)
    elif org not in orgs:
        orgs.append(org)
    _save_setting(db, "departments", {"orgs": orgs, "teams": teams})
    return {"ok": True}
