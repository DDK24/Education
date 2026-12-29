"""模型 → 前端 JSON 结构 的转换（与 web/src/api/types.ts 字段一一对应）。"""
from __future__ import annotations

from typing import Any

from .models import DialogTurn, Evaluation, PracticeSession, Role, Script, Task

MODE_LABELS = {"realtime": "实时语音", "sentence": "一句话语音", "text": "文本"}
DEFAULT_ADVANCED = {
    "followupStrategy": "moderate",
    "roleMemory": True,
    "maxDurationMin": 30,
    "speechRate": "normal",
    "allowInterrupt": True,
    "autoEvaluate": True,
    "keepRecording": True,
    "autoFollowup": False,
}


def mode_label(mode: str) -> str:
    return MODE_LABELS.get(mode, "文本")


def role_to_dict(r: Role) -> dict[str, Any]:
    return {
        "id": r.id,
        "name": r.name,
        "gender": r.gender,
        "group": r.group_name,
        "avatar": r.avatar,
        "voice": r.voice,
        "desc": r.description,
        "tags": list(r.tags or []),
        "customFields": list(r.custom_fields or []),
        "builtin": bool(r.builtin),
    }


def script_to_dict(s: Script, role_ids: list[int]) -> dict[str, Any]:
    return {
        "id": s.id,
        "name": s.name,
        "group": s.group_name,
        "agentType": f"{s.agent_category} / {s.agent_name}",
        "agentCategory": s.agent_category,
        "agentKey": s.agent_key,
        "scene": s.scene or {},
        "knowledgeFile": s.knowledge_file,
        "scriptTags": list(s.script_tags or []),
        "customerTags": list(s.customer_tags or []),
        "roleIds": list(role_ids),
        "framework": s.framework or {"theme": "", "fileName": "", "nodes": []},
        "rubric": s.rubric or {},
        "advanced": {**DEFAULT_ADVANCED, **(s.advanced or {})},
        "updatedAt": s.updated_at,
        "createdAt": s.created_at,
        "creator": s.creator,
    }


def progress_to_dict(task_id: int, required_times: int, completed_times: int) -> dict[str, Any]:
    return {
        "taskId": task_id,
        "completedTimes": completed_times,
        "requiredTimes": required_times,
        "requirementStatus": "已通过" if completed_times >= required_times else "待完成",
    }


def task_to_dict(t: Task, completed_times: int = 0) -> dict[str, Any]:
    return {
        "id": t.id,
        "name": t.name,
        "scriptId": t.script_id,
        "mode": t.mode,
        "status": t.status,
        "desc": t.desc,
        "background": t.background,
        "cover": t.cover,
        "group": t.group_name,
        "requiredTimes": t.required_times,
        "passScore": t.pass_score,
        "endTime": t.end_time,
        "practicedCount": t.practiced_count,
        "nodeHint": bool(t.node_hint),
        "speechHint": bool(t.speech_hint),
        "allowEvaluation": bool(t.allow_evaluation),
        "autoPush": bool(getattr(t, "auto_push", False)),
        "scopeUsers": list(t.scope_users or []),
        "defaultRoleId": t.default_role_id,
        "createdAt": t.created_at,
        "updatedAt": t.updated_at,
        "progress": progress_to_dict(t.id, t.required_times, completed_times),
    }


def turn_to_dict(t: DialogTurn) -> dict[str, Any]:
    d: dict[str, Any] = {
        "id": t.id,
        "speaker": t.speaker,
        "text": t.text,
        "at": t.at,
    }
    if t.interrupted:
        d["interrupted"] = True
    audio_url = getattr(t, "audio_url", "") or ""
    if audio_url:
        d["audioUrl"] = audio_url
    return d


def session_to_dict(
    s: PracticeSession,
    turns: list[DialogTurn],
    evaluation: dict[str, Any] | None = None,
) -> dict[str, Any]:
    d: dict[str, Any] = {
        "id": s.id,
        "taskId": s.task_id,
        "scriptId": s.script_id,
        "roleId": s.role_id,
        "mode": s.mode,
        "status": s.status,
        "startedAt": s.started_at,
        "elapsedBeforePause": s.elapsed_before_pause,
        "turns": [turn_to_dict(t) for t in turns],
        "stageIndex": s.stage_index,
    }
    if s.ended_at is not None:
        d["endedAt"] = s.ended_at
    if s.evaluating_since is not None:
        d["evaluatingSince"] = s.evaluating_since
    recording_url = (s.context or {}).get("recordingUrl") if isinstance(s.context, dict) else None
    if recording_url:
        d["recordingUrl"] = recording_url
    if evaluation is not None:
        d["evaluation"] = evaluation
    return d


def evaluation_to_dict(e: Evaluation) -> dict[str, Any]:
    return dict(e.payload or {})
