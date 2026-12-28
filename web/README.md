# 智能陪练系统 · 前端（Demo 版）

基于 `前端样图/` 19 张设计稿还原的完整前端工程：教学端 14 个页面 + 学员端 5 个页面。
**默认调用真实后端**：后端（`../server`）单进程同时托管页面与 `/api`，启动后访问 `http://127.0.0.1:8000/` 即完整系统。

## 快速开始（开发模式）

```bash
# 先启动后端（../server）：python run.py  → http://127.0.0.1:8000
npm install
npm run dev        # http://127.0.0.1:5173（热更新，/api 代理到 8000）
npm run build      # 构建产物直接输出到 ../server/static，由后端单进程托管
npm run preview    # 预览构建产物（可选）
```

- 需要 Node 18+（已在 Node 22 验证）。
- 登录：打开系统后先进入 `/login`，可点击演示账号快速填入（`admin` 教学端；`test` / `zhangxm` / `lifang` 学员），口令统一 `123456`。
- 质量脚本：`npm run type-check`（vue-tsc 类型检查）、`npm run e2e`（`e2e/smoke.mjs` 57 项浏览器端到端检查，前置后端已启动且为种子数据；跑完会新增练习/审计记录，可执行 `server` 下 `python -m app.seed --reset` 还原）。
- 架构文档：`../docs/架构方案_v2.md`（9 张产品规划图对照、20 张表、核心流程、模糊项与修改建议）。
- 开发端口为 `5173`，`/api` 已代理到 `http://127.0.0.1:8000`（FastAPI 默认端口）。
- 修改前端后要让单进程（8000）生效：执行一次 `npm run build`，刷新 `http://127.0.0.1:8000/` 即可。

## 运行模式

在 `web/` 下新建 `.env.local`（可从 `.env.example` 复制）：

| 变量 | 取值 | 说明 |
|---|---|---|
| `VITE_API_MODE` | `http`（默认） | 调用真实后端；请求统一走 `src/api/client.ts`，同源 `/api` |
| `VITE_API_BASE` | 留空 | 后端单独部署在其它域名时才填，例如 `http://127.0.0.1:8000` |
| `VITE_API_MODE` | `mock` | 可选：离线演示，不启动后端时使用浏览器内模拟数据（`localStorage`） |

**两种使用方式**

- **完整系统（推荐）**：`server` 下单进程 `python run.py`，浏览器打开 `http://127.0.0.1:8000/`，页面与接口同源，不需要单独起前端。
- **前端开发**：先起后端 8000，再 `npm run dev` 打开 `http://127.0.0.1:5173`，改动实时热更新。
- **离线 mock（可选）**：`web/.env.local` 写 `VITE_API_MODE=mock`；重置数据在控制台执行 `localStorage.removeItem('edu_demo_db_v1')`。

后端演示数据重置：在 `server/` 下执行 `python -m app.seed --reset`（恢复 2 个剧本、2 个任务、4 门公开课、8 条知识资产、3 个 SOP 剧本，进度 39/10 与 7/10）。

## 页面与路由

### 教学端

