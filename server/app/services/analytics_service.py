"""数据中心服务：任务/剧本/学员统计、分组 PK、对练记录、学员画像与人才库。"""
from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..errors import ApiError
from ..models import Evaluation, PracticeSession, Script, SopScript, SopSession, Task, User, now_str
from ..serializers import mode_label
from . import task_service


def _user_label(u: User | None) -> str:
    if not u:
        return "未知学员"
    return u.name or u.username or f"用户{u.id}"


def _level(avg: float, count: int) -> str:
    if count <= 0:
        return "暂无数据"
    if avg >= 85:
        return "优秀"
    if avg >= 70:
        return "良好"
    if avg >= 60:
        return "达标"
    return "待提升"


def _num(value: float | None, digits: int = 1) -> float:
    if value is None:
        return 0
    return round(float(value), digits)


def overview(db: Session) -> dict[str, Any]:
    users = {u.id: u for u in db.scalars(select(User)).all()}
    sessions = list(db.scalars(select(PracticeSession).order_by(PracticeSession.created_at.desc())).all())
    evals = list(db.scalars(select(Evaluation)).all())
    eval_by_session = {e.session_id: e for e in evals}
    tasks = list(db.scalars(select(Task).order_by(Task.created_at.desc(), Task.id.desc())).all())
    scripts = list(db.scalars(select(Script).order_by(Script.id)).all())
    script_names = {s.id: s.name for s in scripts}
    task_names = {t.id: t.name for t in tasks}

    # ---------------- 任务统计 ----------------
    task_rows: list[dict[str, Any]] = []
    for t in tasks:
        ts = [s for s in sessions if s.task_id == t.id]
        participant_ids = sorted({int(s.user_id) for s in ts if s.user_id})
        participant_names = [_user_label(users.get(uid)) for uid in participant_ids]
        task_evals = [eval_by_session[s.id] for s in ts if s.id in eval_by_session]
        scores = [e.total_score for e in task_evals]
        passed_evals = [e for e in task_evals if e.pass_result == "passed"]
        passed_users = {
            int(s.user_id) for s in ts if eval_by_session.get(s.id) and eval_by_session[s.id].pass_result == "passed"
        }
        completion_rate = round(len(passed_users) / len(participant_ids) * 100, 2) if participant_ids else 0.0
        progress = task_service.progress_of(db, t)
        hint_count = int(bool(t.node_hint)) + int(bool(t.speech_hint))
        hints = "全部开启" if hint_count == 2 else ("全部关闭" if hint_count == 0 else "部分开启")
        task_rows.append(
            {
                "taskId": t.id,
                "taskName": t.name,
                "createdAt": t.created_at,
                "updatedAt": t.updated_at,
                "scriptId": t.script_id,
                "scriptNames": [script_names.get(t.script_id, "已删除剧本")],
                "practiceCount": len(ts),
                "studentCount": len(participant_ids),
                "studentNames": participant_names,
                "hints": hints,
                "mode": t.mode,
                "modeLabel": mode_label(t.mode),
                "status": t.status,
                "learners": t.practiced_count,
                "completedTimes": progress["completedTimes"],
                "requiredTimes": progress["requiredTimes"],
                "requirementStatus": progress["requirementStatus"],
                "passUsers": len(passed_users),
                "completionRate": completion_rate,
                "avgScore": _num(sum(scores) / len(scores)) if scores else 0,
                "maxScore": max(scores) if scores else 0,
                "passRate": round(len(passed_evals) / len(task_evals) * 100, 1) if task_evals else 0.0,
            }
        )

    # ---------------- 剧本统计 ----------------
    script_rows: list[dict[str, Any]] = []
    for sc in scripts:
        sc_sessions = [s for s in sessions if s.script_id == sc.id]
        sc_evals = [eval_by_session[s.id] for s in sc_sessions if s.id in eval_by_session]
        scores = [e.total_score for e in sc_evals]
        passed = sum(1 for e in sc_evals if e.pass_result == "passed")
        script_rows.append(
            {
                "scriptId": sc.id,
                "name": sc.name,
                "group": sc.group_name,
                "taskCount": sum(1 for t in tasks if t.script_id == sc.id),
                "nodeCount": len(((sc.framework or {}).get("nodes") or [])),
                "dimCount": len(((sc.rubric or {}).get("dims") or [])),
                "sessionCount": len(sc_sessions),
                "evaluationCount": len(sc_evals),
                "avgScore": _num(sum(scores) / len(scores)) if scores else 0,
                "passRate": round(passed / len(sc_evals) * 100, 1) if sc_evals else 0.0,
                "updatedAt": sc.updated_at,
            }
        )

    # ---------------- 学员统计 / 人才库 ----------------
    student_rows: list[dict[str, Any]] = []
    student_users = [u for u in users.values() if u.role == "student"]
    for u in student_users:
        us = [s for s in sessions if int(s.user_id or 0) == u.id]
        ue = [eval_by_session[s.id] for s in us if s.id in eval_by_session]
        scores = [e.total_score for e in ue]
        passed = sum(1 for e in ue if e.pass_result == "passed")
        avg = _num(sum(scores) / len(scores)) if scores else 0.0
        student_rows.append(
            {
                "userId": u.id,
                "name": _user_label(u),
                "username": u.username or "",
                "group": u.group_name or "未分组",
                "practiceCount": len(us),
                "evaluationCount": len(ue),
                "avgScore": avg,
                "maxScore": max(scores) if scores else 0,
                "passedCount": passed,
                "passRate": round(passed / len(ue) * 100, 1) if ue else 0.0,
                "completedTasks": len({s.task_id for s in us}),
                "lastAt": us[0].created_at if us else "",
                "level": _level(avg, len(ue)),
            }
        )
    student_rows.sort(key=lambda r: (-float(r["avgScore"]), -int(r["practiceCount"])))

    # ---------------- 分组 PK ----------------
    group_map: dict[str, dict[str, Any]] = {}
    for row in student_rows:
        g = row["group"]
        item = group_map.setdefault(
            g, {"group": g, "studentCount": 0, "practiceCount": 0, "scoreSum": 0.0, "scoredStudents": 0, "passCount": 0}
        )
        item["studentCount"] += 1
        item["practiceCount"] += int(row["practiceCount"])
        item["passCount"] += int(row["passedCount"])
        if row["evaluationCount"]:
            item["scoreSum"] += float(row["avgScore"])
            item["scoredStudents"] += 1
    groups = [
        {
            "group": g["group"],
            "studentCount": g["studentCount"],
            "practiceCount": g["practiceCount"],
            "avgScore": _num(g["scoreSum"] / g["scoredStudents"]) if g["scoredStudents"] else 0,
            "passCount": g["passCount"],
            "level": _level(g["scoreSum"] / g["scoredStudents"] if g["scoredStudents"] else 0, g["scoredStudents"]),
        }
        for g in group_map.values()
    ]
    groups.sort(key=lambda r: (-float(r["avgScore"]), -int(r["practiceCount"])))

    # ---------------- 对练记录（文本回看） ----------------
    records: list[dict[str, Any]] = []
    for s in sessions[:60]:
        ev = eval_by_session.get(s.id)
        ctx = s.context or {}
        role_ctx = ctx.get("role") or {}
        records.append(
            {
                "sessionId": s.id,
                "taskId": s.task_id,
                "taskName": task_names.get(s.task_id) or ((ctx.get("task") or {}).get("name") or "已删除任务"),
                "scriptName": (ctx.get("script") or {}).get("name") or script_names.get(s.script_id, ""),
                "studentId": int(s.user_id or 0),
                "studentName": _user_label(users.get(int(s.user_id or 0))),
                "roleName": role_ctx.get("name") or "",
                "mode": s.mode,
                "modeLabel": mode_label(s.mode),
                "status": s.status,
                "score": ev.total_score if ev else 0,
                "passResult": ev.pass_result if ev else "",
                "hasEvaluation": bool(ev),
                "durationMs": int(s.elapsed_before_pause or 0),
                "recordingUrl": (s.context or {}).get("recordingUrl") or "",
                "createdAt": s.created_at,
            }
        )

    # ---------------- SOP 统计 ----------------
    sop_scripts = list(db.scalars(select(SopScript)).all())
    sop_sessions = list(db.scalars(select(SopSession).order_by(SopSession.created_at.desc())).all())
    finished = [s for s in sop_sessions if s.status == "已完成"]
    sop_scores = [s.score for s in finished]
    sop_recent = []
    for s in sop_sessions[:20]:
        sop_recent.append(
            {
                "id": s.id,
                "sopName": s.sop_name,
                "studentName": _user_label(users.get(int(s.user_id or 0))),
                "status": s.status,
                "score": s.score,
                "totalScore": s.total_score,
                "passScore": s.pass_score,
                "passed": s.status == "已完成" and s.score >= s.pass_score,
                "createdAt": s.created_at,
                "endedAt": s.ended_at,
            }
        )
    sop = {
        "scriptCount": len(sop_scripts),
        "enabledCount": sum(1 for x in sop_scripts if x.status == "启用"),
        "sessionCount": len(sop_sessions),
        "completedCount": len(finished),
        "avgScore": _num(sum(sop_scores) / len(sop_scores)) if sop_scores else 0,
        "passRate": round(sum(1 for s in finished if s.score >= s.pass_score) / len(finished) * 100, 1) if finished else 0.0,
        "recent": sop_recent,
    }

    return {
        "generatedAt": now_str(),
        "tasks": task_rows,
        "scripts": script_rows,
        "students": student_rows,
        "groups": groups,
        "records": records,
        "sop": sop,
    }


