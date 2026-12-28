# 智能陪练系统 · 后端 + 前端托管（Demo 版）

FastAPI + SQLAlchemy 2 + SQLite 单体服务，**同一进程同时提供 `/api` 接口与前端页面（`server/static`）**：
启动后访问 `http://127.0.0.1:8000/` 就是完整系统（前端已构建好并默认连接真实后端）。

## 快速开始（一键完整系统）

```bash
cd server
python -m pip install -r requirements.txt

python run.py                     # http://127.0.0.1:8000/ 即完整系统（自动建库并写入演示数据）
```

接入真实大模型（火山引擎方舟 / 豆包）：编辑 `server/.env`（已预置方舟 base_url），只需填写：

```ini
LLM_API_KEY=你的方舟 API Key
LLM_MODEL=你的推理接入点 ID 或模型名（如 ep-2025xxxx-xxxx）
```

保存后重启 `python run.py`；`curl -X POST http://127.0.0.1:8000/api/ai/test` 返回 `{"ok": true, ...}` 即生效。不填 Key 时对话/评分/润色走内置演示引擎。

> 说明：`LLM_BASE_URL` 填 `.../api/v3/responses` 或 `.../chat/completions` 也能识别，会自动归一为 `.../api/v3`；模型输出解析已做容错（`85分`、字符串形式的优缺点、节点名模糊匹配），仅当仍不合法或超时才回落演示引擎并写入 `ai_call_logs(detail)`。

Windows 也可直接双击项目根目录的 `start.bat`。

**登录（演示账号，口令统一 `123456`）**：`admin`（教学端，可切换学员端预览）、`test` / `zhangxm`（学员，分组=培训）、`lifang`（学员，分组=未分组）。除 `/health`、`/docs`、`/openapi.json`、`/api/auth/*` 与图片文件 `GET /api/files/*` 外，所有接口需携带 `Authorization: Bearer <token>`。

- 系统首页：http://127.0.0.1:8000/ （`/admin/*`、`/student/*` 深链接可直接刷新，SPA 自动回退）
- Swagger 文档：http://127.0.0.1:8000/docs
- 健康检查：http://127.0.0.1:8000/health
- 数据库文件：`server/data/education.db`（可用环境变量 `DATABASE_URL` 覆盖）
- 重置演示数据：`python -m app.seed --reset`
- 运行测试：`python -m pytest -q`（29 个用例，覆盖接口契约、完整练习闭环、关闭评价、大模型评分解析与回落、语音合成缓存与降级、知识库解析/注入、任务生命周期、报表导出、智能助手、登录鉴权、学员范围、高级设置、时长上限、合规红线、分组、图片上传、SSE 流式、限流、公开课、知识资产、SOP 画布与机器人、SOP 学员对练、数据中心）

### 前端如何更新

前端源码在 `../web`，构建产物输出到 `server/static`（已随工程提供一份最新构建）：

```bash
cd ../web
npm install
npm run build        # 输出到 ../server/static，刷新 8000 页面即可
# 或开发模式热更新：先运行 python run.py，再 npm run dev → http://127.0.0.1:5173
```

> 也可以继续用 `python -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000` 启动，效果相同。

## 环境变量

复制 `.env.example` 为 `.env` 后按需修改：

