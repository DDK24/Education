"""AI 辅助服务：场景润色、生成会话框架、文档解析（占位）、预览调试、实时对练回复。

策略：配置了 LLM_API_KEY 时优先调用大模型；未配置或调用失败时回落到 demo_engine 演示引擎，
并写入 ai_call_logs 记录每次调用的供应商与耗时。
"""
from __future__ import annotations

import json
import time
import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..errors import ApiError
from ..models import AiCallLog, PracticeSession, Role, now_str
from ..serializers import role_to_dict
from . import demo_engine, document_service, prompts, role_service, script_service
from .llm_client import extract_json, llm_client


def _ms(t0: float) -> int:
    return int((time.perf_counter() - t0) * 1000)


def _log(db: Session, scene: str, provider: str, ok: bool, latency_ms: int, detail: str = "") -> None:
    db.add(
        AiCallLog(
            scene=scene,
            provider=provider,
            ok=ok,
            latency_ms=latency_ms,
            detail=detail[:500],
            created_at=now_str(),
        )
    )


def _new_node_id() -> str:
    return f"n-{uuid.uuid4().hex[:10]}"


def generate_stage_suggestions(
    db: Session,
    script_dict: dict[str, Any],
    role: dict[str, Any],
    nodes: list[dict[str, Any]],
) -> list[str]:
    """按剧本真实会话节点生成参考话术（有 LLM 用 LLM，失败时回落到演示话术）。"""
    if not nodes:
        return []
    existing = [str(n.get("suggestion") or "").strip() for n in nodes]
    if all(existing):
        return existing
    t0 = time.perf_counter()
    used_llm = False
    llm_ok = True
    detail = ""
    out_map: dict[str, str] = {}
    if llm_client.enabled:
        knowledge = document_service.knowledge_excerpt(db, script_dict)
        raw = llm_client.chat(
            prompts.build_stage_suggestions_messages(script_dict, role, nodes, knowledge),
            temperature=0.5,
            max_tokens=1400,
            json_mode=True,
        )
        parsed = extract_json(raw)
        items = parsed.get("suggestions") if isinstance(parsed, dict) else None
        if isinstance(items, list):
            for it in items:
                if isinstance(it, dict):
                    title = str(it.get("title") or "").strip()
                    sug = str(it.get("suggestion") or "").strip()
                    if title and sug:
                        out_map[title] = sug
            used_llm = bool(out_map)
        if not used_llm:
            llm_ok = False
            detail = llm_client.last_error or "模型返回结构不合法"
    demo = demo_engine.dialogue_for(int(script_dict.get("id") or 0), script_dict.get("name", ""))
    demo_stages = demo.get("stages") or []
    result: list[str] = []
    for i, n in enumerate(nodes):
        title = str(n.get("title") or "").strip()
        sug = str(n.get("suggestion") or "").strip() or out_map.get(title, "")
        if not sug and i < len(demo_stages):
            sug = str(demo_stages[i].get("suggestion") or "")
        if not sug:
            sug = "您好，关于这个问题我先为您做个简要说明，再结合您的实际情况给您更合适的建议。"
        result.append(sug)
    _log(db, "suggestions", "llm" if used_llm else "demo", llm_ok, _ms(t0), detail)
    db.commit()
    return result


# --------------------------------------------------------------------------- #
# 场景润色
# --------------------------------------------------------------------------- #
def polish(db: Session, text: str, mode: str = "polish") -> dict[str, str]:
    t0 = time.perf_counter()
    out: str | None = None
    used_llm = False
    llm_ok = True
    detail = ""
    if llm_client.enabled:
        raw = llm_client.chat(prompts.build_polish_messages(text, mode), temperature=0.5, max_tokens=600)
        if raw and raw.strip():
            out = raw.strip()
            used_llm = True
        else:
            llm_ok = False
            detail = llm_client.last_error
    if out is None:
        out = demo_engine.polish(text, mode)
    _log(db, "polish", "llm" if used_llm else "demo", llm_ok, _ms(t0), f"mode={mode} {detail}".strip())
    db.commit()
    return {"text": out}


