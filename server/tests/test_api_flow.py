"""接口契约与完整业务闭环测试（不依赖前端，模拟学员走完全流程）。

覆盖：
  1. 种子数据 & 首页看板
  2. 角色库 / 剧本 CRUD / 复制 / 删除保护 / AI 辅助（润色、框架、上传、预览、雷达测试）
  3. 任务 CRUD / 复制 / 学员端任务与准备页数据
  4. 实时练习闭环：开始 → 发言 → 暂停/继续 → 打断 → 挂断 → 评价 → 反馈 → 继续拨打
  5. 快照隔离：任务创建后修改剧本，不影响已创建任务的练习与报告
  6. 响应结构与前端 types.ts 对齐
"""
from __future__ import annotations

import time

from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.services import practice_service

SCRIPT_KEYS = {
    "id", "name", "group", "agentType", "agentCategory", "agentKey", "scene", "knowledgeFile",
    "scriptTags", "customerTags", "roleIds", "framework", "rubric", "advanced", "updatedAt", "createdAt", "creator",
}
TASK_KEYS = {
    "id", "name", "scriptId", "mode", "status", "desc", "background", "cover", "group",
    "requiredTimes", "passScore", "endTime", "practicedCount", "nodeHint", "speechHint",
    "allowEvaluation", "autoPush", "scopeUsers", "defaultRoleId", "createdAt", "updatedAt", "progress",
}
ROLE_KEYS = {"id", "name", "gender", "group", "avatar", "voice", "desc", "tags", "customFields", "builtin"}
EVAL_KEYS = {
    "sessionId", "taskId", "totalScore", "fullScore", "passScore", "passResult", "resultText",
    "nodeEvals", "radar", "overall", "completedTimes", "requiredTimes", "requirementStatus", "createdAt",
}


def poll_evaluation(client: TestClient, session_id: str, timeout: float = 4.0) -> dict:
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        res = client.get(f"/api/sessions/{session_id}/evaluation")
        assert res.status_code == 200, res.text
        last = res.json()
        if last["status"] == "done":
            return last["evaluation"]
        time.sleep(0.08)
    raise AssertionError(f"评价未在 {timeout}s 内完成：{last}")


# --------------------------------------------------------------------------- #
# 1. 种子数据 & 看板
# --------------------------------------------------------------------------- #
def test_health_and_seed(client: TestClient):
    health = client.get("/health").json()
    assert health["status"] == "ok"
    assert health["ai"]["provider"] == "demo"

    roles = client.get("/api/roles").json()
    assert [r["name"] for r in roles] == ["赵女士", "刘先生"]
    assert set(roles[0].keys()) == ROLE_KEYS

    scripts = client.get("/api/scripts").json()
    assert [s["id"] for s in scripts] == [2671, 2672]
    assert set(scripts[0].keys()) == SCRIPT_KEYS
    assert scripts[0]["agentType"] == "通用 / 线上客服"
    assert scripts[0]["roleIds"] == [101, 102]
    assert len(scripts[0]["rubric"]["dims"]) == 5
    assert len(scripts[0]["framework"]["nodes"]) == 5

    tasks = client.get("/api/tasks").json()
    assert [t["id"] for t in tasks] == [9001, 9002]
    assert set(tasks[0].keys()) == TASK_KEYS
    assert tasks[0]["progress"] == {
        "taskId": 9001, "completedTimes": 39, "requiredTimes": 10, "requirementStatus": "已通过",
    }
    assert tasks[1]["progress"]["completedTimes"] == 7
    assert tasks[1]["progress"]["requirementStatus"] == "待完成"

    scoped = client.get("/api/users/scope").json()
    assert len(scoped) == 6
    assert scoped[2] == {"id": 3, "name": "admin [admin]", "type": "学员", "joinedAt": "2025-10-11 17:50:02"}

    dash = client.get("/api/dashboard").json()
    assert dash["taskTotal"] == 2
    assert dash["taskOverview"][1] == {"status": "进行中(2)", "value": 2, "color": "#4b8bff"}
    assert len(dash["scripts"]) == 2 and len(dash["tasks"]) == 2
    # 看板指标由业务表实时计算（初始种子：6 个用户、无练习记录、最高分 0、最多练习 39、客户库 2）
    assert dash["totalUsers"] == 6 and dash["activeUsers"] == 0 and dash["activeRate"] == 0
    assert dash["topScore"] == 0 and dash["mostPractice"] == 39
    # 资源概览全部来自真实资源计数：试题 3 + 素材 3 + 模拟客户 2 + 机器人 2 + 案例 2 = 12
    assert dash["resourceDetail"][2]["value"] == 2 and dash["resourceTotal"] == 12

    home = client.get("/api/student/home").json()
    assert home["completed"] == 1 and home["total"] == 2
    assert home["completedTaskNames"] == ["金融理财产品营销"]
    assert home["ranking"] == []  # 还没有练习记录
    assert [t["name"] for t in home["tasks"]] == ["金融理财产品营销", "金融保险客服"]
    assert client.get("/api/student/reports").json() == []


