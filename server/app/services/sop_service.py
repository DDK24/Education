"""SOP 流程陪练：可视化剧本（节点 / 分支跳转 / 评分规则）、测试机器人、学员对练会话。"""
from __future__ import annotations

import difflib
import random
import re
import time
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..errors import ApiError
from ..models import SopScript, SopSession, User, now_str
from . import compliance_service

TEACHER_ROLES = ("teacher", "admin")


def _now_ms() -> int:
    return int(time.time() * 1000)


def _uid() -> str:
    return f"sop-{_now_ms()}-{uuid.uuid4().hex[:6]}"


def _is_teacher(user: Any) -> bool:
    return bool(user and getattr(user, "role", "student") in TEACHER_ROLES)


def _clamp_int(value: Any, default: int, low: int, high: int) -> int:
    try:
        n = int(value)
    except (TypeError, ValueError):
        n = default
    return max(low, min(high, n))


def clean_keywords(raw: Any) -> list[str]:
    """关键词支持数组或字符串（中英文逗号、分号、斜杠、换行分隔），去重保序。"""
    if isinstance(raw, str):
        parts = re.split(r"[,，;；/\n]+", raw)
    elif isinstance(raw, (list, tuple)):
        parts = [str(x) for x in raw]
    else:
        parts = []
    out: list[str] = []
    for item in parts:
        text = str(item or "").strip()
        if text and text not in out:
            out.append(text[:40])
    return out[:20]


def normalize_nodes(raw_nodes: Any) -> list[dict[str, Any]]:
    nodes: list[dict[str, Any]] = []
    if not isinstance(raw_nodes, list):
        return nodes
    for item in raw_nodes:
        if not isinstance(item, dict):
            continue
        node_type = "jump" if str(item.get("type") or "").strip() == "jump" else "question"
        node_id = str(item.get("id") or "").strip() or f"n-{uuid.uuid4().hex[:8]}"
        branches: list[dict[str, Any]] = []
        for b in item.get("branches") or []:
            if not isinstance(b, dict):
                continue
            kws = clean_keywords(b.get("keywords"))
            target = str(b.get("targetId") or "").strip()
            if kws and target:
                branches.append({"keywords": kws, "targetId": target})
        node = {
            "id": node_id[:40],
            "type": node_type,
            "title": str(item.get("title") or "").strip()[:80] or f"节点{len(nodes) + 1}",
            "prompt": str(item.get("prompt") or "").strip()[:1000],
            "modelAnswer": str(item.get("modelAnswer") or "").strip()[:2000],
            "keywords": clean_keywords(item.get("keywords")),
            "score": _clamp_int(item.get("score"), 10, 0, 100) if node_type == "question" else 0,
            "maxAttempts": _clamp_int(item.get("maxAttempts"), 2, 1, 5),
            "branches": branches,
            "nextId": str(item.get("nextId") or "").strip() or None,
            "hint": str(item.get("hint") or "").strip()[:500],
        }
        nodes.append(node)

    ids = [n["id"] for n in nodes]
    if len(set(ids)) != len(ids):
        raise ApiError("节点 ID 不能重复")
    valid = set(ids)
    for n in nodes:
        if n["nextId"] and n["nextId"] not in valid:
            n["nextId"] = None
        n["branches"] = [b for b in n["branches"] if b["targetId"] in valid]
    if nodes and not any(n["type"] == "question" for n in nodes):
        raise ApiError("SOP 剧本至少需要一个对练节点")
    return nodes


def _normalize_config(raw: Any) -> dict[str, Any]:
    cfg = raw if isinstance(raw, dict) else {}
    return {
        "passScore": _clamp_int(cfg.get("passScore"), 60, 0, 100),
        "intro": str(cfg.get("intro") or "").strip()[:500],
        # 考试设置：examDurationMin=0 表示不限时；randomCount=0 表示按原顺序全部出题
        "examDurationMin": _clamp_int(cfg.get("examDurationMin"), 0, 0, 300),
        "randomCount": _clamp_int(cfg.get("randomCount"), 0, 0, 200),
    }


