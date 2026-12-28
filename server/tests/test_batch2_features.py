"""第二批能力测试：登录与权限、学员范围、高级设置、时长上限、合规红线、分组、图片上传、SSE 流式、限流。"""
from __future__ import annotations

import base64
import json
import time

import pytest
from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.models import PracticeSession


def as_user(client: TestClient, username: str, password: str = "123456") -> dict:
    res = client.post("/api/auth/login", json={"username": username, "password": password})
    assert res.status_code == 200, res.text
    data = res.json()
    client.headers.update({"Authorization": f"Bearer {data['token']}"})
    return data["user"]


# --------------------------------------------------------------------------- #
# 1. 登录与接口鉴权
# --------------------------------------------------------------------------- #
def test_auth_login_and_guards(client: TestClient, fastapi_app):
    # 未登录：教学端与学员端接口均 401
    with TestClient(fastapi_app) as anon:
        r = anon.get("/api/scripts")
        assert r.status_code == 401 and r.json()["message"] == "请先登录"
        assert anon.get("/api/student/home").status_code == 401
        assert anon.get("/api/dashboard").status_code == 401
        # 公开接口
        assert anon.get("/health").status_code == 200
        assert anon.get("/api/auth/demo-accounts").json()["accounts"][0]["username"] == "admin"
        # 错误口令
        bad = anon.post("/api/auth/login", json={"username": "admin", "password": "wrong"})
        assert bad.status_code == 401 and bad.json()["message"] == "账号或密码错误"
        assert anon.post("/api/auth/login", json={"username": "admin", "password": ""}).status_code == 400
        # 正确登录
        ok = anon.post("/api/auth/login", json={"username": "admin", "password": "123456"}).json()
        assert ok["user"]["role"] == "teacher" and ok["user"]["id"] == 3 and ok["token"]
        anon.headers.update({"Authorization": f"Bearer {ok['token']}"})
        assert anon.get("/api/auth/me").json()["username"] == "admin"
        assert anon.get("/api/dashboard").status_code == 200

    # 学员账号：可访问学员端，不可访问教学端
    user = as_user(client, "test")
    assert user["role"] == "student" and user["group"] == "培训"
    for path in ("/api/dashboard", "/api/scripts", "/api/tasks", "/api/documents", "/api/groups?kind=script"):
        assert client.get(path).status_code == 403, path
    assert client.post("/api/scripts/2671/upload", files={"file": ("a.txt", b"x", "text/plain")}).status_code == 403
    assert client.get("/api/student/home").status_code == 200
    assert client.get("/api/student/tasks").status_code == 200
    # 登录失败也写入审计
    as_user(client, "admin")
    logs = client.get("/api/audit/logs").json()
    actions = {(x["action"], x["actorName"]) for x in logs}
    assert ("登录成功", "admin") in actions and ("登录失败", "匿名") in actions