# --------------------------------------------------------------------------- #
# 生成会话框架
# --------------------------------------------------------------------------- #
def generate_framework(
    db: Session,
    script_id: int,
    node_count: int | None = None,
    granularity: str = "medium",
    include_indicator: bool = True,
) -> dict[str, Any]:
    script = script_service.get_script_row(db, script_id)
    script_dict = script_service.to_dict(db, script)
    t0 = time.perf_counter()
    nodes: list[dict[str, Any]] | None = None
    theme: str | None = None
    used_llm = False
    llm_ok = True
    detail = ""

    if llm_client.enabled:
        knowledge = document_service.knowledge_excerpt(db, script_dict)
        raw = llm_client.chat(
            prompts.build_framework_messages(script_dict, knowledge), temperature=0.4, max_tokens=1200, json_mode=True
        )
        parsed = extract_json(raw)
        if parsed and isinstance(parsed.get("nodes"), list):
            built = []
            for i, n in enumerate(parsed["nodes"]):
                if not isinstance(n, dict):
                    continue
                title = str(n.get("title") or "").strip()
                desc = str(n.get("desc") or "").strip()
                if not title and not desc:
                    continue
                built.append(
                    {
                        "id": _new_node_id(),
                        "seq": len(built) + 1,
                        "title": title or f"节点{len(built) + 1}",
                        "desc": desc,
                        "indicator": str(n.get("indicator") or "").strip(),
                    }
                )
            if built:
                nodes = built
                theme = str(parsed.get("theme") or "").strip() or None
                used_llm = True
        if not used_llm:
            llm_ok = False
            detail = llm_client.last_error or "模型返回结构不合法"
    if nodes is None:
        existing = (script.framework or {}).get("nodes") or []
        if existing:
            nodes = [{**n, "id": _new_node_id(), "seq": i + 1} for i, n in enumerate(existing)]
        else:
            nodes = [{"id": _new_node_id(), **n} for n in demo_engine.default_framework_nodes()]
    # 生成参数：节点数量 / 颗粒度 / 是否生成评价指标
    target_count = node_count
    if not target_count:
        target_count = {"coarse": 4, "medium": 6, "fine": 8}.get(granularity)
    if target_count and nodes:
        nodes = nodes[: max(1, min(8, int(target_count)))]
    for i, n in enumerate(nodes):
        n["seq"] = i + 1
        if not include_indicator:
            n["indicator"] = ""
    if not theme:
        theme = (script.framework or {}).get("theme") or (
            f"{script.scene.get('scene') or script.name}：业务人员向客户介绍产品，客户了解产品权益、优势、风险与办理方式后，最终决定是否购买。"
        )
    _log(db, "framework", "llm" if used_llm else "demo", llm_ok, _ms(t0), detail)
    db.commit()
    return {"theme": theme, "nodes": nodes}


# --------------------------------------------------------------------------- #
# 文档上传解析（演示占位：只回状态，不落库；前端会写入 draft.knowledgeFile）
# --------------------------------------------------------------------------- #
def upload_knowledge(db: Session, script_id: int, name: str) -> dict[str, str]:
    script_service.get_script_row(db, script_id)
    return {"name": name or "话术文档.xlsx", "status": "已完成"}


# --------------------------------------------------------------------------- #
# 预览调试
# --------------------------------------------------------------------------- #
def preview_chat(
    db: Session,
    script_id: int,
    role_id: int | None,
    messages: list[dict[str, Any]],
) -> dict[str, str]:
    script = script_service.get_script_row(db, script_id)
    script_dict = script_service.to_dict(db, script)
    role_row = role_service.find_role_optional(db, role_id)
    if role_row is None:
        role_row = db.scalars(select(Role).order_by(Role.id)).first()
    role = role_to_dict(role_row) if role_row else {"name": "客户", "avatar": "a01", "desc": "", "gender": "未知"}

    t0 = time.perf_counter()
    reply: str | None = None
    used_llm = False
    llm_ok = True
    detail = ""
    if llm_client.enabled:
        last_user = next(
            (str(m.get("content") or "") for m in reversed(messages) if m.get("role") != "assistant"), ""
        )
        knowledge = document_service.knowledge_excerpt(db, script_dict, query=last_user)
        chat_messages: list[dict[str, str]] = [
            {"role": "system", "content": prompts.build_preview_system(script_dict, role, knowledge)}
        ]
        for m in messages:
            content = str(m.get("content") or "").strip()
            if not content:
                continue
            chat_messages.append(
                {"role": "assistant" if m.get("role") == "assistant" else "user", "content": content}
            )
        raw = llm_client.chat(chat_messages, temperature=0.8, max_tokens=300)
        if raw and raw.strip():
            reply = raw.strip()
            used_llm = True
        else:
            llm_ok = False
            detail = llm_client.last_error
    if reply is None:
        reply = demo_engine.preview_reply(script.id, role, messages)
    _log(db, "preview", "llm" if used_llm else "demo", llm_ok, _ms(t0), detail)
    db.commit()
    return {"reply": reply, "roleName": role.get("name") or "客户"}


