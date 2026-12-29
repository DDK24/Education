"""数据中心服务：任务/剧本/学员统计、分组 PK、对练记录、学员画像与人才库。"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..errors import ApiError
from ..models import Evaluation, PracticeSession, Script, SopScript, SopSession, Task, User, now_str
from ..serializers import mode_label
from . import task_service

WEEKDAY_LABELS = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
TEAM_ORDER = ["理财团队", "保险团队", "门店团队"]


def _parse_dt(text: str | None) -> datetime | None:
    if not text:
        return None
    raw = str(text)[:19]
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(raw, fmt)
        except ValueError:
            continue
    return None


def _add_months(day: datetime, months: int) -> datetime:
    total = day.year * 12 + (day.month - 1) + months
    year, month = divmod(total, 12)
    return day.replace(year=year, month=month + 1, day=1)


def _range_bounds(range_key: str) -> tuple[datetime, datetime, datetime] | None:
    """统计区间：本周（周一~周日）/ 本月（自然月）/ 本季（自然季度）；其他返回 None（全部）。"""
    if range_key not in ("week", "month", "quarter"):
        return None
    now = datetime.now()
    day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if range_key == "week":
        start = day - timedelta(days=day.weekday())
        return start, start + timedelta(days=7), start - timedelta(days=7)
    if range_key == "month":
        start = day.replace(day=1)
        return start, _add_months(start, 1), _add_months(start, -1)
    q_month = ((now.month - 1) // 3) * 3 + 1
    start = day.replace(month=q_month, day=1)
    return start, _add_months(start, 3), _add_months(start, -3)


def _in_period(text: str | None, start: datetime, end: datetime) -> bool:
    dt = _parse_dt(text)
    return bool(dt and start <= dt < end)


def _team_of_user(user: User | None) -> str:
    if not user:
        return "未分组"
    dept = (getattr(user, "department", "") or "").strip()
    if dept:
        parts = [p.strip() for p in dept.replace("/", " / ").split("/") if p.strip()]
        if parts:
            return parts[-1]
    return (user.group_name or "未分组").strip() or "未分组"


def _round0(value: float | None) -> int:
    return int(round(value or 0))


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


def overview(db: Session, range_key: str = "") -> dict[str, Any]:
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

    # ---------------- A14 数据中心：区间指标 / 趋势 / 任务完成 / 任务明细 / 团队排行 ----------------
    bounds = _range_bounds(range_key)
    if bounds:
        start, end, prev_start = bounds
        cur_sessions = [s for s in sessions if _in_period(s.created_at, start, end)]
        prev_sessions = [s for s in sessions if _in_period(s.created_at, prev_start, start)]
    else:
        cur_sessions = sessions
        prev_sessions = []
    cur_evals = [eval_by_session[s.id] for s in cur_sessions if s.id in eval_by_session]
    cur_scores = [int(e.total_score or 0) for e in cur_evals]
    avg_score_int = _round0(sum(cur_scores) / len(cur_scores)) if cur_scores else 0
    pass_score = 60
    if tasks:
        pass_score = _round0(sum(int(t.pass_score or 60) for t in tasks) / len(tasks))
    pass_gap = max(0, pass_score - avg_score_int)
    pass_rate_int = _round0(sum(1 for e in cur_evals if e.pass_result == "passed") / len(cur_evals) * 100) if cur_evals else 0
    participant_ids = {int(s.user_id or 0) for s in cur_sessions if int(s.user_id or 0) > 0}
    participants = len(participant_ids)
    student_total = len(student_users)
    coverage_rate = min(100, _round0(participants / student_total * 100)) if student_total else 0
    total_ms = sum(int(s.elapsed_before_pause or 0) for s in cur_sessions)
    total_hours = round(total_ms / 3600000, 1)
    compare_pct = _round0((len(cur_sessions) - len(prev_sessions)) / len(prev_sessions) * 100) if prev_sessions else None

    weekday_counts = [0] * 7
    for s in cur_sessions:
        dt = _parse_dt(s.created_at)
        if dt:
            weekday_counts[dt.weekday()] += 1
    trend = {
        "max": max(weekday_counts) if weekday_counts else 0,
        "points": [{"label": WEEKDAY_LABELS[i], "value": weekday_counts[i]} for i in range(7)],
    }

    def _task_metrics(ts: list[PracticeSession]) -> dict[str, Any]:
        learners = {int(s.user_id or 0) for s in ts if int(s.user_id or 0) > 0}
        evs = [eval_by_session[s.id] for s in ts if s.id in eval_by_session]
        scores = [int(e.total_score or 0) for e in evs]
        durations = [int(s.elapsed_before_pause or 0) for s in ts if int(s.elapsed_before_pause or 0) > 0]
        return {
            "learners": len(learners),
            "evaluationCount": len(evs),
            "avgScore": _round0(sum(scores) / len(scores)) if scores else 0,
            "maxScore": max(scores) if scores else 0,
            "passRate": _round0(sum(1 for e in evs if e.pass_result == "passed") / len(evs) * 100) if evs else 0,
            "avgDurationSec": _round0(sum(durations) / len(durations) / 1000) if durations else 0,
        }

    task_completion_items: list[dict[str, Any]] = []
    task_detail: list[dict[str, Any]] = []
    completion_tones = ["blue", "green", "purple"]
    for idx, t in enumerate(tasks):
        ts = [s for s in cur_sessions if s.task_id == t.id]
        if not ts:
            continue
        m = _task_metrics(ts)
        task_completion_items.append(
            {
                "key": f"task-{t.id}",
                "taskId": t.id,
                "name": t.name,
                "learners": m["learners"],
                "avgScore": m["avgScore"],
                "percent": min(100, _round0(m["learners"] / student_total * 100)) if student_total else 0,
                "tone": completion_tones[idx % len(completion_tones)],
            }
        )
        task_detail.append(
            {
                "taskId": t.id,
                "taskName": t.name,
                "mode": t.mode,
                "modeLabel": mode_label(t.mode),
                "learners": m["learners"],
                "avgScore": m["avgScore"],
                "maxScore": m["maxScore"],
                "passRate": m["passRate"],
                "avgDurationSec": m["avgDurationSec"],
            }
        )

    reach_ok = 0
    for e in cur_evals:
        payload = e.payload or {}
        try:
            done = int(payload.get("completedTimes") or 0)
            need = int(payload.get("requiredTimes") or 0)
        except (TypeError, ValueError):
            done, need = 0, 0
        if payload.get("requirementStatus") == "已通过" or (need > 0 and done >= need):
            reach_ok += 1
    reach_rate = _round0(reach_ok / len(cur_evals) * 100) if cur_evals else 0
    task_completion = {
        "items": task_completion_items,
        "reachRate": reach_rate,
        "reachTone": "orange",
    }

    team_map: dict[str, dict[str, Any]] = {}

    def _team_bucket(team: str) -> dict[str, Any]:
        return team_map.setdefault(
            team, {"team": team, "studentCount": 0, "practiceCount": 0, "scoreSum": 0, "scored": 0}
        )

    for u in student_users:
        _team_bucket(_team_of_user(u))["studentCount"] += 1
    for s in cur_sessions:
        u = users.get(int(s.user_id or 0))
        if not u or u.role != "student":
            continue
        bucket = _team_bucket(_team_of_user(u))
        bucket["practiceCount"] += 1
        ev = eval_by_session.get(s.id)
        if ev is not None:
            bucket["scoreSum"] += int(ev.total_score or 0)
            bucket["scored"] += 1
    team_ranking = [
        {
            "team": b["team"],
            "avgScore": _round0(b["scoreSum"] / b["scored"]) if b["scored"] else 0,
            "studentCount": b["studentCount"],
            "practiceCount": b["practiceCount"],
        }
        for b in team_map.values()
    ]

    def _team_sort(item: dict[str, Any]) -> tuple:
        if item["team"] in TEAM_ORDER:
            return (0, TEAM_ORDER.index(item["team"]), 0, "")
        return (1, 0, -int(item["avgScore"]), item["team"])

    team_ranking.sort(key=_team_sort)

    summary = {
        "totalSessions": len(cur_sessions),
        "sessionComparePct": compare_pct,
        "participants": participants,
        "studentTotal": student_total,
        "coverageRate": coverage_rate,
        "avgScore": avg_score_int,
        "passScore": pass_score,
        "passGap": pass_gap,
        "passRate": pass_rate_int,
        "totalHours": total_hours,
    }

    return {
        "generatedAt": now_str(),
        "tasks": task_rows,
        "scripts": script_rows,
        "students": student_rows,
        "groups": groups,
        "records": records,
        "sop": sop,
        "summary": summary,
        "trend": trend,
        "taskCompletion": task_completion,
        "taskDetail": task_detail,
        "teamRanking": team_ranking,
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