# --------------------------------------------------------------------------- #
# 2. 学员范围与数据隔离
# --------------------------------------------------------------------------- #
def test_student_scope_and_data_isolation(client: TestClient):
    # 仅张小明（id=5）可见的任务
    only_zm = client.post(
        "/api/tasks",
        json={
            "name": "张小明专属任务",
            "scriptId": 2671,
            "scopeUsers": [{"id": 5, "name": "张小明 [zhangxm]", "type": "学员", "joinedAt": "2025-10-18 14:22:08"}],
            "defaultRoleId": 101,
        },
    ).json()
    # 仅“未分组”机构可见的任务
    only_org = client.post(
        "/api/tasks",
        json={
            "name": "未分组机构任务",
            "scriptId": 2671,
            "scopeUsers": [{"id": 1, "name": "未分组", "type": "机构", "joinedAt": "2025-08-27 09:43:12"}],
            "defaultRoleId": 101,
        },
    ).json()

    # test（id=4，培训）：看不到两个受限任务
    as_user(client, "test")
    names = [t["name"] for t in client.get("/api/student/tasks").json()]
    assert "张小明专属任务" not in names and "未分组机构任务" not in names
    assert "金融理财产品营销" in names and "金融保险客服" in names
    assert client.get(f"/api/student/tasks/{only_zm['id']}").status_code == 404
    assert client.post(f"/api/student/tasks/{only_zm['id']}/sessions", json={"roleId": 101}).status_code == 404
    home = client.get("/api/student/home").json()
    assert "张小明专属任务" not in [t["name"] for t in home["tasks"]]

    # test 开始练习 → 会话归属 test
    s_test = client.post("/api/student/tasks/9001/sessions", json={"roleId": 101}).json()
    # 学员不能访问教学端 / 他人会话
    assert client.get(f"/api/sessions/{s_test['id']}").status_code == 200
    client.post(f"/api/sessions/{s_test['id']}/turns", json={"text": "您好"})
    client.post(f"/api/sessions/{s_test['id']}/hangup")
    for _ in range(30):
        time.sleep(0.1)
        if client.get(f"/api/sessions/{s_test['id']}/evaluation").json()["status"] == "done":
            break
    reports = client.get("/api/student/reports").json()
    assert len(reports) == 1 and reports[0]["sessionId"] == s_test["id"]

    # zhangxm（id=5，培训）：能看到专属任务与 9001；访问 test 的会话 403
    as_user(client, "zhangxm")
    names_zm = [t["name"] for t in client.get("/api/student/tasks").json()]
    assert "张小明专属任务" in names_zm and "未分组机构任务" not in names_zm
    assert client.get(f"/api/sessions/{s_test['id']}").status_code == 403
    assert client.post(f"/api/sessions/{s_test['id']}/turns", json={"text": "hi"}).status_code == 403
    s_zm = client.post("/api/student/tasks/9001/sessions", json={"roleId": 101}).json()
    # 学员报告列表与首页只反映自己的数据
    assert client.get("/api/student/reports").json() == []
    # 学员尝试伪造 userId 无效（忽略 body.userId）
    assert s_zm["id"].startswith("s-")

    # lifang（id=6，未分组）：能看到“未分组机构任务”，看不到张小明专属
    as_user(client, "lifang")
    names_lf = [t["name"] for t in client.get("/api/student/tasks").json()]
    assert "未分组机构任务" in names_lf and "张小明专属任务" not in names_lf

    # 教学端 admin 可见全部任务、全部报告
    as_user(client, "admin")
    all_names = [t["name"] for t in client.get("/api/student/tasks").json()]
    assert {"张小明专属任务", "未分组机构任务", "金融理财产品营销"} <= set(all_names)
    all_reports = client.get("/api/student/reports").json()
    assert len(all_reports) == 1 and all_reports[0]["sessionId"] == s_test["id"]
    assert client.get(f"/api/sessions/{s_test['id']}").status_code == 200