| 路由 | 页面 | 对应样图 | 已实现交互 |
|---|---|---|---|
| `/admin/home` | 教学首页 | 01 | 数据卡片、快捷入口、列表跳转、侧边栏父子菜单悬停展开 |
| `/admin/scripts` | 会话创建（剧本列表） | 02/04 | 搜索、卡片悬停操作、复制、删除（二次确认）、分页、新建剧本弹窗、进入编辑器；左侧分组栏支持新建 / 重命名 / 删除分组与批量移动分组 |
| `/admin/scripts` → 编辑弹窗 | 剧本编辑器 | 03/05 | 五个分区（场景设置/角色设置/会话框架/能力雷达/高级设置）、AI 润色、文档上传、AI 生成框架、添加节点、角色绑定与新建角色（支持上传自定义形象）、右侧预览调试、保存；高级设置（追问策略 / 角色记忆 / 会话时长上限）真实保存并生效 |
| `/admin/rubrics/:id/edit` | 能力雷达编辑 | 07 | 维度增删、提示词编辑、计分模型切换、右侧雷达预览、能力雷达测试（输入话术即时打分并记录） |
| `/admin/tasks` | 会话任务 | 08 | 搜索、分页、分组栏（新建 / 重命名 / 删除 / 筛选）、批量操作（删除 / 移动分组）、暂停 / 开始 / 结束、真实报表分析与登录态导出 Excel、复制、删除、新建任务 |
| `/admin/tasks/new`、`/admin/tasks/:id/edit` | 编辑任务 | 09/10 | 基本信息、练习对象（机构/学员穿梭框）、练习设置（模式、次数、通关分、时间、提示词）、封面本地上传（服务端存储）、分组下拉动态加载、保存校验、返回列表 |
| `/login` | 登录 | 新增 | 账号密码登录、演示账号点击填入、错误提示；登录后按角色分流（教学端 / 学员端），未登录访问受保护页面自动跳转 |
| `/admin/kb` | 知识库 | 14 | 5 个 Tab：文档知识（上传解析、预览、删除、注入剧本）、素材库、试题库、公开课（课程管理：创建/编辑/发布/下架/删除/批量操作/筛选）、案例库 |
| `/admin/sop`、`/admin/sop/:id` | SOP 陪练 | 新增 | 剧本列表 + 流程编排（对练节点/跳转节点、分支关键词跳转、关键要点与分值、尝试次数、标准话术）+ 右侧机器人实时测试（命中/缺失要点、相似度、得分、纠错建议） |
| `/admin/data` | 数据中心 | 新增 | 数据统计（任务/剧本/学员 + 筛选）、任务分析（含 SOP 统计）、练习 PK、对练记录文本回看、学员画像（能力雷达 + 成长趋势）、企业人才库（等级 + CSV 导出） |
| `/admin/compliance` | 合规与审计 | 新增 | 红线词库展示、合规命中记录（学员拦截 / 模型标记，按来源筛选）、操作审计日志；合规拦截与 AI 标记均带时间、命中词与原文 |
| 全局 | 404 页面 | 新增 | 未匹配路由显示「页面不存在」并提供返回首页 / 上一页 |
| `/admin/ops`、`/admin/data`、`/admin/config` | 智能运营 / 数据中心 / 配置中心 | 14 及侧边栏入口 | 统一占位页，标明模块定位，待后续迭代 |

### 学员端

| 路由 | 页面 | 对应样图 | 已实现交互 |
|---|---|---|---|
| `/student/home` | 学员首页 | 15 | 横幅、学习数据、任务卡片、进入练习 |
| `/student/tasks` | 我的任务 | 16 | 任务卡片、状态筛选、要求标签、开始演练 |
| `/student/tasks/:id` | 练习准备 | 17/18 | 客户角色卡（随机客户 + 可切换角色）、场景描述、沟通目标、开始演练 |
| `/student/practice/:sessionId` | 实时对练 | 19 | **SSE 逐字流式回复**（中断自动回落同步接口）、红线词命中在输入区红色提示并保留原文、会话时长上限倒计时（到点自动挂断）、AI 主动开场并自动语音播报、建议话术、打字或语音输入（一句话/实时语音模式区分）、大模型回复自动合成自然音色音频播放（女声晓伊 / 男声云希，失败回落浏览器语音，点气泡可打断）、暂停/继续、挂断、继续拨打 |
| `/student/reports` | 练习记录 | 新增 | 本人历史报告列表（按登录学员过滤；任务名、客户角色、用时、得分、是否通过、要求达成），点击回看报告；空状态引导去练习 |
| `/student/learning` | 学习中心 | 新增 | 学习地图（公开课 → 任务对练 → SOP 流程考试 → 能力报告）、公开课学习（大纲弹窗 + 学习人数统计）、SOP 入口、案例库 |
| `/student/sop`、`/student/sop/practice/:sessionId` | SOP 陪练 | 新增 | 启用剧本列表与我的 SOP 练习记录；三栏对练（流程提示与进度 / 对话作答与语音输入 / 实时自查：命中要点、相似度、语速、评分反馈、话术纠错）；结果页（得分环、通过状态、分步明细、再来一次） |
| `/student/report/:sessionId` | 练习报告 | 12/13/14 | 得分环、通过/未通过徽标、练习要求达成情况、话术评价/对话总评/能力雷达三个 Tab、话术展开收起、重新练习、继续拨打、学员反馈浮窗 |

> 沉浸式页面（准备、对练、报告）使用独立布局，不显示侧边栏与全局顶栏，与样图一致。

## 目录结构

