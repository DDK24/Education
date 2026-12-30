"""SQLAlchemy 数据模型。

表清单：
  users            用户 / 组织机构（任务范围选择用，后续接入登录后扩展）
  roles            角色库（客户画像：性别、头像、音色、标签、描述）
  scripts          剧本（场景、会话框架、能力雷达；嵌套结构用 JSON 存储）
  script_roles     剧本 ↔ 角色 关联（保持顺序）
  tasks            任务（绑定剧本，创建时固化 script_snapshot 快照）
  learner_progress 学员任务进度（已完成次数；达标状态由次数与要求实时推导）
  practice_sessions 练习会话（状态机：live / paused / evaluating / reported）
  dialog_turns     会话轮次（学员与 AI 的每一句话，含打断标记）
  evaluations      评价报告（整份报告以 JSON 固化，保证历史可复现）
  session_feedbacks 学员对报告的反馈
  ai_call_logs     AI 调用日志（场景、供应商、耗时、是否降级）
  knowledge_documents 知识库文档（解析后的纯文本）
  groups           分组（剧本 / 任务）
  compliance_logs  合规红线词命中记录
  audit_logs       操作审计日志
  courses          公开课（课程管理）
  course_learners  公开课学习记录（按学员去重统计学习人数）
  knowledge_assets 知识库资产（素材库 / 试题库 / 案例库）
  sop_scripts      SOP 流程剧本（节点 / 分支跳转 / 评分规则）
  sop_sessions     SOP 对练会话（得分 / 步骤日志 / 回看）
  push_campaigns   智能运营 · 学习推送（对象 / 通道 / 触达与打开 / 状态）
"""
from __future__ import annotations

from datetime import datetime

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


def now_str() -> str:
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class User(Base):
    __tablename__ = "users"
    __table_args__ = {"sqlite_autoincrement": True}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    username: Mapped[str | None] = mapped_column(String(80), nullable=True)
    type: Mapped[str] = mapped_column(String(20), default="学员")  # 机构 / 学员
    joined_at: Mapped[str] = mapped_column(String(32), default=now_str)
    password_hash: Mapped[str] = mapped_column(String(200), default="")
    role: Mapped[str] = mapped_column(String(20), default="student")  # teacher / admin / student
    group_name: Mapped[str] = mapped_column(String(60), default="未分组")
    phone: Mapped[str] = mapped_column(String(30), default="")
    department: Mapped[str] = mapped_column(String(120), default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)


class AppSetting(Base):
    __tablename__ = "app_settings"

    key: Mapped[str] = mapped_column(String(80), primary_key=True)
    value: Mapped[dict] = mapped_column(JSON, default=dict)


class Role(Base):
    __tablename__ = "roles"
    __table_args__ = {"sqlite_autoincrement": True}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    gender: Mapped[str] = mapped_column(String(10), default="未知")
    group_name: Mapped[str] = mapped_column(String(60), default="未分组")
    avatar: Mapped[str] = mapped_column(String(40), default="a01")
    voice: Mapped[str] = mapped_column(String(60), default="小刚")
    description: Mapped[str] = mapped_column(Text, default="")
    tags: Mapped[list] = mapped_column(JSON, default=list)
    custom_fields: Mapped[list] = mapped_column(JSON, default=list)
    builtin: Mapped[bool] = mapped_column(Boolean, default=False)


class Script(Base):
    __tablename__ = "scripts"
    __table_args__ = {"sqlite_autoincrement": True}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    group_name: Mapped[str] = mapped_column(String(60), default="未分组")
    agent_category: Mapped[str] = mapped_column(String(60), default="通用")
    agent_key: Mapped[str] = mapped_column(String(60), default="online_cs")
    agent_name: Mapped[str] = mapped_column(String(80), default="线上客服")
    scene: Mapped[dict] = mapped_column(JSON, default=dict)
    knowledge_file: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    script_tags: Mapped[list] = mapped_column(JSON, default=list)
    customer_tags: Mapped[list] = mapped_column(JSON, default=list)
    framework: Mapped[dict] = mapped_column(JSON, default=dict)
    rubric: Mapped[dict] = mapped_column(JSON, default=dict)
    advanced: Mapped[dict] = mapped_column(JSON, default=dict)
    creator: Mapped[str] = mapped_column(String(60), default="test")
    created_at: Mapped[str] = mapped_column(String(32), default=now_str)
    updated_at: Mapped[str] = mapped_column(String(32), default=now_str)


