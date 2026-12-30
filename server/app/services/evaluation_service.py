"""评价服务：能力雷达测试打分 + 挂断后的异步评价报告。

- 配置了 LLM_API_KEY 时，雷达测试与评价报告优先调用大模型（按剧本 rubric 维度与框架节点打分）；
- 未配置、超时或模型返回结构不合法时，回落到 demo_engine 的确定性演示评分（保证演示稳定）；
- 评价报告幂等：同一会话只生成一份报告、练习次数只 +1、任务练过人次只 +1。
"""
from __future__ import annotations

import copy
import math
import re
import time
from typing import Any

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import settings
from ..database import SessionLocal
from ..errors import ApiError
from ..models import AiCallLog, DialogTurn, Evaluation, LearnerProgress, PracticeSession, Task, User, now_str
from . import audit_service, demo_engine, prompts
from .llm_client import extract_json, llm_client


def _now_ms() -> int:
    return int(time.time() * 1000)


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


def _clamp_score(value: Any) -> int | None:
    """把模型返回的分数（数字或 "85分" / "85/100" 等字符串）规范成 0~100 整数。"""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        n = float(value)
    elif isinstance(value, str):
        m = re.search(r"-?\d+(?:\.\d+)?", value.replace(",", ""))
        if not m:
            return None
        n = float(m.group(0))
    else:
        return None
    if math.isnan(n):
        return None
    return max(0, min(100, math.floor(n + 0.5)))


def _to_text_list(value: Any) -> list[str]:
    """兼容模型返回数组或换行/分号分隔的字符串。"""
    if isinstance(value, list):
        return [str(x).strip() for x in value if str(x).strip()]
    if isinstance(value, str):
        parts = re.split(r"[\n;；]+", value)
        cleaned = []
        for p in parts:
            p = re.sub(r"^[\s\-•·*]*(?:\d+[.、)）]\s*)?", "", p).strip()
            if p:
                cleaned.append(p)
        return cleaned
    return []


def _pick_scored(
    raw_list: list[Any], name: str, key_fields: tuple[str, ...], index: int
) -> dict[str, Any] | None:
    """按名称精确/模糊匹配模型返回的条目，匹配不到时退回同位置条目。"""
    dicts = [x for x in raw_list if isinstance(x, dict)]

    def key_of(item: dict[str, Any]) -> str:
        for k in key_fields:
            if item.get(k):
                return str(item.get(k)).strip()
        return ""

    for item in dicts:
        if key_of(item) == name:
            return item
    for item in dicts:
        k = key_of(item)
        if k and (k in name or name in k):
            return item
    if 0 <= index < len(raw_list) and isinstance(raw_list[index], dict):
        return raw_list[index]
    return None


def _existing_evaluation(db: Session, session_id: str) -> Evaluation | None:
    return db.scalar(select(Evaluation).where(Evaluation.session_id == session_id))


# 当前进程内正在执行后台评价的会话（防止前端轮询在模型评分期间重复触发同步重算）
_active_workers: set[str] = set()


# --------------------------------------------------------------------------- #
# 能力雷达测试
# --------------------------------------------------------------------------- #
def rubric_test(db: Session, dims: list[dict[str, Any]], text: str = "") -> dict[str, Any]:
    """能力雷达测试打分：默认演示引擎；配置大模型后按维度真实打分，失败自动回落。"""
    t0 = time.perf_counter()
    scores: list[dict[str, Any]] | None = None
    used_llm = False
    llm_ok = True
    detail = ""

    if llm_client.enabled:
        raw = llm_client.chat(
            prompts.build_rubric_test_messages(dims, text), temperature=0.2, max_tokens=600
        )
        parsed = extract_json(raw)
        if parsed and isinstance(parsed.get("scores"), list):
            by_name: dict[str, Any] = {}
            for item in parsed["scores"]:
                if isinstance(item, dict):
                    key = str(item.get("dim") or item.get("name") or "").strip()
                    if key:
                        by_name[key] = item.get("score")
            built: list[dict[str, Any]] | None = []
            for i, d in enumerate(dims):
                name = str(d.get("name") or "")
                val = by_name.get(name)
                if val is None and i < len(parsed["scores"]) and isinstance(parsed["scores"][i], dict):
                    val = parsed["scores"][i].get("score")
                score = _clamp_score(val)
                if score is None:
                    built = None
                    break
                built.append({"dim": name, "score": score})
            if built:
                scores = built
                used_llm = True
        if not used_llm:
            llm_ok = False
            detail = llm_client.last_error or "模型返回结构不合法"

    if scores is None:
        scores = demo_engine.rubric_test(dims)

    if scores:
        avg = sum(s["score"] for s in scores) / len(scores)
        node_score = math.floor(avg * 10 + 0.5) / 10
    else:
        node_score = 0.0

    _log(db, "rubric_test", "llm" if used_llm else "demo", llm_ok, _ms(t0), detail)
    db.commit()
    return {"scores": scores, "nodeScore": node_score}