# --------------------------------------------------------------------------- #
# 3. 高级设置：追问策略 / 角色记忆 / 会话时长上限
# --------------------------------------------------------------------------- #
def test_advanced_settings_effective(client: TestClient, monkeypatch):
    from dataclasses import replace

    from app.config import settings
    from app.services.llm_client import llm_client

    # 保存高级设置
    updated = client.put(
        "/api/scripts/2671",
        json={"advanced": {"followupStrategy": "active", "roleMemory": False, "maxDurationMin": 15}},
    ).json()
    assert updated["advanced"] == {"followupStrategy": "active", "roleMemory": False, "maxDurationMin": 15}

    # 非法值自动归一
    clamped = client.put(
        "/api/scripts/2671",
        json={"advanced": {"followupStrategy": "bogus", "maxDurationMin": 999}},
    ).json()["advanced"]
    assert clamped["followupStrategy"] == "moderate" and clamped["maxDurationMin"] == 240

    # 改回有效值后创建任务（快照带高级设置），会话上下文生效
    client.put(
        "/api/scripts/2671",
        json={"advanced": {"followupStrategy": "active", "roleMemory": False, "maxDurationMin": 15}},
    )
    task = client.post("/api/tasks", json={"name": "高级设置任务", "scriptId": 2671, "scopeUsers": []}).json()
    session = client.post(f"/api/student/tasks/{task['id']}/sessions", json={"roleId": 101}).json()
    detail = client.get(f"/api/sessions/{session['id']}").json()
    assert detail["task"]["maxDurationMin"] == 15
    assert detail["script"]["advanced"]["followupStrategy"] == "active"

    # 用假模型捕获提示词：积极追问 + 角色记忆关闭 + 仅带最近 4 轮历史
    captured: dict = {}

    def fake_chat(messages, **_kwargs):
        captured["messages"] = messages
        return "那我还想问问收益大概能有多少？"

    monkeypatch.setattr(llm_client, "_cfg", replace(settings, llm_api_key="k", llm_model="m"))
    monkeypatch.setattr(llm_client, "chat", fake_chat)

    # 先补几轮对话，再检查历史裁剪
    client.post(f"/api/sessions/{session['id']}/turns", json={"text": "第一句"})
    client.post(f"/api/sessions/{session['id']}/turns", json={"text": "第二句"})
    client.post(f"/api/sessions/{session['id']}/turns", json={"text": "第三句"})
    msgs = captured["messages"]
    system = msgs[0]["content"]
    assert "积极追问" in system and "角色记忆】关闭" in system
    # 关闭记忆：system + 最近 4 条（最后是学员第 3 句）
    assert len(msgs) == 1 + 4 and msgs[-1]["content"] == "第三句"

    # 开启记忆 + 适度追问：完整历史 + 记忆摘要
    client.put("/api/scripts/2672", json={"advanced": {"followupStrategy": "moderate", "roleMemory": True, "maxDurationMin": 0}})
    task2 = client.post("/api/tasks", json={"name": "记忆开启任务", "scriptId": 2672, "scopeUsers": []}).json()
    s2 = client.post(f"/api/student/tasks/{task2['id']}/sessions", json={"roleId": 102}).json()
    client.post(f"/api/sessions/{s2['id']}/turns", json={"text": "先聊聊需求"})
    system2 = captured["messages"][0]["content"]
    assert "适度追问" in system2 and "角色记忆】开启" in system2 and "你之前已经向学员表达过的信息摘要：" in system2
    assert captured["messages"][-1]["content"] == "先聊聊需求"


# --------------------------------------------------------------------------- #
# 4. 会话时长上限：到点自动结束并生成评价
# --------------------------------------------------------------------------- #
def test_session_duration_limit_timeout(client: TestClient):
    client.put("/api/scripts/2671", json={"advanced": {"maxDurationMin": 1}})
    task = client.post("/api/tasks", json={"name": "限时任务", "scriptId": 2671, "scopeUsers": [], "allowEvaluation": True}).json()
    session = client.post(f"/api/student/tasks/{task['id']}/sessions", json={"roleId": 101}).json()
    sid = session["id"]
    # 模拟已经进行了 61 秒
    with SessionLocal() as db:
        row = db.get(PracticeSession, sid)
        row.started_at = int(time.time() * 1000) - 61_000
        db.commit()
    detail = client.get(f"/api/sessions/{sid}").json()
    assert detail["session"]["status"] == "evaluating" and "endedAt" in detail["session"]
    # 轮询评价：兜底同步生成报告（无需后台 worker）
    ev = None
    for _ in range(30):
        time.sleep(0.1)
        r = client.get(f"/api/sessions/{sid}/evaluation").json()
        if r["status"] == "done":
            ev = r["evaluation"]
            break
    assert ev is not None and ev["totalScore"] == 43 and ev["passResult"] == "failed"

    # 超时后的会话不能再发言（409）
    task_b = client.post("/api/tasks", json={"name": "限时任务B", "scriptId": 2671, "scopeUsers": []}).json()
    sb = client.post(f"/api/student/tasks/{task_b['id']}/sessions", json={"roleId": 101}).json()
    with SessionLocal() as db:
        row = db.get(PracticeSession, sb["id"])
        row.started_at = int(time.time() * 1000) - 62_000
        db.commit()
    blocked = client.post(f"/api/sessions/{sb['id']}/turns", json={"text": "还在吗"})
    assert blocked.status_code == 409 and "时长上限" in blocked.json()["message"]
    stream_blocked = client.post(f"/api/sessions/{sb['id']}/turns/stream", json={"text": "还在吗"})
    assert stream_blocked.status_code == 409