| 变量 | 默认值 | 说明 |
|---|---|---|
| `DATABASE_URL` | `sqlite:///server/data/education.db` | 数据库连接串 |
| `CORS_ORIGINS` | `*` | 允许的跨域来源，逗号分隔 |
| `LLM_API_KEY` | 空 | 留空时 AI 能力走内置演示引擎；填写后启用 OpenAI 兼容接口 |
| `LLM_BASE_URL` | `https://ark.cn-beijing.volces.com/api/v3` | 火山引擎方舟 OpenAI 兼容地址（.env 中已预置） |
| `LLM_MODEL` | 空 | 方舟推理接入点 ID（`ep-...`）或模型名 |
| `LLM_TIMEOUT` | `60` | 单次调用超时（秒）；豆包推理模型耗时较长 |
| `EVAL_DELAY_MS` | `1100` | 挂断后评价的模拟等待时间，用于演示「分析中 → 报告」 |
| `TTS_ENABLED` | `true` | 是否启用服务端语音合成（AI 回复转音频） |
| `TTS_VOICE_FEMALE` | `zh-CN-XiaoyiNeural` | 默认女声（晓伊，年轻自然）；可换 `zh-CN-XiaoxiaoNeural` 等 |
| `TTS_VOICE_MALE` | `zh-CN-YunxiNeural` | 默认男声（云希，年轻自然）；可换 `zh-CN-YunyangNeural` 等 |
| `AUTH_SECRET` | `smart-trainer-demo-secret-change-me` | 登录令牌 HMAC 签名密钥（正式部署请修改） |
| `TOKEN_TTL_HOURS` | `24` | 登录令牌有效期（小时） |
| `RATE_LIMIT_PER_MIN` | `600` | 单 IP 每分钟 `/api` 请求上限（内存滑动窗口，超限 429） |
| `LOGIN_RATE_LIMIT_PER_MIN` | `30` | 单 IP 每分钟登录尝试上限 |
| `COMPLIANCE_WORDS` | 11 个默认词 | 合规红线词库，逗号分隔（如 `保本,保收益,稳赚不赔,...`） |
| `ADMIN_USERNAME` | `admin` | 升级老库时自动赋予教学端角色的用户名 |

## 目录结构

```
server/
├─ requirements.txt
├─ run.py                 # 一键启动完整系统（uvicorn，HOST/PORT 可用环境变量覆盖）
├─ .env.example
├─ static/                # 前端构建产物（cd ../web && npm run build 生成）
├─ data/                  # education.db、uploads/（知识文档与封面）、tts_cache/（语音缓存）
├─ app/
│  ├─ main.py              # 应用工厂：CORS、异常处理、路由注册、SPA 托管、启动建表+种子
│  ├─ config.py            # 环境变量 / .env 读取
│  ├─ database.py          # engine、SessionLocal、Base、get_db
│  ├─ models.py            # 11 张表
│  ├─ schemas.py           # 请求体模型（camelCase，对齐前端）
│  ├─ serializers.py       # 模型 → 前端 JSON 结构
│  ├─ errors.py            # ApiError → {message, code}
│  ├─ seed.py              # 种子数据 + CLI（python -m app.seed）
│  ├─ routers/             # 路由层：只做参数解析与调用 service
│  └─ services/            # 领域服务层
│     ├─ script_service.py      # 剧本 CRUD / 复制 / 删除保护 / 角色绑定 / 雷达保存
│     ├─ role_service.py        # 角色库
│     ├─ task_service.py        # 任务 CRUD / 进度 / 快照固化
│     ├─ practice_service.py    # 会话状态机与对话轮次
│     ├─ evaluation_service.py  # 异步评价、幂等计数、雷达测试
│     ├─ ai_service.py          # 润色 / 生成框架 / 预览 / 实时对话回复
│     ├─ dashboard_service.py   # 教学首页 / 学员首页 / 学员任务
│     ├─ llm_client.py          # OpenAI 兼容大模型客户端（超时即降级，不抛异常）
│     ├─ prompts.py             # 提示词装配（配置即提示）
│     ├─ tts_service.py         # 语音合成（edge-tts 神经网络音色，MP3 缓存，失败可降级）
│     ├─ document_service.py    # 知识库文档：上传解析（txt/csv/xlsx/docx/pdf）、列表、摘要注入
│     ├─ report_export.py       # 任务报表 Excel 导出
│     └─ demo_engine.py         # 未配置大模型时的确定性演示引擎
└─ tests/                  # pytest：接口契约 + 完整业务流程
```

## 数据模型（20 张表）