# --------------------------------------------------------------------------- #
# 实时对练中的 AI 客户回复（同步 / SSE 流式）
# --------------------------------------------------------------------------- #
def _live_stage(session: PracticeSession) -> tuple[list[dict[str, Any]], dict[str, Any] | None, str]:
    """生成下一句 AI 回复时，引导到“下一个尚未完成的会话节点”。

    开场白已是第 1 个节点（索引 0）；学员回应后，AI 应推进到下一个节点，
    不再重复当前节点的开场问题，避免答非所问。
    """
    ctx = session.context or {}
    dialogue = ctx.get("dialogue") or demo_engine.dialogue_for(session.script_id)
    stages = dialogue.get("stages") or []
    closing = dialogue.get("closing") or "好的，那我再考虑考虑，有需要再联系你，谢谢。"
    if not stages:
        return stages, {"title": "自由对话", "desc": closing, "indicator": "自然结束对话"}, closing
    next_idx = session.stage_index + 1
    if next_idx < len(stages):
        stage = stages[next_idx]
        fallback = prompts.clean_customer_line(stage.get("aiReplyAfter") or stage.get("desc")) or closing
        return stages, stage, fallback
    stage = {
        "title": "自由对话",
        "desc": closing,
        "indicator": "客户礼貌结束沟通，不再提出新的问题",
    }
    return stages, stage, closing


def _live_messages(db: Session, session: PracticeSession, history: list[dict[str, Any]]) -> list[dict[str, str]]:
    ctx = session.context or {}
    _stages, stage, _fallback = _live_stage(session)
    script_ctx = ctx.get("script") or {}
    advanced = script_ctx.get("advanced") or {}
    role_memory = bool(advanced.get("roleMemory", True))
    usable = history if role_memory else list(history)[-4:]
    last_student = next((str(h.get("text") or "") for h in reversed(history) if h.get("speaker") == "student"), "")
    knowledge = document_service.knowledge_excerpt(db, script_ctx, query=last_student)

    memory_block = ""
    if role_memory:
        ai_lines = [str(h.get("text") or "").strip() for h in history if h.get("speaker") == "ai"]
        memory_block = "；".join(line[:60] for line in ai_lines[-6:] if line)

    system = prompts.build_live_system(ctx, stage or {}, knowledge, advanced=advanced, memory_block=memory_block)
    messages: list[dict[str, str]] = [{"role": "system", "content": system}]
    messages.extend(prompts.turns_to_messages(usable))
    return messages


def live_suggestion(db: Session, session: PracticeSession, history: list[dict[str, Any]]) -> str:
    """按当前真实上下文生成话术提示；失败时回落到当前节点缓存话术。"""
    ctx = session.context or {}
    dialogue = ctx.get("dialogue") or {}
    stages = dialogue.get("stages") or []
    if not stages or session.stage_index >= len(stages):
        return ""
    stage = stages[session.stage_index] or {}
    fallback = str(stage.get("suggestion") or "").strip()
    if not llm_client.enabled:
        return fallback
    script_ctx = ctx.get("script") or {}
    last_text = next((str(h.get("text") or "") for h in reversed(history) if h.get("speaker") == "ai"), "")
    knowledge = document_service.knowledge_excerpt(db, script_ctx, query=last_text or str(stage.get("title") or ""))
    t0 = time.perf_counter()
    raw = llm_client.chat(
        prompts.build_live_suggestion_messages(ctx, stage, history, knowledge),
        temperature=0.7,
        max_tokens=220,
    )
    if raw and raw.strip():
        text = raw.strip().strip('"“”').replace("\n", " ").strip()
        _log(db, "suggestion", "llm", True, _ms(t0), "")
        return text[:260]
    _log(db, "suggestion", "demo", False, _ms(t0), llm_client.last_error)
    return fallback