class ScriptRole(Base):
    __tablename__ = "script_roles"

    script_id: Mapped[int] = mapped_column(Integer, ForeignKey("scripts.id"), primary_key=True)
    role_id: Mapped[int] = mapped_column(Integer, ForeignKey("roles.id"), primary_key=True)
    position: Mapped[int] = mapped_column(Integer, default=0)


class Task(Base):
    __tablename__ = "tasks"
    __table_args__ = {"sqlite_autoincrement": True}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    script_id: Mapped[int] = mapped_column(Integer, ForeignKey("scripts.id"))
    mode: Mapped[str] = mapped_column(String(20), default="realtime")  # realtime / sentence / text
    status: Mapped[str] = mapped_column(String(20), default="进行中")
    desc: Mapped[str] = mapped_column(Text, default="")
    background: Mapped[str] = mapped_column(Text, default="")
    cover: Mapped[str] = mapped_column(String(30), default="cover1")
    group_name: Mapped[str] = mapped_column(String(60), default="未分组")
    required_times: Mapped[int] = mapped_column(Integer, default=10)
    pass_score: Mapped[int] = mapped_column(Integer, default=60)
    end_time: Mapped[str] = mapped_column(String(32), default="2099-12-30 23:59")
    practiced_count: Mapped[int] = mapped_column(Integer, default=0)
    node_hint: Mapped[bool] = mapped_column(Boolean, default=True)
    speech_hint: Mapped[bool] = mapped_column(Boolean, default=True)
    allow_evaluation: Mapped[bool] = mapped_column(Boolean, default=True)
    auto_push: Mapped[bool] = mapped_column(Boolean, default=False)
    scope_users: Mapped[list] = mapped_column(JSON, default=list)
    default_role_id: Mapped[int] = mapped_column(Integer, default=101)
    # 任务创建时固化的剧本快照：之后即使剧本被编辑，历史任务与报告仍按当时配置执行
    script_snapshot: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[str] = mapped_column(String(32), default=now_str)
    updated_at: Mapped[str] = mapped_column(String(32), default=now_str)


class LearnerProgress(Base):
    __tablename__ = "learner_progress"

    task_id: Mapped[int] = mapped_column(Integer, ForeignKey("tasks.id"), primary_key=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), primary_key=True)
    completed_times: Mapped[int] = mapped_column(Integer, default=0)
    updated_at: Mapped[str] = mapped_column(String(32), default=now_str)


class PracticeSession(Base):
    __tablename__ = "practice_sessions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    task_id: Mapped[int] = mapped_column(Integer, ForeignKey("tasks.id"), index=True)
    script_id: Mapped[int] = mapped_column(Integer)
    role_id: Mapped[int] = mapped_column(Integer)
    mode: Mapped[str] = mapped_column(String(20), default="realtime")
    status: Mapped[str] = mapped_column(String(20), default="live")
    # 练习学员（演示版无登录，默认记到 4 号演示学员 test；接入登录后改为当前用户）
    user_id: Mapped[int] = mapped_column(Integer, default=4)
    started_at: Mapped[int] = mapped_column(BigInteger, default=0)  # epoch ms（当前段计时起点）
    elapsed_before_pause: Mapped[int] = mapped_column(BigInteger, default=0)
    ended_at: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    evaluating_since: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    stage_index: Mapped[int] = mapped_column(Integer, default=0)
    # 会话上下文快照：task / script / role / roles / dialogue
    context: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[str] = mapped_column(String(32), default=now_str)


class DialogTurn(Base):
    __tablename__ = "dialog_turns"
    __table_args__ = (UniqueConstraint("session_id", "seq", name="uq_turn_seq"),)

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    session_id: Mapped[str] = mapped_column(String(64), ForeignKey("practice_sessions.id"), index=True)
    seq: Mapped[int] = mapped_column(Integer, default=0)
    speaker: Mapped[str] = mapped_column(String(16))  # ai / student
    text: Mapped[str] = mapped_column(Text)
    at: Mapped[int] = mapped_column(BigInteger, default=0)
    interrupted: Mapped[bool] = mapped_column(Boolean, default=False)
    audio_url: Mapped[str] = mapped_column(String(300), default="")


