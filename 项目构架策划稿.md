# 小哆陪练 · 项目构架策划稿（待批准）

> 目标：在 `/home/ubuntu/data/education` 下从零重建一套干净、可维护、与 Figma 设计稿 1:1 对齐的「小哆陪练」系统。
> 本文档覆盖项目全部页面、功能、数据、接口、设计规范、开发流程与验收标准。**经你确认批准后，再按页面逐一制作、逐页验收。**

---

## 一、项目总览

| 项目 | 说明 |
| --- | --- |
| 项目名称 | 小哆陪练（AI 实战陪练平台） |
| 新项目根目录 | `/home/ubuntu/data/education` |
| Figma 设计稿目录 | `/home/ubuntu/data/education/UI`（已放齐 46 张页面/弹层样图 + 3 张切图素材） |
| 目标终端 | PC 端为主（1440 基准），兼容 1280 ~ 1920 及平板 |
| 角色 | 教学管理员 / 培训师（教学端）、学员（学员端） |
| 核心业务 | 知识库沉淀 → 剧本配置 → 会话任务下发 → 学员实时语音/文字对练 → 自动评分与报告 → 合规审计与数据中心 |

### 1.1 与旧项目的关系
- 旧项目 `/home/ubuntu/data/Education` 保持不动，仅作为业务逻辑、接口和数据的参考。
- 新项目独立目录、独立依赖、独立数据库，**不复制旧前端代码**。
- 复用原则：参考旧项目已验证的后端业务逻辑（语音转写、TTS、LLM 流式、评分、合规），但每个模块都要重新审核与测试后才能合入。

### 1.2 技术选型

**前端**
- Vue 3 + TypeScript + Vite
- Vue Router（history 路由 + 登录/角色守卫）
- Pinia（登录态、全局配置、通知）
- 自定义设计令牌 CSS（不引入重型 UI 框架，保证 Figma 1:1）
- 图表：轻量 SVG 雷达图 / 柱状图 / 环形图自研或 ECharts（按图定制）
- 流式对话：SSE（fetch ReadableStream）
- 语音：MediaRecorder 录音 → 后端 ASR；TTS 播放；失败自动降级文字输入

**后端**
- FastAPI + SQLAlchemy 2 + Pydantic
- 数据库：SQLite（演示/单机部署默认），保留切换 MySQL 能力
- 认证：账号密码 + 签名 Token（PBKDF2 密码哈希）
- AI：火山方舟 LLM（流式）、语音识别 ASR、语音合成 TTS
- 文件：文档解析（txt/md/csv/xlsx/docx/pdf）

**部署**
- Nginx 反向代理：HTTP 23791、HTTPS 23793（自签证书）
- 后端 Uvicorn 0.0.0.0:8100
- 前端 `npm run build` 产物由后端/nginx 统一托管
- 语音输入说明：浏览器限制非 localhost 的 HTTP 页面不能使用麦克风，系统在 HTTP 页面给出提示并自动升级到 HTTPS 地址（或本机 localhost 直接可用）