# --------------------------------------------------------------------------- #
# 2. 剧本域
# --------------------------------------------------------------------------- #
def test_script_crud_and_ai_helpers(client: TestClient):
    # 新建
    res = client.post(
        "/api/scripts",
        json={"name": "基金定投客户沟通", "group": "未分组", "agentCategory": "通用", "agentKey": "online_cs", "agentName": "线上客服"},
    )
    assert res.status_code == 200
    script = res.json()
    assert script["id"] == 2673
    assert script["scene"]["scene"] == "基金定投客户沟通场景"
    assert script["rubric"]["name"] == "基金定投客户沟通能力雷达"
    assert script["framework"] == {"theme": "", "fileName": "", "nodes": []}
    # 新建的剧本排在最前
    assert client.get("/api/scripts").json()[0]["id"] == 2673

    # 搜索
    assert [s["id"] for s in client.get("/api/scripts", params={"keyword": "保险"}).json()] == [2672]

    # AI 润色
    polished = client.post("/api/scripts/ai/polish", json={"text": "太短", "mode": "polish"}).json()
    assert polished["text"].startswith("【场景】金融理财产品营销场景")
    write = client.post("/api/scripts/ai/polish", json={"text": "公募基金定投营销", "mode": "write"}).json()
    assert write["text"].startswith("【场景】")
    long_text = client.post(
        "/api/scripts/ai/polish", json={"text": "  请帮我  润色 一下 这段超过二十个字的场景文案内容 ", "mode": "polish"}
    ).json()
    assert " " not in long_text["text"] and len(long_text["text"]) > 20

    # 更新剧本（前端编辑器整包提交）
    updated = client.put(
        "/api/scripts/2673",
        json={
            "id": 2673,
            "name": "基金定投客户沟通（定稿）",
            "scene": {"scene": "基金定投营销场景", "yourRole": "客户", "communication": "电话", "task": "了解定投"},
            "roleIds": [102],
            "knowledgeFile": {"name": "基金话术.xlsx", "status": "已完成"},
            "framework": {"theme": "定投框架", "fileName": "基金话术.xlsx", "nodes": []},
            "agentType": "通用 / 智能陪练助手",
            "updatedAt": "1999-01-01 00:00:00",
        },
    ).json()
    assert updated["name"] == "基金定投客户沟通（定稿）"
    assert updated["scene"]["communication"] == "电话"
    assert updated["roleIds"] == [102]
    assert updated["agentType"] == "通用 / 智能陪练助手"
    assert updated["updatedAt"] != "1999-01-01 00:00:00"

    # 生成会话框架（空框架 → 5 个默认节点）
    fw = client.post("/api/scripts/2673/ai/framework").json()
    assert len(fw["nodes"]) == 5 and fw["theme"] == "定投框架"
    assert all(n["id"].startswith("n-") and n["seq"] == i + 1 for i, n in enumerate(fw["nodes"]))
    # 已有节点 → 重新生成 id
    save = client.put("/api/scripts/2673", json={"framework": fw}).json()
    fw2 = client.post("/api/scripts/2673/ai/framework").json()
    assert [n["title"] for n in fw2["nodes"]] == [n["title"] for n in save["framework"]["nodes"]]
    assert not ({n["id"] for n in fw2["nodes"]} & {n["id"] for n in save["framework"]["nodes"]})
    assert fw2["nodes"][0]["id"] != save["framework"]["nodes"][0]["id"]

    # 文档上传（真实 multipart，解析 txt 原文）
    up_res = client.post(
        "/api/scripts/2673/upload",
        files={"file": ("基金话术.txt", "基金定投：每月定投，分散风险。".encode("utf-8"), "text/plain")},
    )
    up = up_res.json()
    assert up_res.status_code == 200
    assert up["name"] == "基金话术.txt" and up["status"] == "已完成" and up["chars"] > 0 and up["docId"] > 0
    # 知识文档挂在剧本上
    script_after_upload = next(x for x in client.get("/api/scripts").json() if x["id"] == 2673)
    assert script_after_upload["knowledgeFile"]["docId"] == up["docId"]

    # 能力雷达保存 + 测试
    rubric = client.get("/api/scripts").json()[0]["rubric"]
    saved_rubric = client.put("/api/scripts/2673/rubric", json=rubric).json()
    assert saved_rubric["name"] == rubric["name"]
    test_res = client.post("/api/scripts/2673/rubric/test", json={"text": "话术"}).json()
    assert [s["score"] for s in test_res["scores"]] == [78, 72, 66, 74, 70]
    assert test_res["nodeScore"] == 72.0

    # 预览调试
    preview = client.post(
        "/api/scripts/2673/preview",
        json={"roleId": 102, "messages": [{"role": "user", "content": "你好"}]},
    ).json()
    assert preview["roleName"] == "刘先生"
    assert preview["reply"] == "你好，我是刘先生，想了解一下你们的产品。"
    preview2 = client.post(
        "/api/scripts/2673/preview",
        json={"roleId": 101, "messages": [{"role": "user", "content": "你好"}, {"role": "assistant", "content": "你好"}]},
    ).json()
    assert preview2["roleName"] == "赵女士"
    assert preview2["reply"] == "那这些产品的风险等级是怎么划分的？我平时比较看重稳妥。"

    # 复制 / 删除
    copied = client.post("/api/scripts/2673/copy").json()
    assert copied["id"] == 2674 and copied["name"] == "基金定投客户沟通（定稿）（副本）"
    assert copied["roleIds"] == [102]
    assert client.delete("/api/scripts/2674").json() == {"ok": True}
    assert client.delete("/api/scripts/2673").json() == {"ok": True}

    # 被进行中任务引用的剧本不可删除
    blocked = client.delete("/api/scripts/2671")
    assert blocked.status_code == 400
    assert blocked.json()["message"] == "该剧本已被进行中的任务引用，暂不可删除"

    # 不存在
    missing = client.put("/api/scripts/999999", json={"name": "x"})
    assert missing.status_code == 404
    assert missing.json() == {"message": "剧本不存在或已被删除", "code": 404}


