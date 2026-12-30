"""教学首页看板、学员首页、学员任务列表/详情、学员练习报告列表。

看板与学员首页的所有指标均由业务表实时计算（不再写死）：
  - 用户数 / 新增用户：users
  - 活跃用户：已有练习记录的学员（practice_sessions.user_id 去重）
  - 学习时长：已结束会话的 elapsed_before_pause 累计
  - 最高分：evaluations.total_score 最大值；最多练习：learner_progress.completed_times 最大值
  - 学生排行：按学员（practice_sessions.user_id）聚合成平均分（支持任务 / 角色 / SOP 筛选）
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..errors import ApiError
from ..models import (
    Course,
    Evaluation,
    KnowledgeAsset,
    LearnerProgress,
    PracticeSession,
    Role,
    SopScript,
    SopSession,
    Task,
    User,
)
from ..serializers import mode_label, role_to_dict, task_to_dict
from .task_service import task_visible_to
from . import role_service, script_service, task_service


def _parse_dt(text: str | None) -> datetime | None:
    if not text:
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(str(text)[:19], fmt)
        except ValueError:
            continue
    return None


def _period_start(range_key: str, now: datetime) -> datetime:
    day = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if range_key == "month":
        return day.replace(day=1)
    if range_key == "quarter":
        q_month = ((now.month - 1) // 3) * 3 + 1
        return day.replace(month=q_month, day=1)
    if range_key == "year":
        return day.replace(month=1, day=1)
    return day - timedelta(days=day.weekday())  # week


def _in_range(text: str | None, start: datetime, end: datetime | None = None) -> bool:
    dt = _parse_dt(text)
    if dt is None:
        return False
    if dt < start:
        return False
    if end is not None and dt >= end:
        return False
    return True


def _pct(cur: float, prev: float) -> float | None:
    if prev <= 0:
        return 0.0 if cur <= 0 else None
    return round((cur - prev) / prev * 100, 1)


def _round_score(value: float) -> int | float:
    return int(round(value)) if abs(value - round(value)) < 1e-6 else round(value, 1)


def get_dashboard(db: Session, range_key: str = "week") -> dict[str, Any]:
    scripts = script_service.list_scripts(db)
    tasks = task_service.list_tasks(db)
    now = datetime.now()
    range_key = range_key if range_key in ("week", "month", "quarter", "year") else "week"
    start = _period_start(range_key, now)
    delta = now - start
    prev_start = start - delta

    status_counts: dict[str, int] = {"未开始": 0, "进行中": 0, "已结束": 0, "已暂停": 0}
    for t in tasks:
        status_counts[t["status"]] = status_counts.get(t["status"], 0) + 1

    total_users = int(db.scalar(select(func.count()).select_from(User)) or 0)
    month_prefix = now.strftime("%Y-%m")
    new_users = int(
        db.scalar(select(func.count()).select_from(User).where(User.joined_at.like(f"{month_prefix}%"))) or 0
    )
    active_users = int(db.scalar(select(func.count(func.distinct(PracticeSession.user_id)))) or 0)
    active_rate = round(active_users / total_users * 100) if total_users else 0

    total_ms = int(
        db.scalar(
            select(func.coalesce(func.sum(PracticeSession.elapsed_before_pause), 0)).where(
                PracticeSession.ended_at.is_not(None)
            )
        )
        or 0
    )
    finished_sessions = int(
        db.scalar(select(func.count()).select_from(PracticeSession).where(PracticeSession.ended_at.is_not(None))) or 0
    )
    total_hours = round(total_ms / 3600000, 1)
    avg_online_minutes = round(total_ms / 60000 / finished_sessions, 1) if finished_sessions else 0

    # 期间对比（当前周期 vs 上一周期）：新增用户、练习次数、学习时长、活跃学员
    users = list(db.scalars(select(User)).all())
    sessions = list(db.scalars(select(PracticeSession)).all())
    cur_new = sum(1 for u in users if _in_range(u.joined_at, start, now + timedelta(seconds=1)))
    prev_new = sum(1 for u in users if _in_range(u.joined_at, prev_start, start))
    cur_sessions = [s for s in sessions if _in_range(s.created_at, start, now + timedelta(seconds=1))]
    prev_sessions = [s for s in sessions if _in_range(s.created_at, prev_start, start)]
    cur_ms = sum(int(s.elapsed_before_pause or 0) for s in cur_sessions if s.ended_at is not None)
    prev_ms = sum(int(s.elapsed_before_pause or 0) for s in prev_sessions if s.ended_at is not None)
    cur_active = len({int(s.user_id or 0) for s in cur_sessions if s.user_id})
    prev_active = len({int(s.user_id or 0) for s in prev_sessions if s.user_id})
    compare = {
        "users": _pct(cur_new, prev_new),
        "active": _pct(cur_active, prev_active),
        "hours": _pct(cur_ms, prev_ms),
        "training": _pct(len(cur_sessions), len(prev_sessions)),
    }

    top_score = int(db.scalar(select(func.max(Evaluation.total_score))) or 0)
    most_practice = int(db.scalar(select(func.max(LearnerProgress.completed_times))) or 0)
    role_count = int(db.scalar(select(func.count()).select_from(Role)) or 0)

    # 知识库资产真实计数
    asset_counts: dict[str, int] = {"question": 0, "material": 0, "case": 0}
    for kind, cnt in db.execute(select(KnowledgeAsset.kind, func.count()).group_by(KnowledgeAsset.kind)).all():
        if kind in asset_counts:
            asset_counts[kind] = int(cnt or 0)
    sop_scripts = list(db.scalars(select(SopScript)).all())
    sop_enabled = sum(1 for s in sop_scripts if s.status == "启用")
    course_count = int(db.scalar(select(func.count()).select_from(Course)) or 0)
    sop_sessions = list(db.scalars(select(SopSession)).all())

    resource_detail = [
        {"key": "question", "label": "试题库试题", "value": asset_counts["question"]},
        {"key": "material", "label": "素材库素材", "value": asset_counts["material"]},
        {"key": "customer", "label": "模拟客户库", "value": role_count},
        {"key": "robot", "label": "机器人", "value": sop_enabled},
        {"key": "case", "label": "案例库", "value": asset_counts["case"]},
    ]
    resource_total = sum(v["value"] for v in resource_detail if isinstance(v["value"], int))

    quick_counts = {
        "training": None,  # 培训中心规划中
        "courseTask": len(tasks),
        "questionTask": asset_counts["question"],
        "publicCourse": course_count,
        "question": asset_counts["question"],
        "material": asset_counts["material"],
    }

    # 机构 & 部门排行（按任务分组 / SOP 场景聚合，全部来自真实练习与评价）
    task_ranking: list[dict[str, Any]] = []
    for t in tasks:
        task_sessions = [s for s in sessions if s.task_id == t["id"]]
        if not task_sessions:
            continue
        ev_scores = [
            ev.total_score
            for ev in db.scalars(
                select(Evaluation)
                .join(PracticeSession, PracticeSession.id == Evaluation.session_id)
                .where(PracticeSession.task_id == t["id"])
            ).all()
        ]
        per_user: dict[int, int] = {}
        for s in task_sessions:
            uid = int(s.user_id or 0)
            per_user[uid] = per_user.get(uid, 0) + 1
        task_ranking.append(
            {
                "taskId": t["id"],
                "taskName": t["name"],
                "group": t.get("group") or "未分组",
                "topScore": max(ev_scores) if ev_scores else 0,
                "mostPractice": max(per_user.values()) if per_user else 0,
                "practiceCount": len(task_sessions),
            }
        )
    task_ranking.sort(key=lambda r: (-int(r["topScore"]), -int(r["mostPractice"])))
    sop_ranking: list[dict[str, Any]] = []
    for sc in sop_scripts:
        rows = [s for s in sop_sessions if s.sop_id == sc.id]
        if not rows:
            continue
        scores = [int(s.score or 0) for s in rows if s.status == "已完成"]
        per_user: dict[int, int] = {}
        for s in rows:
            uid = int(s.user_id or 0)
            per_user[uid] = per_user.get(uid, 0) + 1
        sop_ranking.append(
            {
                "sopId": sc.id,
                "taskName": sc.name,
                "group": sc.scene or "通用业务场景",
                "topScore": max(scores) if scores else 0,
                "mostPractice": max(per_user.values()) if per_user else 0,
                "practiceCount": len(rows),
            }
        )
    sop_ranking.sort(key=lambda r: (-int(r["topScore"]), -int(r["mostPractice"])))

    return {
        "totalUsers": total_users,
        "activeUsers": active_users,
        "activeRate": active_rate,
        "totalLearningHours": total_hours,
        "avgOnlineTime": avg_online_minutes,
        "trainingSessions": len(sessions),
        "examCount": len(sop_sessions),
        "newUsers": new_users,
        "compare": compare,
        "quickCounts": quick_counts,
        "resourceTotal": resource_total,
        "resourceDetail": resource_detail,
        "taskOverview": [
            {"status": f"未开始({status_counts.get('未开始', 0)})", "value": status_counts.get("未开始", 0), "color": "#37c978"},
            {"status": f"进行中({status_counts.get('进行中', 0)})", "value": status_counts.get("进行中", 0), "color": "#4b8bff"},
            {"status": f"已结束({status_counts.get('已结束', 0)})", "value": status_counts.get("已结束", 0), "color": "#f5b83d"},
            {"status": f"已暂停({status_counts.get('已暂停', 0)})", "value": status_counts.get("已暂停", 0), "color": "#f58f4b"},
        ],
        "taskOverviewByType": [
            {"key": "llm", "label": "大模型对练", "count": len(tasks), "byStatus": status_counts},
            {"key": "sop", "label": "SOP 陪练", "count": len(sop_scripts), "enabled": sop_enabled},
        ],
        "ranking": {"llm": task_ranking, "sop": sop_ranking},
        "taskTotal": len(tasks),
        "topScore": top_score,
        "mostPractice": most_practice,
        "scripts": scripts,
        "tasks": tasks,
    }


def get_student_home(
    db: Session,
    user: Any = None,
    ranking_type: str = "llm",
    task_id: int | None = None,
    role_id: int | None = None,
) -> dict[str, Any]:
    rows = db.scalars(select(Task).order_by(Task.created_at.desc(), Task.id.desc())).all()
    all_tasks = [task_service.present(db, row) for row in rows if task_visible_to(row, user)]
    tasks = [t for t in all_tasks if t["status"] == "进行中"]
    completed_tasks = [t for t in tasks if (t.get("progress") or {}).get("requirementStatus") == "已通过"]

    ranking: list[dict[str, Any]] = []
    filter_tasks: list[dict[str, Any]] = []
    filter_roles: list[dict[str, Any]] = []
    users = {u.id: u for u in db.scalars(select(User)).all()}

    if ranking_type == "sop":
        sop_rows = list(db.scalars(select(SopScript).order_by(SopScript.id)).all())
        filter_tasks = [{"id": s.id, "name": s.name} for s in sop_rows]
        q = select(SopSession).where(SopSession.status == "已完成")
        if task_id:
            q = q.where(SopSession.sop_id == task_id)
        sop_sessions = list(db.scalars(q).all())
        grouped: dict[int, list[int]] = {}
        for s in sop_sessions:
            grouped.setdefault(int(s.user_id or 0), []).append(int(s.score or 0))
        for rank, (uid, scores) in enumerate(
            sorted(grouped.items(), key=lambda kv: -(sum(kv[1]) / len(kv[1])))[:10], start=1
        ):
            u = users.get(uid)
            name = (u.name if u else "") or "学员"
            ranking.append(
                {
                    "rank": rank,
                    "name": name,
                    "score": _round_score(sum(scores) / len(scores)),
                    "avatarText": name[:1] or "学",
                }
            )
    else:
        filter_tasks = [{"id": t["id"], "name": t["name"]} for t in all_tasks]
        # 角色筛选：来自练习会话上下文里出现过的客户角色
        role_names: dict[int, str] = {}
        for s in db.scalars(select(PracticeSession)).all():
            rid = int(s.role_id or 0)
            if rid and rid not in role_names:
                role_names[rid] = ((s.context or {}).get("role") or {}).get("name") or f"角色{rid}"
        filter_roles = [{"id": rid, "name": name} for rid, name in role_names.items()]

        q = (
            select(PracticeSession.user_id, func.avg(Evaluation.total_score))
            .join(Evaluation, Evaluation.session_id == PracticeSession.id)
            .group_by(PracticeSession.user_id)
        )
        if task_id:
            q = q.where(PracticeSession.task_id == task_id)
        if role_id:
            q = q.where(PracticeSession.role_id == role_id)
        grouped_rows = db.execute(q).all()
        for rank, (uid, avg) in enumerate(sorted(grouped_rows, key=lambda r: -float(r[1] or 0))[:10], start=1):
            user_row = users.get(int(uid)) if uid is not None else None
            name = (user_row.name if user_row else "") or "学员"
            ranking.append(
                {
                    "rank": rank,
                    "name": name,
                    "score": _round_score(float(avg or 0)),
                    "avatarText": name[:1] or "学",
                }
            )

    return {
        "completed": len(completed_tasks),
        "total": len(tasks),
        "completedTaskNames": [t["name"] for t in completed_tasks],
        "ranking": ranking,
        "tasks": [{"id": t["id"], "name": t["name"]} for t in tasks],
        "filterTasks": filter_tasks,
        "filterRoles": filter_roles,
        "rankingType": ranking_type,
    }


def _last_report_of(db: Session, user: Any, task_id: int) -> dict[str, Any] | None:
    q = (
        select(Evaluation, PracticeSession)
        .join(PracticeSession, PracticeSession.id == Evaluation.session_id)
        .where(PracticeSession.task_id == task_id)
        .order_by(Evaluation.id.desc())
    )
    is_teacher = bool(user and getattr(user, "role", "student") in ("teacher", "admin"))
    if not is_teacher and user is not None:
        q = q.where(PracticeSession.user_id == int(user.id))
    row = db.execute(q).first()
    if not row:
        return None
    ev, sess = row
    payload = ev.payload or {}
    return {
        "lastSessionId": ev.session_id,
        "lastScore": ev.total_score,
        "lastPassResult": ev.pass_result,
        "lastAt": payload.get("createdAt") or ev.created_at,
    }


def list_student_tasks(db: Session, keyword: str = "", user: Any = None) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for t in task_service.list_tasks_for_user(db, user, keyword):
        if t["status"] != "进行中":
            continue
        row = db.get(Task, t["id"])
        snapshot = (row.script_snapshot if row else None) or {}
        agent = {
            "agentKey": snapshot.get("agentKey") or "",
            "agentCategory": snapshot.get("agentCategory") or "",
            "agentName": snapshot.get("agentType") or "",
        }
        last = _last_report_of(db, user, t["id"]) or {}
        result.append({**t, **agent, "modeLabel": mode_label(t["mode"]), **last})
    return result


def student_task_detail(db: Session, task_id: int, user: Any = None) -> dict[str, Any]:
    task = task_service.get_task_row(db, task_id)
    if not task_visible_to(task, user):
        raise ApiError("任务不存在或不在您的练习范围内", 404)
    if task.status != "进行中":
        raise ApiError("任务未开始或已结束，暂不可练习")
    script_dict = task_service.resolve_task_script(db, task)

    roles: list[dict[str, Any]] = []
    for rid in script_dict.get("roleIds") or []:
        role = role_service.find_role_optional(db, int(rid))
        if role:
            roles.append(role_to_dict(role))
    default_role = next((r for r in roles if r["id"] == task.default_role_id), roles[0] if roles else None)
    if default_role is None:
        raise ApiError("该任务尚未配置可用的客户角色", 400)

    framework = script_dict.get("framework") or {"theme": "", "fileName": "", "nodes": []}
    uid = None if (user and getattr(user, "role", "student") in ("teacher", "admin")) else (int(user.id) if user is not None else None)
    progress = task_service.progress_of(db, task, uid)
    task_payload = task_to_dict(task, progress["completedTimes"])

    # 每个客户角色的练习统计（名单完成率 / 还需拨打 / 角色切换使用）
    is_teacher = bool(user and getattr(user, "role", "student") in ("teacher", "admin"))
    q = select(PracticeSession).where(PracticeSession.task_id == task_id)
    if not is_teacher and user is not None:
        q = q.where(PracticeSession.user_id == int(user.id))
    sessions = list(db.scalars(q).all())
    role_stats: list[dict[str, Any]] = []
    for r in roles:
        mine = [s for s in sessions if int(s.role_id or 0) == int(r["id"])]
        role_stats.append(
            {
                "roleId": r["id"],
                "roleName": r["name"],
                "practicedTimes": len(mine),
                "lastAt": mine[-1].created_at if mine else "",
                "practiced": len(mine) > 0,
            }
        )
    completed_roles = sum(1 for r in role_stats if r["practiced"])

    return {
        "task": task_payload,
        "script": {"id": script_dict["id"], "name": script_dict["name"], "framework": framework},
        "roles": roles,
        "defaultRoleId": default_role["id"],
        "progress": progress,
        "roleStats": role_stats,
        "completedRoleCount": completed_roles,
        "totalRoleCount": len(role_stats),
    }


def list_student_reports(db: Session, limit: int = 50, user: Any = None) -> list[dict[str, Any]]:
    """学员历史练习报告列表（最新在前）；学员仅看到自己的记录，教学端可见全部。"""
    rows = db.scalars(select(Evaluation).order_by(Evaluation.id.desc()).limit(limit)).all()
    result: list[dict[str, Any]] = []
    is_teacher = bool(user and getattr(user, "role", "student") in ("teacher", "admin"))
    for ev in rows:
        payload = ev.payload or {}
        session = db.get(PracticeSession, ev.session_id)
        if not is_teacher and user is not None and (not session or int(session.user_id or 0) != int(user.id)):
            continue
        task_row = db.get(Task, ev.task_id)
        ctx = (session.context if session else None) or {}
        task_ctx = ctx.get("task") or {}
        role_ctx = ctx.get("role") or {}
        result.append(
            {
                "sessionId": ev.session_id,
                "taskId": ev.task_id,
                "taskName": task_row.name if task_row else (task_ctx.get("name") or "已删除任务"),
                "roleName": role_ctx.get("name") or "",
                "totalScore": ev.total_score,
                "fullScore": payload.get("fullScore", 100),
                "passScore": payload.get("passScore", 0),
                "passResult": ev.pass_result,
                "resultText": payload.get("resultText", ""),
                "completedTimes": payload.get("completedTimes", 0),
                "requiredTimes": payload.get("requiredTimes", 0),
                "requirementStatus": payload.get("requirementStatus", "待完成"),
                "createdAt": payload.get("createdAt") or ev.created_at,
                "durationMs": (session.elapsed_before_pause if session else 0),
            }
        )
    return result


def task_report(db: Session, task_id: int) -> dict[str, Any]:
    """任务维度报表：完成情况、得分分布、通关率与最近练习记录（真实数据）。"""
    task = task_service.get_task_row(db, task_id)
    sessions = list(
        db.scalars(
            select(PracticeSession)
            .where(PracticeSession.task_id == task_id)
            .order_by(PracticeSession.created_at.desc())
        ).all()
    )
    eval_rows = list(
        db.execute(
            select(Evaluation, PracticeSession)
            .join(PracticeSession, PracticeSession.id == Evaluation.session_id)
            .where(PracticeSession.task_id == task_id)
            .order_by(Evaluation.id.desc())
        ).all()
    )
    scores = [ev.total_score for ev, _s in eval_rows]
    count = len(scores)
    avg_score = round(sum(scores) / count, 1) if count else 0
    max_score = max(scores) if scores else 0
    min_score = min(scores) if scores else 0
    passed_count = sum(1 for ev, _s in eval_rows if ev.pass_result == "passed")
    pass_rate = round(passed_count / count * 100, 1) if count else 0

    buckets = {"0-59": 0, "60-69": 0, "70-79": 0, "80-89": 0, "90-100": 0}
    for score in scores:
        if score < 60:
            buckets["0-59"] += 1
        elif score < 70:
            buckets["60-69"] += 1
        elif score < 80:
            buckets["70-79"] += 1
        elif score < 90:
            buckets["80-89"] += 1
        else:
            buckets["90-100"] += 1

    recent: list[dict[str, Any]] = []
    for ev, sess in eval_rows[:10]:
        ctx = sess.context or {}
        role_name = (ctx.get("role") or {}).get("name") or ""
        payload = ev.payload or {}
        recent.append(
            {
                "sessionId": ev.session_id,
                "roleName": role_name,
                "totalScore": ev.total_score,
                "passResult": ev.pass_result,
                "completedTimes": payload.get("completedTimes", 0),
                "requiredTimes": payload.get("requiredTimes", 0),
                "requirementStatus": payload.get("requirementStatus", ""),
                "durationMs": sess.elapsed_before_pause or 0,
                "createdAt": payload.get("createdAt") or ev.created_at,
            }
        )

    progress = task_service.progress_of(db, task)
    return {
        "taskId": task.id,
        "taskName": task.name,
        "status": task.status,
        "mode": task.mode,
        "requiredTimes": task.required_times,
        "passScore": task.pass_score,
        "practicedCount": task.practiced_count,
        "completedTimes": progress["completedTimes"],
        "requirementStatus": progress["requirementStatus"],
        "evaluationCount": count,
        "sessionCount": len(sessions),
        "avgScore": avg_score,
        "maxScore": max_score,
        "minScore": min_score,
        "passRate": pass_rate,
        "distribution": [{"label": k, "value": v} for k, v in buckets.items()],
        "recent": recent,
    }