class Evaluation(Base):
    __tablename__ = "evaluations"
    __table_args__ = {"sqlite_autoincrement": True}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    task_id: Mapped[int] = mapped_column(Integer, index=True)
    total_score: Mapped[int] = mapped_column(Integer, default=0)
    pass_result: Mapped[str] = mapped_column(String(16), default="failed")
    payload: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[str] = mapped_column(String(32), default=now_str)


class SessionFeedback(Base):
    __tablename__ = "session_feedbacks"
    __table_args__ = {"sqlite_autoincrement": True}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[str] = mapped_column(String(64), index=True)
    rating: Mapped[int] = mapped_column(Integer, default=0)
    comment: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[str] = mapped_column(String(32), default=now_str)


class AiCallLog(Base):
    __tablename__ = "ai_call_logs"
    __table_args__ = {"sqlite_autoincrement": True}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    scene: Mapped[str] = mapped_column(String(40))  # polish / framework / preview / dialogue
    provider: Mapped[str] = mapped_column(String(16), default="demo")  # llm / demo
    ok: Mapped[bool] = mapped_column(Boolean, default=True)
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    detail: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[str] = mapped_column(String(32), default=now_str)


class KnowledgeDocument(Base):
    """知识库文档：上传的话术/产品资料，解析出纯文本供对话提示词引用。"""

    __tablename__ = "knowledge_documents"
    __table_args__ = {"sqlite_autoincrement": True}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    script_id: Mapped[int | None] = mapped_column(Integer, index=True, nullable=True)
    filename: Mapped[str] = mapped_column(String(255))
    stored_path: Mapped[str] = mapped_column(String(255), default="")
    ext: Mapped[str] = mapped_column(String(16), default="")
    size: Mapped[int] = mapped_column(Integer, default=0)
    chars: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20), default="已完成")
    content: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[str] = mapped_column(String(32), default=now_str)


class Group(Base):
    """分组字典：剧本 / 任务侧边栏的分组（未分组为内置）。"""

    __tablename__ = "groups"
    __table_args__ = {"sqlite_autoincrement": True}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    kind: Mapped[str] = mapped_column(String(20))  # script / task
    name: Mapped[str] = mapped_column(String(60))
    created_at: Mapped[str] = mapped_column(String(32), default=now_str)


class ComplianceLog(Base):
    """合规红线词命中留痕（学员输入或 AI 输出）。"""

    __tablename__ = "compliance_logs"
    __table_args__ = {"sqlite_autoincrement": True}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    source: Mapped[str] = mapped_column(String(16), default="student")  # student / ai
    action: Mapped[str] = mapped_column(String(16), default="blocked")  # blocked / flagged
    matched: Mapped[list] = mapped_column(JSON, default=list)
    text: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[str] = mapped_column(String(32), default=now_str)


class AuditLog(Base):
    """操作审计日志：登录、删除、导出、上传等关键动作留痕。"""

    __tablename__ = "audit_logs"
    __table_args__ = {"sqlite_autoincrement": True}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    actor_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    actor_name: Mapped[str] = mapped_column(String(80), default="")
    action: Mapped[str] = mapped_column(String(60), default="")
    target: Mapped[str] = mapped_column(String(120), default="")
    detail: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[str] = mapped_column(String(32), default=now_str)


class Course(Base):
    """公开课：可发布给学员学习（课程管理）。"""

    __tablename__ = "courses"
    __table_args__ = {"sqlite_autoincrement": True}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(120))
    category: Mapped[str] = mapped_column(String(60), default="通用")
    course_type: Mapped[str] = mapped_column(String(40), default="视频")  # 视频 / 文档 / 图文 / 音频
    chapter_count: Mapped[int] = mapped_column(Integer, default=1)
    file_format: Mapped[str] = mapped_column(String(20), default="视频")
    audience: Mapped[str] = mapped_column(String(40), default="所有人")
    status: Mapped[str] = mapped_column(String(20), default="草稿")  # 草稿 / 已发布 / 已下架
    description: Mapped[str] = mapped_column(Text, default="")
    content: Mapped[str] = mapped_column(Text, default="")
    learners: Mapped[int] = mapped_column(Integer, default=0)
    creator: Mapped[str] = mapped_column(String(60), default="admin")
    created_at: Mapped[str] = mapped_column(String(32), default=now_str)
    updated_at: Mapped[str] = mapped_column(String(32), default=now_str)