def test_role_create(client: TestClient):
    res = client.post(
        "/api/roles",
        json={"name": "周先生", "gender": "男", "group": "青年客户", "avatar": "a03", "voice": "小刚", "desc": "28岁", "tags": ["稳健型客户"]},
    )
    assert res.status_code == 200
    role = res.json()
    assert role["id"] == 103 and role["builtin"] is False and role["group"] == "青年客户"
    assert client.post("/api/roles", json={"name": "  "}).status_code == 400
    assert len(client.get("/api/roles").json()) == 3


# --------------------------------------------------------------------------- #
# 3. 任务域
# --------------------------------------------------------------------------- #
def test_task_crud_and_student_views(client: TestClient):
    payload = {
        "name": "基金定投客户沟通演练",
        "scriptId": 2671,
        "mode": "realtime",
        "group": "未分组",
        "cover": "cover1",
        "background": "基金定投客户沟通场景，针对特定产品，开展对客营销，大模型扮演有潜力的客户，学员扮演客户经理；",
        "desc": "前端冗余字段会被忽略",
        "requiredTimes": 5,
        "passScore": 70,
        "endTime": "2099-12-30 23:59",
        "nodeHint": True,
        "speechHint": True,
        "allowEvaluation": True,
        "scopeUsers": [{"id": 3, "name": "admin [admin]", "type": "学员", "joinedAt": "2025-10-11 17:50:02"}],
        "defaultRoleId": 0,
    }
    created = client.post("/api/tasks", json=payload).json()
    assert created["id"] == 9003
    assert created["status"] == "进行中"
    assert created["desc"].startswith("基金定投客户沟通场景")
    assert created["requiredTimes"] == 5 and created["passScore"] == 70
    assert created["defaultRoleId"] == 101  # 0 → 回落到剧本首个角色
    assert created["progress"] == {"taskId": 9003, "completedTimes": 0, "requiredTimes": 5, "requirementStatus": "待完成"}
    assert client.get("/api/tasks").json()[0]["id"] == 9003

    # 校验：不存在的剧本
    bad = client.post("/api/tasks", json={"name": "x", "scriptId": 88888})
    assert bad.status_code == 404 and bad.json()["message"] == "剧本不存在或已被删除"
    assert client.post("/api/tasks", json={"name": "x"}).json()["message"] == "请选择剧本"

    # 更新
    updated = client.put("/api/tasks/9003", json={**payload, "name": "基金定投客户沟通演练（改）", "requiredTimes": 8, "mode": "text"}).json()
    assert updated["name"] == "基金定投客户沟通演练（改）" and updated["requiredTimes"] == 8 and updated["mode"] == "text"

    # 复制
    copied = client.post("/api/tasks/9003/copy").json()
    assert copied["id"] == 9004 and copied["name"] == "基金定投客户沟通演练（改）（副本）"
    assert copied["progress"]["completedTimes"] == 0
    assert client.delete("/api/tasks/9004").json() == {"ok": True}
    assert client.get("/api/tasks/9004").status_code == 404

    # 学员端
    st = client.get("/api/student/tasks", params={"keyword": "基金"}).json()
    assert len(st) == 1 and st[0]["modeLabel"] == "文本"
    assert all(t["modeLabel"] == "实时语音" for t in client.get("/api/student/tasks").json() if t["mode"] == "realtime")

    detail = client.get("/api/student/tasks/9001").json()
    assert detail["task"]["id"] == 9001
    assert detail["script"]["id"] == 2671 and len(detail["script"]["framework"]["nodes"]) == 5
    assert [r["id"] for r in detail["roles"]] == [101, 102]
    assert detail["defaultRoleId"] == 101
    assert detail["progress"]["completedTimes"] == 39


