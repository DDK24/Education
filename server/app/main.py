"""FastAPI 应用入口：单进程同时提供 /api 接口与前端页面（server/static）。

启动（完整系统）：
    cd server
    python run.py                      # http://127.0.0.1:8000/ 即完整系统
接口文档：http://127.0.0.1:8000/docs
"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse

from .config import BASE_DIR, settings
from .database import Base, SessionLocal, engine, ensure_light_migrations
from .errors import ApiError
from .middleware import AccessLogMiddleware
from .models import User
from .routers import (
    analytics,
    users,
    asr,
    asr_stream,
    assets,
    assistant,
    auth,
    common,
    compliance,
    courses,
    dashboard,
    documents,
    groups,
    ops,
    roles,
    scripts,
    sessions,
    sop,
    student,
    tasks,
    tts,
    uploads,
)
from .security import DEFAULT_PASSWORD, hash_password
from .seed import ensure_push_seed, ensure_seed

logger = logging.getLogger("education")

# 前端构建产物目录（web 执行 npm run build 后输出到这里）
STATIC_DIR = BASE_DIR / "static"
_RESERVED_PREFIXES = {"api", "docs", "redoc", "openapi.json", "health"}


def _backfill_users(db) -> None:
    """老库升级：补齐演示账号口令哈希与教学端角色，保证升级后无需重置即可登录。"""
    rows = db.query(User).all()
    changed = False
    for u in rows:
        if u.username and (u.name or "").strip() in ("admin [admin]", "test [test]", "张小明 [zhangxm]", "李芳 [lifang]"):
            u.name = (u.name or "").split(" [", 1)[0].strip()
            changed = True
        if u.username and not u.password_hash:
            u.password_hash = hash_password(DEFAULT_PASSWORD)
            changed = True
        if u.username == settings.admin_username and u.role != "admin":
            u.role = "admin"
            changed = True
        # Figma 样张成员数据：姓名、账号、部门、手机号一一对应
        figma_profiles = {
            "admin": ("admin", "金融事业部 / 理财团队", "13800002041"),
            "test": ("test", "金融事业部 / 理财团队", "13900007710"),
            "zhangxm": ("周天", "金融事业部 / 保险团队", "13600003328"),
            "zhoutian": ("周天", "金融事业部 / 保险团队", "13600003328"),
            "lifang": ("林可", "金融事业部 / 理财团队", "13700009012"),
            "linke": ("林可", "金融事业部 / 理财团队", "13700009012"),
        }
        if u.username in ("zhangxm",):
            u.username = "zhoutian"
            changed = True
        if u.username in ("lifang",):
            u.username = "linke"
            changed = True
        if u.username in figma_profiles:
            nm, dept, phone = figma_profiles[u.username]
            if u.username not in ("admin", "test"):
                if u.name != nm:
                    u.name = nm
                    changed = True
            if (u.department or "") != dept:
                u.department = dept
                changed = True
            if (u.phone or "") != phone:
                u.phone = phone
                changed = True
        elif u.username and not (u.department or "").strip():
            u.department = "零售事业部 / 门店团队"
            u.phone = u.phone or "13500006672"
            changed = True
    figma_extra = [
        ("陈小满", "chenxm", "金融事业部 / 保险团队", "13500006671"),
        ("张一鸣", "zhangym", "零售事业部 / 门店团队", "13200004410"),
    ]
    for nm, uname, dept, phone in figma_extra:
        if db.query(User).filter(User.username == uname).first() is None:
            db.add(User(
                name=nm,
                username=uname,
                password_hash=hash_password(DEFAULT_PASSWORD),
                role="student",
                type="学员",
                group_name=dept.split(" / ")[-1],
                phone=phone,
                department=dept,
                is_active=True,
                joined_at="2025-08-27 09:43:12",
            ))
            changed = True
    if changed:
        db.commit()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # 建表 + 轻量列迁移 + 空库时写入演示种子数据
    Base.metadata.create_all(engine)
    ensure_light_migrations()
    with SessionLocal() as db:
        # 先写入空库种子，再做老账号/演示成员回填，避免空库时额外成员占用自增 id 引发冲突
        created = ensure_seed(db)
        _backfill_users(db)
        ensure_push_seed(db)
    if created:
        logger.info("已写入演示种子数据")
    yield


def _register_spa(app: FastAPI) -> None:
    """托管前端单页应用：静态资源直接返回，前端路由（/admin/*、/student/* 等）回退到 index.html。"""

    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa_fallback(full_path: str):
        first = full_path.split("/", 1)[0]
        if first in _RESERVED_PREFIXES:
            raise ApiError(f"接口不存在：GET /{full_path}", 404)

        index_file = STATIC_DIR / "index.html"
        if not index_file.exists():
            raise ApiError(f"接口不存在：GET /{full_path}", 404)

        base = STATIC_DIR.resolve()
        candidate = (base / full_path).resolve()
        # 只允许读取 static 目录内的真实文件，防止路径穿越
        if full_path and candidate.is_file() and base in candidate.parents:
            if full_path.startswith("assets/"):
                return FileResponse(candidate, headers={"Cache-Control": "public, max-age=31536000, immutable"})
            return FileResponse(candidate)

        # 其余路径交给前端路由（history 模式）处理
        return FileResponse(index_file, headers={"Cache-Control": "no-cache"})


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version="0.2.0",
        description=(
            "智能陪练系统演示版（FastAPI + SQLite + Vue 3 单进程托管）。\n\n"
            "- 页面入口：http://127.0.0.1:8000/ （前端构建产物位于 server/static）\n"
            "- 接口前缀：/api；除 /api/auth/* 与 /health 外均需登录（Bearer token）\n"
            "- 演示账号：admin（教学端）/ test（学员端），初始口令 123456"
        ),
        lifespan=lifespan,
    )

    allow_all = "*" in settings.cors_origins
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"] if allow_all else list(settings.cors_origins),
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(
        AccessLogMiddleware,
        limit=settings.rate_limit_per_min,
        login_limit=settings.login_rate_limit_per_min,
    )

    @app.exception_handler(ApiError)
    async def handle_api_error(_request: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(status_code=exc.status, content={"message": exc.message, "code": exc.status})

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(_request: Request, exc: RequestValidationError) -> JSONResponse:
        message = "参数校验失败"
        try:
            first = exc.errors()[0]
            loc = ".".join(str(x) for x in first.get("loc", [])[1:])
            message = f"参数校验失败：{loc} {first.get('msg', '')}".strip()
        except Exception:  # noqa: BLE001
            pass
        return JSONResponse(status_code=422, content={"message": message, "code": 422})

    for module in (
        common,
        users,
        auth,
        dashboard,
        roles,
        scripts,
        documents,
        assistant,
        tasks,
        student,
        sessions,
        tts,
        asr,
        asr_stream,
        groups,
        compliance,
        uploads,
        courses,
        assets,
        sop,
        analytics,
        ops,
    ):
        app.include_router(module.router)

    # 必须在全部 API 路由之后注册，保证 /api 与 /docs 优先匹配
    _register_spa(app)
    return app


app = create_app()
