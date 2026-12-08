# ADR-0087: 首页学习台--身份只问一次、闭环连成一条线

- 状态:已接受
- 日期:2026-12-08

## 背景

`docs/product/ui-plan.md` §1 记的五条现状（2026-12-07 核对）：

1. **六个页面各自都有一张身份表单**——`index.html`「你是谁」、`diagnosis.html`「诊断哪个目标」、`plan.html`「哪个目标的计划」、`progress.html`「看谁的进度」、`session.html`「在哪学」、`dashboard.html`「看谁的看板」——而身份已经在 `localStorage` 里（`ui/assets/app.js` 的 `currentLearner` / `currentApiKey` / `currentGoal`，键 `aglc.learner` / `aglc.apikey` / `aglc.goal`）。**表单只是再问一遍。**
2. **每个页面都挂全量六页导航，外加一个「接下来」区块**——两套导航在说同一件事。
3. **闭环六段散在六页**——学习者要自己记住「现在到哪一段」，页面上没有一处把六段连成一条线。
4. **看板已经把六段结果一次算齐，但它只是第六个页面**——`GET /dashboard` 返回 `next_step` / `points` / `weaknesses` / `plan` / `changes` / `due_reviews`，一屏拿齐，却不是首页。
5. **课程标识没进 `localStorage`**——只有 learner / apikey / goal 三样，课程靠目标带出来（`GoalResponse.course_id`）。

第一期（Day 83）的范围就是首页这一屏。**后端已经够用**（ui-plan §3）：`GET /dashboard` 一屏拿齐，`GET /learners/{id}/goals` 每条目标带 `course_id`，复习能直接开始（ADR-0081）。**这一轮不需要新端点。**

## 决策

### 1. 首页是学习台

`ui/index.html` 一屏给出：**当前学习者 + 切换 / 当前目标与课程 / 闭环六段导轨 / 下一步 / 到期复习 / 刚发生了什么 / 知识点 / 薄弱点**。

- **导轨六段**（诊断 → 计划 → 学习 → 练习 → 评估 → 调整）的状态**只用 `GET /dashboard` 已经给的字段算**（`ui/assets/app.js` 的 `railStates`）：诊断 done 看计划的 `diagnosis_id` 或有没有知识点不是「未开始」；计划 done 看 `plan` 非空；学习 done 看下一步不是「要学的新单元」；练习 done 看 `point.evidence` 非空；评估 done 看 `point.mastery` 非空（**「不知道」不是 0**，ADR-0023）；调整 done 看 `changes` 多于一个版本（**首版不算调整**）。
- **不新增端点、不新增字段**——状态是现有响应体的读法，不是新的事实。
- **「开始」不带知识点**——它只带学习者与课程；**要学哪个点由学习者在会话页挑**。**会话不自动开始**——会话有副作用（建记录、教练答一句），自动开始是替学习者做决定（ADR-0081）。

### 2. 身份只问一次

- **没有 `aglc.learner` 或没有 `aglc.apikey` 时**才出登记表单；**有了就只显示「当前学习者 + 切换」**。
- **「切换」是唯一的出口**——它清掉 `aglc.learner` / `aglc.apikey` / `aglc.goal`，回到登记那张表单。**服务端不认「登出」**（令牌自包含，撤销靠重签发），但**界面得能走人**。
- **登录先问再存**（ADR-0077）：手里那把先去问 `/learners/me`，问成了才存——**一把错的密钥不能顶掉原来那个学习者**。

### 3. 六个旧 URL 全部保留、不重定向

`/ui/index.html`、`/ui/dashboard.html`、`/ui/diagnosis.html`、`/ui/plan.html`、`/ui/progress.html`、`/ui/session.html` 继续可用。**重定向了就是「旧地址没了」**——演示指南与 CI 都在点这些地址。

**其余五页仍是次级视图**：它们各自的身份表单与重复的「接下来」区块留到第二期再收拾。

## 后果

- 好处：**一屏回答三个问题**（我在哪儿 / 下一步做什么 / 刚发生了什么）；**闭环连成一条线**，学习者不用自己在六页之间找；**身份只问一次**。
- 代价：**导轨的状态是读法**——后端字段变了，六段的判定要跟着改；它不是后端保证的事实。
- 代价：**首页脚本比原来长**（渲染六段），而 `index.html` 仍是一个原生脚本页面（ADR-0062）——**没有构建步骤，也就没有拆包**。
- 未做：**第二期**（五页的身份表单改成只读上下文条、去掉重复的「接下来」区块）与**第三期**（诊断与计划并进旅程）。

## 被否掉的方案

- **新端点「学习台」**——`GET /dashboard` 已经一屏拿齐，再加一个端点就是把同一份事实存两处（ADR-0015）；
- **首页重定向到看板**——旧地址就没了，演示指南与 CI 都在点它；
- **导轨状态让后端给**——六段是**界面上的读法**，不是领域事实；放后端就是给读模型再加一个派生字段；
- **进首页就自动开始会话**——会话有副作用，那是替学习者做决定（ADR-0081）。

## 接入说明

见 [`docs/product/ui-plan.md`](../../product/ui-plan.md)、[`docs/engineering/domain.md`](../../engineering/domain.md) §4.54。
学习笔记见 [`docs/learning/topics/83-ui-home-station.md`](../../learning/topics/83-ui-home-station.md)。

## 相关

- 界面页面之间要带上下文:[ADR-0081](0081-review-link-and-params.md)
- 身份只问一次与登录入口:[ADR-0077](0077-login-and-conversation-access.md)
- 静态页 + 原生脚本:[ADR-0062](0062-learning-ui.md)
- 界面进 CI、真浏览器点:[ADR-0076](0076-ui-in-ci.md)
- 同一个事实不放两处:[ADR-0015](0015-learning-domain-boundaries.md)
