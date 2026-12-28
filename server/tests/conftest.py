"""pytest 公共配置：使用独立测试库，关闭真实大模型调用。"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

SERVER_DIR = Path(__file__).resolve().parent.parent
if str(SERVER_DIR) not in sys.path:
    sys.path.insert(0, str(SERVER_DIR))

TEST_DB = SERVER_DIR / "data" / "test_education.db"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB.as_posix()}"
os.environ["LLM_API_KEY"] = ""
os.environ["EVAL_DELAY_MS"] = "400"
os.environ["RATE_LIMIT_PER_MIN"] = "100000"
os.environ["LOGIN_RATE_LIMIT_PER_MIN"] = "100000"
os.environ["AUTH_SECRET"] = "test-secret"


@pytest.fixture(scope="session")
def fastapi_app():
    if TEST_DB.exists():
        TEST_DB.unlink()
    from app.main import app  # noqa: PLC0415 - 必须在设置环境变量之后导入

    return app


@pytest.fixture()
def db_session(fastapi_app):
    """每个用例前重置为种子数据，保证用例相互独立。"""
    from app import models  # noqa: F401, PLC0415 - 注册全部表
    from app.database import Base, SessionLocal, engine  # noqa: PLC0415
    from app.seed import reset_and_seed  # noqa: PLC0415

    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        reset_and_seed(db)
        yield db


@pytest.fixture()
def client(fastapi_app, db_session):
    from fastapi.testclient import TestClient  # noqa: PLC0415

    with TestClient(fastapi_app) as c:
        # 默认以教学端演示账号 admin 登录（大部分用例验证教学端 + 教学端可见全部数据）
        res = c.post("/api/auth/login", json={"username": "admin", "password": "123456"})
        assert res.status_code == 200, res.text
        c.headers.update({"Authorization": f"Bearer {res.json()['token']}"})
        yield c


def login_as(client, username: str = "test", password: str = "123456"):
    """切换 TestClient 的登录身份（用于学员范围 / 权限隔离用例）。"""
    res = client.post("/api/auth/login", json={"username": username, "password": password})
    assert res.status_code == 200, res.text
    client.headers.update({"Authorization": f"Bearer {res.json()['token']}"})
    return res.json()["user"]
