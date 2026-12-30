"""数据库引擎、会话工厂与声明基类。"""
from __future__ import annotations

from pathlib import Path

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import settings


def _ensure_sqlite_dir(url: str) -> None:
    if url.startswith("sqlite:///") and ":memory:" not in url:
        raw = url[len("sqlite:///") :]
        Path(raw).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)


_ensure_sqlite_dir(settings.database_url)

_is_sqlite = settings.database_url.startswith("sqlite")
engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False} if _is_sqlite else {},
    future=True,
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, class_=Session)


class Base(DeclarativeBase):
    pass


def get_db():
    """FastAPI 依赖：每请求一个数据库会话。"""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def ensure_light_migrations() -> None:
    """演示版轻量迁移：为已存在的 SQLite 库补齐新增列（生产环境应使用 Alembic）。"""
    if not _is_sqlite:
        return
    insp = inspect(engine)
    if "practice_sessions" not in insp.get_table_names():
        return
    cols = {c["name"] for c in insp.get_columns("practice_sessions")}
    with engine.begin() as conn:
        if "user_id" not in cols:
            conn.execute(text("ALTER TABLE practice_sessions ADD COLUMN user_id INTEGER DEFAULT 4"))

    # 第二批：登录/角色/分组、剧本高级设置
    user_cols = {c["name"] for c in insp.get_columns("users")}
    with engine.begin() as conn:
        if "password_hash" not in user_cols:
            conn.execute(text("ALTER TABLE users ADD COLUMN password_hash VARCHAR(200) DEFAULT ''"))
        if "role" not in user_cols:
            conn.execute(text("ALTER TABLE users ADD COLUMN role VARCHAR(20) DEFAULT 'student'"))
        if "group_name" not in user_cols:
            conn.execute(text("ALTER TABLE users ADD COLUMN group_name VARCHAR(60) DEFAULT '未分组'"))
        if "phone" not in user_cols:
            conn.execute(text("ALTER TABLE users ADD COLUMN phone VARCHAR(30) DEFAULT ''"))
        if "department" not in user_cols:
            conn.execute(text("ALTER TABLE users ADD COLUMN department VARCHAR(120) DEFAULT ''"))
        if "is_active" not in user_cols:
            conn.execute(text("ALTER TABLE users ADD COLUMN is_active BOOLEAN DEFAULT 1"))
    if "scripts" in insp.get_table_names():
        script_cols = {c["name"] for c in insp.get_columns("scripts")}
        with engine.begin() as conn:
            if "advanced" not in script_cols:
                conn.execute(text("ALTER TABLE scripts ADD COLUMN advanced JSON DEFAULT '{}'"))

    # 学员语音消息保留原始录音地址，用于消息后回放
    if "dialog_turns" in insp.get_table_names():
        turn_cols = {c["name"] for c in insp.get_columns("dialog_turns")}
        with engine.begin() as conn:
            if "audio_url" not in turn_cols:
                conn.execute(text("ALTER TABLE dialog_turns ADD COLUMN audio_url VARCHAR(300) DEFAULT ''"))

    # 学员进度按 (task_id, user_id) 隔离：旧表只有 task_id 主键，需要重建并按历史会话回填
    if "learner_progress" in insp.get_table_names():
        lp_cols = {c["name"] for c in insp.get_columns("learner_progress")}
        if "user_id" not in lp_cols:
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE learner_progress RENAME TO learner_progress_old"))
                conn.execute(
                    text(
                        "CREATE TABLE learner_progress ("
                        "task_id INTEGER NOT NULL, user_id INTEGER NOT NULL, "
                        "completed_times INTEGER NOT NULL DEFAULT 0, updated_at VARCHAR(32), "
                        "PRIMARY KEY (task_id, user_id))"
                    )
                )
                if "practice_sessions" in insp.get_table_names():
                    conn.execute(
                        text(
                            "INSERT INTO learner_progress (task_id, user_id, completed_times, updated_at) "
                            "SELECT task_id, COALESCE(user_id, 0), COUNT(*), MAX(created_at) "
                            "FROM practice_sessions WHERE status IN ('reported','ended') "
                            "GROUP BY task_id, COALESCE(user_id, 0)"
                        )
                    )
                conn.execute(text("DROP TABLE learner_progress_old"))

    # 第三批：任务自动推送、SOP 随机出题计划
    if "tasks" in insp.get_table_names():
        task_cols = {c["name"] for c in insp.get_columns("tasks")}
        with engine.begin() as conn:
            if "auto_push" not in task_cols:
                conn.execute(text("ALTER TABLE tasks ADD COLUMN auto_push BOOLEAN DEFAULT 0"))
    if "sop_sessions" in insp.get_table_names():
        sop_cols = {c["name"] for c in insp.get_columns("sop_sessions")}
        with engine.begin() as conn:
            if "node_plan" not in sop_cols:
                conn.execute(text("ALTER TABLE sop_sessions ADD COLUMN node_plan JSON DEFAULT '[]'"))