**目录结构（新项目）**
```
/home/ubuntu/data/education
├── UI/                      # 46 张 Figma 样图 + 切图素材（已完成）
├── 项目构架策划稿.md         # 本文档
├── docs/                    # 接口文档、数据字典、验收记录
│   ├── page-specs/          # 每页对照 Figma 的实现规格与截图验收
│   └── api/                 # OpenAPI 导出与字段说明
├── web/                     # 前端
│   ├── src/
│   │   ├── api/             # 请求封装、SSE、类型
│   │   ├── components/      # 通用组件（Modal/AppShell/UserAvatar/Pagination…）
│   │   ├── layouts/         # AdminLayout / StudentLayout / FocusLayout
│   │   ├── styles/          # tokens.css / base.css / components.css
│   │   ├── views/
│   │   │   ├── auth/        # L1 L2
│   │   │   ├── admin/       # A1 ~ A17
│   │   │   └── student/     # S1 ~ S6
│   │   ├── stores/          # auth / config / notice
│   │   ├── composables/     # useSpeechInput / useConfirm / usePagination…
│   │   └── router/
│   └── public/
├── server/                  # 后端
│   ├── app/
│   │   ├── routers/         # auth/users/org/roles/kb/scripts/tasks/compliance/ops/data/student/sessions/asr/tts
│   │   ├── services/        # 业务逻辑层（可单测）
│   │   ├── models.py        # SQLAlchemy 模型
│   │   ├── schemas.py       # Pydantic 请求/响应
│   │   ├── security.py      # 密码、Token
│   │   ├── db.py            # 连接、迁移、种子
│   │   └── main.py
│   ├── tests/               # pytest 单元/接口测试
│   └── data/                # 数据库、上传文件
└── scripts/                 # 构建、启动、校验脚本
```

---

## 二、Figma 页面与功能全量清单（46 张样图 100% 覆盖）

### 2.1 登录（2 页）

| 编号 | 样图 | 路由 | 功能与字段 |
| --- | --- | --- | --- |
| L1 | L1_登录页（教学端）.png | `/login`（默认教学端） | 品牌背景图、小哆智能 logo、slogan「把每一次对练，练成真本事。」、登录卡片：教学端/学员端切换（深色激活态）、欢迎语、管理员账号、密码（显隐切换）、记住我、忘记密码、进入教学端按钮、演示账号快捷填入 |
| L2 | L2_登录页（学员端）.png | `/login?portal=student` | 学员端样式：学员工号/手机号、学员端说明、进入学员端按钮 |

**登录规则（重点修复）**
- 教学端只允许 `admin / teacher` 角色登录；学员端只允许 `student` 角色登录。
- 角色不匹配时后端拒绝并返回明确提示，前端停留在登录页并高亮错误。
- 停用账号禁止登录；记住我仅本地保存账号名。
- 演示账号：以 Figma 样张为准（admin、test、周天、林可、陈小满、张一鸣；统一初始口令 123456，可在配置中心修改/重置）。

### 2.2 教学端（17 页）

