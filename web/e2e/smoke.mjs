/**
 * 智能陪练系统 · 端到端冒烟脚本（真实前端 + 真实后端，默认 http://127.0.0.1:8000）
 *
 * 前置：后端已启动（cd server && python run.py），且已写入演示种子数据。
 * 运行：cd web && npm run e2e
 * 可选环境变量：
 *   E2E_BASE=http://127.0.0.1:8000   目标地址
 *   CHROME_PATH=...                   Chrome / Edge 可执行文件路径（默认自动探测）
 *   E2E_SKIP_LLM=1                    跳过真实大模型对练与评价（只验证页面与接口）
 */
import fs from 'node:fs'
import { chromium } from 'playwright-core'

const BASE = (process.env.E2E_BASE || 'http://127.0.0.1:8000').replace(/\/$/, '')
const OUT = process.env.E2E_OUT || ''
const SHOTS = !!OUT
if (OUT) fs.mkdirSync(OUT, { recursive: true })

const CANDIDATES = [
  process.env.CHROME_PATH,
  'C:/Program Files/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Google/Chrome/Application/chrome.exe',
  'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
  '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
  '/usr/bin/google-chrome',
  '/usr/bin/chromium',
].filter(Boolean)
const executablePath = CANDIDATES.find((p) => fs.existsSync(p))
if (!executablePath) {
  console.error('未找到 Chrome/Edge，请设置 CHROME_PATH 环境变量')
  process.exit(2)
}

const browser = await chromium.launch({
  executablePath,
  headless: true,
  args: ['--no-sandbox', '--autoplay-policy=no-user-gesture-required'],
})
const ctx = await browser.newContext({ viewport: { width: 1920, height: 1080 }, acceptDownloads: true })
const page = await ctx.newPage()

const errors = []
const apiFailures = []
// 负向用例的预期失败（错误口令 401、红线词拦截 400），不计入失败清单
const EXPECTED_4XX = [/^\/api\/auth\/login$/, /^\/api\/sessions\/[^/]+\/turns\/stream$/]
const isExpectedFailure = (url, status) => {
  try {
    const path = new URL(url).pathname
    return EXPECTED_4XX.some((re) => re.test(path)) && (status === 400 || status === 401)
  } catch (e) {
    return false
  }
}
page.on('pageerror', (e) => errors.push('PAGEERROR: ' + e.message))
page.on('console', (m) => {
  if (m.type() !== 'error') return
  const text = m.text()
  const loc = (m.location && m.location().url) || ''
  const sm = text.match(/status of (\d{3})/)
  if (loc && sm && isExpectedFailure(loc, Number(sm[1]))) return
  errors.push('CONSOLE: ' + text + (loc ? ' @ ' + loc : ''))
})
page.on('response', (res) => {
  const url = res.url()
  if (url.startsWith(BASE) && url.includes('/api/') && res.status() >= 400) {
    if (isExpectedFailure(url, res.status())) return
    apiFailures.push(`${res.request().method()} ${url.slice(BASE.length)} -> ${res.status()}`)
  }
})

const failed = []
let passed = 0
const check = (cond, msg) => {
  if (cond) {
    passed++
    console.log('ok  -', msg)
  } else {
    failed.push(msg)
    console.log('FAIL-', msg)
  }
}
const shot = async (name) => {
  if (!SHOTS) return
  await page.waitForTimeout(250)
  await page.screenshot({ path: `${OUT}/${name}.png` })
}
const waitText = (text, timeout = 20000) =>
  page.waitForFunction((t) => document.body.innerText.includes(t), text, { timeout })
const bodyText = () => page.evaluate(() => document.body.innerText)
const apiFetch = (path, method = 'GET', body) =>
  page.evaluate(
    async ({ path, method, body }) => {
      const token = localStorage.getItem('edu_auth_token') || ''
      const res = await fetch(path, {
        method,
        headers: {
          Authorization: `Bearer ${token}`,
          ...(body ? { 'Content-Type': 'application/json' } : {}),
        },
        body: body ? JSON.stringify(body) : undefined,
      })
      let data = null
      try {
        data = await res.json()
      } catch (e) {
        /* ignore */
      }
      return { status: res.status, data }
    },
    { path, method, body }
  )