# --------------------------------------------------------------------------- #
# 5. 合规红线词：学员命中拦截 + 留痕；AI 命中标记
# --------------------------------------------------------------------------- #
def test_compliance_redline_blocks_and_logs(client: TestClient, monkeypatch):
    session = client.post("/api/student/tasks/9001/sessions", json={"roleId": 101}).json()
    sid = session["id"]

    blocked = client.post(f"/api/sessions/{sid}/turns", json={"text": "您放心，这款产品保本保收益，稳赚不赔！"})
    assert blocked.status_code == 400
    msg = blocked.json()["message"]
    assert "合规红线词" in msg and "保本" in msg and "稳赚不赔" in msg
    # 被拦截的发言不落轮次
    detail = client.get(f"/api/sessions/{sid}").json()
    assert len(detail["session"]["turns"]) == 1
    # 留痕
    logs = client.get("/api/compliance/logs").json()
    assert len(logs) == 1
    assert logs[0]["source"] == "student" and logs[0]["action"] == "blocked"
    assert set(logs[0]["matched"]) == {"保本", "保收益", "稳赚不赔"} and logs[0]["sessionId"] == sid

    # 正常话术可发送
    ok = client.post(f"/api/sessions/{sid}/turns", json={"text": "我为您介绍风险等级与适合的产品"})
    assert ok.status_code == 200

    # AI 输出红线词：不打断对话，但写 flagged 记录
    from app.services import ai_service

    monkeypatch.setattr(ai_service, "live_reply", lambda *_a, **_k: "这款产品零风险，您完全可以放心购买。")
    ok2 = client.post(f"/api/sessions/{sid}/turns", json={"text": "风险大吗？"})
    assert ok2.status_code == 200 and "零风险" in ok2.json()["reply"]["text"]
    logs2 = client.get("/api/compliance/logs").json()
    ai_logs = [x for x in logs2 if x["source"] == "ai"]
    assert len(ai_logs) == 1 and ai_logs[0]["action"] == "flagged" and ai_logs[0]["matched"] == ["零风险"]

    words = client.get("/api/compliance/words").json()
    assert "保本" in words["words"] and words["count"] == len(words["words"]) >= 8

    # 学员无权查看合规记录
    as_user(client, "test")
    assert client.get("/api/compliance/logs").status_code == 403


# --------------------------------------------------------------------------- #
# 6. 分组管理：新建 / 重命名 / 批量移动 / 删除
# --------------------------------------------------------------------------- #
def test_groups_management(client: TestClient):
    groups = client.get("/api/groups", params={"kind": "script"}).json()
    assert groups[0] == {"name": "未分组", "count": 2}

    created = client.post("/api/groups", json={"kind": "script", "name": "新人培训"})
    assert created.status_code == 200 and created.json()["group"] == "新人培训"
    assert client.post("/api/groups", json={"kind": "script", "name": "新人培训"}).status_code == 400
    assert client.post("/api/groups", json={"kind": "script", "name": "  "}).status_code == 400
    assert client.post("/api/groups", json={"kind": "script", "name": "未分组"}).status_code == 400
    assert {"name": "新人培训", "count": 0} in client.get("/api/groups", params={"kind": "script"}).json()

    # 批量移动剧本
    moved = client.post("/api/scripts/batch-group", json={"ids": [2671, 2672], "group": "新人培训"}).json()
    assert moved["updated"] == 2
    scripts = {s["id"]: s for s in client.get("/api/scripts").json()}
    assert scripts[2671]["group"] == "新人培训" and scripts[2672]["group"] == "新人培训"
    assert client.post("/api/scripts/batch-group", json={"ids": [], "group": "新人培训"}).status_code == 400

    # 重命名分组：条目自动跟随
    renamed = client.put("/api/groups", json={"kind": "script", "oldName": "新人培训", "newName": "旺季营销"})
    assert renamed.status_code == 200
    scripts = {s["id"]: s for s in client.get("/api/scripts").json()}
    assert scripts[2671]["group"] == "旺季营销"
    assert client.put("/api/groups", json={"kind": "script", "oldName": "未分组", "newName": "x"}).status_code == 400

    # 删除分组：条目回到未分组
    deleted = client.request("DELETE", "/api/groups", json={"kind": "script", "name": "旺季营销"}).json()
    assert deleted == {"ok": True, "moved": 2}
    scripts = {s["id"]: s for s in client.get("/api/scripts").json()}
    assert scripts[2671]["group"] == "未分组"
    assert client.request("DELETE", "/api/groups", json={"kind": "script", "name": "未分组"}).status_code == 400

    # 任务分组批量移动（自动建分组）
    res = client.post("/api/tasks/batch-group", json={"ids": [9001, 9002], "group": "培训任务"}).json()
    assert res["updated"] == 2
    tasks = {t["id"]: t for t in client.get("/api/tasks").json()}
    assert tasks[9001]["group"] == "培训任务" and tasks[9002]["group"] == "培训任务"
    assert {"name": "培训任务", "count": 2} in client.get("/api/groups", params={"kind": "task"}).json()

    # 学员无权操作分组
    as_user(client, "test")
    assert client.post("/api/groups", json={"kind": "script", "name": "x"}).status_code == 403
    assert client.post("/api/scripts/batch-group", json={"ids": [2671], "group": "x"}).status_code == 403


