"""演示数据：在基础种子数据之上，补充对练会话、评价报告与 SOP 考试记录。

用法（在 server 目录下）：
    python -m app.demo_seed            # 清空并重建完整演示数据（推荐演示前执行）
    python -m app.demo_seed --keep     # 保留已有业务数据，仅追加演示会话
"""
from __future__ import annotations

import argparse
import copy
from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from .database import Base, SessionLocal, engine, ensure_light_migrations
from .models import (
    DialogTurn,
    Evaluation,
    PracticeSession,
    Script,
    SopScript,
    SopSession,
    Task,
    User,
)
from .seed import reset_and_seed
from .services import demo_engine

FINANCE_TURNS = [
    ("ai", "你好，我想了解一下你们这边的理财产品，有什么推荐的吗？"),
    ("student", "您好，我们的理财产品分为稳健型和收益型。稳健型风险等级 R2，适合追求稳健收益的客户。"),
    ("ai", "稳健型和收益高一点的有什么区别？风险等级是怎么划分的？"),
    ("student", "稳健型主要投资低波动资产，风险等级 R2；收益型净值会随市场波动，风险等级 R3，需要先做风险测评。"),
    ("ai", "那如果急用钱的话能不能取出来？起购金额是多少？"),
    ("student", "稳健型有 90 天和 180 天期限，到期可赎回；起购金额 1 万元，购买前需要完成风险揭示书签署。"),
    ("ai", "好的，听起来比较适合我，具体怎么买？"),
    ("student", "我帮您预约风险测评，确认适当性匹配后就可以在手机银行上直接购买，我不承诺具体收益，但会把风险讲清楚。"),
]

INSURANCE_TURNS = [
    ("ai", "你好，我想了解一下你们的保险产品，有什么推荐的吗？"),
    ("student", "您好，方便先了解一下您的保障需求和家庭情况吗？这样我能帮您匹配合适的险种。"),
    ("ai", "医疗险和重疾险有什么区别？我这种情况更适合哪一种？"),
    ("student", "医疗险主要报销住院和门诊费用，重疾险是确诊约定疾病后一次性给付；两者作用不同，可以搭配配置。"),
    ("ai", "保额买多少合适？保费大概要多少？"),
    ("student", "保额建议结合您的收入与家庭责任来定，一般建议覆盖 3 到 5 年收入，保费控制在年收入 10% 左右比较合理。"),
    ("ai", "投保时有什么需要特别注意的吗？比如健康告知或者等待期。"),
    ("student", "投保时一定要如实告知健康状况和既往病史，医疗险一般有 30 天等待期，具体以条款为准。"),
]

# Figma A14 数据中心样张：本周（周一~周日）对练次数分布，共 144 次；上一周 129 次（较上周期 +12%）
WEEK_COUNTS = [14, 21, 12, 26, 31, 18, 22]
PREV_WEEK_COUNTS = [18, 19, 17, 20, 19, 18, 18]

# 本周样本分布：(任务ID, 学员ID, 课次, 目标均分, 达标(≥60)次数, 最高分)
# 汇总后：任务1（金融理财产品营销）48 次 · 均分 52 · 最高 69 · 通关 21% · 平均 1 分 48 秒
#         任务2（金融保险客服）96 次 · 均分 58 · 最高 71 · 通关 47% · 平均 2 分 12 秒
#         团队排行：理财团队 56 / 保险团队 58 / 门店团队 41；整体均分 56
WEEK_BUCKETS = [
    (9001, 4, 12, 52.5, 2, 69),
    (9001, 6, 12, 52.5, 3, 69),
    (9002, 4, 21, 58.5, 11, 71),
    (9002, 6, 21, 58.5, 11, 71),
    (9001, 5, 6, 62.0, 3, 69),
    (9001, 7, 6, 62.0, 2, 69),
    (9002, 5, 27, 57.5, 12, 71),
    (9002, 7, 27, 57.5, 11, 71),
    (9001, 8, 12, 41.0, 0, 69),
]

TASK_DURATION_SEC = {9001: 108, 9002: 132}
TASK_ROLE_ID = {9001: 101, 9002: 102}