# --------------------------------------------------------------------------- #
# 4. 完整练习闭环
# --------------------------------------------------------------------------- #
def test_practice_flow_finance(client: TestClient):
    start = client.post("/api/student/tasks/9001/sessions", json={"roleId": 101})
    assert start.status_code == 200
    session = start.json()
    sid = session["id"]
    assert session["status"] == "live"
    assert session["taskId"] == 9001 and session["roleId"] == 101
    assert len(session["turns"]) == 1
    assert session["turns"][0]["speaker"] == "ai"
    assert session["turns"][0]["text"] == "你好，我想了解一下咱们的理财产品，你这有什么推荐的吗？"

    # 换个角色（刘先生）→ 开场白措辞不同
    liu = client.post("/api/student/tasks/9001/sessions", json={"roleId": 102}).json()
    assert liu["turns"][0]["text"] == "你好，我想了解一下你们的理财产品，你这有什么推荐的吗？"

    detail = client.get(f"/api/sessions/{sid}").json()
    assert detail["role"]["name"] == "赵女士"
    assert [r["name"] for r in detail["roles"]] == ["赵女士", "刘先生"]
    assert detail["progress"]["completedTimes"] == 39
    assert len(detail["dialogue"]["stages"]) == 5
    assert detail["task"]["passScore"] == 60 and detail["task"]["requiredTimes"] == 10
    assert detail["script"]["rubric"]["dims"][0]["name"] == "开场破冰"

    # 空内容
    empty = client.post(f"/api/sessions/{sid}/turns", json={"text": "   "})
    assert empty.status_code == 400 and empty.json()["message"] == "发言内容不能为空"

    # 第一轮发言
    turn1 = client.post(f"/api/sessions/{sid}/turns", json={"text": "我们提供多种理财产品，涵盖稳健型和收益型。"}).json()
    assert turn1["reply"]["speaker"] == "ai"
    assert turn1["reply"]["text"] == "听起来还不错，那你们这都有哪些类型的理财产品呀？稳健的和收益高的分别有什么区别？"
    assert len(turn1["session"]["turns"]) == 3
    assert turn1["session"]["stageIndex"] == 1

    # 暂停 → 不能发言 → 继续
    paused = client.post(f"/api/sessions/{sid}/pause").json()
    assert paused["status"] == "paused" and paused["elapsedBeforePause"] >= 0
    blocked = client.post(f"/api/sessions/{sid}/turns", json={"text": "暂停中发言"})
    assert blocked.status_code == 400 and blocked.json()["message"] == "当前会话不在通话中"
    # 重复暂停无副作用
    assert client.post(f"/api/sessions/{sid}/pause").json()["status"] == "paused"
    resumed = client.post(f"/api/sessions/{sid}/resume").json()
    assert resumed["status"] == "live"

    # 第二轮发言 + 打断标记
    turn2 = client.post(f"/api/sessions/{sid}/turns", json={"text": "我们的产品风险等级从 R1 到 R5。"}).json()
    assert turn2["reply"]["text"] == "这些产品的风险等级是怎么划分的？像我这样承受能力一般的人适合哪一类？"
    assert turn2["session"]["stageIndex"] == 2
    interrupted = client.post(f"/api/sessions/{sid}/interrupt").json()
    assert interrupted["turns"][-1].get("interrupted") is True
    assert turn2["reply"]["id"] == interrupted["turns"][-1]["id"]

    # 挂断 → 评价
    hang = client.post(f"/api/sessions/{sid}/hangup").json()
    assert hang == {"status": "evaluating"}
    evaluation = poll_evaluation(client, sid)
    assert set(evaluation.keys()) == EVAL_KEYS
    assert evaluation["sessionId"] == sid and evaluation["taskId"] == 9001
    assert evaluation["totalScore"] == 43
    assert evaluation["fullScore"] == 100 and evaluation["passScore"] == 60
    assert evaluation["passResult"] == "failed"
    assert evaluation["resultText"] == "很遗憾，您未通过练习"
    assert [n["node"] for n in evaluation["nodeEvals"]][:3] == ["开场询问", "理财产品类型了解", "风险等级确认"]
    assert [n["score"] for n in evaluation["nodeEvals"]] == [65, 65, 0, 48, 0]
    assert evaluation["radar"][0] == {"dim": "开场破冰", "score": 55}
    assert len(evaluation["overall"]["strengths"]) == 2 and len(evaluation["overall"]["improvements"]) == 3
    assert evaluation["completedTimes"] == 40
    assert evaluation["requiredTimes"] == 10
    assert evaluation["requirementStatus"] == "已通过"
    assert evaluation["createdAt"].endswith("Z")

    # 幂等：重复查询不会再次计数
    again = poll_evaluation(client, sid)
    assert again["completedTimes"] == 40
    assert client.get("/api/tasks/9001").json()["progress"]["completedTimes"] == 40
    # 已挂断会话再次挂断返回当前状态，不再触发评价
    assert client.post(f"/api/sessions/{sid}/hangup").json() == {"status": "reported"}
    # 报告生成后不能继续发言
    late = client.post(f"/api/sessions/{sid}/turns", json={"text": "还能说话吗"})
    assert late.status_code == 400

    # 会话详情包含报告
    final = client.get(f"/api/sessions/{sid}").json()
    assert final["session"]["status"] == "reported"
    assert final["session"]["evaluation"]["totalScore"] == 43
    assert len(final["session"]["turns"]) == 5
    assert "endedAt" in final["session"]

    # 学员反馈
    assert client.post(f"/api/sessions/{sid}/feedback", json={"rating": 5, "comment": "很有帮助"}).json() == {"ok": True}

    # 继续拨打：新会话，完成后次数继续累加
    nxt = client.post("/api/student/tasks/9001/sessions", json={"roleId": 101}).json()
    assert nxt["id"] != sid and nxt["status"] == "live" and len(nxt["turns"]) == 1
    client.post(f"/api/sessions/{nxt['id']}/hangup")
    ev2 = poll_evaluation(client, nxt["id"])
    assert ev2["completedTimes"] == 41

    # 练过人次随评价累加（种子 46 → 两次练习后 48）
    final_task = client.get("/api/tasks/9001").json()
    assert final_task["practicedCount"] == 48
    # 学员排行：默认记到 4 号演示学员 test [test]
    home = client.get("/api/student/home").json()
    assert home["ranking"][0]["name"] == "test [test]" and home["ranking"][0]["score"] == 43
    # 看板统计变为真实练习结果
    dash = client.get("/api/dashboard").json()
    assert dash["activeUsers"] == 1 and dash["topScore"] == 43 and dash["mostPractice"] == 41
    # 历史报告列表（最新在前，两条）
    reports = client.get("/api/student/reports").json()
    assert len(reports) == 2
    assert reports[0]["sessionId"] == nxt["id"] and reports[0]["totalScore"] == 43
    assert reports[0]["taskName"] == "金融理财产品营销" and reports[0]["roleName"] == "赵女士"
    assert reports[0]["passResult"] == "failed" and reports[0]["requirementStatus"] == "已通过"
    assert reports[0]["completedTimes"] == 41 and reports[0]["durationMs"] >= 0

    # 不存在的会话
    nf = client.get("/api/sessions/not-exist")
    assert nf.status_code == 404 and nf.json()["message"] == "练习会话不存在或已过期"