| 表 | 作用 | 要点 |
|---|---|---|
| `users` | 用户 / 组织机构 | 任务范围选择用（`/api/users/scope`） |
| `roles` | 客户画像角色 | 预置赵女士 / 刘先生，可新建 |
| `scripts` | 剧本 | 场景、会话框架、能力雷达等嵌套配置以 JSON 存储 |
| `script_roles` | 剧本 ↔ 角色 | 保留绑定顺序 |
| `tasks` | 任务 | 创建时固化 `script_snapshot`（剧本快照） |
| `learner_progress` | 学员进度 | 仅存 `completed_times`，达标状态 = 次数 ≥ 要求次数，实时推导 |
| `practice_sessions` | 练习会话 | 状态 `live / paused / evaluating / reported`；`context` 保存会话快照 |
| `dialog_turns` | 对话轮次 | 逐句存储，含 `interrupted` 打断标记 |
| `evaluations` | 评价报告 | 整份报告 JSON 固化，`session_id` 唯一 |
| `session_feedbacks` | 学员反馈 | 评分 + 评语 |
| `ai_call_logs` | AI 调用日志 | 场景、供应商（llm/demo）、耗时、是否降级，便于后续观测成本 |
| `knowledge_documents` | 知识库文档 | 上传文件解析出的纯文本与解析状态，供提示词摘录注入 |
| `groups` | 分组字典 | 剧本 / 任务分组名称（`未分组` 为内置） |
| `compliance_logs` | 合规命中留痕 | 来源（student/ai）、动作（blocked/flagged）、命中词、原文片段、会话 id |
| `audit_logs` | 操作审计 | 操作人、动作、对象、详情、时间 |
| `courses` | 公开课 | 标题、分类、类型、格式、课时数、参与学员、状态（草稿/已发布/已下架）、大纲、学习人数 |
| `course_learners` | 公开课学习记录 | `(course_id, user_id)` 唯一，按学员去重统计学习人数 |
| `knowledge_assets` | 知识资产 | `kind = material / question / case`，标题、分类、内容、选项、答案、格式、标签 |
| `sop_scripts` | SOP 剧本 | 节点数组（对练/跳转、提示词、标准话术、关键要点、分值、尝试次数、分支、下一节点）与通关分配置 |
| `sop_sessions` | SOP 对练会话 | 当前节点、累计得分、步骤日志（命中/缺失要点、相似度、得分增量、语速、纠错建议）、完成时间 |

## 接口清单