class CourseCategory(Base):
    """公开课分类字典：课程管理「分类管理」Tab 维护。"""

    __tablename__ = "course_categories"
    __table_args__ = {"sqlite_autoincrement": True}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(60), unique=True)
    sort: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[str] = mapped_column(String(32), default=now_str)


class CourseLearner(Base):
    __tablename__ = "course_learners"
    __table_args__ = (UniqueConstraint("course_id", "user_id", name="uq_course_learner"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    course_id: Mapped[int] = mapped_column(Integer, index=True)
    user_id: Mapped[int] = mapped_column(Integer, index=True)
    created_at: Mapped[str] = mapped_column(String(32), default=now_str)


class KnowledgeAsset(Base):
    """知识库资产：素材库 / 试题库 / 案例库。"""

    __tablename__ = "knowledge_assets"
    __table_args__ = {"sqlite_autoincrement": True}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    kind: Mapped[str] = mapped_column(String(20), default="material")  # material / question / case
    title: Mapped[str] = mapped_column(String(160))
    category: Mapped[str] = mapped_column(String(60), default="通用")
    content: Mapped[str] = mapped_column(Text, default="")
    options: Mapped[list] = mapped_column(JSON, default=list)
    answer: Mapped[str] = mapped_column(Text, default="")
    file_format: Mapped[str] = mapped_column(String(20), default="文档")
    tags: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[str] = mapped_column(String(32), default=now_str)


class SopScript(Base):
    """SOP 流程剧本：节点、分支跳转与评分规则以 JSON 存储。"""

    __tablename__ = "sop_scripts"
    __table_args__ = {"sqlite_autoincrement": True}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120))
    scene: Mapped[str] = mapped_column(String(80), default="通用业务场景")
    description: Mapped[str] = mapped_column(Text, default="")
    status: Mapped[str] = mapped_column(String(20), default="草稿")  # 草稿 / 启用
    config: Mapped[dict] = mapped_column(JSON, default=dict)  # {passScore, intro}
    nodes: Mapped[list] = mapped_column(JSON, default=list)
    creator: Mapped[str] = mapped_column(String(60), default="admin")
    created_at: Mapped[str] = mapped_column(String(32), default=now_str)
    updated_at: Mapped[str] = mapped_column(String(32), default=now_str)


class SopSession(Base):
    """SOP 对练 / 考试会话：当前节点、累计得分与步骤日志（支持回看）。"""

    __tablename__ = "sop_sessions"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    sop_id: Mapped[int] = mapped_column(Integer, index=True)
    sop_name: Mapped[str] = mapped_column(String(120), default="")
    user_id: Mapped[int] = mapped_column(Integer, default=4, index=True)
    status: Mapped[str] = mapped_column(String(20), default="进行中")  # 进行中 / 已完成
    current_node_id: Mapped[str] = mapped_column(String(64), default="")
    current_attempts: Mapped[int] = mapped_column(Integer, default=0)
    current_started_at: Mapped[int] = mapped_column(BigInteger, default=0)
    score: Mapped[int] = mapped_column(Integer, default=0)
    total_score: Mapped[int] = mapped_column(Integer, default=100)
    pass_score: Mapped[int] = mapped_column(Integer, default=60)
    step_logs: Mapped[list] = mapped_column(JSON, default=list)
    # 随机出题时的节点顺序（为空表示按剧本原流程）；考试限时从 created_at 起算
    node_plan: Mapped[list] = mapped_column(JSON, default=list)
    created_at: Mapped[str] = mapped_column(String(32), default=now_str)
    ended_at: Mapped[str | None] = mapped_column(String(32), nullable=True)


class PushCampaign(Base):
    """智能运营 · 学习推送：推送到指定事业部 / 团队，统计触达与打开情况。"""

    __tablename__ = "push_campaigns"
    __table_args__ = {"sqlite_autoincrement": True}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(160))
    schedule: Mapped[str] = mapped_column(String(80), default="")
    target_org: Mapped[str] = mapped_column(String(80), default="")
    target_team: Mapped[str] = mapped_column(String(80), default="")
    channels: Mapped[list] = mapped_column(JSON, default=list)
    reach_count: Mapped[int] = mapped_column(Integer, default=0)
    open_count: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20), default="进行中")  # 进行中 / 已结束
    content: Mapped[str] = mapped_column(Text, default="")
    task_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[str] = mapped_column(String(32), default=now_str)
    updated_at: Mapped[str] = mapped_column(String(32), default=now_str)