def test_practice_flow_insurance_passed(client: TestClient):
    session = client.post("/api/student/tasks/9002/sessions", json={"roleId": 102}).json()
    sid = session["id"]
    assert session["turns"][0]["text"] == "你好，我想了解一下你们的保险产品，有什么推荐的吗？"

    turn = client.post(f"/api/sessions/{sid}/turns", json={"text": "医疗险报销医疗费用，重疾险确诊后一次性给付。"}).json()
    assert turn["reply"]["text"] == "我比较担心万一生大病，医疗费用压力很大，那医疗险和重疾险有什么区别？"

    client.post(f"/api/sessions/{sid}/hangup")
    evaluation = poll_evaluation(client, sid)
    assert evaluation["totalScore"] == 72
    assert evaluation["passResult"] == "passed"
    assert evaluation["resultText"] == "恭喜您，已通过本次练习"
    assert [n["node"] for n in evaluation["nodeEvals"]][0] == "了解保险需求"
    assert evaluation["completedTimes"] == 8
    assert evaluation["requiredTimes"] == 10
    assert evaluation["requirementStatus"] == "待完成"


def test_evaluation_analyzing_then_done(client: TestClient, db_session):
    """不经过路由的后台任务，直接验证「分析中 → 完成」两段状态与幂等。"""
    session = client.post("/api/student/tasks/9001/sessions", json={"roleId": 101}).json()
    sid = session["id"]

    with SessionLocal() as db:
        assert practice_service.hangup(db, sid) == {"status": "evaluating"}

    first = client.get(f"/api/sessions/{sid}/evaluation").json()
    assert first == {"status": "analyzing"}

    time.sleep(0.55)
    done = client.get(f"/api/sessions/{sid}/evaluation").json()
    assert done["status"] == "done" and done["evaluation"]["totalScore"] == 43
    # 再次调用不会重复计数
    again = client.get(f"/api/sessions/{sid}/evaluation").json()
    assert again["evaluation"]["completedTimes"] == 40
    assert client.get("/api/tasks/9001").json()["progress"]["completedTimes"] == 40

    # 未挂断会话取评价
    live = client.post("/api/student/tasks/9001/sessions", json={"roleId": 101}).json()
    res = client.get(f"/api/sessions/{live['id']}/evaluation")
    assert res.status_code == 400 and res.json()["message"] == "评价尚未开始"


# --------------------------------------------------------------------------- #
# 5. 快照隔离
# --------------------------------------------------------------------------- #
def test_task_snapshot_isolated_from_script_edit(client: TestClient):
    created = client.post("/api/tasks", json={"name": "快照验证任务", "scriptId": 2672, "requiredTimes": 2}).json()
    tid = created["id"]

    # 剧本被改名、删节点、改雷达
    script = client.get("/api/scripts").json()
    ins = next(s for s in script if s["id"] == 2672)
    ins["name"] = "金融保险客服（改名后）"
    ins["framework"]["nodes"] = ins["framework"]["nodes"][:2]
    client.put("/api/scripts/2672", json=ins)

    # 已建任务仍按快照执行：节点数、名称、评价报告不变
    detail = client.get(f"/api/student/tasks/{tid}").json()
    assert detail["script"]["name"] == "金融保险客服"
    assert len(detail["script"]["framework"]["nodes"]) == 5

    session = client.post(f"/api/student/tasks/{tid}/sessions", json={"roleId": 102}).json()
    client.post(f"/api/sessions/{session['id']}/hangup")
    evaluation = poll_evaluation(client, session["id"])
    assert evaluation["totalScore"] == 72
    assert [n["node"] for n in evaluation["nodeEvals"]] == [
        "了解保险需求", "险种区别说明", "保额与保费沟通", "投保规则说明", "促成成交",
    ]

    # 前端保存任务时会带上 scriptId：同一剧本不刷新快照
    task_payload = client.get(f"/api/tasks/{tid}").json()
    task_payload.pop("progress")
    updated = client.put(f"/api/tasks/{tid}", json=task_payload).json()
    assert updated["id"] == tid
    assert len(client.get(f"/api/student/tasks/{tid}").json()["script"]["framework"]["nodes"]) == 5

    # 换成另一个剧本：刷新快照
    task_payload["scriptId"] = 2671
    client.put(f"/api/tasks/{tid}", json=task_payload)
    swapped = client.get(f"/api/student/tasks/{tid}").json()
    assert swapped["script"]["id"] == 2671
    assert swapped["script"]["name"] == "金融理财产品营销"


# --------------------------------------------------------------------------- #
# 6. 任务关闭评价：挂断直接结束，不出报告，但累计次数与练过人次
# --------------------------------------------------------------------------- #
def test_task_without_evaluation(client: TestClient):
    task = client.post(
        "/api/tasks",
        json={
            "name": "不评价任务",
            "scriptId": 2671,
            "requiredTimes": 3,
            "passScore": 60,
            "nodeHint": False,
            "speechHint": False,
            "allowEvaluation": False,
            "scopeUsers": [],
            "defaultRoleId": 101,
        },
    ).json()
    tid = task["id"]
    assert task["allowEvaluation"] is False and task["nodeHint"] is False and task["speechHint"] is False

    session = client.post(f"/api/student/tasks/{tid}/sessions", json={"roleId": 101}).json()
    sid = session["id"]
    detail = client.get(f"/api/sessions/{sid}").json()
    assert detail["task"]["allowEvaluation"] is False
    assert detail["task"]["nodeHint"] is False and detail["task"]["speechHint"] is False

    hang = client.post(f"/api/sessions/{sid}/hangup").json()
    assert hang == {"status": "ended"}
    ev = client.get(f"/api/sessions/{sid}/evaluation")
    assert ev.status_code == 400 and ev.json()["message"] == "该任务未开启评价"
    after = client.get(f"/api/sessions/{sid}").json()
    assert after["session"]["status"] == "ended" and "endedAt" in after["session"]
    assert "evaluation" not in after["session"]
    # 次数与练过人次 +1
    t_after = client.get(f"/api/tasks/{tid}").json()
    assert t_after["progress"]["completedTimes"] == 1 and t_after["practicedCount"] == 1
    assert t_after["progress"]["requirementStatus"] == "待完成"
    # 重复挂断不重复计数
    assert client.post(f"/api/sessions/{sid}/hangup").json() == {"status": "ended"}
    assert client.get(f"/api/tasks/{tid}").json()["progress"]["completedTimes"] == 1
    # 结束后不能发言、没有报告记录
    assert client.post(f"/api/sessions/{sid}/turns", json={"text": "hi"}).status_code == 400
    assert client.get("/api/student/reports").json() == []