# --------------------------------------------------------------------------- #
# 7. 图片上传：封面 / 头像素材
# --------------------------------------------------------------------------- #
PNG_1PX = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


def test_image_upload_serving_and_usage(client: TestClient):
    up = client.post(
        "/api/uploads/image", files={"file": ("cover.png", PNG_1PX, "image/png")}
    )
    assert up.status_code == 200
    data = up.json()
    assert data["url"].startswith("/api/files/img_") and data["url"].endswith(".png") and data["size"] == len(PNG_1PX)

    fetched = client.get(data["url"])
    assert fetched.status_code == 200 and fetched.headers["content-type"].startswith("image/png")
    assert fetched.content == PNG_1PX
    assert "max-age" in fetched.headers.get("cache-control", "")

    # 用作角色头像
    role = client.post("/api/roles", json={"name": "自定义头像角色", "avatar": data["url"], "voice": "小刚", "gender": "女"}).json()
    assert role["avatar"] == data["url"]
    # 用作任务封面
    task = client.post("/api/tasks", json={"name": "自定义封面任务", "scriptId": 2671, "cover": data["url"], "scopeUsers": []}).json()
    assert task["cover"] == data["url"]
    updated = client.put(f"/api/tasks/{task['id']}", json={"cover": data["url"]}).json()
    assert updated["cover"] == data["url"]

    # 校验：伪造图片 / 不支持格式 / 空文件 / 路径穿越
    fake = client.post("/api/uploads/image", files={"file": ("fake.png", b"not an image", "image/png")})
    assert fake.status_code == 400 and "不是有效的图片" in fake.json()["message"]
    exe = client.post("/api/uploads/image", files={"file": ("a.exe", b"MZ", "application/octet-stream")})
    assert exe.status_code == 400 and "仅支持" in exe.json()["message"]
    empty = client.post("/api/uploads/image", files={"file": ("empty.png", b"", "image/png")})
    assert empty.status_code == 400 and empty.json()["message"] == "图片内容为空"
    assert client.get("/api/files/evil.exe").status_code == 404
    assert client.get("/api/files/nope.png").status_code == 404

    # 学员不能上传
    as_user(client, "test")
    denied = client.post("/api/uploads/image", files={"file": ("cover.png", PNG_1PX, "image/png")})
    assert denied.status_code == 403


# --------------------------------------------------------------------------- #
# 8. SSE 流式回复（演示回退 + 真实流式）
# --------------------------------------------------------------------------- #
def _parse_sse(text: str) -> list[tuple[str, dict]]:
    events: list[tuple[str, dict]] = []
    for block in text.strip().split("\n\n"):
        event, payload = "message", ""
        for line in block.split("\n"):
            if line.startswith("event:"):
                event = line[6:].strip()
            elif line.startswith("data:"):
                payload += line[5:].strip()
        if payload:
            events.append((event, json.loads(payload)))
    return events


