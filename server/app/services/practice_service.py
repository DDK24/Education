"""练习会话服务：会话状态机（live / paused / evaluating / reported）与对话轮次。"""
from __future__ import annotations

import copy
import re
import time
import uuid
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..errors import ApiError
from ..models import (
    AiCallLog,
    DialogTurn,
    Evaluation,
    LearnerProgress,
    PracticeSession,
    Role,
    SessionFeedback,
    Task,
    now_str,
)
from ..serializers import (
    progress_to_dict,
    role_to_dict,
    session_to_dict,
    turn_to_dict,
)
from . import ai_service, compliance_service, demo_engine, evaluation_service, prompts, role_service, task_service


def _now_ms() -> int:
    return int(time.time() * 1000)


def _uid(prefix: str) -> str:
    return f"{prefix}-{_now_ms()}-{uuid.uuid4().hex[:5]}"


def _build_dialogue(db: Session, script_dict: dict[str, Any], role: dict[str, Any]) -> dict[str, Any]:
    """根据剧本真实场景、角色和会话框架节点生成对练阶段与参考话术。"""
    demo = copy.deepcopy(demo_engine.dialogue_for(int(script_dict.get("id") or 0), script_dict.get("name", "")))
    framework = script_dict.get("framework") or {}
    nodes = [n for n in (framework.get("nodes") or []) if isinstance(n, dict)]
    if not nodes:
        return demo
    # 参考话术读取剧本节点已缓存的 suggestion（或演示兜底），不在开场同步调用大模型，避免进入对练等待
    demo_by_title = {str(st.get("title") or ""): str(st.get("suggestion") or "") for st in (demo.get("stages") or [])}
    demo_stages = demo.get("stages") or []
    stages: list[dict[str, Any]] = []
    for i, n in enumerate(nodes):
        title = str(n.get("title") or f"节点{i + 1}").strip()
        desc = str(n.get("desc") or "").strip()
        spoken = prompts.clean_customer_line(desc)
        indicator = str(n.get("indicator") or "").strip()
        suggestion = str(n.get("suggestion") or "").strip() or demo_by_title.get(title, "")
        if not suggestion and i < len(demo_stages):
            suggestion = str(demo_stages[i].get("suggestion") or "")
        if not suggestion:
            suggestion = f"您好，关于{title}，我先结合您的情况为您做个说明，再根据您的需求给出合适的建议。"
        stages.append(
            {
                "title": title,
                "desc": desc,
                "indicator": indicator,
                "suggestion": suggestion,
                "aiReplyAfter": spoken,
            }
        )
    first_desc = str(nodes[0].get("desc") or "")
    opening = prompts.clean_customer_line(first_desc) or demo.get("opening") or "你好。"
    closing = demo.get("closing") or ""
    return {"opening": opening, "closing": closing, "stages": stages}


def _find_session(db: Session, session_id: str, not_found: str = "会话不存在") -> PracticeSession:
    session = db.get(PracticeSession, session_id)
    if not session:
        raise ApiError(not_found, 404)
    return session


def _turns(db: Session, session_id: str) -> list[DialogTurn]:
    stmt = select(DialogTurn).where(DialogTurn.session_id == session_id).order_by(DialogTurn.seq, DialogTurn.id)
    return list(db.scalars(stmt))


def _next_seq(db: Session, session_id: str) -> int:
    current = db.scalar(select(func.max(DialogTurn.seq)).where(DialogTurn.session_id == session_id))
    return int(current or 0) + 1


def _elapsed_ms(session: PracticeSession) -> int:
    total = int(session.elapsed_before_pause or 0)
    if session.status == "live":
        total += _now_ms() - int(session.started_at or 0)
    return max(0, total)


def _max_duration_min(session: PracticeSession) -> int:
    ctx = session.context or {}
    task_ctx = ctx.get("task") or {}
    script_ctx = ctx.get("script") or {}
    try:
        value = int(task_ctx.get("maxDurationMin") or (script_ctx.get("advanced") or {}).get("maxDurationMin") or 0)
    except (TypeError, ValueError):
        value = 0
    return max(0, value)


def _is_timed_out(session: PracticeSession) -> bool:
    limit = _max_duration_min(session)
    return limit > 0 and session.status in ("evaluating", "ended") and _elapsed_ms(session) >= limit * 60_000