| 分组 | 方法与路径 | 说明 |
|---|---|---|
| 公共 | `GET /health`、`GET /api/users/scope`、`POST /api/ai/test` | 健康检查（公开）、范围用户（教师）、大模型连通性自测（教师） |
| 登录 | `POST /api/auth/login`、`GET /api/auth/me`、`GET /api/auth/demo-accounts` | 账号口令登录（PBKDF2 + HMAC 令牌）、当前用户、登录页演示账号列表 |
| 分组 | `GET/POST/PUT/DELETE /api/groups`、`POST /api/scripts/batch-group`、`POST /api/tasks/batch-group` | 剧本/任务分组新建、重命名、删除、批量移动 |
| 合规审计 | `GET /api/compliance/words`、`GET /api/compliance/logs`、`GET /api/audit/logs` | 红线词库、命中记录、操作审计日志（教师） |
| 图片上传 | `POST /api/uploads/image`、`GET /api/files/{name}` | 封面上传/头像上传（教师，≤5MB，类型与魔数校验）、公开读取 |
| 公开课 | `GET/POST /api/courses`、`GET/PUT/DELETE /api/courses/{id}`、`POST /api/courses/{id}/publish`、`GET /api/student/courses`、`POST /api/student/courses/{id}/study` | 课程管理 CRUD、发布/下架、学员已发布课程列表与学习去重统计（教师 / 登录学员） |
| 知识资产 | `GET/POST /api/assets`、`DELETE /api/assets/{id}`、`GET /api/student/cases` | 素材库/试题库/案例库（教师）、学员只读案例 |
| SOP 陪练 | `GET/POST /api/sop-scripts`、`GET/PUT/DELETE /api/sop-scripts/{id}`、`POST /api/sop-scripts/{id}/test`、`GET /api/sop`、`GET/POST /api/sop/sessions...`、`POST /api/sop/{id}/sessions`、`POST /api/sop/sessions/{id}/answer｜finish` | 剧本画布 CRUD、测试机器人、启用剧本列表、开始/作答/结束/记录（教师 / 学员，含归属校验与红线拦截） |
| 数据中心 | `GET /api/analytics/overview`、`GET /api/analytics/students/{user_id}` | 任务/剧本/学员/分组/对练记录/SOP 统计，学员能力雷达与成长趋势（教师） |
| 知识库 | `GET /api/documents`、`GET/DELETE /api/documents/{id}` | 文档列表/搜索、详情（含全文）、删除并解除剧本引用 |
| 智能助手 | `POST /api/assistant/chat` | 悬浮球问答（带历史上下文，调用大模型；未配置时兜底文案） |
| 首页 | `GET /api/dashboard`、`GET /api/student/home` | 教学首页看板、学员首页 |
| 角色 | `GET /api/roles`、`POST /api/roles` | 角色列表 / 新建 |
| 剧本 | `GET/POST /api/scripts`、`PUT/DELETE /api/scripts/{id}`、`POST /api/scripts/{id}/copy` | 列表搜索、新建、整体保存、删除保护、复制 |
| 剧本 AI | `POST /api/scripts/ai/polish`、`POST /api/scripts/{id}/ai/framework`、`POST /api/scripts/{id}/upload`（multipart）、`POST /api/scripts/{id}/preview` | 润色/撰写、生成会话框架、上传解析知识文档（txt/md/csv/xlsx/docx/pdf）、预览调试（均引用文档摘录） |
| 能力雷达 | `PUT /api/scripts/{id}/rubric`、`POST /api/scripts/{id}/rubric/test` | 保存雷达配置、雷达测试打分 |
| 任务 | `GET/POST /api/tasks`、`GET/PUT/DELETE /api/tasks/{id}`、`POST /api/tasks/{id}/copy`、`GET /api/tasks/{id}/report`、`GET /api/tasks/{id}/report/export` | 列表、新建（固化快照）、详情、更新（含开始/暂停/结束状态）、删除、复制、真实报表统计、导出 Excel |
| 学员 | `GET /api/student/home`、`GET /api/student/tasks`、`GET /api/student/tasks/{id}`、`POST /api/student/tasks/{id}/sessions`、`GET /api/student/reports` | 学员首页、任务列表（按 scopeUsers 过滤）、准备页数据、开始练习（即「继续拨打」）、本人历史报告列表 |
| 会话 | `GET /api/sessions/{id}`、`POST /api/sessions/{id}/turns`、`POST /api/sessions/{id}/turns/stream` | 会话详情（校验归属）、发送话术获得 AI 回复、SSE 流式回复（`delta` / `done` / `error`） |
| 会话控制 | `POST /api/sessions/{id}/pause｜resume｜interrupt｜hangup` | 状态机操作；挂断触发后台评价 |
| 评价 | `GET /api/sessions/{id}/evaluation`、`POST /api/sessions/{id}/feedback` | 轮询报告（`analyzing` / `done`）、学员反馈 |
| 语音合成 | `POST /api/tts/synthesize`、`GET /api/tts/voices` | AI 回复转 MP3 音频（神经网络音色，按性别匹配，结果缓存）、可选音色列表 |

统一错误格式：非 2xx 返回 `{"message": "中文提示", "code": 4xx}`；参数校验失败返回 422 及同样结构。
成功响应直接返回业务 JSON（与前端 mock 完全一致，无外层信封）。

## 关键设计