# --------------------------------------------------------------------------- #
# 评价报告
# --------------------------------------------------------------------------- #
def _normalize_live_evaluation(
    parsed: dict[str, Any],
    *,
    node_names: list[str],
    dim_names: list[str],
    progress: dict[str, Any],
    session_id: str,
    task_id: int,
    pass_score: int,
) -> dict[str, Any] | None:
    """校验并规范化大模型返回的评价 JSON；结构不合法返回 None（触发回落）。"""
    if not isinstance(parsed, dict):
        return None
    radar_raw = parsed.get("radar")
    node_raw = parsed.get("nodeEvals")
    overall_raw = parsed.get("overall")
    # 容忍模型把列表放在其它常见键名下
    if radar_raw is None:
        radar_raw = parsed.get("radarScores") or parsed.get("dims")
    if node_raw is None:
        node_raw = parsed.get("nodeEvaluations") or parsed.get("nodes")
    if not isinstance(radar_raw, list) or not isinstance(node_raw, list) or not isinstance(overall_raw, dict):
        return None

    radar: list[dict[str, Any]] = []
    for i, name in enumerate(dim_names):
        item = _pick_scored(radar_raw, name, ("dim", "name", "dimension"), i)
        if not isinstance(item, dict):
            return None
        score = _clamp_score(item.get("score"))
        if score is None:
            return None
        radar.append({"dim": name, "score": score})

    node_evals: list[dict[str, Any]] = []
    for i, name in enumerate(node_names):
        item = _pick_scored(node_raw, name, ("node", "title", "name"), i)
        if not isinstance(item, dict):
            return None
        score = _clamp_score(item.get("score"))
        if score is None:
            return None
        comment = str(item.get("comment") or item.get("evaluation") or "").strip() or "整体表现中规中矩，建议结合节点评价指标进一步优化。"
        node_evals.append({"node": name, "score": score, "comment": comment})

    overall_text = str(overall_raw.get("overall") or overall_raw.get("summary") or "").strip()
    strengths = _to_text_list(overall_raw.get("strengths") or overall_raw.get("advantages"))
    improvements = _to_text_list(overall_raw.get("improvements") or overall_raw.get("suggestions"))
    if not overall_text or not strengths or not improvements:
        return None

    total_score = demo_engine.js_round(sum(r["score"] for r in radar) / len(radar)) if radar else 0
    passed = total_score >= pass_score
    return {
        "sessionId": session_id,
        "taskId": task_id,
        "totalScore": total_score,
        "fullScore": 100,
        "passScore": pass_score,
        "passResult": "passed" if passed else "failed",
        "resultText": "恭喜您，已通过本次练习" if passed else "很遗憾，您未通过练习",
        "nodeEvals": node_evals,
        "radar": radar,
        "overall": {
            "overall": overall_text,
            "strengths": strengths,
            "improvements": improvements,
        },
        "completedTimes": progress["completedTimes"],
        "requiredTimes": progress["requiredTimes"],
        "requirementStatus": progress["requirementStatus"],
        "createdAt": demo_engine.iso_now(),
    }