def apply_timeout_if_needed(db: Session, session: PracticeSession) -> str | None:
    """会话时长上限：达到上限的进行中/暂停会话自动挂断（进入评价或直接结束）。"""
    limit = _max_duration_min(session)
    if limit <= 0 or session.status not in ("live", "paused"):
        return None
    if _elapsed_ms(session) < limit * 60_000:
        return None
    if session.status == "live":
        session.elapsed_before_pause = int(session.elapsed_before_pause or 0) + (
            _now_ms() - int(session.started_at or 0)
        )
    allow_eval = bool(((session.context or {}).get("task") or {}).get("allowEvaluation", True))
    if allow_eval:
        now = _now_ms()
        session.status = "evaluating"
        session.ended_at = now
        session.evaluating_since = now
        db.commit()
        return "evaluating"
    _finish_without_evaluation(db, session)
    return "ended"


def _session_dict(db: Session, session: PracticeSession, turns: list[DialogTurn] | None = None) -> dict[str, Any]:
    if turns is None:
        turns = _turns(db, session.id)
    evaluation_row = db.scalar(select(Evaluation).where(Evaluation.session_id == session.id))
    evaluation = copy.deepcopy(evaluation_row.payload) if evaluation_row else None
    return session_to_dict(session, turns, evaluation)


# --------------------------------------------------------------------------- #
# 开始练习 / 查询会话
# --------------------------------------------------------------------------- #
def _effective_user_id(user: Any) -> int:
    """学员记到本人；教学端预览练习默认记到演示学员 test（id=4），便于与演示数据一致。"""
    if user is not None and getattr(user, "role", "student") not in ("teacher", "admin"):
        return int(user.id)
    return 4


def start_session(
    db: Session,
    task_id: int,
    role_id: int | None = None,
    user_id: int | None = None,
    user: Any = None,
) -> dict[str, Any]:
    task = task_service.get_task_row(db, task_id)
    if user is not None and not task_service.task_visible_to(task, user):
        raise ApiError("任务不存在或不在您的练习范围内", 404)
    if task.status != "进行中":
        raise ApiError("任务未开始或已结束，暂不可练习")
    script_dict = task_service.resolve_task_script(db, task)
    advanced = script_dict.get("advanced") or {}
    max_duration = int(advanced.get("maxDurationMin") or 0)

    role = role_service.find_role_optional(db, int(role_id)) if role_id is not None else None
    if role is None:
        role = role_service.find_role_optional(db, task.default_role_id)
    if role is None:
        role = db.scalars(select(Role).order_by(Role.id)).first()
    if role is None:
        raise ApiError("角色库为空，请先创建角色")

    roles: list[dict[str, Any]] = []
    for rid in script_dict.get("roleIds") or []:
        r = role_service.find_role_optional(db, int(rid))
        if r:
            roles.append(role_to_dict(r))
    if not roles:
        roles = [role_to_dict(role)]

    dialogue = _build_dialogue(db, script_dict, role_to_dict(role))
    opening = dialogue["opening"].replace(
        "咱们的理财产品", "你们的理财产品" if role.avatar == "liu" else "咱们的理财产品"
    )

    ctx = {
        "task": {
            "id": task.id,
            "name": task.name,
            "mode": task.mode,
            "requiredTimes": task.required_times,
            "passScore": task.pass_score,
            "nodeHint": bool(task.node_hint),
            "speechHint": bool(task.speech_hint),
            "allowEvaluation": bool(task.allow_evaluation),
            "maxDurationMin": max_duration,
        },
        "script": {
            "id": script_dict["id"],
            "name": script_dict["name"],
            "framework": script_dict.get("framework") or {"theme": "", "fileName": "", "nodes": []},
            "rubric": script_dict.get("rubric") or {},
            "scene": script_dict.get("scene") or {},
            "advanced": advanced,
        },
        "role": role_to_dict(role),
        "roles": roles,
        "dialogue": dialogue,
    }

    now = _now_ms()
    session = PracticeSession(
        id=_uid("s"),
        task_id=task.id,
        script_id=int(script_dict["id"]),
        role_id=role.id,
        mode=task.mode,
        status="live",
        user_id=_effective_user_id(user),
        started_at=now,
        elapsed_before_pause=0,
        stage_index=0,
        context=ctx,
        created_at=now_str(),
    )
    db.add(session)
    db.flush()
    opening_turn = DialogTurn(
        id=_uid("t"), session_id=session.id, seq=1, speaker="ai", text=opening, at=now, interrupted=False
    )
    db.add(opening_turn)
    db.commit()
    db.refresh(session)
    return session_to_dict(session, [opening_turn])