| 编号 | 样图 | 路由 | 核心功能 |
| --- | --- | --- | --- |
| A1 | A1_教学首页.png | `/admin/home` | 问候语与今日概况、4 项指标卡（总用户数/活跃用户数/学习总时长/培训场次，首卡深色）、任务看板（本周/本月切换、4 条任务、人数/时间/去编辑）、资源总览环形图、任务总览四状态统计、常用功能（可自定义显隐）、机构&部门排行（最高得分/最多练习）、合规速览（红线词/学员拦截/输出标记数量 + 入口） |
| A2 | A2_知识库.png | `/admin/kb/docs` | 文档知识库：全部/已解析/解析中胶囊筛选、搜索、刷新、上传文档弹层（M5）、文档表格（文件类型块、文件名、大小时间、关联剧本、解析状态与字数、查看/删除）、底部资料说明与合规提示卡片 |
| A3 | A3_剧本库.png | `/admin/scripts` | 大模型陪练页签（剧本库/会话任务）、左分组栏（全部/各分组/新建分组 M19）、2 列剧本卡片（封面字块、名称、场景摘要、标签、启用状态、剧本 ID/关联任务/更新时间、配置剧本→、编辑/复制/删除）、新建剧本 M1 |
| A4 | A4_剧本配置_场景设置.png | `/admin/scripts/:id/edit?tab=scene` | 剧本配置页：面包屑返回剧本库、标题+启用中/分类标签+副标题、取消/重置预览/保存；左「剧本配置」五页签卡片；右「预览调试」；场景页字段：智能体、剧本名称、引用知识库资料（上传/移除/添加资料）、会话场景配置（帮我润色/帮我写）、字数与格式建议、内容标签（选择弹层） |
| A5 | A5_剧本配置_角色设置.png | `...?tab=role` | 已绑定角色卡片（头像、姓名、性别/年龄/职业、标签、联系人/头像/编辑/删除）、角色库（M11）、新建角色（M21）、预览调试角色切换 |
| A6 | A6_剧本配置_会话框架.png | `...?tab=frame` | 框架主题、会话节点列表（标题、框架描述、详细说明、增删排序、节点设置）、导入知识库资料、AI 重新生成会话框架 |
| A7 | A7_剧本配置_能力雷达.png | `...?tab=rubric` | 能力雷达模板选择、维度与权重展示、编辑能力雷达入口、调整能力权重 M20 |
| A8 | A8_剧本配置_高级设置.png | `...?tab=advanced` | 追问策略、角色记忆开关、会话时长上限、其他高级项，保存立即生效提示 |
| A9 | A9_会话任务.png | `/admin/tasks` | 页签（剧本库/会话任务）、状态筛选（全部/进行中/已结束）、搜索、任务表格（任务名称、对练模式、关联剧本、练习/通关、学员数、状态、截止时间、编辑/报表/暂停/结束等）、报表分析弹层 M12、新建任务入口 |
| A10 | A10_编辑会话任务.png | `/admin/tasks/:id/edit` | 任务表单：对练模式、任务名称、会话剧本、任务分组、任务封面（M2）、业务背景、练习次数/通关分/结束时间、学员范围（M3 选择学员）、学员评价开关、保存/取消 |
| A11 | A11_新建会话任务.png | `/admin/tasks/new` | 同 A10，空表单初始化默认值与校验 |
| A12 | A12_合规与审计.png | `/admin/compliance` | 红线词库概览（配置红线词库 M6）、命中记录筛选与表格（时间、来源、命中词、处理结果）、合规命中详情弹层 M17 |
| A13 | A13_智能运营.png | `/admin/ops` | 能力雷达模板管理 / 运营推送管理；新建雷达模板、新建学习推送 M18（推送对象、内容、时间）、推送记录 |
| A14 | A14_数据中心.png | `/admin/data` | 数据总览指标、任务统计表格与筛选、学员排行、学员画像弹层 M4（能力雷达、历史成绩、薄弱项） |
| A15 | A15_配置中心_组织与成员.png | `/admin/config`（组织与成员） | 组织架构树（全部成员/事业部/团队/新建部门）、成员表格（姓名头像、角色、部门、脱敏手机号、状态「启用」、编辑/停用）、新建/编辑成员、重置密码、启停用 |
| A16 | A16_配置中心_角色与权限.png | `/admin/config?tab=roles` | 教学管理员/培训师/学员 3 张权限卡片（人数、说明、权限标签、编辑权限弹层，权限可勾选保存） |
| A17 | A17_配置中心_评分规则.png | `/admin/config?tab=scoring` | 默认通关分 stepper、默认练习次数 stepper、单次会话时长上限下拉、挂断后自动评分开关、合规命中自动拦截开关、分值算法说明卡；修改自动保存 |

### 2.3 学员端（6 页）