# --------------------------------------------------------------------------- #
# 7. 大模型评分通道（用假模型验证解析、回落与日志，不依赖外网）
# --------------------------------------------------------------------------- #
def test_llm_evaluation_and_rubric_path(client: TestClient, monkeypatch):
    import json
    from dataclasses import replace

    from app.config import settings
    from app.services import evaluation_service
    from app.services.llm_client import llm_client

    monkeypatch.setattr(llm_client, "_cfg", replace(settings, llm_api_key="test-key", llm_model="fake-doubao"))

    def fake_live(messages, **_kwargs):
        system = messages[0]["content"]
        if "待评估话术" in system:
            return json.dumps({"scores": [{"dim": n, "score": s} for n, s in [
                ("开场破冰", 91), ("促进成单", 88), ("异议处理", 86), ("传递价值", 90), ("了解需求", 87)]]})
        if "nodeEvals" in system:
            return json.dumps({
                "nodeEvals": [
                    {"node": "开场询问", "score": "88分", "comment": "开场自然，主动确认了客户需求。"},
                    {"node": "理财产品类型了解", "score": 85, "comment": "类型介绍清晰，能结合客户情况。"},
                    {"node": "风险等级确认", "score": 82, "comment": "说明了风险等级划分。"},
                    {"node": "短期与中长期产品对比", "score": 80, "comment": "对比了期限与流动性。"},
                    {"node": "促成成交", "score": 78, "comment": "说明了购买流程。"},
                ],
                "radar": [
                    {"dim": "开场破冰", "score": 90}, {"dim": "促进成单", "score": 80},
                    {"dim": "异议处理", "score": 82}, {"dim": "传递价值", "score": 84},
                    {"dim": "了解需求", "score": 86},
                ],
                "overall": {
                    "overall": "整体表现稳定，能够覆盖主要节点。",
                    "strengths": "- 开场自然\n- 风险说明完整",
                    "improvements": "1. 促成环节可更主动；2. 可补充适当性匹配",
                },
            })
        return "unexpected"

    monkeypatch.setattr(llm_client, "chat", fake_live)

    # 雷达测试走大模型分数
    res = client.post("/api/scripts/2671/rubric/test", json={"text": "我会先了解您的风险偏好再推荐产品。"}).json()
    assert [s["score"] for s in res["scores"]] == [91, 88, 86, 90, 87]
    assert res["nodeScore"] == 88.4

    # 完整练习 → 大模型评价
    session = client.post("/api/student/tasks/9001/sessions", json={"roleId": 101}).json()
    sid = session["id"]
    client.post(f"/api/sessions/{sid}/turns", json={"text": "您好，我先了解一下您的投资目标。"})
    client.post(f"/api/sessions/{sid}/hangup")
    ev = poll_evaluation(client, sid)
    assert ev["totalScore"] == 84  # (90+80+82+84+86)/5 = 84.4 → 84
    assert ev["passResult"] == "passed" and ev["resultText"] == "恭喜您，已通过本次练习"
    assert ev["nodeEvals"][0]["score"] == 88 and "开场自然" in ev["nodeEvals"][0]["comment"]
    assert ev["overall"]["strengths"] == ["开场自然", "风险说明完整"]
    assert ev["completedTimes"] == 40 and ev["requirementStatus"] == "已通过"

    # 模型返回非 JSON → 自动回落到演示引擎（43 分）
    monkeypatch.setattr(llm_client, "chat", lambda *_a, **_k: "抱歉，我无法按 JSON 输出")
    session2 = client.post("/api/student/tasks/9001/sessions", json={"roleId": 101}).json()
    client.post(f"/api/sessions/{session2['id']}/hangup")
    ev2 = poll_evaluation(client, session2["id"])
    assert ev2["totalScore"] == 43 and ev2["passResult"] == "failed"

    # AI 调用日志：记录 provider=llm / demo 与降级
    from sqlalchemy import select
    from app.models import AiCallLog
    with SessionLocal() as db:
        logs = list(db.scalars(select(AiCallLog).order_by(AiCallLog.id)))
    scenes = {(l.scene, l.provider, l.ok) for l in logs}
    assert ("rubric_test", "llm", True) in scenes or any(l.scene == "rubric_test" for l in logs)
    assert any(l.scene == "evaluation" and l.provider == "llm" and l.ok for l in logs)
    assert any(l.scene == "evaluation" and l.provider == "demo" and not l.ok for l in logs)