def get_session(db: Session, session_id: str) -> dict[str, Any]:
    session = _find_session(db, session_id, "练习会话不存在或已过期")
    apply_timeout_if_needed(db, session)
    turns = _turns(db, session.id)
    ctx = session.context or {}
    task_ctx = ctx.get("task") or {}
    script_ctx = ctx.get("script") or {}

    task_row = db.get(Task, session.task_id)
    required = task_row.required_times if task_row else int(task_ctx.get("requiredTimes") or 10)
    completed = task_service.completed_times(db, session.task_id, int(session.user_id or 0)) if task_row else 0
    progress = progress_to_dict(session.task_id, required, completed)

    role_ctx = ctx.get("role")
    if not role_ctx:
        role_row = db.get(Role, session.role_id)
        role_ctx = role_to_dict(role_row) if role_row else {}
    roles_ctx = ctx.get("roles") or [role_ctx]

    dialogue = ctx.get("dialogue") or copy.deepcopy(
        demo_engine.dialogue_for(session.script_id, script_ctx.get("name", ""))
    )
    # 若旧会话仍使用演示引擎写死阶段，按剧本真实会话框架重建（含按节点生成的参考话术）
    fw_nodes = [n for n in ((script_ctx.get("framework") or {}).get("nodes") or []) if isinstance(n, dict)]
    cur_titles = [str(st.get("title") or "") for st in (dialogue.get("stages") or [])]
    fw_titles = [str(n.get("title") or "") for n in fw_nodes]
    if fw_nodes and (cur_titles != fw_titles or any(not st.get("suggestion") for st in (dialogue.get("stages") or []))):
        dialogue = _build_dialogue(db, script_ctx, role_ctx)
        ctx["dialogue"] = dialogue
        session.context = ctx
        db.commit()
    task_out = {
        "id": session.task_id,
        "name": task_ctx.get("name") or (task_row.name if task_row else ""),
        "mode": task_ctx.get("mode") or session.mode,
        "requiredTimes": task_ctx.get("requiredTimes", required),
        "passScore": task_ctx.get("passScore", task_row.pass_score if task_row else 60),
        "nodeHint": task_ctx.get("nodeHint", True),
        "speechHint": task_ctx.get("speechHint", True),
        "allowEvaluation": task_ctx.get("allowEvaluation", True),
        "maxDurationMin": int(task_ctx.get("maxDurationMin") or 0),
    }
    script_out = {
        "id": script_ctx.get("id", session.script_id),
        "name": script_ctx.get("name") or "",
        "framework": script_ctx.get("framework") or {"theme": "", "fileName": "", "nodes": []},
        "rubric": script_ctx.get("rubric") or {},
        "advanced": script_ctx.get("advanced") or {},
    }
    # 所有节点完成后进入自由对话：服务端也清空话术建议，避免前端缓存旧状态时继续显示最后一句建议
    dialogue_out = dialogue
    stages_list = (dialogue or {}).get("stages") or []
    if stages_list and int(session.stage_index or 0) >= len(stages_list):
        dialogue_out = copy.deepcopy(dialogue)
        for st in dialogue_out.get("stages") or []:
            st["suggestion"] = ""
    return {
        "session": _session_dict(db, session, turns),
        "task": task_out,
        "script": script_out,
        "role": role_ctx,
        "roles": roles_ctx,
        "progress": progress,
        "dialogue": dialogue_out,
    }