| 编号 | 样图 | 路由 | 核心功能 |
| --- | --- | --- | --- |
| S1 | S1_学员首页.png | `/student/home` | 深色英雄区（继续对练/查看练习记录）、本周进度卡、大模型陪练任务列表（进度条、开始对练）、学生排行（任务筛选）、常用功能（练习记录/培训信息） |
| S2 | S2_大模型陪练（任务列表）.png | `/student/tasks` | 全部/进行中/已完成页签计数、搜索、任务卡片（彩色封面、名称、描述、模式、人数、我的进度 N/N 次、开始对练） |
| S3 | S3_练习记录.png | `/student/reports` | 报告列表（任务首字块、任务名、客户、时间、用时、实时语音标签、练习要求、得分、通过/未通过、进入报告） |
| S4 | S4_对练准备页.png | `/student/tasks/:id` | 顶部栏（返回、任务名、实时语音·准备、开始/休息/培训/成绩）、客户画像卡（头像环、姓名、标签、描述、说明）、本次名单三指标卡（名单完成率/还需拨打/已练习次数）、开始对练按钮、提示与标签、准备清单、要求侧栏（练习次数、通关分、当前最高分、结束时间、培训信息、上次报告） |
| S5 | S5_对练进行页.png | `/student/practice/:sessionId` | 深色三栏：客户画像、对话区（节点进度条、AI/学员气泡、流式回复、语音播报、话术建议、合规提示）、输入区（麦克风录音转文字、文字发送、Enter 发送提示）、挂断/暂停、要求侧栏（次数、时长倒计时、培训信息）；M14 休息、M15 确认挂断、M16 生成评分遮罩 |
| S6 | S6_练习报告.png | `/student/report/:sessionId` | 报告页：总分与结论、分项得分与五维进度条、能力雷达、逐句点评、合规提醒、下一步建议、返回记录/再做一次 |

### 2.4 弹层 / 状态（21 张）

| 编号 | 样图 | 所属页面 | 说明 |
| --- | --- | --- | --- |
| M1 | M1_新建剧本.png | A3 | 剧本名称、分组、智能体/分类等创建表单 |
| M2 | M2_更换任务封面.png | A10/A11 | 封面模板选择/上传 |
| M3 | M3_选择学员.png | A10/A11 | 按机构/分组勾选学员 |
| M4 | M4_学员画像.png | A14 | 学员画像详情（雷达、成绩、薄弱项） |
| M5 | M5_上传文档.png | A2 | 上传文档并关联剧本、解析状态 |
| M6 | M6_配置红线词库.png | A12 | 红线词增删改与保存 |
| M7 | M7_全局搜索.png | 全局 | 顶栏搜索页面与功能 |
| M8 | M8_通知中心.png | 全局 | 通知列表、已读 |
| M9 | M9_帮助与快捷键.png | 全局 | 使用说明、快捷键 |
| M10 | M10_账号.png | 全局 | 账号信息、个人资料、修改密码、帮助、退出登录 |
| M11 | M11_角色库.png | A5 | 跨剧本复用角色卡 2 列网格、已选状态、引用所选角色 |
| M12 | M12_任务数据.png | A9 | 任务练习数据报表、得分分布、导出 |
| M13 | M13_培训信息.png | S4/S5 | 评分维度、通关规则、角色/要求说明 |
| M14 | M14_休息一下.png | S4/S5 | 暂停休息弹层：继续对练 / 结束本次并评分 |
| M15 | M15_确认挂断.png | S5 | 挂断二次确认 |
| M16 | M16_正在生成评分报告.png | S5 | 评价生成中状态与进度提示 |
| M17 | M17_合规命中详情.png | A12 | 命中上下文、处理结果、来源会话 |
| M18 | M18_新建学习推送.png | A13 | 推送标题、对象、内容、时间 |
| M19 | M19_新建分组.png | A3/A9 | 新建剧本/任务分组 |
| M20 | M20_调整能力权重.png | A7 | 五维能力权重调整，合计 100% |
| M21 | M21_新建角色.png | A5 | 角色姓名、性别、年龄、职业、标签、头像、描述、声音 |

### 2.5 封存（不在 Figma 中、不展示入口）
旧项目中的「学习中心 / SOP 考试 / 案例学习」「知识库素材/试题/公开课/案例」「配置中心基础配置/合规页签」等不进入新前端导航；如需保留接口，仅作为内部能力，不在页面暴露。

---

## 三、核心业务流程与逻辑设计