# --------------------------------------------------------------------------- #
# 8. 语音合成（AI 回复转音频）：音色选择、缓存、错误降级
# --------------------------------------------------------------------------- #
def test_tts_synthesize_cache_and_voice(client: TestClient, monkeypatch, tmp_path):
    from app.services import tts_service

    monkeypatch.setattr(tts_service, "CACHE_DIR", tmp_path)
    calls = {"n": 0}

    async def fake_edge(text, voice):
        calls["n"] += 1
        return b"ID3fake-mp3-" + f"{voice}:{text}".encode("utf-8")

    monkeypatch.setattr(tts_service, "_synthesize_edge", fake_edge)

    r = client.post("/api/tts/synthesize", json={"text": "赵女士您好，我们有多款理财产品", "gender": "女"})
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("audio/mpeg")
    assert r.headers["x-tts-voice"] == "zh-CN-XiaoyiNeural"
    assert r.content.startswith(b"ID3fake-mp3-")
    assert calls["n"] == 1 and len(list(tmp_path.glob("*.mp3"))) == 1

    # 相同文本与音色命中缓存，不再调用合成
    again = client.post("/api/tts/synthesize", json={"text": "赵女士您好，我们有多款理财产品", "gender": "女"})
    assert again.content == r.content and calls["n"] == 1

    # 男声走年轻男声（云希）
    male = client.post("/api/tts/synthesize", json={"text": "赵女士您好，我们有多款理财产品", "gender": "男"})
    assert male.headers["x-tts-voice"] == "zh-CN-YunxiNeural" and calls["n"] == 2

    # 空文本
    empty = client.post("/api/tts/synthesize", json={"text": "   "})
    assert empty.status_code == 400 and empty.json()["message"] == "语音文本不能为空"

    # 合成失败 → 503 + 可读提示（前端会回落浏览器语音）
    async def boom(_text, _voice):
        raise RuntimeError("network down")

    monkeypatch.setattr(tts_service, "_synthesize_edge", boom)
    bad = client.post("/api/tts/synthesize", json={"text": "这段全新文本会触发真实合成", "gender": "女"})
    assert bad.status_code == 503 and "语音合成" in bad.json()["message"]

    # 音色列表
    voices = client.get("/api/tts/voices").json()
    ids = {v["id"]: v for v in voices}
    assert ids["zh-CN-XiaoyiNeural"]["gender"] == "女" and ids["zh-CN-XiaoyiNeural"]["default"] is True
    assert ids["zh-CN-YunxiNeural"]["gender"] == "男"