def live_reply(db: Session, session: PracticeSession, history: list[dict[str, Any]]) -> str:
    _stages, _stage, fallback = _live_stage(session)
    t0 = time.perf_counter()
    text: str | None = None
    used_llm = False
    llm_ok = True
    detail = ""
    if llm_client.enabled:
        raw = llm_client.chat(_live_messages(db, session, history), temperature=0.9, max_tokens=200)
        if raw and raw.strip():
            text = prompts.clean_customer_line(raw.strip().strip('"“”'))
            used_llm = True
        else:
            llm_ok = False
            detail = llm_client.last_error
    if text is None:
        text = fallback
    _log(db, "dialogue", "llm" if used_llm else "demo", llm_ok, _ms(t0), detail)
    return text


def iter_live_chunks(
    db: Session,
    session: PracticeSession,
    history: list[dict[str, Any]],
    meta: dict[str, Any],
) -> Any:
    """流式生成 AI 客户回复：逐段 yield 增量文本；结束时把完整文本/供应商/耗时写入 meta。"""
    _stages, _stage, fallback = _live_stage(session)
    t0 = time.perf_counter()
    text = ""
    used_llm = False
    llm_ok = True
    detail = ""
    if llm_client.enabled:
        messages = _live_messages(db, session, history)
        try:
            for chunk in llm_client.stream_chat(messages, temperature=0.9, max_tokens=200):
                if not chunk:
                    continue
                if not text and chunk.strip().startswith(('"', '“')):
                    chunk = chunk.lstrip('"“”')
                if not chunk:
                    continue
                text += chunk
                used_llm = True
                yield chunk
        except Exception as exc:  # noqa: BLE001 - 流中断时保留已生成内容或回落
            detail = f"{type(exc).__name__}: {exc}"[:200]
        if not text.strip():
            llm_ok = False
            detail = llm_client.last_error or detail or "模型返回为空"
            text = ""
    if not text.strip():
        used_llm = False
        text = fallback
        yield text
    meta.update(
        {
            "text": text.strip().strip('"“”'),
            "used_llm": used_llm,
            "llm_ok": llm_ok,
            "detail": detail,
            "latency_ms": _ms(t0),
        }
    )


# --------------------------------------------------------------------------- #
# 智能助手（悬浮球）
# --------------------------------------------------------------------------- #
ASSISTANT_FALLBACK = (
    "我是智能陪练助手。当前未接通大模型，我可以简单介绍：教学端在「大模型陪练」创建剧本与任务，"
    "学员端在「大模型陪练」完成对练并查看报告、练习记录；知识库支持上传 txt/md/csv/xlsx/docx 文档。"
)


def assistant_chat(db: Session, message: str, history: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    text = (message or "").strip()
    if not text:
        raise ApiError("请输入问题")
    t0 = time.perf_counter()
    reply: str | None = None
    used_llm = False
    llm_ok = True
    detail = ""
    if llm_client.enabled:
        messages: list[dict[str, str]] = [{"role": "system", "content": prompts.ASSISTANT_SYSTEM_PROMPT}]
        for h in (history or [])[-8:]:
            role = "assistant" if h.get("role") == "assistant" else "user"
            content = str(h.get("content") or "").strip()
            if content:
                messages.append({"role": role, "content": content[:800]})
        messages.append({"role": "user", "content": text[:800]})
        raw = llm_client.chat(messages, temperature=0.5, max_tokens=600)
        if raw and raw.strip():
            reply = raw.strip()
            used_llm = True
        else:
            llm_ok = False
            detail = llm_client.last_error
    if reply is None:
        reply = ASSISTANT_FALLBACK
    _log(db, "assistant", "llm" if used_llm else "demo", llm_ok, _ms(t0), detail)
    db.commit()
    return {"reply": reply, "provider": "llm" if used_llm else "demo"}
