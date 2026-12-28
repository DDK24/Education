"""公开课 / 知识资产 / SOP 陪练 / 数据中心 的后端测试。"""
from __future__ import annotations

import time

from fastapi.testclient import TestClient


def as_user(client: TestClient, username: str, password: str = "123456") -> dict:
    res = client.post("/api/auth/login", json={"username": username, "password": password})
    assert res.status_code == 200, res.text
    data = res.json()
    client.headers.update({"Authorization": f"Bearer {data['token']}"})
    return data["user"]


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
    raise AssertionError(f"评价未完成：{last}")


# --------------------------------------------------------------------------- #
# 1. 公开课：CRUD / 发布 / 学员学习去重
# --------------------------------------------------------------------------- #
def test_courses_crud_publish_and_study(client: TestClient):
    all_courses = client.get("/api/courses").json()
    assert len(all_courses) == 4
    assert {c["title"] for c in all_courses} >= {"D7DMH-前脸", "D7DMH-驱动", "汽车术语合集"}
    assert len(client.get("/api/courses", params={"category": "汽车行情"}).json()) == 3
    assert [c["title"] for c in client.get("/api/courses", params={"keyword": "前脸"}).json()] == ["D7DMH-前脸"]
    assert len(client.get("/api/courses", params={"status": "已发布"}).json()) == 3
    assert len(client.get("/api/courses", params={"courseType": "文档"}).json()) == 2

    created = client.post(
        "/api/courses",
        json={"title": "基金定投入门课", "category": "金融", "courseType": "文档", "chapterCount": 2, "status": "草稿", "description": "定投基础", "content": "第一章 定投原理"},
    )
    assert created.status_code == 200
    course = created.json()
    cid = course["id"]
    assert course["status"] == "草稿" and course["learners"] == 0 and course["fileFormat"] == "视频"  # 默认格式

    # 草稿学员不可见、不可学习
    as_user(client, "test")
    assert client.get("/api/courses").status_code == 403
    assert all(c["id"] != cid for c in client.get("/api/student/courses").json())
    blocked = client.post(f"/api/student/courses/{cid}/study")
    assert blocked.status_code == 400 and "尚未发布" in blocked.json()["message"]

    # 发布后可见、可学习；同一学员重复学习不重复计数
    as_user(client, "admin")
    pub = client.post(f"/api/courses/{cid}/publish", json={"publish": True}).json()
    assert pub["status"] == "已发布"

    as_user(client, "test")
    listed = client.get("/api/student/courses").json()
    assert any(c["id"] == cid and c["title"] == "基金定投入门课" for c in listed)
    first = client.post(f"/api/student/courses/{cid}/study").json()
    assert first["learners"] == 1 and first["learned"] is True
    again = client.post(f"/api/student/courses/{cid}/study").json()
    assert again["learners"] == 1

    # 另一名学员学习 → 2
    as_user(client, "zhangxm")
    second = client.post(f"/api/student/courses/{cid}/study").json()
    assert second["learners"] == 2

    # 编辑 / 下架 / 删除
    as_user(client, "admin")
    updated = client.put(f"/api/courses/{cid}", json={"title": "基金定投进阶课", "category": "金融", "chapterCount": 3}).json()
    assert updated["title"] == "基金定投进阶课" and updated["chapterCount"] == 3
    off = client.post(f"/api/courses/{cid}/publish", json={"publish": False}).json()
    assert off["status"] == "已下架"
    assert client.delete(f"/api/courses/{cid}").json() == {"ok": True}
    assert client.get(f"/api/courses/{cid}").status_code == 404
    assert client.post("/api/courses", json={"title": "  "}).status_code == 400
    logs = client.get("/api/audit/logs").json()
    actions = {x["action"] for x in logs}
    assert {"创建公开课", "发布公开课", "下架公开课", "更新公开课", "删除公开课"} <= actions


# --------------------------------------------------------------------------- #
# 2. 知识库资产：素材库 / 试题库 / 案例库
# --------------------------------------------------------------------------- #
def test_knowledge_assets_crud_and_student_cases(client: TestClient):
    assert len(client.get("/api/assets", params={"kind": "material"}).json()) == 3
    assert len(client.get("/api/assets", params={"kind": "question"}).json()) == 3
    assert len(client.get("/api/assets", params={"kind": "case"}).json()) == 2
    assert len(client.get("/api/assets", params={"kind": "question", "keyword": "保险金额"}).json()) == 1
    assert client.get("/api/assets", params={"kind": "bad"}).status_code == 400

    created = client.post(
        "/api/assets",
        json={"kind": "question", "title": "什么是等待期？", "category": "保险基础", "content": "等待期是指（ ）。", "options": "A. 合同生效后的一段时间\nB. 缴费期\nC. 保障期", "answer": "A. 合同生效后的一段时间"},
    ).json()
    assert created["title"] == "什么是等待期？" and len(created["options"]) == 3 and created["answer"].startswith("A.")
    assert client.post("/api/assets", json={"kind": "material", "title": ""}).status_code == 400
    assert client.post("/api/assets", json={"kind": "question", "title": "无题干", "content": ""}).status_code == 400

    assert client.delete(f"/api/assets/{created['id']}").json() == {"ok": True}
    assert client.delete(f"/api/assets/{created['id']}").status_code == 404

    # 学员：不可访问资产管理接口，可只读案例
    as_user(client, "test")
    assert client.get("/api/assets", params={"kind": "material"}).status_code == 403
    cases = client.get("/api/student/cases").json()
    assert len(cases) == 2 and all(c["kind"] == "case" for c in cases)


