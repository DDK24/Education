"""请求体模型（字段名与前端请求 JSON 保持一致，camelCase）。"""
from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class _Flexible(BaseModel):
    model_config = ConfigDict(extra="ignore")


# ----------------------------- 角色 ----------------------------- #
class RoleCreate(_Flexible):
    name: str = ""
    gender: str | None = None
    group: str | None = None
    avatar: str | None = None
    voice: str | None = None
    desc: str | None = None
    tags: list[str] | None = None
    customFields: list[dict[str, Any]] | None = None


# ----------------------------- 剧本 ----------------------------- #
class ScriptCreate(_Flexible):
    name: str = "未命名剧本"
    group: str | None = None
    agentCategory: str | None = None
    agentKey: str | None = None
    agentName: str | None = None


class ScriptUpdate(_Flexible):
    name: str | None = None
    group: str | None = None
    agentCategory: str | None = None
    agentKey: str | None = None
    agentName: str | None = None
    agentType: str | None = None
    scene: dict[str, Any] | None = None
    knowledgeFile: dict[str, Any] | None = None
    scriptTags: list[str] | None = None
    customerTags: list[str] | None = None
    roleIds: list[int] | None = None
    framework: dict[str, Any] | None = None
    rubric: dict[str, Any] | None = None
    advanced: dict[str, Any] | None = None


class PolishRequest(_Flexible):
    text: str = ""
    mode: str = "polish"


class UploadRequest(_Flexible):
    name: str = "话术文档.xlsx"


class PreviewMessage(_Flexible):
    role: str = "user"
    content: str = ""


class PreviewRequest(_Flexible):
    roleId: int | None = None
    messages: list[PreviewMessage] = Field(default_factory=list)


class RubricTestRequest(_Flexible):
    text: str = ""
    rubric: dict[str, Any] | None = None


# ----------------------------- 任务 ----------------------------- #
class TaskPayload(_Flexible):
    name: str | None = None
    scriptId: int | None = None
    mode: str | None = None
    status: str | None = None
    desc: str | None = None
    background: str | None = None
    cover: str | None = None
    group: str | None = None
    requiredTimes: int | None = None
    passScore: int | None = None
    endTime: str | None = None
    nodeHint: bool | None = None
    speechHint: bool | None = None
    allowEvaluation: bool | None = None
    autoPush: bool | None = None
    scopeUsers: list[dict[str, Any]] | None = None
    defaultRoleId: int | None = None


# ----------------------------- 练习 ----------------------------- #
class StartSessionRequest(_Flexible):
    roleId: int | None = None
    userId: int | None = None


class TurnRequest(_Flexible):
    text: str = ""
    audioUrl: str = ""


class FeedbackRequest(_Flexible):
    rating: int = 0
    comment: str = ""


# ----------------------------- 语音合成 ----------------------------- #
class TtsRequest(_Flexible):
    text: str = ""
    gender: str | None = None
    voice: str | None = None


# ----------------------------- 智能助手 ----------------------------- #
class AssistantRequest(_Flexible):
    message: str = ""
    history: list[dict[str, Any]] = Field(default_factory=list)


# ----------------------------- 登录 ----------------------------- #
class LoginRequest(_Flexible):
    username: str = ""
    password: str = ""
    portal: str = ""


# ----------------------------- 分组 ----------------------------- #
class GroupCreate(_Flexible):
    kind: str = "script"
    name: str = ""


class GroupRename(_Flexible):
    kind: str = "script"
    oldName: str = ""
    newName: str = ""


class GroupDelete(_Flexible):
    kind: str = "script"
    name: str = ""


class BatchGroupMove(_Flexible):
    ids: list[int] = Field(default_factory=list)
    group: str = ""


# ----------------------------- 公开课 ----------------------------- #
class CoursePayload(_Flexible):
    title: str | None = None
    category: str | None = None
    courseType: str | None = None
    chapterCount: int | None = None
    fileFormat: str | None = None
    audience: str | None = None
    status: str | None = None
    description: str | None = None
    content: str | None = None


class CoursePublish(_Flexible):
    publish: bool = True


class CourseCategoryPayload(_Flexible):
    name: str | None = None
    sort: int | None = None


# ----------------------------- 知识资产 ----------------------------- #
class AssetPayload(_Flexible):
    kind: str = "material"
    title: str = ""
    category: str | None = None
    content: str = ""
    options: list[str] | str | None = None
    answer: str | None = None
    format: str | None = None
    tags: list[str] | str | None = None


# ----------------------------- SOP 陪练 ----------------------------- #
class SopScriptPayload(_Flexible):
    name: str | None = None
    scene: str | None = None
    description: str | None = None
    status: str | None = None
    config: dict[str, Any] | None = None
    nodes: list[dict[str, Any]] | None = None


class SopTestRequest(_Flexible):
    nodeId: str | None = None
    text: str = ""
    mode: str = "node"
    count: int = 1


class SopAnswerRequest(_Flexible):
    text: str = ""


# ----------------------------- 智能运营 · 学习推送 ----------------------------- #
class PushPayload(_Flexible):
    title: str | None = None
    schedule: str | None = None
    targetOrg: str | None = None
    targetTeam: str | None = None
    target: str | None = None
    channels: list[str] | str | None = None
    reach: int | None = None
    opened: int | None = None
    status: str | None = None
    content: str | None = None
    taskId: int | None = None