1. **单进程托管完整系统**：`create_app()` 在所有 API 路由之后注册 SPA 回退路由 — `/assets/*` 直接返回带长缓存的静态文件，`/admin/*`、`/student/*` 等前端路由回退到 `static/index.html`；未知 `/api/*` 仍返回 JSON 404（`{message, code}`）。页面与接口同源，无需 CORS 与额外 Web 服务。
2. **分层与依赖方向**：`router → service → model / serializer`；跨领域只调用对方的 service 函数，不绕 HTTP，后续拆微服务时替换为 HTTP 客户端即可。
2. **任务快照**：`POST /api/tasks` 与更换剧本时固化 `script_snapshot`；之后编辑剧本不影响已创建任务的准备页、对练与报告（由 `test_task_snapshot_isolated_from_script_edit` 覆盖）。
3. **会话状态机**：`live ↔ paused`，`live/paused → evaluating → reported`；非 `live` 状态发言返回 400；暂停/继续通过 `elapsed_before_pause` 累计有效练习时长。
4. **异步评价 + 幂等**：挂断后 `BackgroundTasks` 延迟约 `EVAL_DELAY_MS` 生成报告；期间轮询返回 `analyzing`，超时未完成时轮询接口会同步补算。`evaluations.session_id` 唯一约束 + 先查后写，保证同一会话只计一次练习次数、只出一份报告。
5. **评价与达标分离**：报告中的 `passResult` 表示本次得分是否达到通关分；`requirementStatus` 表示练习次数是否达到要求次数，两者独立计算，与演示视频一致（43 分未通过但要求已通过）。
6. **AI 可插拔**：`ai_service` 与 `evaluation_service` 先尝试大模型（`llm_client`，OpenAI 兼容协议，已适配火山引擎方舟：base_url `https://ark.cn-beijing.volces.com/api/v3`、模型可填推理接入点 ID、`response_format` 不支持时自动去掉重试），超时/异常/JSON 不合法时静默回落到 `demo_engine`，并写入 `ai_call_logs`；**实时对话、预览、润色、框架生成、能力雷达测试、挂断评价**均已接入大模型通道，回落分数与演示视频一致（43 / 72 分）。
7. **任务开关生效**：`nodeHint`（对练页节点/阶段条）、`speechHint`（话术建议卡）、`allowEvaluation`（关闭时挂断直接结束：`status=ended`，仍累计次数与练过人次，不生成报告）。
8. **统计口径**：看板与学员首页指标实时计算；`practice_sessions.user_id` 记录学员（演示版默认 4 号学员 `test`，登录接入后替换），学生排行按 `user_id` 聚合平均分；`practiced_count` 随每次完成练习（评价完成或关闭评价结束）+1。
9. **删除保护**：被「进行中」任务引用的剧本不可删除；已删除任务的历史会话仍可通过会话快照查询。
10. **语音播报**：`tts_service` 用 edge-tts 神经网络音色把 AI 回复合成为 MP3（女声晓伊 / 男声云希，按角色性别匹配），结果按「音色+文本」哈希缓存到 `data/tts_cache`；未启用、超时或失败返回 503，由前端回落到浏览器 Web Speech（同上按性别挑自然音色）。
11. **知识库与提示词注入**：文档上传后用 openpyxl / python-docx / pypdf 抽取纯文本入库（`knowledge_documents`），剧本的 `knowledgeFile` 记录 `docId`；实时对练、预览调试、生成框架时按用户问题做关键词定位，摘录约 1200 字注入 system 提示词（非向量检索）。
12. **任务生命周期**：通过 `PUT /api/tasks/{id}` 的 `status` 控制 进行中 / 已暂停 / 已结束；学员端列表与首页只展示「进行中」任务，非进行中任务开始练习返回 400。
13. **任务报表**：实时聚合 `evaluations` 与 `practice_sessions`（平均/最高/最低分、通关率、得分分布、最近记录），`report_export` 用 openpyxl 生成「任务概览 + 练习记录」两张表的 xlsx 下载流。
14. **轻量登录与权限**：`security.py` 提供 PBKDF2 口令哈希与 HMAC 签名令牌；`deps.py` 提供 `get_current_user`（401）、`require_teacher`（403）、`require_session_access`（学员仅能访问自己的会话）。演示账号建在 seed（`admin`=teacher，其余学员，默认口令 123456）；老库启动时 `_backfill_users` 自动补口令哈希与管理员角色。
15. **学员范围**：`task_visible_to` 规则——教学端可见全部；学员需命中 `scopeUsers` 中的本人 id，或命中「机构」条目且该机构名等于学员 `group_name`（未分组/培训）；范围为空视为全员可见。学员端列表/首页/准备页/开始练习以及报告列表全部按此过滤。
16. **SSE 流式**：`turns/stream` 先做归属/状态/红线校验（失败返回普通 JSON 4xx），通过后 `StreamingResponse` 逐段推送 `delta`；`llm_client.stream_chat` 读取 OpenAI 兼容 SSE；模型不可用时回落演示引擎并整段作为一次 delta 推送；`complete_stream` 落库回复、推进阶段并写 AI 调用日志。
17. **合规红线**：`compliance_service.scan` 按 `COMPLIANCE_WORDS` 子串匹配（忽略大小写）；学员输入命中写 `blocked` 并 400 拦截；AI 输出命中写 `flagged` 不打断对话；`/api/compliance/*` 与审计日志仅教师可见。
18. **高级设置**：`scripts.advanced` JSON（`followupStrategy` / `roleMemory` / `maxDurationMin`）随剧本快照进入会话上下文；`prompts.build_live_system` 注入追问策略与角色记忆块；关闭角色记忆时只带最近 4 轮历史；`apply_timeout_if_needed` 在查询会话/发言时兜底判定超时并自动进入评价（或直接结束），正常路径由前端倒计时到点主动挂断。
19. **图片上传与访问**：`uploads.py` 仅接受 png/jpg/jpeg/webp/gif（≤5MB + 魔数校验），存 `data/uploads/images/img_<uuid>.<ext>`；`GET /api/files/{name}` 白名单文件名 + 解析后父目录校验，防路径穿越。
20. **访问日志与限流**：纯 ASGI 中间件 `AccessLogMiddleware`（不缓冲流式响应）按 IP 滑动窗口限流（登录单独阈值，超限 429 JSON），并写访问日志 `data/logs/access.log`（时间、方法、路径、状态、耗时、IP）。
21. **公开课与学习去重**：`course_service` 管理课程状态机（草稿 → 已发布 → 已下架）；学员学习写入 `course_learners`（唯一约束按 course+user 去重）并累加 `learners`；学员端仅返回已发布课程。
22. **SOP 评分引擎**：`sop_service.evaluate_node` 按「关键要点命中比例」计分（≥50% 通过），`difflib` 计算与标准话术相似度用于纠错建议；`_node_after` 按「节点分支关键词 → nextId → 列表顺序」路由并自动穿过跳转节点；同一节点多次作答取最高分（只补差额），达到最多尝试次数自动推进下一步；`sop_sessions.step_logs` 保存完整作答日志供回看。
23. **数据中心聚合**：`analytics_service` 以 `practice_sessions / evaluations / users / tasks / scripts / sop_sessions` 实时聚合任务、剧本、学员、分组 PK、对练记录、SOP 统计；学员画像按历史评价的 `payload.radar` 求均值并生成分数趋势；无独立中间表（小数据量演示足够，大数据量建议定时汇总表）。

## 与完整版架构的差距（后续迭代）

- 生产级多租户、完整 RBAC 权限矩阵、SSO / 组织同步（当前为轻量账号 + teacher/student 两种角色 + 简单范围校验；令牌密钥默认值正式部署需更换）
- 向量语义检索（当前知识注入为关键词定位 + 文本摘录，未接入 embedding / 向量库）
- 实时语音通话链路：RTC 双向语音流、服务端 ASR、VAD 自动打断（当前已具备：浏览器语音识别 + 服务端神经网络 TTS 播报 + 点气泡手动打断；尚无真流式双向通话）
- 智能运营、数据中心、配置中心（前端仍为占位页）；知识库已完成文档解析基础版（不支持向量检索、文档版本管理）
- 完整 RBAC 权限矩阵、向量语义检索、真实 RTC 双向语音（当前为浏览器识别 + 服务端 TTS + 手动打断）