def student_profile(db: Session, user_id: int) -> dict[str, Any]:
    user = db.get(User, user_id)
    if not user:
        raise ApiError("学员不存在", 404)
    rows = list(
        db.execute(
            select(Evaluation, PracticeSession)
            .join(PracticeSession, PracticeSession.id == Evaluation.session_id)
            .where(PracticeSession.user_id == user_id)
            .order_by(Evaluation.id.asc())
        ).all()
    )
    dim_values: dict[str, list[int]] = {}
    trend: list[dict[str, Any]] = []
    trend_dims: list[str] = []
    task_scores: dict[int, dict[str, Any]] = {}
    task_names = {t.id: t.name for t in db.scalars(select(Task)).all()}
    scores: list[int] = []
    passed = 0
    for ev, sess in rows:
        payload = ev.payload or {}
        scores.append(ev.total_score)
        if ev.pass_result == "passed":
            passed += 1
        ctx = sess.context or {}
        task_name = task_names.get(sess.task_id) or ((ctx.get("task") or {}).get("name") or f"任务{sess.task_id}")
        created = str(payload.get("createdAt") or ev.created_at or "")
        point_dims: dict[str, int] = {}
        for item in payload.get("radar") or []:
            if not isinstance(item, dict):
                continue
            name = str(item.get("dim") or "").strip()
            if not name:
                continue
            try:
                val = int(round(float(item.get("score") or 0)))
            except (TypeError, ValueError):
                continue
            dim_values.setdefault(name, []).append(val)
            point_dims[name] = val
            if name not in trend_dims:
                trend_dims.append(name)
        trend.append({"date": created[:10], "score": ev.total_score, "taskName": task_name, "dims": point_dims})
        bucket = task_scores.setdefault(sess.task_id, {"taskId": sess.task_id, "taskName": task_name, "count": 0, "sum": 0})
        bucket["count"] += 1
        bucket["sum"] += ev.total_score

    radar = [
        {"dim": name, "score": int(round(sum(vals) / len(vals)))}
        for name, vals in dim_values.items()
        if vals
    ]
    avg = _num(sum(scores) / len(scores)) if scores else 0.0
    ordered = sorted(radar, key=lambda r: -int(r["score"]))
    tasks = [
        {
            "taskId": b["taskId"],
            "taskName": b["taskName"],
            "count": b["count"],
            "avgScore": _num(b["sum"] / b["count"]) if b["count"] else 0,
        }
        for b in task_scores.values()
    ]
    tasks.sort(key=lambda x: -int(x["count"]))
    return {
        "student": {
            "userId": user.id,
            "name": _user_label(user),
            "username": user.username or "",
            "group": user.group_name or "未分组",
            "type": user.type,
        },
        "summary": {
            "practiceCount": len(rows),
            "avgScore": avg,
            "maxScore": max(scores) if scores else 0,
            "passedCount": passed,
            "passRate": round(passed / len(rows) * 100, 1) if rows else 0.0,
            "completedTasks": len(tasks),
            "level": _level(avg, len(rows)),
        },
        "radar": radar,
        "strongDims": [r["dim"] for r in ordered[:2]],
        "weakDims": [r["dim"] for r in ordered[-2:]][::-1] if len(ordered) >= 2 else [],
        "trend": trend[-20:],
        "trendDims": trend_dims,
        "tasks": tasks,
    }