# --------------------------------------------------------------------------- #
# 3. SOP 剧本画布：CRUD + 测试机器人 + 分支跳转
# --------------------------------------------------------------------------- #
def test_sop_script_crud_and_test_robot(client: TestClient):
    scripts = client.get("/api/sop-scripts").json()
    assert len(scripts) == 3 and {s["status"] for s in scripts} == {"启用", "草稿"}
    seed_sop = next(s for s in scripts if s["id"] == 1)
    assert seed_sop["totalScore"] == 85 and seed_sop["questionCount"] == 5

    created = client.post(
        "/api/sop-scripts",
        json={
            "name": "测试机器人验证剧本",
            "scene": "通用",
            "description": "临时",
            "nodes": [
                {"id": "a1", "type": "question", "title": "打招呼", "prompt": "客户：你好", "modelAnswer": "您好，请问有什么可以帮您？", "keywords": ["您好", "请问"], "score": 20, "maxAttempts": 2, "nextId": "a2"},
                {"id": "a2", "type": "question", "title": "确认需求", "prompt": "客户：想了解理财", "modelAnswer": "好的，请问您更关注稳健还是收益？", "keywords": ["稳健", "收益"], "score": 30},
            ],
            "config": {"passScore": 30, "intro": "测试"},
        },
    )
    assert created.status_code == 200
    sop = created.json()
    sid = sop["id"]
    assert sop["totalScore"] == 50 and sop["questionCount"] == 2 and sop["status"] == "草稿"

    # 测试机器人：完整命中
    t1 = client.post(f"/api/sop-scripts/{sid}/test", json={"nodeId": "a1", "text": "您好，请问您想咨询什么业务？"}).json()
    assert t1["result"]["matchedKeywords"] == ["您好", "请问"]
    assert t1["result"]["passed"] is True and t1["result"]["score"] == 20
    assert t1["result"]["similarity"] > 0 and t1["nextNodeId"] == "a2" and t1["nextNodeTitle"] == "确认需求"

    # 只命中一半：按比例得分，仍可通过（≥50%）
    t2 = client.post(f"/api/sop-scripts/{sid}/test", json={"nodeId": "a1", "text": "您好，这边为您服务"}).json()
    assert t2["result"]["matchedKeywords"] == ["您好"] and t2["result"]["score"] == 10 and t2["result"]["passed"] is True
    assert "请问" in t2["result"]["missingKeywords"]

    # 未命中：不得分、不通过、给出标准话术建议
    t3 = client.post(f"/api/sop-scripts/{sid}/test", json={"nodeId": "a2", "text": "随便说说"}).json()
    assert t3["result"]["passed"] is False and t3["result"]["score"] == 0
    assert "稳健" in t3["result"]["missingKeywords"] and "建议参考标准话术" in t3["result"]["suggestion"]

    # 种子剧本分支跳转：含“异地” → n3；不含 → n4
    jump = client.post("/api/sop-scripts/1/test", json={"nodeId": "n1", "text": "政策执行期内，2022年7月到2023年1月完成申报，购买新能源汽车，异地购车也可以吗"}).json()
    assert jump["result"]["passed"] is True and jump["nextNodeId"] == "n3"
    normal = client.post("/api/sop-scripts/1/test", json={"nodeId": "n1", "text": "政策执行期内，2022年7月到2023年1月完成申报，购买新能源汽车"}).json()
    assert normal["nextNodeId"] == "n4"
    assert client.post(f"/api/sop-scripts/{sid}/test", json={"nodeId": "a1", "text": "   "}).status_code == 400

    # 校验：重复节点 id / 无对练节点 / 空名称
    dup = client.put(f"/api/sop-scripts/{sid}", json={"nodes": [{"id": "x", "type": "question", "title": "一"}, {"id": "x", "type": "question", "title": "二"}]})
    assert dup.status_code == 400 and "不能重复" in dup.json()["message"]
    only_jump = client.put(f"/api/sop-scripts/{sid}", json={"nodes": [{"id": "j1", "type": "jump", "title": "跳转"}]})
    assert only_jump.status_code == 400 and "对练节点" in only_jump.json()["message"]
    assert client.put(f"/api/sop-scripts/{sid}", json={"name": " "}).status_code == 400

    # 启用 + 更新 + 删除
    upd = client.put(f"/api/sop-scripts/{sid}", json={"status": "启用", "config": {"passScore": 40}}).json()
    assert upd["status"] == "启用" and upd["config"]["passScore"] == 40
    assert client.delete(f"/api/sop-scripts/{sid}").json() == {"ok": True}
    assert client.get(f"/api/sop-scripts/{sid}").status_code == 404

    # 学员不可访问画布与测试接口
    as_user(client, "test")
    assert client.get("/api/sop-scripts").status_code == 403
    assert client.post(f"/api/sop-scripts/1/test", json={"text": "您好"}).status_code == 403
    # 学员只看到已启用剧本
    enabled = client.get("/api/sop").json()
    assert len(enabled) == 2 and all(s["status"] == "启用" for s in enabled)