def _total_score(nodes: list[dict[str, Any]]) -> int:
    return sum(int(n.get("score") or 0) for n in nodes if n.get("type") == "question")


def script_to_dict(s: SopScript) -> dict[str, Any]:
    nodes = list(s.nodes or [])
    cfg = _normalize_config(s.config)
    return {
        "id": s.id,
        "name": s.name,
        "scene": s.scene,
        "description": s.description,
        "status": s.status,
        "config": cfg,
        "nodes": nodes,
        "totalScore": _total_score(nodes),
        "questionCount": sum(1 for n in nodes if n.get("type") == "question"),
        "updatedAt": s.updated_at,
        "createdAt": s.created_at,
        "creator": s.creator,
    }


def get_script_row(db: Session, sop_id: int) -> SopScript:
    row = db.get(SopScript, sop_id)
    if not row:
        raise ApiError("SOP 剧本不存在或已被删除", 404)
    return row


def get_script(db: Session, sop_id: int) -> dict[str, Any]:
    return script_to_dict(get_script_row(db, sop_id))


def list_scripts(db: Session, only_enabled: bool = False) -> list[dict[str, Any]]:
    stmt = select(SopScript).order_by(SopScript.updated_at.desc(), SopScript.id.desc())
    rows = db.scalars(stmt).all()
    return [script_to_dict(r) for r in rows if not only_enabled or r.status == "启用"]