### 3.1 登录与账号
1. 输入账号密码 → 前端携带所选端 `portal=teacher|student`。
2. 后端验证账号存在、密码正确、账号启用、角色与 portal 匹配。
3. 通过后签发 token；教学端角色进入 `/admin/home`，学员进入 `/student/home`。
4. 账号管理 A15：新建成员默认密码 123456、可改密码/停用启用/重置密码/删除（逻辑删除）；不能停用/删除自己；组织架构由成员部门实时汇总 + 可新建部门/团队。
5. 权限 A16：角色权限配置保存后用于前端菜单与路由守卫（管理员固定全量权限，培训师可配，学员固定学员端）。

### 3.2 知识库
- 上传文档（≤15MB，txt/md/csv/xlsx/docx/pdf）→ 解析纯文本、字数、状态（解析中/已完成/解析失败）→ 绑定剧本。
- 剧本场景设置可引用知识库文档；预览调试与实时对练时检索相关资料注入提示词。
- 解析失败可重试；删除文档后解除剧本引用。

### 3.3 剧本配置
- 五个页签独立成页（仅显示当前页签内容），左导航可切换；右上保存/取消/重置预览；有未保存修改离开需确认。
- 保存统一提交整份剧本草稿（场景、角色绑定、会话框架、能力雷达、高级设置），后端校验必填项并返回最新剧本。
- 角色库跨剧本复用，引用关系存 `script_roles`；删除已绑定角色需二次确认。
- 会话框架节点支持增删改、排序、节点设置（是否提示节点进展等）；支持 AI 生成/重新生成，失败保留旧内容。
- 能力雷达五维权重必须合计 100%，单维 0~100；评分总分 100 分按权重折算。
- 高级设置：追问策略、角色记忆、会话时长上限（0=不限），保存生效。

### 3.4 会话任务
- 任务关联剧本、分组、封面、业务背景、模式、练习次数、通关分、截止时间、学员范围。
- 状态流转：未开始 → 进行中（发布）→ 已暂停 / 已结束；结束/暂停后学员端不可开始新会话，进行中的会话按规则结束。
- 学员范围支持全部学员或按机构/分组/具体学员勾选。
- 校验：练习次数 ≥1，通关分 0~100，截止时间不得早于当前（新建时）。

### 3.5 学员对练主链路（重点）
1. **准备页**：加载任务与角色列表、名单完成率 = 已练习角色数 / 可练习角色数、还需拨打 = 未练习角色数、已练习次数；开始对练创建会话；休息弹层 M14；培训信息 M13；成绩跳转练习记录。
2. **对练页**：
   - 会话状态：live / paused / ended；计时器仅 live 累加（暂停时长不计入）；到达时长上限自动挂断并进入评价。
   - 对话消息：每次发送先本地插入学员消息 + AI 占位；后端持久化 `seq` 顺序的自增 turn；流式返回增量文本；结束后用服务端 turns 做**合并而不是覆盖**，按 id 去重并保留本地未回传的真实消息，彻底修复“第二条 AI 回复消失”问题。
   - 对话顺序固定为：AI 开场 → 学员 → AI → 学员 …，节点推进由服务端 `stageIndex` 驱动；节点进度条同步。
   - 话术建议：当前节点建议话术，可点击发送/收起；发送后自动收起，下一节点恢复。
   - 合规拦截：学员输入命中红线词时拒绝发送、输入框保留原话术并展示合规提示；AI 输出命中时记录审计日志并标记。
   - 语音输入：MediaRecorder 采集 → 静音自动结束（约 1.4s）或手动停止 → 上传后端 ASR → 识别文本自动填入并发送；浏览器不支持或权限拒绝时自动降级文字输入并提示。
   - HTTP/HTTPS：非安全上下文（手机/局域网 http）点击麦克风时给出明确提示并跳转/新窗口打开 HTTPS（23793）地址启用；localhost 直接可用。
   - 休息：点击休息立即暂停计时并弹出 M14；「继续对练」恢复计时与输入；「结束本次并评分」直接挂断。
   - 挂断：点击挂断弹 M15 确认；确认后进入评价遮罩 M16，后端生成评分报告；完成后跳转 S6。