# --------------------------------------------------------------------------- #
# 状态机操作
# --------------------------------------------------------------------------- #
def suggestion_for_session(db: Session, session_id: str) -> dict[str, Any]:
    """基于真实对话历史生成当前学员下一句话术提示。"""
    session = _find_session(db, session_id)
    if session.status != "live":
        return {"suggestion": ""}
    turns = _turns(db, session.id)
    if not turns or turns[-1].speaker != "ai":
        return {"suggestion": ""}
    ctx = session.context or {}
    dialogue = ctx.get("dialogue") or {}
    stages = dialogue.get("stages") or []
    if not stages or session.stage_index >= len(stages):
        return {"suggestion": ""}
    key = f"{turns[-1].id}:{session.stage_index}"
    cache = ctx.get("suggestion_cache") or {}
    if cache.get("key") == key and cache.get("text"):
        return {"suggestion": cache["text"]}
    history = [turn_to_dict(t) for t in turns]
    text = ai_service.live_suggestion(db, session, history)
    if not text:
        text = str((stages[session.stage_index] or {}).get("suggestion") or "")
    session.context = {**ctx, "suggestion_cache": {"key": key, "text": text}}
    db.commit()
    return {"suggestion": text}


def pause_session(db: Session, session_id: str) -> dict[str, Any]:
    session = _find_session(db, session_id)
    if session.status == "live":
        session.elapsed_before_pause += _now_ms() - session.started_at
        session.status = "paused"
        db.commit()
        db.refresh(session)
    return _session_dict(db, session)


def resume_session(db: Session, session_id: str) -> dict[str, Any]:
    session = _find_session(db, session_id)
    if session.status == "paused":
        session.started_at = _now_ms()
        session.status = "live"
        db.commit()
        db.refresh(session)
    return _session_dict(db, session)


def interrupt_session(db: Session, session_id: str) -> dict[str, Any]:
    session = _find_session(db, session_id)
    last_ai = db.scalars(
        select(DialogTurn)
        .where(DialogTurn.session_id == session.id, DialogTurn.speaker == "ai")
        .order_by(DialogTurn.seq.desc())
        .limit(1)
    ).first()
    if last_ai:
        last_ai.interrupted = True
        db.commit()
    return _session_dict(db, session)


def send_turn(db: Session, session_id: str, text: str, audio_url: str = "") -> dict[str, Any]:
    session = _find_session(db, session_id)
    if apply_timeout_if_needed(db, session) or _is_timed_out(session):
        raise ApiError("本次练习已达到会话时长上限，已自动结束", 409)
    if session.status != "live":
        raise ApiError("当前会话不在通话中")
    text = (text or "").strip()
    if not text:
        raise ApiError("发言内容不能为空")
    compliance_service.check_student(db, text, session.id)

    now = _now_ms()
    seq = _next_seq(db, session.id)
    student_turn = DialogTurn(
        id=_uid("t"),
        session_id=session.id,
        seq=seq,
        speaker="student",
        text=text,
        at=now,
        interrupted=False,
        audio_url=audio_url[:300],
    )
    db.add(student_turn)
    db.flush()

    turns = _turns(db, session.id)
    history = [{"speaker": t.speaker, "text": t.text} for t in turns]
    reply_text = ai_service.live_reply(db, session, history)
    compliance_service.check_ai(db, reply_text, session.id)

    reply_turn = DialogTurn(
        id=_uid("t"),
        session_id=session.id,
        seq=seq + 1,
        speaker="ai",
        text=reply_text,
        at=_now_ms(),
        interrupted=False,
    )
    db.add(reply_turn)
    dialogue = (session.context or {}).get("dialogue") or demo_engine.dialogue_for(session.script_id)
    stages = dialogue.get("stages") or []
    session.stage_index = min(session.stage_index + 1, len(stages))
    db.commit()
    db.refresh(session)
    db.refresh(reply_turn)
    return {"session": _session_dict(db, session, turns + [reply_turn]), "reply": turn_to_dict(reply_turn)}