def create_script(db: Session, data: dict[str, Any], creator: str = "admin") -> dict[str, Any]:
    name = str(data.get("name") or "").strip()
    if not name:
        raise ApiError("请输入 SOP 剧本名称")
    nodes = normalize_nodes(data.get("nodes"))
    if not nodes:
        # 新建时给出一个默认开场节点，便于直接进入画布编辑
        nodes = normalize_nodes(
            [
                {
                    "id": "n-1",
                    "type": "question",
                    "title": "开场确认需求",
                    "prompt": "客户：你好，我想咨询一下你们的产品。",
                    "modelAnswer": "您好，很高兴为您服务，请问您主要想了解哪方面的情况？",
                    "keywords": ["您好", "请问", "了解"],
                    "score": 10,
                }
            ]
        )
    status = str(data.get("status") or "草稿")
    if status not in ("草稿", "启用"):
        status = "草稿"
    now = now_str()
    row = SopScript(
        name=name[:100],
        scene=str(data.get("scene") or "通用业务场景")[:80],
        description=str(data.get("description") or "")[:2000],
        status=status,
        config=_normalize_config(data.get("config")),
        nodes=nodes,
        creator=creator[:60],
        created_at=now,
        updated_at=now,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return script_to_dict(row)


def update_script(db: Session, sop_id: int, data: dict[str, Any]) -> dict[str, Any]:
    row = get_script_row(db, sop_id)
    if data.get("name") is not None:
        name = str(data["name"]).strip()
        if not name:
            raise ApiError("请输入 SOP 剧本名称")
        row.name = name[:100]
    if data.get("scene") is not None:
        row.scene = str(data["scene"])[:80]
    if data.get("description") is not None:
        row.description = str(data["description"])[:2000]
    if data.get("status") is not None:
        st = str(data["status"])
        row.status = st if st in ("草稿", "启用") else row.status
    if data.get("config") is not None:
        row.config = _normalize_config(data["config"])
    if data.get("nodes") is not None:
        nodes = normalize_nodes(data["nodes"])
        if not any(n["type"] == "question" for n in nodes):
            raise ApiError("SOP 剧本至少需要一个对练节点")
        row.nodes = nodes
    row.updated_at = now_str()
    db.commit()
    db.refresh(row)
    return script_to_dict(row)


def delete_script(db: Session, sop_id: int) -> dict[str, bool]:
    row = get_script_row(db, sop_id)
    db.delete(row)
    db.commit()
    return {"ok": True}


# --------------------------------------------------------------------------- #
# 评分引擎
# --------------------------------------------------------------------------- #
def _norm_text(text: str) -> str:
    return re.sub(r"[\s，。！？、；：,.!?;:（）()\"'“”‘’]", "", (text or "").lower())


def _hits(keywords: list[str], text: str) -> list[str]:
    lower = (text or "").lower()
    return [k for k in keywords if k and k.lower() in lower]


def evaluate_node(node: dict[str, Any], text: str, attempt: int = 1) -> dict[str, Any]:
    """对单个对练节点的回答打分：关键词命中比例 + 标准话术相似度 + 纠正建议。"""
    raw = (text or "").strip()
    keywords = list(node.get("keywords") or [])
    hits = _hits(keywords, raw)
    missing = [k for k in keywords if k not in hits]
    ratio = (len(hits) / len(keywords)) if keywords else (1.0 if raw else 0.0)
    model = str(node.get("modelAnswer") or "")
    similarity = round(difflib.SequenceMatcher(None, _norm_text(raw), _norm_text(model)).ratio() * 100) if raw and model else 0
    max_score = int(node.get("score") or 0)
    earned = int(round(max_score * ratio)) if keywords else (max_score if raw else 0)
    passed = (ratio >= 0.5) if keywords else bool(len(raw) >= 2)
    max_attempts = int(node.get("maxAttempts") or 2)

    if passed:
        if missing:
            feedback = f"要点部分命中（{len(hits)}/{len(keywords)}），已覆盖主要方向；还可补充：{'、'.join(missing)}。"
        else:
            feedback = f"回答覆盖全部 {len(keywords)} 个关键要点，要点完整。"
    else:
        feedback = (
            f"关键要点命中不足（{len(hits)}/{len(keywords)}），缺少：{'、'.join(missing) or '关键内容'}"
            + (f"；还剩 {max_attempts - attempt} 次机会。" if attempt < max_attempts else "；已达最大尝试次数，将进入下一步。")
        )
    suggestion = ""
    if model:
        if not passed:
            suggestion = f"建议参考标准话术：{model}"
        elif similarity < 55:
            suggestion = "方向正确，建议使用更贴近标准话术的表达（可参考标准话术）。"
    if max_attempts and attempt > max_attempts:
        attempt = max_attempts
    return {
        "score": earned,
        "maxScore": max_score,
        "matchedKeywords": hits,
        "missingKeywords": missing,
        "similarity": similarity,
        "passed": passed,
        "feedback": feedback,
        "suggestion": suggestion,
    }


def _ordered_questions(nodes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [n for n in nodes if n.get("type") == "question"]


def first_question(nodes: list[dict[str, Any]]) -> dict[str, Any] | None:
    questions = _ordered_questions(nodes)
    return questions[0] if questions else None


def _node_after(
    nodes: list[dict[str, Any]], node: dict[str, Any], text: str, by_id: dict[str, dict[str, Any]]
) -> str | None:
    """回答/跳转后计算下一个对练节点：分支关键词 → nextId → 顺序；连续经过跳转节点自动路由。"""
    order = [n["id"] for n in nodes]

    def pick_from(current: dict[str, Any]) -> str | None:
        for b in current.get("branches") or []:
            if _hits(list(b.get("keywords") or []), text):
                return b.get("targetId")
        if current.get("nextId"):
            return current["nextId"]
        cid = current["id"]
        if cid in order:
            idx = order.index(cid)
            if idx + 1 < len(order):
                return order[idx + 1]
        return None

    target = pick_from(node)
    seen: set[str] = set()
    while target and target in by_id and target not in seen:
        seen.add(target)
        nxt = by_id[target]
        if nxt.get("type") != "jump":
            return target
        target = pick_from(nxt)
    if target and target in by_id and by_id[target].get("type") != "jump":
        return target
    return None


def _flow_hint(nodes: list[dict[str, Any]], current_id: str | None = None) -> list[dict[str, Any]]:
    questions = _ordered_questions(nodes)
    return [
        {
            "id": q["id"],
            "title": q["title"],
            "score": q.get("score", 0),
            "index": i + 1,
            "current": q["id"] == current_id,
        }
        for i, q in enumerate(questions)
    ]


def _answer_analysis(node: dict[str, Any], result: dict[str, Any]) -> dict[str, Any]:
    """答案解析：逐条要点命中与计分规则说明（命中 +x 分 / 缺失未得分）。"""
    keywords = list(node.get("keywords") or [])
    max_score = int(node.get("score") or 0)
    matched = list(result.get("matchedKeywords") or [])
    missing = list(result.get("missingKeywords") or [])
    if not keywords:
        return {
            "items": [],
            "rules": [
                {
                    "text": f"未配置关键要点：作答非空即得 {result.get('score', 0)} / {max_score} 分",
                    "hit": bool(result.get("passed")),
                }
            ],
        }
    per = round(max_score / len(keywords), 1)
    items = [
        {"keyword": k, "hit": k in matched, "points": per if k in matched else 0, "maxPoints": per}
        for k in keywords
    ]
    rules = [
        {
            "text": f"命中 {len(matched)}/{len(keywords)} 个要点，每个要点 +{per} 分，合计 +{result.get('score', 0)} 分",
            "hit": bool(matched),
        },
        {
            "text": (
                f"缺失 {len(missing)} 个要点（{'、'.join(missing)}），未得分"
                if missing
                else "全部要点命中，无缺失项"
            ),
            "hit": not missing,
        },
        {
            "text": "要点命中率 ≥ 50% 判定通过并进入下一节点；否则停留在当前节点重试",
            "hit": bool(result.get("passed")),
        },
    ]
    return {"items": items, "rules": rules}


def test_script(
    db: Session,
    sop_id: int,
    node_id: str | None,
    text: str,
    mode: str = "node",
    count: int = 1,
) -> dict[str, Any]:
    """测试机器人：给定节点（或随机抽题）与一段回答，返回命中关键词、相似度、得分、流程提示与答案解析（不落库）。"""
    script = script_to_dict(get_script_row(db, sop_id))
    content = (text or "").strip()
    if not content:
        raise ApiError("请输入测试回答内容")
    nodes = script["nodes"]
    by_id = {n["id"]: n for n in nodes}
    questions = _ordered_questions(nodes)
    if not questions:
        raise ApiError("该 SOP 剧本还没有对练节点")
    if mode == "random":
        node = random.choice(questions)
    else:
        node = by_id.get(str(node_id or "")) or questions[0]
    if node is None:
        raise ApiError("该 SOP 剧本还没有对练节点")
    flow_hint = _flow_hint(nodes, node["id"])
    if node.get("type") == "jump":
        next_id = _node_after(nodes, node, content, by_id)
        return {
            "node": {"id": node["id"], "title": node["title"], "type": "jump", "prompt": node.get("prompt", "")},
            "result": {
                "score": 0,
                "maxScore": 0,
                "matchedKeywords": [],
                "missingKeywords": [],
                "similarity": 0,
                "passed": True,
                "feedback": "跳转节点：按分支关键词路由到下一节点。",
                "suggestion": "",
            },
            "nextNodeId": next_id,
            "nextNodeTitle": by_id[next_id]["title"] if next_id else "",
            "flowHint": flow_hint,
            "answerAnalysis": {"items": [], "rules": []},
            "mode": mode,
            "count": max(1, int(count or 1)),
        }
    result = evaluate_node(node, content, 1)
    next_id = _node_after(nodes, node, content, by_id)
    return {
        "node": {
            "id": node["id"],
            "title": node["title"],
            "type": "question",
            "prompt": node.get("prompt", ""),
            "modelAnswer": node.get("modelAnswer", ""),
            "keywords": node.get("keywords", []),
            "score": node.get("score", 0),
        },
        "result": result,
        "nextNodeId": next_id,
        "nextNodeTitle": by_id[next_id]["title"] if next_id else "",
        "flowHint": flow_hint,
        "answerAnalysis": _answer_analysis(node, result),
        "mode": mode,
        "count": max(1, int(count or 1)),
    }


# --------------------------------------------------------------------------- #
# 学员对练会话
# --------------------------------------------------------------------------- #
def _public_node(node: dict[str, Any], nodes: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    data: dict[str, Any] = {
        "id": node["id"],
        "title": node["title"],
        "type": node.get("type", "question"),
        "prompt": node.get("prompt", ""),
        "hint": node.get("hint", ""),
        "score": node.get("score", 0),
        "maxAttempts": node.get("maxAttempts", 2),
    }
    if nodes is not None:
        questions = _ordered_questions(nodes)
        ids = [q["id"] for q in questions]
        data["index"] = ids.index(node["id"]) + 1 if node["id"] in ids else 0
        data["total"] = len(questions)
    return data


def _public_outline(nodes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {"id": q["id"], "title": q["title"], "score": q.get("score", 0), "index": i + 1}
        for i, q in enumerate(_ordered_questions(nodes))
    ]


def _session_nodes(sop_row: SopScript | None, session: SopSession) -> list[dict[str, Any]]:
    """会话实际使用的节点序列：随机出题时按 node_plan 抽取并按顺序串联，否则使用原流程。"""
    nodes = list((sop_row.nodes if sop_row else []) or [])
    plan = list(getattr(session, "node_plan", None) or [])
    if not plan:
        return nodes
    by_id = {n["id"]: n for n in nodes}
    ordered: list[dict[str, Any]] = []
    for i, nid in enumerate(plan):
        n = by_id.get(nid)
        if not n:
            continue
        nxt = plan[i + 1] if i + 1 < len(plan) else None
        ordered.append({**n, "branches": [], "nextId": nxt})
    return ordered


def _result_summary(session: SopSession, nodes: list[dict[str, Any]]) -> dict[str, Any]:
    logs = list(session.step_logs or [])
    radar: list[dict[str, Any]] = []
    for q in _ordered_questions(nodes):
        node_logs = [l for l in logs if l.get("nodeId") == q["id"]]
        if not node_logs:
            continue
        awarded = sum(int(l.get("awarded") or 0) for l in node_logs)
        max_score = int(q.get("score") or 0) or 1
        radar.append({"dim": q["title"], "score": min(100, int(round(awarded / max_score * 100)))})
    passed = session.status == "已完成" and int(session.score or 0) >= int(session.pass_score or 0)
    if passed:
        comment = f"本次 SOP 考核得分 {session.score}/{session.total_score}，达到通关线 {session.pass_score} 分，流程要点掌握较好。"
    else:
        comment = f"本次 SOP 考核得分 {session.score}/{session.total_score}，未达到通关线 {session.pass_score} 分，建议重点复习缺失要点后再次练习。"
    return {"passed": passed, "comment": comment, "radar": radar}


def _find_session(db: Session, session_id: str) -> SopSession:
    row = db.get(SopSession, session_id)
    if not row:
        raise ApiError("SOP 练习不存在或已过期", 404)
    return row


def _assert_access(session: SopSession, user: Any) -> None:
    if _is_teacher(user):
        return
    if int(session.user_id or 0) != int(getattr(user, "id", 0) or 0):
        raise ApiError("无权访问他人的 SOP 练习记录", 403)


def session_to_summary(s: SopSession, student_name: str = "") -> dict[str, Any]:
    passed = s.status == "已完成" and s.score >= s.pass_score
    data: dict[str, Any] = {
        "id": s.id,
        "sopId": s.sop_id,
        "sopName": s.sop_name,
        "studentName": student_name,
        "status": s.status,
        "score": s.score,
        "totalScore": s.total_score,
        "passScore": s.pass_score,
        "passed": passed,
        "stepCount": len(s.step_logs or []),
        "createdAt": s.created_at,
        "endedAt": s.ended_at,
    }
    return data


def session_detail(db: Session, session: SopSession, sop: SopScript | None = None) -> dict[str, Any]:
    sop_row = sop or db.get(SopScript, session.sop_id)
    nodes = _session_nodes(sop_row, session)
    by_id = {n["id"]: n for n in nodes}
    current = by_id.get(session.current_node_id)
    cfg = _normalize_config((sop_row.config if sop_row else {}) or {})
    summary = session_to_summary(session)
    if cfg.get("examDurationMin"):
        if session.status == "进行中":
            try:
                started = datetime.strptime(str(session.created_at)[:19], "%Y-%m-%d %H:%M:%S")
                elapsed = max(0.0, (datetime.now() - started).total_seconds())
                summary["remainingSeconds"] = max(0, int(cfg["examDurationMin"] * 60 - elapsed))
            except ValueError:
                summary["remainingSeconds"] = int(cfg["examDurationMin"] * 60)
        else:
            summary["remainingSeconds"] = 0
    detail: dict[str, Any] = {
        "session": summary,
        "sop": {
            "id": session.sop_id,
            "name": sop_row.name if sop_row else session.sop_name,
            "scene": sop_row.scene if sop_row else "",
            "description": sop_row.description if sop_row else "",
            "config": cfg,
            "nodes": _public_outline(nodes),
        },
        "current": _public_node(current, nodes) if current and session.status == "进行中" else None,
        "logs": list(session.step_logs or []),
    }
    if session.status == "已完成":
        detail["summary"] = _result_summary(session, nodes)
    return detail


def start_session(db: Session, sop_id: int, user: Any) -> dict[str, Any]:
    row = get_script_row(db, sop_id)
    if row.status != "启用" and not _is_teacher(user):
        raise ApiError("该 SOP 剧本尚未启用，暂不可练习", 400)
    nodes = list(row.nodes or [])
    first = first_question(nodes)
    if first is None:
        raise ApiError("该 SOP 剧本还没有对练节点", 400)
    cfg = _normalize_config(row.config)
    questions = _ordered_questions(nodes)
    plan: list[str] = []
    random_count = int(cfg.get("randomCount") or 0)
    if random_count > 0 and random_count < len(questions):
        plan = [q["id"] for q in random.sample(questions, random_count)]
        first = next((n for n in nodes if n["id"] == plan[0]), first)
    total_score = _total_score(nodes)
    if plan:
        by_id = {n["id"]: n for n in nodes}
        total_score = sum(int(by_id[i].get("score") or 0) for i in plan if i in by_id)
    now_ms = _now_ms()
    session = SopSession(
        id=_uid(),
        sop_id=row.id,
        sop_name=row.name,
        user_id=int(getattr(user, "id", 4) or 4),
        status="进行中",
        current_node_id=first["id"],
        current_attempts=0,
        current_started_at=now_ms,
        score=0,
        total_score=total_score,
        pass_score=cfg["passScore"],
        step_logs=[],
        node_plan=plan,
        created_at=now_str(),
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    return session_detail(db, session, row)


def get_session(db: Session, session_id: str, user: Any) -> dict[str, Any]:
    row = _find_session(db, session_id)
    _assert_access(row, user)
    return session_detail(db, row)


def answer(db: Session, session_id: str, text: str, user: Any) -> dict[str, Any]:
    row = _find_session(db, session_id)
    _assert_access(row, user)
    if row.status != "进行中":
        raise ApiError("本次 SOP 练习已结束", 400)
    content = (text or "").strip()
    if not content:
        raise ApiError("请输入回答内容")
    compliance_service.check_student(db, content, row.id)
    sop = db.get(SopScript, row.sop_id)
    if sop is None:
        raise ApiError("SOP 剧本已不存在", 404)
    nodes = _session_nodes(sop, row)
    by_id = {n["id"]: n for n in nodes}
    node = by_id.get(row.current_node_id)
    if node is None or node.get("type") != "question":
        first = first_question(nodes)
        if first is None:
            raise ApiError("该 SOP 剧本还没有对练节点", 400)
        node = first
        row.current_node_id = first["id"]
        row.current_attempts = 0
        row.current_started_at = _now_ms()

    attempt = int(row.current_attempts or 0) + 1
    now_ms = _now_ms()
    elapsed_ms = max(200, now_ms - int(row.current_started_at or now_ms))
    speed = round(len(content) / (elapsed_ms / 60000)) if elapsed_ms > 0 else 0
    speed_hint = "过快" if speed > 360 else ("偏慢" if speed < 60 else "适中")

    result = evaluate_node(node, content, attempt)
    max_attempts = int(node.get("maxAttempts") or 2)
    passed_natural = bool(result["passed"])
    passed_final = passed_natural or attempt >= max_attempts
    forced = (not passed_natural) and passed_final

    # 同一节点多次作答：累计得分不超过该节点满分（按最佳一次计入）
    logs = list(row.step_logs or [])
    prev_awarded = sum(int(l.get("awarded") or 0) for l in logs if l.get("nodeId") == node["id"])
    awarded = max(0, int(result["score"]) - prev_awarded)
    row.score = min(int(row.total_score or 0), int(row.score or 0) + awarded)

    log = {
        "nodeId": node["id"],
        "nodeTitle": node["title"],
        "prompt": node.get("prompt", ""),
        "text": content,
        "score": result["score"],
        "awarded": awarded,
        "maxScore": result["maxScore"],
        "matchedKeywords": result["matchedKeywords"],
        "missingKeywords": result["missingKeywords"],
        "similarity": result["similarity"],
        "passed": passed_natural,
        "forced": forced,
        "feedback": result["feedback"],
        "suggestion": result["suggestion"],
        "attempts": attempt,
        "elapsedMs": elapsed_ms,
        "speed": speed,
        "speedHint": speed_hint,
        "at": now_str(),
        "ts": now_ms,
    }
    logs.append(log)
    row.step_logs = logs

    next_node_id: str | None = None
    completed = False
    if passed_final:
        next_node_id = _node_after(nodes, node, content, by_id)
        if next_node_id:
            row.current_node_id = next_node_id
            row.current_attempts = 0
            row.current_started_at = now_ms
        else:
            row.status = "已完成"
            row.ended_at = now_str()
            row.current_node_id = ""
            row.current_attempts = 0
            completed = True
    else:
        row.current_attempts = attempt
        row.current_started_at = now_ms

    db.commit()
    db.refresh(row)
    detail = session_detail(db, row, sop)
    detail["result"] = {
        "nodeId": node["id"],
        "nodeTitle": node["title"],
        "score": result["score"],
        "awarded": awarded,
        "maxScore": result["maxScore"],
        "matchedKeywords": result["matchedKeywords"],
        "missingKeywords": result["missingKeywords"],
        "similarity": result["similarity"],
        "passed": passed_natural,
        "forced": forced,
        "feedback": result["feedback"],
        "suggestion": result["suggestion"],
        "attempts": attempt,
        "maxAttempts": max_attempts,
        "speed": speed,
        "speedHint": speed_hint,
        "nextNodeId": next_node_id,
        "completed": completed,
    }
    detail["completed"] = completed
    return detail


def finish_session(db: Session, session_id: str, user: Any) -> dict[str, Any]:
    row = _find_session(db, session_id)
    _assert_access(row, user)
    if row.status == "进行中":
        row.status = "已完成"
        row.ended_at = now_str()
        row.current_node_id = ""
        db.commit()
        db.refresh(row)
    return session_detail(db, row)


def list_sessions(db: Session, user: Any, limit: int = 50) -> list[dict[str, Any]]:
    stmt = select(SopSession).order_by(SopSession.created_at.desc(), SopSession.id.desc()).limit(min(max(limit, 1), 200))
    rows = db.scalars(stmt).all()
    names: dict[int, str] = {}
    result: list[dict[str, Any]] = []
    for s in rows:
        if not _is_teacher(user) and int(s.user_id or 0) != int(getattr(user, "id", 0) or 0):
            continue
        if s.user_id not in names:
            u = db.get(User, int(s.user_id or 0))
            names[s.user_id] = (u.name if u else "") or ""
        result.append(session_to_summary(s, names.get(s.user_id, "")))
    return result