def _make_scores(count: int, avg: float, pass_count: int, max_score: int, low: int = 35) -> list[int]:
    """生成指定均分、通关次数与最高分的确定性分数列表（≥60 视为通关）。"""
    if count <= 0:
        return []
    pass_count = max(0, min(pass_count, count))
    fail_count = count - pass_count
    total = int(round(avg * count))
    if pass_count:
        if pass_count == 1:
            passed = [max_score]
        else:
            passed = [60 + round((max_score - 60) * k / (pass_count - 1)) for k in range(pass_count)]
    else:
        passed = []
    if fail_count:
        if fail_count == 1:
            failed = [(low + 59) // 2]
        else:
            failed = [low + round((59 - low) * k / (fail_count - 1)) for k in range(fail_count)]
    else:
        failed = []
    vals = passed + failed
    diff = total - sum(vals)
    guard = 0
    while diff != 0 and guard < 5000:
        moved = False
        for i in range(count):
            lo, hi = (60, max_score) if i < pass_count else (low, 59)
            if diff > 0 and vals[i] < hi:
                vals[i] += 1
                diff -= 1
                moved = True
            elif diff < 0 and vals[i] > lo:
                vals[i] -= 1
                diff += 1
                moved = True
            if diff == 0:
                break
        if not moved:
            break
        guard += 1
    return vals


def _make_durations(count: int, avg_sec: int) -> list[int]:
    offsets = (-18, 12, -6, 24, -12)
    vals = [avg_sec + offsets[i % len(offsets)] for i in range(count)]
    if vals:
        vals[-1] += avg_sec * count - sum(vals)
    return [max(60, v) for v in vals]


def _force_payload(payload: dict, score: int, pass_score: int, created_at: str) -> dict:
    """按目标分数改写演示评价报告，保证总分 / 结论 / 雷达均值一致。"""
    data = copy.deepcopy(payload)
    offsets = [4, -2, 3, -3, -2]
    for idx, item in enumerate(data.get("radar") or []):
        item["score"] = max(30, min(98, int(score + offsets[idx % len(offsets)])))
    data["totalScore"] = int(score)
    data["passScore"] = int(pass_score)
    data["passResult"] = "passed" if score >= pass_score else "failed"
    data["resultText"] = "恭喜您，已通过本次练习" if score >= pass_score else "很遗憾，您未通过练习"
    data["createdAt"] = created_at
    return data


def _sync_demo_members(db: Session) -> None:
    """demo_seed 独立运行时补齐 Figma 演示成员（周天 / 林可 / 陈小满 / 张一鸣）。"""
    from .security import DEFAULT_PASSWORD, hash_password

    profiles = {
        3: ("admin", "admin", "金融事业部 / 理财团队", "13800002041"),
        4: ("test", "test", "金融事业部 / 理财团队", "13900007710"),
        5: ("周天", "zhoutian", "金融事业部 / 保险团队", "13600003328"),
        6: ("林可", "linke", "金融事业部 / 理财团队", "13700009012"),
    }
    for uid, (name, username, dept, phone) in profiles.items():
        u = db.get(User, uid)
        if not u:
            continue
        u.name = name
        u.username = username
        u.department = dept
        u.group_name = dept.split(" / ")[-1]
        u.phone = phone
    extras = [
        (7, "陈小满", "chenxm", "金融事业部 / 保险团队", "13500006671"),
        (8, "张一鸣", "zhangym", "零售事业部 / 门店团队", "13200004410"),
    ]
    for uid, name, username, dept, phone in extras:
        if db.get(User, uid):
            continue
        db.add(
            User(
                id=uid,
                name=name,
                username=username,
                password_hash=hash_password(DEFAULT_PASSWORD),
                role="student",
                type="学员",
                group_name=dept.split(" / ")[-1],
                phone=phone,
                department=dept,
                is_active=True,
                joined_at="2025-08-27 09:43:12",
            )
        )
    db.flush()

# (SOP会话ID, SOP ID, 学员ID, 创建时间, 得分比例)
DEMO_SOP_SESSIONS = [
    ("demo-sop-001", 1, 4, "2026-12-28 09:10:00", 1.0),
    ("demo-sop-002", 2, 5, "2026-12-26 14:30:00", 1.0),
    ("demo-sop-003", 1, 5, "2026-12-20 11:15:00", 0.85),
    ("demo-sop-004", 2, 6, "2026-12-12 10:40:00", 0.75),
]


def _dt(s: str) -> datetime:
    return datetime.strptime(s, "%Y-%m-%d %H:%M:%S")


def _ms(dt: datetime) -> int:
    return int(dt.timestamp() * 1000)


def _build_week_plan() -> list[dict]:
    """按当前日期所在周生成演示练习计划：本周 144 条（含评价）+ 上一周 129 条（用于环比）。"""
    today = datetime.now().replace(hour=0, minute=0, second=0, microsecond=0)
    monday = today - timedelta(days=today.weekday())
    queues = []
    for task_id, user_id, count, avg, pass_count, max_score in WEEK_BUCKETS:
        queues.append(
            {
                "task_id": task_id,
                "user_id": user_id,
                "count": count,
                "scores": _make_scores(count, avg, pass_count, max_score),
                "durations": _make_durations(count, TASK_DURATION_SEC.get(task_id, 120)),
                "pos": 0,
            }
        )
    descriptors: list[dict] = []
    while any(q["pos"] < q["count"] for q in queues):
        for q in queues:
            if q["pos"] >= q["count"]:
                continue
            k = q["pos"]
            n = q["count"]
            idx = (k * 5) % n
            descriptors.append(
                {
                    "task_id": q["task_id"],
                    "user_id": q["user_id"],
                    "score": q["scores"][idx],
                    "duration_sec": q["durations"][idx],
                }
            )
            q["pos"] += 1

    plans: list[dict] = []
    cursor = 0
    for day_idx, day_count in enumerate(WEEK_COUNTS):
        day = monday + timedelta(days=day_idx)
        for slot in range(day_count):
            item = descriptors[cursor]
            cursor += 1
            created = day + timedelta(minutes=9 * 60 + slot * 15)
            plans.append({**item, "created": created.strftime("%Y-%m-%d %H:%M:%S"), "evaluated": True})

    prev_monday = monday - timedelta(days=7)
    prev_idx = 0
    for day_idx, day_count in enumerate(PREV_WEEK_COUNTS):
        day = prev_monday + timedelta(days=day_idx)
        for slot in range(day_count):
            prev_idx += 1
            task_id = 9001 if prev_idx % 3 == 0 else 9002
            user_id = [4, 5, 6, 7, 8][prev_idx % 5]
            created = day + timedelta(minutes=9 * 60 + slot * 15)
            plans.append(
                {
                    "task_id": task_id,
                    "user_id": user_id,
                    "score": 0,
                    "duration_sec": TASK_DURATION_SEC.get(task_id, 120),
                    "created": created.strftime("%Y-%m-%d %H:%M:%S"),
                    "evaluated": False,
                }
            )
    return plans


def _add_practice_sessions(db: Session) -> int:
    scripts = {s.id: s for s in db.scalars(select(Script)).all()}
    tasks = {t.id: t for t in db.scalars(select(Task)).all()}
    users = {u.id: u for u in db.scalars(select(User)).all()}
    roles = {}
    from .models import Role

    for r in db.scalars(select(Role)).all():
        roles[r.id] = r

    plans = _build_week_plan()
    evaluated_seq = 0
    for seq, plan in enumerate(plans, start=1):
        sid = f"demo-s-{seq:03d}"
        task_id = plan["task_id"]
        user_id = plan["user_id"]
        task = tasks.get(task_id)
        if not task:
            continue
        script = scripts.get(task.script_id)
        if not script:
            continue
        user = users.get(user_id)
        role_id = TASK_ROLE_ID.get(task_id, task.default_role_id or 101)
        role = roles.get(role_id)
        start_dt = _dt(plan["created"])
        duration_ms = int(plan["duration_sec"]) * 1000
        end_dt = start_dt + timedelta(milliseconds=duration_ms)
        ctx = {
            "task": {"id": task.id, "name": task.name},
            "script": {"id": script.id, "name": script.name},
            "role": {
                "id": role_id,
                "name": role.name if role else "客户",
                "gender": role.gender if role else "女",
                "avatar": role.avatar if role else "zhao",
                "voice": role.voice if role else "",
            },
            "user": {"id": user_id, "name": user.name if user else "学员"},
        }
        db.add(
            PracticeSession(
                id=sid,
                task_id=task.id,
                script_id=script.id,
                role_id=role_id,
                mode="realtime",
                status="reported" if plan["evaluated"] else "ended",
                user_id=user_id,
                started_at=_ms(start_dt),
                elapsed_before_pause=duration_ms,
                ended_at=_ms(end_dt),
                stage_index=0,
                context=ctx,
                created_at=plan["created"],
            )
        )
        db.flush()
        if not plan["evaluated"]:
            continue
        evaluated_seq += 1
        turns = FINANCE_TURNS if task.script_id == 2671 else INSURANCE_TURNS
        for seq_turn, (speaker, text) in enumerate(turns, start=1):
            db.add(
                DialogTurn(
                    id=f"{sid}-t{seq_turn}",
                    session_id=sid,
                    seq=seq_turn,
                    speaker=speaker,
                    text=text,
                    at=_ms(start_dt) + seq_turn * 25000,
                    interrupted=False,
                )
            )
        reach_ok = int(round(evaluated_seq * 53 / 100)) > int(round((evaluated_seq - 1) * 53 / 100))
        completed_times = task.required_times if reach_ok else 4
        payload = demo_engine.build_evaluation(
            {"id": task.id, "passScore": task.pass_score},
            {"id": script.id, "name": script.name, "framework": script.framework or {"nodes": []}},
            {
                "completedTimes": completed_times,
                "requiredTimes": task.required_times,
                "requirementStatus": "已通过" if completed_times >= task.required_times else "待完成",
            },
            sid,
        )
        payload = _force_payload(
            payload,
            int(plan["score"]),
            task.pass_score,
            end_dt.strftime("%Y-%m-%d %H:%M:%S"),
        )
        db.add(
            Evaluation(
                session_id=sid,
                task_id=task.id,
                total_score=payload["totalScore"],
                pass_result=payload["passResult"],
                payload=payload,
                created_at=end_dt.strftime("%Y-%m-%d %H:%M:%S"),
            )
        )
    return len(plans)


def _sop_logs(sop: SopScript, ratio: float, at: str) -> tuple[list[dict], int, int]:
    logs: list[dict] = []
    total = 0
    score_sum = 0
    for node in sop.nodes or []:
        if node.get("type") != "question":
            continue
        full = int(node.get("score") or 0)
        total += full
        awarded = int(round(full * ratio))
        score_sum += awarded
        logs.append(
            {
                "nodeId": node["id"],
                "nodeTitle": node.get("title", ""),
                "prompt": node.get("prompt", ""),
                "text": node.get("modelAnswer", ""),
                "score": awarded,
                "awarded": awarded,
                "maxScore": full,
                "matchedKeywords": list(node.get("keywords") or []) if ratio >= 0.8 else list(node.get("keywords") or [])[:1],
                "missingKeywords": [] if ratio >= 0.8 else list(node.get("keywords") or [])[1:],
                "similarity": round(0.5 + ratio * 0.45, 2),
                "passed": ratio >= 0.5,
                "forced": False,
                "feedback": "要点覆盖完整，流程清晰。" if ratio >= 0.8 else "要点部分覆盖，建议补充关键信息。",
                "suggestion": "" if ratio >= 0.8 else f"建议参考标准话术：{node.get('modelAnswer', '')}",
                "attempts": 1,
                "elapsedMs": 12000,
                "speed": 220,
                "speedHint": "适中",
                "at": at,
                "ts": 0,
            }
        )
    return logs, score_sum, total


def _add_sop_sessions(db: Session) -> int:
    sops = {s.id: s for s in db.scalars(select(SopScript)).all()}
    count = 0
    for sid, sop_id, user_id, created, ratio in DEMO_SOP_SESSIONS:
        sop = sops.get(sop_id)
        if not sop:
            continue
        end_dt = _dt(created) + timedelta(minutes=6)
        logs, score, total = _sop_logs(sop, ratio, end_dt.strftime("%Y-%m-%d %H:%M:%S"))
        db.add(
            SopSession(
                id=sid,
                sop_id=sop.id,
                sop_name=sop.name,
                user_id=user_id,
                status="已完成",
                current_node_id="",
                current_attempts=0,
                current_started_at=0,
                score=score,
                total_score=total or 100,
                pass_score=int((sop.config or {}).get("passScore") or 60),
                step_logs=logs,
                node_plan=[],
                created_at=created,
                ended_at=end_dt.strftime("%Y-%m-%d %H:%M:%S"),
            )
        )
        count += 1
    return count


def seed_demo(db: Session, reset: bool = True) -> None:
    if reset:
        reset_and_seed(db)
    else:
        from .seed import ensure_seed

        ensure_seed(db)
    _sync_demo_members(db)
    n_sessions = _add_practice_sessions(db)
    n_sop = _add_sop_sessions(db)
    db.commit()
    print(f"[demo_seed] 演示数据已就绪：基础种子 + {n_sessions} 条对练会话/评价报告 + {n_sop} 条 SOP 考试记录")


def main() -> None:
    parser = argparse.ArgumentParser(description="生成演示用完整数据")
    parser.add_argument("--keep", action="store_true", help="保留已有业务数据，仅追加演示会话")
    args = parser.parse_args()
    Base.metadata.create_all(engine)
    ensure_light_migrations()
    with SessionLocal() as db:
        seed_demo(db, reset=not args.keep)


if __name__ == "__main__":
    main()