3. **报告页**：展示总分、通过结论、五维得分（雷达+条形）、逐句点评、合规提醒、下一步建议；可返回练习记录或再做一次。
4. **次数/状态口径**：完成一次有效对练（挂断并生成报告）累计 1 次练习次数；达到 requiredTimes 后 requirementStatus=已通过，仍可继续练习并累计最高分。

### 3.6 合规与审计
- 红线词库可配置（保存生效，至少 1 条）；每次命中的方向、词、上下文、时间、会话、学员全部入库。
- A12 支持按来源/处理结果/关键词筛选，展示命中详情 M17。

### 3.7 智能运营
- 雷达模板管理：创建/查看模板及其维度权重；模板可用于剧本能力雷达。
- 学习推送：填写标题、推送对象、内容/关联任务、推送时间；保存后进入推送列表（演示环境为本地记录状态）；推送记录支持查看。

### 3.8 数据中心
- 指标：用户数、活跃、学习时长、任务数、完成率、平均分、排行；
- 任务统计表格可按任务查看练过人数/平均分/通关率；
- 学员画像 M4：五维雷达、历史报告、薄弱项建议。

### 3.9 评分规则
- 默认通关分、默认练习次数、会话时长上限用作新建任务默认值；任务内可覆盖。
- 全局开关：挂断后自动评分、合规命中自动拦截，写入配置表并即时生效。

---

## 四、数据模型设计（核心表）

| 表 | 关键字段 |
| --- | --- |
| users | id, name, username(唯一), password_hash, role(admin/teacher/student), phone, department, group_name, is_active, joined_at |
| departments | id, name, parent_id（或用配置存组织树；成员 department 字段存「事业部 / 团队」路径） |
| role_profiles | id, name, gender, age, group(职业), avatar(色系/标识), voice, desc, tags(JSON), custom_fields(JSON), builtin |
| scripts | id, name, group_name, agent_type/category/key, scene(JSON), knowledge_file(JSON), script_tags(JSON), customer_tags(JSON), framework(JSON), rubric(JSON), advanced(JSON), role_ids(JSON), creator, created_at, updated_at |
| knowledge_documents | id, filename, ext, size, chars, status, content, script_id, keywords, created_at |
| tasks | id, name, desc, mode, script_id, group_name, cover, required_times, pass_score, end_time, status, scope(JSON), evaluate_enabled, created_at, updated_at |
| sessions | id, task_id, user_id, role_id, status(live/paused/ended), stage_index, started_at, paused_at, paused_seconds, ended_at, elapsed_seconds |
| session_turns | id, session_id, seq(唯一递增), speaker(ai/student), text, stage_index, audio_url, interrupted, created_at |
| evaluations | id, session_id, task_id, user_id, role_id, total_score, pass_result, dim_scores(JSON), comments(JSON), compliance(JSON), suggestions(JSON), created_at |
| compliance_words | id, word, category, enabled |
| compliance_logs | id, session_id, user_id, source(student/ai), word, context, action(blocked/flagged), created_at |
| radar_templates | id, name, dims(JSON), builtin |
| scoring_rules | 存 app_settings：pass_score, required_times, max_duration_min, auto_evaluate, auto_block |
| role_permissions | 存 app_settings：各角色可访问功能列表 |
| push_campaigns | id, title, target, content, task_id, push_time, status, created_at |
| audit_logs | id, user_id, action, target, detail, created_at |
| app_settings | key(PK), value(JSON) |

---

## 五、API 规划（按模块）