# --------------------------------------------------------------------------- #
# 4. SOP 学员对练：流程提示 / 实时评分 / 跳转 / 完成判定 / 归属隔离
# --------------------------------------------------------------------------- #
def test_sop_student_practice_flow(client: TestClient):
    as_user(client, "test")
    draft_start = client.post("/api/sop/3/sessions")
    assert draft_start.status_code == 400 and "尚未启用" in draft_start.json()["message"]

    # 保险基础知识：满分 60，通关分 60
    started = client.post("/api/sop/2/sessions").json()
    sid = started["session"]["id"]
    assert started["current"]["id"] == "n1" and started["session"]["totalScore"] == 60
    assert started["sop"]["nodes"][0]["title"] == "保险期间" and "modelAnswer" not in started["current"]

    # 第一次答错：不得分、停留当前节点、给出话术纠错
    r1 = client.post(f"/api/sop/sessions/{sid}/answer", json={"text": "不知道呀"}).json()
    res1 = r1["result"]
    assert res1["passed"] is False and res1["score"] == 0 and res1["awarded"] == 0 and res1["attempts"] == 1
    assert res1["speed"] > 0 and res1["speedHint"] in ("过快", "适中", "偏慢")
    assert "建议参考标准话术" in res1["suggestion"] and r1["completed"] is False
    assert r1["current"]["id"] == "n1"

    # 第二次答对全部要点 → 满分 10，推进到 n2
    r2 = client.post(f"/api/sop/sessions/{sid}/answer", json={"text": "保险期间是保险合同约定承保范围内的有效期限"}).json()
    assert r2["result"]["passed"] is True and r2["result"]["awarded"] == 10
    assert r2["session"]["score"] == 10 and r2["current"]["id"] == "n2"

    # 依次完成剩余 4 题
    answers = {
        "n2": "保险金额就是投保的金额，也是保险公司赔付的最高限额",
        "n3": "投保人是与保险公司订立合同并支付保险费的人",
        "n4": "效力中止后两年内可以申请复效并补交保费",
        "n5": "投保时要如实告知健康状况和既往病史",
    }
    last = None
    for node_id, text in answers.items():
        last = client.post(f"/api/sop/sessions/{sid}/answer", json={"text": text}).json()
        assert last["result"]["passed"] is True, (node_id, last["result"])
    assert last["completed"] is True and last["session"]["status"] == "已完成"
    assert last["session"]["score"] == 60 and last["session"]["passed"] is True
    assert len(last["logs"]) == 6  # 1 次答错 + 5 次答对

    # 已结束不能再作答
    after = client.post(f"/api/sop/sessions/{sid}/answer", json={"text": "再答一次"})
    assert after.status_code == 400 and "已结束" in after.json()["message"]

    # 详情回看
    detail = client.get(f"/api/sop/sessions/{sid}").json()
    assert detail["session"]["status"] == "已完成" and len(detail["logs"]) == 6 and detail["current"] is None

    # 分支跳转：含“异地”进入 n3，不含进入 n4
    s_branch = client.post("/api/sop/1/sessions").json()
    bid = s_branch["session"]["id"]
    r_branch = client.post(
        f"/api/sop/sessions/{bid}/answer",
        json={"text": "需要在政策执行期内购买新能源汽车，在2022年7月到2023年1月期间完成申报，异地购车也可以"},
    ).json()
    assert r_branch["result"]["passed"] is True and r_branch["current"]["id"] == "n3"

    s_normal = client.post("/api/sop/1/sessions").json()
    nid = s_normal["session"]["id"]
    r_normal = client.post(
        f"/api/sop/sessions/{nid}/answer",
        json={"text": "需要在政策执行期内购买新能源汽车，在2022年7月到2023年1月期间完成申报"},
    ).json()
    assert r_normal["result"]["passed"] is True and r_normal["current"]["id"] == "n4"

    # 提前结束
    ended = client.post(f"/api/sop/sessions/{nid}/finish").json()
    assert ended["session"]["status"] == "已完成" and ended["session"]["passed"] is False

    # 我的记录
    records = client.get("/api/sop/sessions").json()
    assert len(records) == 3 and records[0]["status"] == "已完成"

    # 权限：他人不可访问；教学端可查看
    as_user(client, "zhangxm")
    assert client.get(f"/api/sop/sessions/{sid}").status_code == 403
    assert client.post(f"/api/sop/sessions/{sid}/answer", json={"text": "hi"}).status_code == 403
    assert all(r["id"] != sid for r in client.get("/api/sop/sessions").json())
    as_user(client, "admin")
    assert client.get(f"/api/sop/sessions/{sid}").status_code == 200