# --------------------------------------------------------------------------- #
# 9. 知识库文档：xlsx / docx 解析、列表、详情、删除、提示词注入
# --------------------------------------------------------------------------- #
def test_knowledge_documents_parse_crud_and_inject(client: TestClient, monkeypatch):
    import io

    from openpyxl import Workbook

    # xlsx 解析
    wb = Workbook()
    ws = wb.active
    ws.title = "产品要点"
    ws.append(["产品", "风险等级", "起购金额"])
    ws.append(["稳健增利90天", "R2", "1万元"])
    buf = io.BytesIO()
    wb.save(buf)
    res = client.post(
        "/api/scripts/2671/upload",
        files={"file": ("理财产品要点.xlsx", buf.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
    )
    assert res.status_code == 200
    d1 = res.json()
    assert d1["status"] == "已完成" and d1["chars"] > 10

    # docx 解析
    import docx as docx_lib

    doc = docx_lib.Document()
    doc.add_paragraph("理财话术：客户问到收益时，先讲风险等级再讲预期收益，不得承诺保本。")
    table = doc.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "产品"
    table.cell(0, 1).text = "稳健增利90天"
    dbuf = io.BytesIO()
    doc.save(dbuf)
    res2 = client.post(
        "/api/scripts/2672/upload",
        files={"file": ("保险与理财话术.docx", dbuf.getvalue(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
    )
    assert res2.status_code == 200
    d2 = res2.json()
    assert d2["status"] == "已完成"

    # 列表 / 搜索 / 详情
    docs = client.get("/api/documents").json()
    assert len(docs) == 2 and docs[0]["filename"] == "保险与理财话术.docx"
    assert docs[0]["scriptName"] == "金融保险客服" and docs[0]["preview"]
    only = client.get("/api/documents", params={"keyword": "产品要点"}).json()
    assert len(only) == 1 and only[0]["filename"] == "理财产品要点.xlsx"
    detail = client.get(f"/api/documents/{d1['docId']}").json()
    assert "稳健增利90天" in detail["content"] and "1万元" in detail["content"]

    # 不支持的类型 / 空文件
    bad = client.post("/api/scripts/2671/upload", files={"file": ("virus.exe", b"MZ", "application/octet-stream")})
    assert bad.status_code == 400 and "仅支持" in bad.json()["message"]
    empty = client.post("/api/scripts/2671/upload", files={"file": ("empty.txt", b"", "text/plain")})
    assert empty.status_code == 400 and empty.json()["message"] == "文件内容为空"

    # 提示词注入：预览调试的 system 消息带上文档摘录
    captured = {}

    def fake_chat(messages, **_kwargs):
        captured["messages"] = messages
        return "我想先了解一下稳健增利90天这款产品。"

    from app.services.llm_client import llm_client

    monkeypatch.setattr(llm_client, "chat", fake_chat)
    from dataclasses import replace

    from app.config import settings

    monkeypatch.setattr(llm_client, "_cfg", replace(settings, llm_api_key="k", llm_model="m"))
    pv = client.post("/api/scripts/2671/preview", json={"roleId": 101, "messages": [{"role": "user", "content": "稳健增利90天风险高吗？"}]})
    assert pv.status_code == 200 and pv.json()["reply"].startswith("我想先了解")
    system_msg = captured["messages"][0]["content"]
    assert "话术/产品资料摘录" in system_msg and "稳健增利90天" in system_msg

    # 删除文档：剧本上的 knowledgeFile 同步清空
    assert client.delete(f"/api/documents/{d1['docId']}").json() == {"ok": True}
    assert client.get(f"/api/documents/{d1['docId']}").status_code == 404
    refreshed = next(x for x in client.get("/api/scripts").json() if x["id"] == 2671)
    assert refreshed["knowledgeFile"] is None
    assert len(client.get("/api/documents").json()) == 1


# --------------------------------------------------------------------------- #
# 10. 任务生命周期：结束/暂停后学员端不可见且不能开始练习
# --------------------------------------------------------------------------- #
def test_task_status_lifecycle(client: TestClient):
    # 结束时：学员端列表 / 首页任务都不可见，开始练习被拒
    ended = client.put("/api/tasks/9001", json={"status": "已结束"})
    assert ended.status_code == 200 and ended.json()["status"] == "已结束"
    assert [t["id"] for t in client.get("/api/student/tasks").json()] == [9002]
    home = client.get("/api/student/home").json()
    assert [t["id"] for t in home["tasks"]] == [9002] and home["total"] == 1
    blocked = client.post("/api/student/tasks/9001/sessions", json={"roleId": 101})
    assert blocked.status_code == 400 and blocked.json()["message"] == "任务未开始或已结束，暂不可练习"

    # 暂停同理不可见
    client.put("/api/tasks/9001", json={"status": "已暂停"})
    assert 9001 not in [t["id"] for t in client.get("/api/student/tasks").json()]
    # 恢复进行中后重新可见并可开始
    client.put("/api/tasks/9001", json={"status": "进行中"})
    assert 9001 in [t["id"] for t in client.get("/api/student/tasks").json()]
    s = client.post("/api/student/tasks/9001/sessions", json={"roleId": 101})
    assert s.status_code == 200 and s.json()["status"] == "live"
    # 看板按状态统计
    dash = client.get("/api/dashboard").json()
    assert dash["taskOverview"][1]["value"] == 2


# --------------------------------------------------------------------------- #
# 11. 任务报表与 Excel 导出
# --------------------------------------------------------------------------- #
def test_task_report_and_excel_export(client: TestClient):
    # 产生两条报告（9001 理财，43 分）
    for _ in range(2):
        s = client.post("/api/student/tasks/9001/sessions", json={"roleId": 101}).json()
        client.post(f"/api/sessions/{s['id']}/hangup")
        poll_evaluation(client, s["id"])

    rep = client.get("/api/tasks/9001/report").json()
    assert rep["taskName"] == "金融理财产品营销" and rep["evaluationCount"] == 2
    assert rep["avgScore"] == 43 and rep["maxScore"] == 43 and rep["minScore"] == 43
    assert rep["passRate"] == 0 and rep["practicedCount"] == 48 and rep["completedTimes"] == 41
    assert rep["distribution"][0] == {"label": "0-59", "value": 2}
    assert len(rep["recent"]) == 2 and rep["recent"][0]["roleName"] == "赵女士"

    # 空任务报表（没有练习记录）也能正常返回与导出
    new_task = client.post("/api/tasks", json={"name": "空报表任务", "scriptId": 2671, "scopeUsers": []}).json()
    empty_rep = client.get(f"/api/tasks/{new_task['id']}/report").json()
    assert empty_rep["evaluationCount"] == 0 and empty_rep["avgScore"] == 0 and empty_rep["recent"] == []

    exp = client.get("/api/tasks/9001/report/export")
    assert exp.status_code == 200
    assert exp.headers["content-type"].startswith("application/vnd.openxmlformats")
    assert "attachment" in exp.headers["content-disposition"]
    import io

    from openpyxl import load_workbook

    wb = load_workbook(io.BytesIO(exp.content))
    assert wb.sheetnames == ["任务概览", "练习记录"]
    ws = wb["任务概览"]
    values = [c.value for row in ws.iter_rows() for c in row if c.value is not None]
    assert "金融理财产品营销" in values and 43 in values and "已完成次数" in values
    ws2 = wb["练习记录"]
    assert ws2.max_row == 3  # 表头 + 2 条记录
    assert ws2.cell(row=2, column=4).value == 43


# --------------------------------------------------------------------------- #
# 12. 智能助手
# --------------------------------------------------------------------------- #
def test_assistant_chat(client: TestClient, monkeypatch):
    # 未配置大模型：返回可读兜底
    fb = client.post("/api/assistant/chat", json={"message": "怎么创建任务？"})
    assert fb.status_code == 200 and fb.json()["provider"] == "demo" and "智能陪练助手" in fb.json()["reply"]
    assert client.post("/api/assistant/chat", json={"message": "   "}).status_code == 400

    # 配置大模型：带历史消息调用
    from dataclasses import replace

    from app.config import settings
    from app.services.llm_client import llm_client

    captured = {}

    def fake_chat(messages, **_kwargs):
        captured["messages"] = messages
        return "在「大模型陪练 → 会话任务」点击「新建任务」，选择剧本与学员范围后保存即可。"

    monkeypatch.setattr(llm_client, "_cfg", replace(settings, llm_api_key="k", llm_model="m"))
    monkeypatch.setattr(llm_client, "chat", fake_chat)
    res = client.post(
        "/api/assistant/chat",
        json={"message": "怎么创建任务？", "history": [{"role": "user", "content": "你好"}, {"role": "assistant", "content": "你好，请问有什么可以帮你？"}]},
    )
    assert res.status_code == 200 and res.json()["provider"] == "llm" and "新建任务" in res.json()["reply"]
    msgs = captured["messages"]
    assert "产品助手" in msgs[0]["content"] and len(msgs) == 4 and msgs[-1]["content"] == "怎么创建任务？"