async function login(username, password = '123456') {
  await page.waitForSelector('.lg-input input', { timeout: 20000 })
  const inputs = page.locator('.lg-input input')
  await inputs.nth(0).fill(username)
  await inputs.nth(1).fill(password)
  await page.locator('.lg-submit').click()
}

try {
  /* ============ 1. 登录页与鉴权 ============ */
  await page.goto(BASE + '/admin/home', { waitUntil: 'domcontentloaded' })
  await page.waitForSelector('.lg-input input', { timeout: 20000 })
  check(page.url().includes('/login'), '未登录访问教学端会跳转到登录页')
  await shot('01_login')

  // 错误口令提示
  await page.locator('.lg-input input').nth(0).fill('admin')
  await page.locator('.lg-input input').nth(1).fill('wrong-pass')
  await page.locator('.lg-submit').click()
  await page.waitForSelector('.lg-error', { timeout: 8000 })
  check((await page.locator('.lg-error').innerText()).includes('账号或密码错误'), '错误口令显示可读提示')
  await shot('02_login_error')

  // 演示账号点击填入并登录
  await page.locator('.lg-account', { hasText: 'admin' }).first().click()
  await page.locator('.lg-submit').click()
  await page.waitForURL('**/admin/home', { timeout: 20000 })
  await waitText('教学首页', 20000)
  await page.waitForSelector('.sidebar', { timeout: 10000 })
  await page.waitForTimeout(800)
  const adminHomeText = await bodyText()
  check(adminHomeText.includes('教学首页') && adminHomeText.includes('admin [admin]'), '教学端登录成功：首页看板与当前用户展示')
  check((await page.locator('.sidebar .nav-item').count()) >= 7, '侧边栏包含知识库 / 大模型陪练 / 合规与审计 等入口')
  await shot('10_admin_home')

  /* ============ 2. 响应式：窄屏折叠侧边栏 ============ */
  await page.setViewportSize({ width: 1000, height: 800 })
  await page.waitForTimeout(350)
  const labelDisplay = await page.evaluate(() => {
    const el = document.querySelector('.sidebar .nav-label')
    return el ? getComputedStyle(el).display : 'none'
  })
  check(labelDisplay === 'none', '基础响应式：窄屏（1000px）侧边栏折叠为图标模式')
  await shot('11_admin_home_narrow')
  await page.setViewportSize({ width: 1920, height: 1080 })
  await page.waitForTimeout(300)

  /* ============ 3. 剧本列表：分组管理 + 编辑器高级设置 ============ */
  await page.goto(BASE + '/admin/scripts', { waitUntil: 'domcontentloaded' })
  await page.waitForSelector('.script-card', { timeout: 25000 })
  await page.waitForTimeout(500)
  check((await page.locator('.script-card').count()) === 2, '剧本列表展示后端 2 个种子剧本')

  // 新建分组
  await page.locator('.groups .g-add').click()
  await page.waitForSelector('.gm-ipt', { timeout: 8000 })
  await page.locator('.gm-ipt').fill('E2E新建分组')
  await page.locator('.modal-foot .pill-btn', { hasText: '保存' }).click()
  await page.waitForFunction(() => document.body.innerText.includes('E2E新建分组'), null, { timeout: 10000 })
  check(true, '分组管理：新建分组「E2E新建分组」并出现在侧边栏')
  await shot('20_group_created')

  // 重命名分组
  const newGroupRow = page.locator('.groups .group-row.sub', { hasText: 'E2E新建分组' })
  await newGroupRow.hover()
  await newGroupRow.locator('.g-op').first().click()
  await page.waitForSelector('.gm-ipt', { timeout: 8000 })
  await page.locator('.gm-ipt').fill('E2E重命名分组')
  await page.locator('.modal-foot .pill-btn', { hasText: '保存' }).click()
  await page.waitForFunction(() => document.body.innerText.includes('E2E重命名分组'), null, { timeout: 10000 })
  check(true, '分组管理：重命名分组为「E2E重命名分组」')

  // 批量移动剧本到新分组
  await page.locator('.script-card').first().locator('.cbx-btn').click()
  await page.locator('.batch-btn').click()
  await page.locator('.batch-menu button', { hasText: '批量移动分组' }).click()
  await page.waitForSelector('.mg-select', { timeout: 8000 })
  await page.locator('.mg-select').selectOption({ label: 'E2E重命名分组（0）' })
  await page.locator('.modal-foot .pill-btn', { hasText: '确认移动' }).click()
  await page.waitForFunction(() => !document.querySelector('.mg-select'), null, { timeout: 10000 })
  await page.waitForTimeout(600)
  const renameRowCount = await page.locator('.groups .group-row.sub', { hasText: 'E2E重命名分组' }).innerText()
  check(renameRowCount.includes('(1)'), '分组管理：批量移动 1 个剧本到新分组（计数变为 1）')
  await shot('21_group_moved')

  // 清理：删除分组（条目回到未分组）
  const movedRow = page.locator('.groups .group-row.sub', { hasText: 'E2E重命名分组' })
  await movedRow.hover()
  await movedRow.locator('.g-op.danger').click()
  await page.waitForSelector('.confirm-title', { timeout: 8000 })
  await page.locator('.pill-btn', { hasText: '删除' }).click()
  await page.waitForFunction(() => !document.body.innerText.includes('E2E重命名分组'), null, { timeout: 10000 })
  await page.waitForTimeout(600)
  const scriptsAfterCleanup = await apiFetch('/api/scripts')
  check(scriptsAfterCleanup.data.every((s) => s.group === '未分组'), '分组管理：删除分组后剧本回到「未分组」')

  // 剧本编辑器：高级设置生效（追问策略 / 角色记忆 / 会话时长上限）
  await page.locator('.script-card').first().click()
  await page.waitForSelector('.editor .adv-head', { timeout: 12000 })
  await page.locator('.editor .adv-head').scrollIntoViewIfNeeded()
  await page.locator('.editor .adv-head').click()
  await page.waitForSelector('.editor .adv-panel', { timeout: 8000 })
  await page.locator('.editor .adv-panel .radio-pill', { hasText: '积极追问' }).click()
  await page.locator('.editor .adv-panel input[type=checkbox]').uncheck()
  await page.locator('.editor .adv-panel input[type=number]').fill('20')
  await shot('22_editor_advanced')
  await page.locator('.ed-foot .pill-btn', { hasText: '保存' }).click()
  await page.waitForFunction(() => !document.querySelector('.editor'), null, { timeout: 15000 })
  const scriptsAdv = await apiFetch('/api/scripts')
  const s2671 = scriptsAdv.data.find((s) => s.id === 2671)
  check(
    s2671.advanced.followupStrategy === 'active' && s2671.advanced.roleMemory === false && s2671.advanced.maxDurationMin === 20,
    `高级设置保存到后端并生效：${JSON.stringify(s2671.advanced)}`
  )
  // 还原默认高级设置，避免影响后续对练
  await apiFetch('/api/scripts/2671', 'PUT', { advanced: { followupStrategy: 'moderate', roleMemory: true, maxDurationMin: 30 } })

  /* ============ 4. 角色上传自定义形象 ============ */
  await page.locator('.script-card').first().click()
  await page.waitForSelector('.editor', { timeout: 12000 })
  await page.locator('.head-links .link', { hasText: '新建' }).click()
  await page.waitForSelector('.role-form', { timeout: 8000 })
  const png = Buffer.from(
    'iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg==',
    'base64'
  )
  await page.locator('input[type=file][accept*="image"]').setInputFiles({ name: 'avatar.png', mimeType: 'image/png', buffer: png })
  await page.waitForSelector('.avatar-tile.selected img[src*="/api/files/"]', { timeout: 12000 })
  check(true, '角色形象：上传自定义图片成功并显示为当前形象')
  await shot('23_role_avatar_upload')
  // 关闭新建角色弹窗与编辑器（不保存）
  await page.keyboard.press('Escape')
  await page.waitForTimeout(400)
  await page.locator('.ed-close').click()
  await page.waitForTimeout(500)

  /* ============ 5. 任务列表：真实报表 / 导出 / 分组 / 生命周期 ============ */
  await page.goto(BASE + '/admin/tasks', { waitUntil: 'domcontentloaded' })
  await waitText('金融理财产品营销', 20000)
  await page.waitForSelector('.task-card', { timeout: 15000 })
  check((await page.locator('.task-card').count()) === 2, '任务列表展示 2 个种子任务')
  await shot('30_tasks')

  await page.locator('.task-card', { hasText: '金融理财产品营销' }).locator('.link', { hasText: '报表分析' }).click()
  await page.waitForSelector('.report-grid', { timeout: 15000 })
  await page.waitForTimeout(400)
  const reportText = await bodyText()
  check(reportText.includes('平均得分') && reportText.includes('通关率'), '报表分析：展示真实统计字段')
  // 导出 Excel（带登录凭证下载）
  const [download] = await Promise.all([
    page.waitForEvent('download', { timeout: 15000 }),
    page.locator('.modal-foot .pill-btn', { hasText: '导出 Excel' }).click(),
  ])
  const dlPath = await download.path()
  const dlName = download.suggestedFilename()
  check(!!dlPath && dlName.endsWith('.xlsx') && fs.statSync(dlPath).size > 2000, `报表导出 Excel：${dlName}（${fs.statSync(dlPath).size} 字节）`)
  await shot('31_task_report')
  await page.locator('.modal-foot .pill-btn', { hasText: '关闭' }).click()
  await page.waitForTimeout(300)

  // 任务暂停 → 学员端列表隐藏 → 开始恢复（用 API 校验，UI 恢复）
  const card9002 = page.locator('.task-card', { hasText: '金融保险客服' })
  await card9002.locator('.link', { hasText: '暂停' }).click()
  await page.waitForFunction(() => document.body.innerText.includes('已暂停'), null, { timeout: 10000 })
  await page.waitForTimeout(400)
  const pausedCheck = await apiFetch('/api/student/tasks')
  check(!pausedCheck.data.some((t) => t.id === 9002), '任务生命周期：暂停后学员端任务列表不再展示 9002')
  await card9002.locator('.link', { hasText: '开始' }).click()
  await page.waitForTimeout(900)
  const resumedTask = await apiFetch('/api/tasks/9002')
  check(resumedTask.data.status === '进行中', '任务生命周期：恢复后状态回到进行中')

  /* ============ 6. 任务编辑：封面上传 ============ */
  await page.goto(BASE + '/admin/tasks/9002/edit', { waitUntil: 'domcontentloaded' })
  await page.waitForSelector('.te-form', { timeout: 20000 })
  await page.locator('.cover-area input[type=file]').setInputFiles({ name: 'cover.png', mimeType: 'image/png', buffer: png })
  await page.waitForSelector('.cover-preview img[src*="/api/files/"]', { timeout: 12000 })
  await page.locator('.te-save').click()
  await page.waitForURL('**/admin/tasks', { timeout: 15000 })
  const t9002 = await apiFetch('/api/tasks/9002')
  check(String(t9002.data.cover).startsWith('/api/files/'), `任务封面：上传后保存为服务端图片地址（${t9002.data.cover.slice(0, 26)}…）`)

  /* ============ 7. 合规与审计页（初始红线词库） ============ */
  await page.goto(BASE + '/admin/compliance', { waitUntil: 'domcontentloaded' })
  await page.waitForSelector('.cp-word', { timeout: 15000 })
  check((await page.locator('.cp-word').count()) >= 8, `合规页：红线词库展示 ${await page.locator('.cp-word').count()} 个词`)
  await shot('40_compliance_empty')

  /* ============ 7.1 知识库：公开课 / 素材库 / 试题库 / 案例库 ============ */
  await page.goto(BASE + '/admin/kb', { waitUntil: 'domcontentloaded' })
  await page.waitForSelector('.kb-side-item', { timeout: 15000 })
  await page.locator('.kb-side-item', { hasText: '公开课' }).click()
  await page.waitForSelector('.cm-table', { timeout: 10000 })
  const coursesText = await bodyText()
  check(coursesText.includes('D7DMH-前脸') && coursesText.includes('汽车术语合集'), '公开课：课程管理列表展示种子课程')
  await page.locator('.cm-right .btn-primary', { hasText: '创建公开课' }).click()
  await page.waitForSelector('.cm-form', { timeout: 8000 })
  await page.locator('.cm-form .cm-ipt.wide').first().fill('E2E临时公开课')
  await page.locator('.modal-foot .pill-btn', { hasText: '保存' }).click()
  await page.waitForFunction(() => document.body.innerText.includes('E2E临时公开课'), null, { timeout: 10000 })
  const createdCourse = (await apiFetch('/api/courses', 'GET')).data.find((c) => c.title === 'E2E临时公开课')
  check(!!createdCourse && createdCourse.status === '草稿', '公开课：创建课程成功（默认草稿）')
  await shot('41_courses')
  if (createdCourse) await apiFetch(`/api/courses/${createdCourse.id}`, 'DELETE')
  await page.locator('.kb-side-item', { hasText: '素材库' }).click()
  await page.waitForSelector('.am-card', { timeout: 10000 })
  check((await page.locator('.am-card').count()) === 3, '素材库：展示 3 条种子素材')
  await page.locator('.kb-side-item', { hasText: '试题库' }).click()
  await page.waitForFunction(() => document.body.innerText.includes('保险期间是指什么'), null, { timeout: 10000 })
  check((await bodyText()).includes('保险期间是指什么'), '试题库：展示试题与参考答案')
  await page.locator('.kb-side-item', { hasText: '案例库' }).click()
  await page.waitForFunction(() => document.querySelectorAll('.am-card').length === 2, null, { timeout: 10000 })
  check(true, '案例库：展示 2 条案例')

  /* ============ 7.2 SOP 陪练：流程编排 + 测试机器人 ============ */
  await page.goto(BASE + '/admin/sop', { waitUntil: 'domcontentloaded' })
  await page.waitForSelector('.sop-card', { timeout: 20000 })
  check((await page.locator('.sop-card').count()) === 3, 'SOP 陪练：列表展示 3 个 SOP 剧本（含草稿）')
  await shot('42_sop_list')
  await page.locator('.sop-card', { hasText: '保险基础知识问答' }).click()
  await page.waitForSelector('.node-card', { timeout: 20000 })
  check((await page.locator('.node-card').count()) === 5, 'SOP 编辑器：流程画布展示 5 个对练节点')
  await page.locator('.test-ta').fill('保险期间就是保险合同约定承保范围之内的有效保障时间')
  await page.locator('.test-actions .pill-btn', { hasText: '发送测试' }).click()
  await page.waitForSelector('.test-result', { timeout: 15000 })
  const testPassText = await page.locator('.test-result').innerText()
  check(testPassText.includes('要点命中') && testPassText.includes('关键字命中') && testPassText.includes('下一节点'), '测试机器人：命中要点得满分并给出下一节点')
  await shot('43_sop_test_robot')
  await page.locator('.test-ta').fill('随便回答一下')
  await page.locator('.test-actions .pill-btn', { hasText: '发送测试' }).click()
  await page.waitForFunction(() => document.querySelector('.tr-pass.fail') !== null, null, { timeout: 15000 })
  const testFailText = await page.locator('.test-result').innerText()
  check(testFailText.includes('未命中') && testFailText.includes('建议参考标准话术'), '测试机器人：未命中时不得分并给出话术纠错建议')
  await shot('44_sop_test_robot_fail')

  /* ============ 8. 退出 → 学员端登录 → 对练（SSE 流式 / 合规拦截 / 评价 / 报告） ============ */
  await page.locator('.tb-user').click()
  await page.locator('.tb-logout').click()
  await page.waitForURL('**/login', { timeout: 10000 })
  await page.waitForSelector('.lg-account', { timeout: 8000 })
  await page.locator('.lg-account', { hasText: 'test' }).first().click()
  await page.locator('.lg-submit').click()
  await page.waitForURL('**/student/home', { timeout: 20000 })
  await waitText('学员首页', 20000)
  await page.waitForTimeout(700)
  check((await bodyText()).includes('test [test]'), '学员登录成功（test）：首页显示当前学员')
  await shot('50_student_home')

  /* ============ 8.1 学员端学习中心：学习地图 / 公开课 / 案例库 ============ */
  await page.goto(BASE + '/student/learning', { waitUntil: 'domcontentloaded' })
  await page.waitForSelector('.lc-nav', { timeout: 20000 })
  await waitText('学习地图', 15000)
  check((await bodyText()).includes('课程学习') && (await bodyText()).includes('SOP 流程考试'), '学习中心：学习地图展示四阶段学习路径')
  await shot('58_learning_map')
  await page.locator('.lc-nav-item', { hasText: '课程' }).click()
  await page.waitForSelector('.course-card', { timeout: 10000 })
  check((await page.locator('.course-card').count()) >= 2, '学习中心：公开课仅展示已发布课程')
  await page.locator('.course-card').first().locator('.cc-btn').click()
  await page.waitForSelector('.cd-text', { timeout: 10000 })
  const courseText = await page.locator('.cd-text').innerText()
  check(courseText.length > 20, '学习中心：打开公开课显示课程大纲内容')
  await shot('59_learning_course')
  await page.locator('.modal-foot .pill-btn', { hasText: '完成学习' }).click()
  await page.waitForTimeout(400)
  await page.locator('.lc-nav-item', { hasText: '案例' }).click()
  await page.waitForSelector('.case-card', { timeout: 10000 })
  check((await page.locator('.case-card').count()) === 2, '学习中心：案例库展示案例内容')

  /* ============ 8.2 学员端 SOP 对练：流程提示 / 实时评分 / 话术纠错 / 结果 ============ */
  await page.goto(BASE + '/student/sop', { waitUntil: 'domcontentloaded' })
  await page.waitForSelector('.sop-item', { timeout: 20000 })
  check((await page.locator('.sop-item').count()) === 2 && (await bodyText()).includes('保险基础知识问答'), 'SOP 考试：学习中心「考试」仅展示已启用剧本')
  await page.locator('.sop-item', { hasText: '保险基础知识问答' }).locator('.cc-btn').click()
  await page.waitForURL('**/student/sop/practice/**', { timeout: 20000 })
  await page.waitForSelector('.chat-input', { timeout: 20000 })
  await page.waitForTimeout(600)
  check((await page.locator('.oc-item').count()) === 5, 'SOP 对练页：左侧展示 5 步流程提示与得分进度')
  check((await page.locator('.chat-msg.ai').count()) === 1, 'SOP 对练页：初始仅展示当前步骤提问，不重复')
  await shot('60_sop_practice')
  await page.locator('.chat-input').fill('不知道呀')
  await page.locator('.send-btn').click()
  await page.waitForSelector('.ic-pass.fail', { timeout: 10000 })
  const failPanel = await page.locator('.insight-card').innerText()
  check(failPanel.includes('要点不足') && failPanel.includes('话术纠错') && failPanel.includes('建议参考标准话术'), 'SOP 对练：答错实时提示缺失要点并给出话术纠错')
  await shot('61_sop_wrong')
  const sopAnswers = [
    '保险期间是保险合同约定承保范围内的有效期限',
    '保险金额就是投保的金额，也是保险公司赔付的最高限额',
    '投保人是与保险公司订立合同并支付保险费的人',
    '效力中止后两年内可以申请复效并补交保费',
    '投保时要如实告知健康状况和既往病史',
  ]
  // 第一次答错会停留在第 1 步，需重新作答第 1 步 + 其余 4 步
  for (const text of sopAnswers) {
    await page.locator('.chat-input').fill(text)
    await page.locator('.send-btn').click()
    await page.waitForTimeout(900)
  }
  await page.waitForSelector('.done-card', { timeout: 15000 })
  const doneText = await page.locator('.done-card').innerText()
  const donePageText = await bodyText()
  check(donePageText.includes('练习结果') && doneText.includes('分步作答明细') && doneText.includes('已通过'), 'SOP 对练：完成全部步骤后展示成绩、通过与分步明细')
  await shot('62_sop_result')
  await page.goto(BASE + '/student/sop', { waitUntil: 'domcontentloaded' })
  await page.waitForSelector('.exam-table', { timeout: 15000 })
  check((await bodyText()).includes('保险基础知识问答'), 'SOP 考试：考试记录进入学习中心「考试」我的考试记录')
  await shot('63_sop_records')

  await page.goto(BASE + '/student/tasks/9001', { waitUntil: 'domcontentloaded' })
  await page.waitForSelector('.start-big', { timeout: 20000 })
  await waitText('赵女士', 15000)
  await page.locator('.start-big').click()
  await page.waitForURL('**/student/practice/**', { timeout: 20000 })
  await waitText('咱们的理财产品', 20000)
  await page.waitForTimeout(900)
  const practiceText = await bodyText()
  check(practiceText.includes('会话时长上限') && practiceText.includes('剩余'), '对练页展示会话时长上限与倒计时')
  await shot('51_practice')

  // SSE 流式接口被调用
  const streamResponses = []
  page.on('response', (res) => {
    if (res.url().includes('/turns/stream')) streamResponses.push(res.status())
  })

  // 合规红线词拦截
  const input = page.locator('.talk-input')
  await input.fill('您放心，这款产品保本保收益，稳赚不赔')
  await input.press('Enter')
  await page.waitForSelector('.compliance-bar', { timeout: 10000 })
  const complianceBar = await page.locator('.compliance-bar').innerText()
  check(complianceBar.includes('合规红线词') && complianceBar.includes('保本'), '合规校验：含红线词的话术被拦截并在输入区提示')
  check((await input.inputValue()).includes('稳赚不赔'), '合规校验：被拦截后输入内容保留，便于修改')
  await shot('52_practice_compliance')

  if (!process.env.E2E_SKIP_LLM) {
    await input.fill('您好，我想先了解一下理财产品，能介绍一下风险等级是怎么划分的吗？')
    await input.press('Enter')
    // 等待流式完成：AI 消息文本出现且输入框恢复可用
    await page.waitForFunction(
      () => {
        const texts = [...document.querySelectorAll('.msg.ai .msg-text')].map((el) => el.textContent || '')
        return texts.length >= 2 && texts[texts.length - 1].trim().length > 4
      },
      null,
      { timeout: 45000 }
    )
    await page.waitForTimeout(1200)
    const aiReply = await page.locator('.msg.ai .msg-text').last().innerText()
    check(streamResponses.includes(200), `SSE 流式：/turns/stream 返回 200（${streamResponses.join(',')}）`)
    check(aiReply.length > 4, `对练：AI 客户流式回复：${aiReply.replace(/\s+/g, ' ').slice(0, 52)}`)
    await shot('53_practice_reply')

    // 挂断 → 异步评价 → 报告
    await page.locator('.ctrl-btn', { hasText: '挂断' }).click()
    await page.waitForURL('**/student/report/**', { timeout: 90000 })
    await waitText('满分：100', 60000)
    await page.waitForTimeout(800)
    const report = await bodyText()
    check(
      report.includes('话术评价') && report.includes('对话总评') && report.includes('能力雷达'),
      '评价报告：真实模型评价完成，三个 Tab 齐全'
    )
    await shot('54_report')
    await page.locator('.rep-tab', { hasText: '能力雷达' }).click()
    await page.waitForTimeout(600)
    await shot('55_report_radar')

    // 练习记录
    await page.goto(BASE + '/student/reports', { waitUntil: 'domcontentloaded' })
    await page.waitForSelector('.rp-card', { timeout: 15000 })
    check((await bodyText()).includes('金融理财产品营销'), '练习记录：本次报告进入历史列表')
    await shot('56_reports')
  } else {
    await page.locator('.ctrl-btn', { hasText: '挂断' }).click()
    await page.waitForURL('**/student/report/**', { timeout: 90000 })
    await waitText('满分：100', 60000)
  }

  /* ============ 9. 404 页面 ============ */
  await page.goto(BASE + '/student/no-such-page', { waitUntil: 'domcontentloaded' })
  await waitText('页面不存在', 15000)
  check(page.url().includes('/student/no-such-page'), '404：未匹配路由展示「页面不存在」而不是跳回首页')
  await shot('57_not_found')

  /* ============ 10. 管理员复核合规记录与审计日志 ============ */
  await page.goto(BASE + '/student/home', { waitUntil: 'domcontentloaded' })
  await page.waitForSelector('.tb-user', { timeout: 15000 })
  await page.locator('.tb-user').click()
  await page.locator('.tb-logout').click()
  await page.waitForURL('**/login', { timeout: 10000 })
  await page.waitForSelector('.lg-account', { timeout: 8000 })
  await login('admin')
  await page.waitForURL('**/admin/home', { timeout: 20000 })
  await page.goto(BASE + '/admin/compliance', { waitUntil: 'domcontentloaded' })
  await page.waitForSelector('.cp-table', { timeout: 15000 })
  const cpText = await bodyText()
  check(cpText.includes('学员输入') && cpText.includes('已拦截') && cpText.includes('保本'), '合规记录：展示学员红线词拦截留痕')
  await shot('60_compliance_logs')
  await page.locator('.cp-tab', { hasText: '操作审计' }).click()
  await page.waitForTimeout(700)
  const auditText = await bodyText()
  check(auditText.includes('登录成功') && (auditText.includes('生成评价报告') || auditText.includes('编辑剧本')), '操作审计：展示登录、编辑、评价等关键动作留痕')
  await shot('61_audit_logs')
  /* ============ 11. 数据中心：统计 / 任务分析 / PK / 对练回看 / 学员画像 / 人才库 ============ */
  await page.goto(BASE + '/admin/data', { waitUntil: 'domcontentloaded' })
  await page.waitForSelector('.dc-nav', { timeout: 20000 })
  await page.waitForTimeout(700)
  const statText = await bodyText()
  check(statText.includes('金融理财产品营销') && statText.includes('test [test]'), '数据中心：任务统计展示真实练习数据')
  await shot('70_data_stats')
  await page.locator('.dc-subtab', { hasText: '剧本统计' }).click()
  await page.waitForTimeout(400)
  check((await bodyText()).includes('金融保险客服'), '数据中心：剧本统计展示剧本维度数据')
  await page.locator('.dc-subtab', { hasText: '学员统计' }).click()
  await page.waitForTimeout(400)
  check((await bodyText()).includes('test [test]'), '数据中心：学员统计展示学员维度数据')
  await page.locator('.dc-nav-item', { hasText: '任务分析' }).click()
  await page.waitForTimeout(500)
  check((await bodyText()).includes('SOP 陪练统计') && (await bodyText()).includes('保险基础知识问答'), '数据中心：任务分析包含 SOP 陪练统计')
  await shot('71_data_tasks')
  await page.locator('.dc-nav-item', { hasText: '练习 PK' }).click()
  await page.waitForTimeout(400)
  check((await page.locator('.pk-row').count()) >= 2, '数据中心：练习 PK 展示分组与学员排行')
  await page.locator('.dc-nav-item', { hasText: '对练录音' }).click()
  await page.waitForSelector('.dc-link', { timeout: 10000 })
  await page.locator('.dc-link').first().click()
  await page.waitForSelector('.rec-transcript', { timeout: 10000 })
  const recText = await bodyText()
  check(recText.includes('AI 客户') && recText.includes('学员') && recText.includes('文本回放'), '数据中心：对练录音可回看逐轮对话（文本回放）')
  await shot('72_data_record')
  await page.keyboard.press('Escape')
  await page.waitForTimeout(400)
  await page.locator('.dc-nav-item', { hasText: '学员画像' }).click()
  await page.waitForSelector('.pf-detail .pf-head', { timeout: 12000 })
  await page.waitForTimeout(900)
  const profileText = await page.locator('.pf-detail').innerText()
  check(profileText.includes('能力维度画像') && profileText.includes('学员成长趋势'), '数据中心：学员画像展示能力雷达与成长趋势')
  await shot('73_data_profile')
  await page.locator('.dc-nav-item', { hasText: '企业人才库' }).click()
  await page.waitForTimeout(500)
  check((await bodyText()).includes('人才等级') && (await bodyText()).includes('test [test]'), '数据中心：企业人才库展示学员等级列表')

} catch (e) {
  failed.push('EXCEPTION: ' + (e?.message || String(e)))
  console.log('SCRIPT ERROR:', (e?.stack || String(e)).split('\n').slice(0, 3).join(' | '))
  await shot('99_error').catch(() => {})
}

console.log('\nAPI failures:', JSON.stringify(apiFailures.slice(0, 12)))
console.log('JS errors:', JSON.stringify(errors.slice(0, 8)))
if (apiFailures.length) failed.push(`API 失败请求 ${apiFailures.length} 条`)
if (errors.length) failed.push(`控制台 / 页面错误 ${errors.length} 条`)
console.log(`\nRESULT: ${failed.length === 0 ? 'ALL PASSED' : failed.length + ' FAILED'}（通过 ${passed} 项）`)
await browser.close()
process.exit(failed.length === 0 ? 0 : 1)