def prepare_stream(db: Session, session_id: str, text: str, audio_url: str = "") -> dict[str, Any]:
    """SSE 流式发言：完成校验并落库学员发言，返回生成回复所需上下文（出错走普通 HTTP 错误）。"""
    session = _find_session(db, session_id)
    if apply_timeout_if_needed(db, session) or _is_timed_out(session):
        raise ApiError("本次练习已达到会话时长上限，已自动结束", 409)
    if session.status != "live":
        raise ApiError("当前会话不在通话中")
    text = (text or "").strip()
    if not text:
        raise ApiError("发言内容不能为空")
    compliance_service.check_student(db, text, session.id)

    now = _now_ms()
    seq = _next_seq(db, session.id)
    student_turn = DialogTurn(
        id=_uid("t"),
        session_id=session.id,
        seq=seq,
        speaker="student",
        text=text,
        at=now,
        interrupted=False,
        audio_url=audio_url[:300],
    )
    db.add(student_turn)
    db.flush()
    turns = _turns(db, session.id)
    history = [{"speaker": t.speaker, "text": t.text} for t in turns]
    db.commit()
    return {
        "session_id": session.id,
        "reply_id": _uid("t"),
        "reply_seq": seq + 1,
        "history": history,
    }


def complete_stream(db: Session, prep: dict[str, Any], reply_text: str, meta: dict[str, Any]) -> dict[str, Any]:
    """流式结束：落库 AI 回复、推进阶段并写 AI 调用日志。"""
    session = db.get(PracticeSession, prep["session_id"])
    if not session:
        raise ApiError("练习会话不存在或已过期", 404)
    text = (reply_text or "").strip() or "好的，我了解了。"
    compliance_service.check_ai(db, text, session.id)
    reply_turn = DialogTurn(
        id=prep["reply_id"],
        session_id=session.id,
        seq=int(prep["reply_seq"]),
        speaker="ai",
        text=text,
        at=_now_ms(),
        interrupted=False,
    )
    db.add(reply_turn)
    dialogue = (session.context or {}).get("dialogue") or demo_engine.dialogue_for(session.script_id)
    stages = dialogue.get("stages") or []
    session.stage_index = min(session.stage_index + 1, len(stages))
    db.add(
        AiCallLog(
            scene="dialogue",
            provider="llm" if meta.get("used_llm") else "demo",
            ok=bool(meta.get("llm_ok", True)),
            latency_ms=int(meta.get("latency_ms") or 0),
            detail=str(meta.get("detail") or "")[:500],
            created_at=now_str(),
        )
    )
    db.commit()
    db.refresh(session)
    db.refresh(reply_turn)
    turns = _turns(db, session.id)
    return {"session": _session_dict(db, session, turns), "reply": turn_to_dict(reply_turn)}


def _finish_without_evaluation(db: Session, session: PracticeSession) -> None:
    """任务关闭了评价：挂断即结束，只累计完成次数与练过人次，不生成报告。"""
    task_row = db.get(Task, session.task_id)
    uid = int(session.user_id or 0)
    progress = db.get(LearnerProgress, (session.task_id, uid)) if task_row is not None else None
    if progress is None and task_row is not None:
        progress = LearnerProgress(task_id=session.task_id, user_id=uid, completed_times=0, updated_at=now_str())
        db.add(progress)
    if progress is not None:
        progress.completed_times += 1
        progress.updated_at = now_str()
    if task_row is not None:
        task_row.practiced_count = (task_row.practiced_count or 0) + 1
    session.status = "ended"
    session.ended_at = _now_ms()
    db.commit()


def hangup(db: Session, session_id: str) -> dict[str, str]:
    session = _find_session(db, session_id)
    if session.status == "live":
        session.elapsed_before_pause += _now_ms() - session.started_at
    elif session.status != "paused":
        return {"status": session.status}
    allow_evaluation = bool(((session.context or {}).get("task") or {}).get("allowEvaluation", True))
    if not allow_evaluation:
        _finish_without_evaluation(db, session)
        return {"status": "ended"}
    now = _now_ms()
    session.status = "evaluating"
    session.ended_at = now
    session.evaluating_since = now
    db.commit()
    return {"status": "evaluating"}


def get_evaluation(db: Session, session_id: str) -> dict[str, Any]:
    return evaluation_service.get_evaluation(db, session_id)


def submit_feedback(db: Session, session_id: str, rating: int, comment: str) -> dict[str, bool]:
    _find_session(db, session_id)
    db.add(
        SessionFeedback(
            session_id=session_id,
            rating=int(rating or 0),
            comment=comment or "",
            created_at=now_str(),
        )
    )
    db.commit()
    return {"ok": True}


def run_evaluation_worker(session_id: str) -> None:
    evaluation_service.evaluation_worker(session_id)