def test_sse_stream_turn_fallback_and_live(client: TestClient, monkeypatch):
    session = client.post("/api/student/tasks/9001/sessions", json={"roleId": 101}).json()
    sid = session["id"]

    # 红线词在建立流之前拦截（普通 400 JSON）
    blocked = client.post(f"/api/sessions/{sid}/turns/stream", json={"text": "我保证保本保收益"})
    assert blocked.status_code == 400 and "合规红线词" in blocked.json()["message"]

    # 演示回退：delta + done
    with client.stream("POST", f"/api/sessions/{sid}/turns/stream", json={"text": "您好，想了解一下理财产品"}) as res:
        assert res.status_code == 200
        assert res.headers["content-type"].startswith("text/event-stream")
        body = "".join(res.iter_text())
    events = _parse_sse(body)
    kinds = [e[0] for e in events]
    assert kinds.count("delta") >= 1 and kinds[-1] == "done"
    streamed = "".join(p["text"] for e, p in events if e == "delta")
    done_payload = events[-1][1]
    assert done_payload["reply"]["speaker"] == "ai" and done_payload["reply"]["text"] == streamed
    assert streamed.startswith("听起来还不错")
    assert done_payload["session"]["turns"][-1]["text"] == streamed
    assert done_payload["session"]["stageIndex"] == 1
    # 落库
    detail = client.get(f"/api/sessions/{sid}").json()
    assert len(detail["session"]["turns"]) == 3 and detail["session"]["stageIndex"] == 1

    # 真实流式（假模型逐段产出）
    from dataclasses import replace

    from app.config import settings
    from app.services.llm_client import llm_client

    monkeypatch.setattr(llm_client, "_cfg", replace(settings, llm_api_key="k", llm_model="m"))

    def fake_stream(messages, **_kwargs):
        assert any("【场景】" in m["content"] for m in messages[:1])
        yield "那"
        yield "收益"
        yield "大概有多少？"

    monkeypatch.setattr(llm_client, "stream_chat", fake_stream)
    with client.stream("POST", f"/api/sessions/{sid}/turns/stream", json={"text": "收益怎么样"}) as res:
        assert res.status_code == 200
        body2 = "".join(res.iter_text())
    events2 = _parse_sse(body2)
    deltas = [p["text"] for e, p in events2 if e == "delta"]
    assert deltas == ["那", "收益", "大概有多少？"]
    done2 = events2[-1][1]
    assert done2["reply"]["text"] == "那收益大概有多少？"
    assert client.get(f"/api/sessions/{sid}").json()["session"]["stageIndex"] == 2

    # 暂停 / 挂断后不能再流式发言
    client.post(f"/api/sessions/{sid}/pause")
    assert client.post(f"/api/sessions/{sid}/turns/stream", json={"text": "喂"}).status_code == 400
    client.post(f"/api/sessions/{sid}/resume")
    client.post(f"/api/sessions/{sid}/hangup")
    assert client.post(f"/api/sessions/{sid}/turns/stream", json={"text": "喂"}).status_code == 400


# --------------------------------------------------------------------------- #
# 9. 限流中间件（独立小应用验证 429）
# --------------------------------------------------------------------------- #
def test_rate_limit_middleware():
    from fastapi import FastAPI

    from app.middleware import AccessLogMiddleware

    mini = FastAPI()
    mini.add_middleware(AccessLogMiddleware, limit=2, login_limit=1, window_sec=60)

    @mini.get("/api/ping")
    def ping():
        return {"ok": True}

    @mini.post("/api/auth/login")
    def fake_login():
        return {"ok": True}

    with TestClient(mini) as c:
        assert c.get("/api/ping").status_code == 200
        assert c.get("/api/ping").status_code == 200
        third = c.get("/api/ping")
        assert third.status_code == 429 and third.json()["code"] == 429
        assert "请求过于频繁" in third.json()["message"]
        assert c.post("/api/auth/login").status_code == 200
        h = c.post("/api/auth/login")
        assert h.status_code == 429