def compute_evaluation(db: Session, session: PracticeSession) -> dict[str, Any]:
    """计算并固化评价报告，同时把练习次数、任务练过人次各 +1。

    幂等：同一会话只会计数一次、只生成一份报告（evaluations.session_id 唯一约束兜底并发）。
    """
    existing = _existing_evaluation(db, session.id)
    if existing:
        if session.status != "reported":
            session.status = "reported"
            db.commit()
        return copy.deepcopy(existing.payload)

    ctx = session.context or {}
    task_ctx = ctx.get("task") or {}
    script_ctx = ctx.get("script") or {}

    task_row = db.get(Task, session.task_id)
    uid = int(session.user_id or 0)
    progress = db.get(LearnerProgress, (session.task_id, uid)) if task_row is not None else None
    if progress is None and task_row is not None:
        progress = LearnerProgress(task_id=session.task_id, user_id=uid, completed_times=0, updated_at=now_str())
        db.add(progress)

    required = task_row.required_times if task_row else int(task_ctx.get("requiredTimes") or 10)
    pass_score = task_row.pass_score if task_row else int(task_ctx.get("passScore") or 60)
    next_count = (progress.completed_times if progress else 0) + 1
    requirement_status = "已通过" if next_count >= required else "待完成"
    progress_info = {
        "completedTimes": next_count,
        "requiredTimes": required,
        "requirementStatus": requirement_status,
    }

    nodes = (script_ctx.get("framework") or {}).get("nodes") or []
    dims = (script_ctx.get("rubric") or {}).get("dims") or []
    node_names = [str(n.get("title") or "") for n in nodes if isinstance(n, dict) and n.get("title")]
    dim_names = [str(d.get("name") or "") for d in dims if isinstance(d, dict) and d.get("name")]

    payload: dict[str, Any] | None = None
    used_llm = False
    llm_ok = True
    detail = ""
    t0 = time.perf_counter()

    if llm_client.enabled and node_names and dim_names:
        turns = list(
            db.scalars(
                select(DialogTurn).where(DialogTurn.session_id == session.id).order_by(DialogTurn.seq, DialogTurn.id)
            )
        )
        transcript = "\n".join(
            ("客户：" if t.speaker == "ai" else "学员：") + t.text for t in turns if (t.text or "").strip()
        )
        raw = llm_client.chat(
            prompts.build_evaluation_messages(
                script_name=str(script_ctx.get("name") or ""),
                dims=dims,
                nodes=nodes,
                transcript=transcript,
                pass_score=pass_score,
                required_times=required,
                completed_times=next_count,
            ),
            temperature=0.2,
            max_tokens=3200,
            json_mode=True,
        )
        parsed = extract_json(raw)
        if parsed:
            payload = _normalize_live_evaluation(
                parsed,
                node_names=node_names,
                dim_names=dim_names,
                progress=progress_info,
                session_id=session.id,
                task_id=session.task_id,
                pass_score=pass_score,
            )
        if payload:
            used_llm = True
        else:
            llm_ok = False
            detail = llm_client.last_error or "模型返回结构不合法"
            if raw:
                detail = f"{detail} | raw={raw[:300]}"

    if payload is None:
        payload = demo_engine.build_evaluation(
            {"id": session.task_id, "passScore": pass_score},
            {
                "id": script_ctx.get("id", session.script_id),
                "name": script_ctx.get("name", ""),
                "framework": script_ctx.get("framework") or {"nodes": []},
            },
            progress_info,
            session.id,
        )

    if progress is not None:
        progress.completed_times = next_count
        progress.updated_at = now_str()
    if task_row is not None:
        task_row.practiced_count = (task_row.practiced_count or 0) + 1
    db.add(
        Evaluation(
            session_id=session.id,
            task_id=session.task_id,
            total_score=payload["totalScore"],
            pass_result=payload["passResult"],
            payload=payload,
            created_at=now_str(),
        )
    )
    session.status = "reported"
    _log(db, "evaluation", "llm" if used_llm else "demo", llm_ok, _ms(t0), detail)
    try:
        db.commit()
    except IntegrityError:
        # 并发情况下另一个请求已生成报告：回滚本次计数，返回已有结果
        db.rollback()
        existing = _existing_evaluation(db, session.id)
        if existing:
            return copy.deepcopy(existing.payload)
        raise
    try:
        actor = db.get(User, int(session.user_id or 0))
        audit_service.log(
            db, actor, "生成评价报告", session.task_id and f"session={session.id}", f"{payload.get('totalScore', 0)} 分 {payload.get('passResult', '')}"
        )
    except Exception:  # noqa: BLE001 - 审计失败不影响评价结果返回
        db.rollback()
    return payload


def _get_session_row(db: Session, session_id: str) -> PracticeSession:
    session = db.get(PracticeSession, session_id)
    if not session:
        raise ApiError("会话不存在", 404)
    return session


def get_evaluation(db: Session, session_id: str) -> dict[str, Any]:
    session = _get_session_row(db, session_id)
    if session.status == "reported":
        row = _existing_evaluation(db, session.id)
        if row:
            return {"status": "done", "evaluation": copy.deepcopy(row.payload)}
        raise ApiError("评价结果不存在", 404)
    if session.status == "ended":
        raise ApiError("该任务未开启评价")
    if session.status != "evaluating":
        raise ApiError("评价尚未开始")
    since = session.evaluating_since or _now_ms()
    # 后台任务在跑（大模型评分可能需要数秒到数十秒）或仍在演示延迟内，都返回 analyzing；
    # 若后台任务异常退出（不在 _active_workers），轮询会在此处兜底补算
    if session.id in _active_workers or _now_ms() - since < settings.eval_delay_ms:
        return {"status": "analyzing"}
    payload = compute_evaluation(db, session)
    return {"status": "done", "evaluation": payload}


def evaluation_worker(session_id: str) -> None:
    """挂断后在后台生成报告（大模型评分较慢，前端轮询期间展示「分析中」状态）。"""
    if session_id in _active_workers:
        return
    _active_workers.add(session_id)
    try:
        time.sleep(settings.eval_delay_ms / 1000.0 + 0.05)
        with SessionLocal() as db:
            session = db.get(PracticeSession, session_id)
            if not session or session.status != "evaluating":
                return
            try:
                compute_evaluation(db, session)
            except Exception:  # noqa: BLE001 - 后台任务失败时，轮询会兜底重算
                db.rollback()
    finally:
        _active_workers.discard(session_id)