- **认证**：`POST /api/auth/login`（含 portal 校验）、`GET /api/auth/me`、`GET /api/auth/demo-accounts`、`PUT /api/auth/profile`、`POST /api/auth/password`
- **账号与组织**：`GET/POST /api/users`、`PUT/DELETE /api/users/{id}`、`POST /api/users/{id}/toggle`、`POST /api/users/{id}/reset-password`、`GET/POST /api/config/departments`
- **配置**：`GET/PUT /api/config/scoring`、`GET/PUT /api/config/permissions`
- **知识库**：`GET /api/documents`、`POST /api/documents/upload`、`GET /api/documents/{id}`、`DELETE /api/documents/{id}`
- **角色库**：`GET/POST /api/roles`、`PUT/DELETE /api/roles/{id}`
- **剧本**：`GET/POST /api/scripts`、`GET/PUT/DELETE /api/scripts/{id}`、`POST /api/scripts/{id}/generate-framework`、`POST /api/scripts/{id}/preview`、`POST /api/ai/polish`、`POST /api/ai/framework`
- **分组**：`GET/POST /api/groups`、`PUT/DELETE ...`
- **任务**：`GET/POST /api/tasks`、`GET/PUT/DELETE /api/tasks/{id}`、状态流转、`GET /api/tasks/{id}/report`、`GET /api/tasks/{id}/students`
- **合规**：`GET/PUT /api/compliance/words`、`GET /api/compliance/logs`
- **运营**：`GET/POST/DELETE /api/radar-templates`、`GET/POST /api/pushes`
- **数据中心**：`GET /api/analytics/overview`、`GET /api/analytics/tasks`、`GET /api/analytics/ranking`、`GET /api/analytics/students/{id}/profile`
- **学员端**：`GET /api/student/home`、`GET /api/student/tasks`、`GET /api/student/tasks/{id}`、`POST /api/student/tasks/{id}/sessions`、`GET /api/sessions/{id}`、`POST /api/sessions/{id}/turns/stream`（SSE）、`POST /api/sessions/{id}/turns`（同步兜底）、`POST /api/sessions/{id}/pause|resume|hangup`、`GET /api/evaluations/{sessionId}`、`GET /api/student/reports`
- **语音**：`POST /api/asr/transcribe`、`POST /api/tts/synthesize`
- **仪表盘/助手**：`GET /api/dashboard`、`POST /api/assistant/chat`
- **通用**：`GET /api/config/status`、通知、帮助等

统一返回：成功直接返回数据；错误 `{ code, message }`，HTTP 状态码语义化（400 参数、401 未登录、403 无权限/停用/角色不符、404 不存在）。除登录外全部接口需 Token。

---

## 六、视觉与设计规范（所有页面统一执行）

- **画布基准**：1440 × 900，内容区左右 32px，顶栏 62px，侧栏 236px。
- **颜色**：背景 `#F4F1EA`；卡片 `#FFFDF9`；描边 `#E1DBCB/#EAE5D9`；主文字 `#16181C`，次文字 `#77736A`，弱文字 `#9B978D`；主色 `#1657E9`；强调橙 `#DE5327`；成功 `#0E8A76/#E1F2ED`；警告 `#B97413/#FAEFD9`；危险 `#C0392B/#FDECEA`；深色侧栏/对练区 `#16181C/#0F1115/#171A20`。
- **字体**：正文 Noto Sans SC / PingFang SC；大数字与登录 slogan 用 Noto Serif SC。
- **圆角**：卡片 16，登录卡 22，按钮/输入框 10，小标签 11（胶囊）。
- **头像**：全部使用首字圆形色块——AI 客户橙/蓝/绿/琥珀渐变、管理员深色、普通成员浅蓝底蓝字；不使用照片。
- **组件**：顶部栏（面包屑/搜索/通知/帮助/头像）、深色侧栏（教学 7 项、学员 3 项）、胶囊页签、表格、表单、弹层、空状态、加载态、分页、Toast/确认框。
- **交互**：hover 边框/背景反馈、按钮 loading 防重复提交、弹层 Esc/遮罩关闭、未保存离开确认、响应式最小宽度适配。

---

## 七、开发与审核流程（你要求的“审核后才能放上去”）