```
web/
├─ index.html
├─ vite.config.ts            # 别名 @ → src；/api 代理到 127.0.0.1:8000
├─ src/
│  ├─ main.ts / App.vue
│  ├─ router/index.ts        # 全部路由 + 登录守卫（未登录跳 /login，学员不可进 /admin）+ 404
│  ├─ stores/auth.ts         # 登录态、角色判断、登录/退出
│  ├─ views/LoginView.vue、NotFound.vue、admin/ComplianceView.vue
│  ├─ components/GroupSidebar.vue、MoveGroupDialog.vue   # 分组管理（剧本 / 任务共用）
│  ├─ e2e/smoke.mjs          # 端到端冒烟脚本（npm run e2e）
│  ├─ api/
│  │  ├─ client.ts           # 统一 request()：mock / http 双模式切换
│  │  ├─ index.ts            # 全部接口函数（按领域分组）
│  │  ├─ types.ts            # 领域类型定义
│  │  └─ mock/
│  │     ├─ db.ts            # 种子数据 + localStorage 持久化
│  │     ├─ handlers.ts      # Mock 接口实现（与后端 REST 路径一一对应）
│  │     └─ dialogue.ts      # 剧本驱动的模拟对话与评分
│  ├─ components/            # AppShell、Modal、ToastHost、ConfirmHost、RadarChart、ScoreGauge、AiBall 等
│  ├─ composables/feedback.ts
│  ├─ data/constants.ts      # 内置角色、音色、智能体、维度等常量
│  ├─ utils/assets.ts        # 头像/封面资源解析、时长格式化
│  ├─ styles/base.css        # 设计变量与全局样式
│  ├─ assets/                # 从样图裁切的头像、封面、横幅
│  └─ views/
│     ├─ admin/              # 教学端页面与弹窗组件
│     └─ student/            # 学员端页面
```

## 接口约定（供后端实现参考）

Mock 层 `src/api/mock/handlers.ts` 中的路径、方法、请求体与返回结构即前端期望的契约，后端按同路径实现即可无缝切换：

- 剧本：`GET/POST /api/scripts`、`GET/PUT/DELETE /api/scripts/:id`、`POST /api/scripts/:id/copy`
- 编辑器 AI：`POST /api/scripts/ai/polish`、`POST /api/scripts/:id/ai/framework`、`POST /api/scripts/:id/upload`、`POST /api/scripts/:id/preview`
- 能力雷达：`PUT /api/scripts/:id/rubric`、`POST /api/scripts/:id/rubric/test`
- 角色：`GET/POST /api/roles`
- 任务：`GET/POST /api/tasks`（列表/详情返回的 `progress` 内嵌练习次数与要求状态）、`GET/PUT/DELETE /api/tasks/:id`、`POST /api/tasks/:id/copy`、`GET /api/users/scope`
- 学员端与练习：`GET /api/student/home`、`GET /api/student/tasks`、`GET /api/student/tasks/:id`、`POST /api/student/tasks/:id/sessions`（开始/继续拨打）、`GET /api/sessions/:id`、`POST /api/sessions/:id/turns`（发送话术）、`POST /api/sessions/:id/pause|resume|interrupt|hangup`、`GET /api/sessions/:id/evaluation`、`POST /api/sessions/:id/feedback`
- 首页：`GET /api/dashboard`

统一返回约定：直接返回业务 JSON（不包裹外层信封），HTTP 非 2xx 时 `{ message }` 作为错误提示。后续如后端采用 `{ code, message, data }` 信封，只需改 `client.ts` 一处解析逻辑。

## 说明与后续

- 当前实现覆盖：登录权限、剧本/任务/知识库（文档+资产+公开课）、大模型对练（SSE + 语音播报）、SOP 流程陪练、数据中心、学习中心、合规审计；仍为占位或未做的能力（智能运营、配置中心、培训中心完整模块、数字人/RTC 真实通话、多端渠道等）与不确定项见 `../docs/架构方案_v2.md` 第 10 节。

- 默认连接真实后端（模型对话、评价、TTS、SSE、上传、鉴权均生效）；仅显式 `VITE_API_MODE=mock` 时使用浏览器内 Mock。
- 智能运营、数据中心、配置中心为占位页；知识库与合规审计已实现基础版。
- 响应式为基础适配：≤1180px 侧边栏折叠为图标，≤900px 顶栏精简；页面主要按 1920 桌面稿设计。