# --------------------------------------------------------------------------- #
# 5. 数据中心：总览与学员画像
# --------------------------------------------------------------------------- #
def test_analytics_overview_and_student_profile(client: TestClient):
    # 用教学端预览模式为 test 学员产生一条真实评价（教学端预览默认记到 4 号学员 test）
    session = client.post("/api/student/tasks/9001/sessions", json={"roleId": 101}).json()
    client.post(f"/api/sessions/{session['id']}/turns", json={"text": "您好，我先了解您的风险偏好和资金期限。"})
    client.post(f"/api/sessions/{session['id']}/hangup")
    ev = poll_evaluation(client, session["id"])
    assert ev["totalScore"] == 43

    # SOP 记录
    as_user(client, "test")
    s = client.post("/api/sop/2/sessions").json()
    client.post(f"/api/sop/sessions/{s['session']['id']}/answer", json={"text": "保险期间是保险合同约定承保范围内的有效期限"})
    client.post(f"/api/sop/sessions/{s['session']['id']}/finish")
    assert client.get("/api/analytics/overview").status_code == 403

    as_user(client, "admin")
    ov = client.get("/api/analytics/overview").json()
    assert len(ov["tasks"]) == 2
    t9001 = next(t for t in ov["tasks"] if t["taskId"] == 9001)
    assert t9001["practiceCount"] == 1 and t9001["studentCount"] == 1 and t9001["studentNames"] == ["test [test]"]
    assert t9001["avgScore"] == 43 and t9001["passRate"] == 0 and t9001["modeLabel"] == "实时语音"
    assert t9001["hints"] == "全部开启"
    assert len(ov["scripts"]) == 2
    s2671 = next(x for x in ov["scripts"] if x["scriptId"] == 2671)
    assert s2671["sessionCount"] == 1 and s2671["avgScore"] == 43 and s2671["nodeCount"] == 5

    student = next(x for x in ov["students"] if x["userId"] == 4)
    assert student["name"] == "test [test]" and student["group"] == "培训" and student["avgScore"] == 43
    assert student["practiceCount"] == 1 and student["evaluationCount"] == 1 and student["level"] == "待提升"
    assert student["completedTasks"] == 1
    groups = {g["group"]: g for g in ov["groups"]}
    assert groups["培训"]["studentCount"] == 2 and groups["培训"]["avgScore"] == 43

    assert len(ov["records"]) == 1
    rec = ov["records"][0]
    assert rec["sessionId"] == session["id"] and rec["score"] == 43 and rec["studentName"] == "test [test]"
    assert rec["roleName"] == "赵女士" and rec["hasEvaluation"] is True

    assert ov["sop"]["scriptCount"] == 3 and ov["sop"]["enabledCount"] == 2
    assert ov["sop"]["sessionCount"] == 1 and ov["sop"]["completedCount"] == 1
    assert ov["sop"]["avgScore"] == 10 and "test [test]" in [x["studentName"] for x in ov["sop"]["recent"]]

    # 学员画像
    profile = client.get("/api/analytics/students/4").json()
    assert profile["student"]["name"] == "test [test]" and profile["student"]["group"] == "培训"
    assert profile["summary"]["practiceCount"] == 1 and profile["summary"]["avgScore"] == 43
    assert profile["summary"]["level"] == "待提升"
    assert len(profile["radar"]) == 5 and len(profile["trend"]) == 1 and profile["trend"][0]["score"] == 43
    assert len(profile["tasks"]) == 1 and profile["tasks"][0]["avgScore"] == 43
    assert len(profile["strongDims"]) == 2 and len(profile["weakDims"]) == 2

    # 无练习数据的学员
    empty_profile = client.get("/api/analytics/students/6").json()
    assert empty_profile["summary"]["practiceCount"] == 0 and empty_profile["radar"] == []
    assert empty_profile["summary"]["level"] == "暂无数据"
    assert client.get("/api/analytics/students/999").status_code == 404