### 7.1 单页开发闭环
1. 对照 `UI/` 中对应样图，列出页面字段与交互清单。
2. 先写接口与业务逻辑（含校验、权限、异常处理），补后端测试。
3. 前端实现，使用统一设计令牌与组件，不自造样式。
4. **提交前自审**：
   - 逻辑审查：空数据、加载失败、重复点击、权限越权、边界值、状态流转、消息时序。
   - 代码审查：无硬编码密钥、无调试日志、无未使用代码、类型完整、命名清晰、无越权接口。
   - 运行检查：`tsc` 类型检查、`npm run build`、后端 `pytest` 全通过。
   - 页面验收：1440 截图与样图逐项比对（布局、间距、颜色、字体、字段、按钮、弹层），并记录到 `docs/page-specs/`。
   - 功能验收：按页面操作路径实测（CRUD、搜索筛选、弹层、异常提示）。
5. 自审通过后把结果（检查项 + 截图 + 遗留问题）提交你确认，再进行下一页。

### 7.2 重点回归清单
- 登录端角色隔离（双向均拒绝）。
- 对话消息：连续发送 3 轮以上，AI/学员消息条数、顺序、内容不丢失；刷新后从服务端恢复一致。
- 休息暂停计时/恢复、挂断确认、评价遮罩、报告生成。
- 语音输入：localhost 与 HTTPS 正常识别；HTTP 非安全地址提示并升级；无麦克风权限降级文字。
- 账号管理：新建/编辑/停用/重置密码/组织 filter；不能操作自己。
- 权限与角色数量、评分规则保存即时生效。
- 所有 Figma 46 页入口可达，封存功能无入口暴露。

---

## 八、实施顺序（每完成 1~2 页提交验收）

1. **里程碑 0**：项目骨架、设计令牌、通用组件、后端基础框架、数据库迁移与种子数据、nginx 运行脚本。
2. **里程碑 1**：L1/L2 登录 + M7/M8/M9/M10 全局弹层 + 布局壳。
3. **里程碑 2**：A15/A16/A17 配置中心（含账号管理、权限、评分规则）。
4. **里程碑 3**：A2 知识库（M5）+ A3 剧本库（M1/M19）+ A4~A8 剧本配置（M11/M20/M21）。
5. **里程碑 4**：A9/A10/A11 任务管理（M2/M3/M12）+ A12 合规（M6/M17）+ A13 运营（M18）+ A14 数据中心（M4）。
6. **里程碑 5**：A1 教学首页。
7. **里程碑 6**：S1/S2/S3 + S4 准备（M13/M14）+ S5 对练（M14/M15/M16、语音、SSE 消息稳定）+ S6 报告。
8. **里程碑 7**：全量回归（7.2 清单）、逐页 Figma 对比验收、性能与安全检查、部署交付。

---

## 九、待你确认的事项

1. 是否同意上述新项目目录结构（`/home/ubuntu/data/education/{web,server,docs,UI}`）与 Vue3 + FastAPI + SQLite 技术栈？
2. 数据是否**全新初始化**，演示账号/剧本/任务/成员严格按 Figma 样张造数（admin、test、周天、林可、陈小满、张一鸣；2 个剧本：金融理财产品营销、金融保险客服）？还是需要从旧库迁移历史数据？
3. 旧项目中的「学习中心 / SOP 考试 / 知识库素材、试题、公开课、案例 / 配置中心基础配置」确认全部封存（不实现页面）吗？
4. AI 能力（LLM、ASR、TTS）是否沿用旧项目 `.env` 中的火山方舟配置？若沿用，新后端直接读取同环境的密钥配置，不写进代码和文档。
5. 部署端口是否继续沿用后端 8100、HTTP 23791、HTTPS 23793？
6. 是否按第八节里程碑顺序逐页开发、每完成一页由你验收后再继续？

你确认以上内容后，我再开始搭建项目骨架并逐页制作。
