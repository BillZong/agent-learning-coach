# 当前工作

> 更新：2026-12-10 ｜ 本页是「上一轮做到哪、这一轮做什么」的唯一权威

## 1. 上一轮报告（Day 85 · 诊断与计划并进旅程）

上一轮的范围由 `docs/product/ui-plan.md` §8 定下：第三期把**诊断与计划并进首页内一段「旅程」**（目标没排好计划时在首页内做完），**诊断题由模型生成**。**前两期已交付**（见 §3）。

交付七项：

1. **新应用层服务 `src/agent_learning_coach/core/application/diagnosis_questions.py`**——`DiagnosticQuestionService` 编排「读目标 → 读课程 → 取点 → 调生成器 → 按内容推导的标识落库」。**领域层一行没改**（`core/learning/generation.py` 的 `ExerciseGenerator` 复用，Topic 21）。
2. **新端点 `POST /api/v1/goals/{goal_id}/exercises/generate`**：只认目标主人（别人的 → 401）；`point_ids` 不给就覆盖目标要求的全部点；**给的点必须在目标要求里且在课程里**（否则 404）；**同内容不重复入库**（第二次 200 而非 201）；模型调不通 → **503 + `generation_failed`**。
3. **mock 客户端加诊断题分支**（`api/app.py`）——按请求的难度与知识点出题，**题面必须提到该知识点名**（领域层的两层校验会查这一点，ADR-0021）。
4. **两个生成异常改成非 frozen**（`core/learning/generation.py` 的 `ExerciseGenerationError`、`core/learning/exercise_generation.py` 的 `PracticeExerciseGenerationError`）——**frozen 的异常挂不上 `__traceback__`**，框架接住时那一步直接崩，「模型挂了」变成空壳 500。**顺带修好了既有的练习生成端点**（同一个坑）。`api/errors.py` 补 `PracticeExerciseGenerationError` 的 503 处理器。
5. **首页长出「旅程」区块**（`ui/index.html`）：目标**没排好计划**时出现，第一步（出题 → 答题 → 自评「会 / 不会 / 未判定」→ 提交诊断）、第二步（排计划 → 概要 + 「看完整计划」链接）。**旅程用学习台已有的上下文，没有身份输入框；不自动开始会话**（ADR-0081）。
6. **`ui/assets/app.js` 追加四个导出**：`VERDICT_LABELS` / `GRADING_LABELS` / `VERDICT_BY_GRADING` / `GRADING_BY_VERDICT`——**诊断页与旅程共用同一份「自评 ↔ 判定 ↔ 依据」的映射**（同一个事实不放两处，ADR-0015）。诊断页原来的本地副本删掉。
7. **测试**：`tests/test_ui_browser.py` 新增五条旅程用例；`tests/test_diagnosis_questions_api.py` 新建六条接口用例。**文档**：ADR-0089、主题笔记 85、`domain.md` §4.56、`architecture.md`、`ui-plan.md` §8、`demo-guide.md`、`examples/seed_demo.py` 提示。

数字（2026-12-10 实测）：

| 数字 | 值 |
| --- | --- |
| 源文件 | 129 |
| 测试文件 | 99 |
| 领域层模块 | 31（`core/learning/` 下不含 `__init__.py`） |
| 收集到的用例 | 2208 |
| 全量本地 | 2165 passed、43 skipped（**含真浏览器**，`AGLC_REQUIRE_BROWSER=1`） |
| `make ci` | **EXIT=0**（fmt-check / lint / typecheck / test-cov / eval / build） |
| 界面用例 | 29（`tests/test_ui_browser.py`） |
| 覆盖率 | 94.83%（缺 698 行 / 13505 行） |
| ADR | 89（索引 89 行） |
| 主题笔记 | 85（索引 85 行） |
| HTTP 端点 / router | 37 / 13 |

与上一轮（Day 84）报告的差异：

- **收集到的用例 2194 → 2208**（+14）：**界面用例 +5**（本轮新增五条旅程用例），**接口用例 +6**（新建 `tests/test_diagnosis_questions_api.py`），**`tests/test_docs_links.py` +3**（本轮新增 ADR-0089、主题笔记 85 与本地每日记录 `docs/learning/daily/day-085.md`）。
- **全量本地 2151 → 2165 passed**：+14，与上面一致。
- **源文件 128 → 129**：新增 `core/application/diagnosis_questions.py` ✓✓--**领域层模块仍是 31** ✓✓--**`core/learning/` 一行没改** ✓✓ ✓✓。
- **HTTP 端点 36 → 37**：新增一条生成端点 ✓✓。
- **覆盖率 94.82% → 94.83%**（缺 694 行 / 13408 行 → 698 行 / 13505 行）：本轮新增的应用层服务与端点都带测试，**新增的行基本被覆盖** ✓✓。

验证（2026-12-10 实测）：

- `AGLC_REQUIRE_BROWSER=1 uv run --frozen --group dev --group browser pytest -q tests/test_ui_browser.py` → **29 passed**（无 skip，Chromium 真跑）；
- `AGLC_REQUIRE_BROWSER=1 uv run --frozen --group dev --group browser pytest -q` → **2165 passed、43 skipped**（43 条是 PostgreSQL 契约用例，本机没有 `AGLC_TEST_DSN`）；
- `make ci` → **EXIT=0**（fmt-check / lint / typecheck / test-cov / eval / build）；
- `make test-cov` → **94.83%**（覆盖率闸门 90% 过）。

**验收十条逐条对照**：

| # | 验收 | 证据 |
| --- | ---- | ---- |
| 1 | 目标没排好计划时首页出现「旅程」；**已经排好计划的目标不出现它** | `test_the_journey_shows_up_when_the_goal_has_no_plan` |
| 2 | 旅程第一步为**每个要求点**各生成一道题（返回列表，每道带 `point_id`） | `test_the_journey_generates_a_question_for_every_point`（两道题、题面带知识点名）+ `test_generating_covers_every_point_the_goal_asks_for` |
| 3 | 每道题填答案 + 选「会 / 不会 / 未判定」→ 提交；**判「会」的那条带依据** | `test_the_journey_records_the_diagnosis`（诊断多一份、两条判定、known 那条有依据） |
| 4 | 点「排一份计划」→ 首页出现计划概要 + 「看完整计划」链接 | `test_the_journey_makes_a_plan` |
| 5 | **判「会」的点不进计划范围，判「不会」的进** | `test_the_journey_makes_a_plan`（计划单元里没有 k1、有 k2） |
| 6 | 旅程排完让位；导轨「诊断」「计划」变 done、「学习」段成为 current | `test_the_journey_makes_a_plan`（`#rail li.done` 恰 2 条、含「诊断」「计划」；`#rail li.current` 恰 1 条、含「学习」） |
| 7 | 六个旧 URL 全部保留、不重定向；诊断页与计划页仍能各自完成 | `test_the_six_old_urls_still_work_without_redirects`（未改）+ 诊断页 / 计划页原有用例（未改） |
| 8 | 新端点契约：只认目标主人（401）；`point_ids` 不给就覆盖全部点；**同内容不重复入库**（200 而非 201）；模型调不通给有意义的错误 | `test_generating_for_somebody_elses_goal_returns_401`、`test_generating_covers_every_point_the_goal_asks_for`、`test_the_same_questions_are_not_stored_twice`、`test_a_failing_model_gives_a_meaningful_error` |
| 9 | mock 也能出题：题目难度与要求一致、题面提到该知识点 | `test_the_mock_client_can_produce_questions` |
| 10 | 旅程不引入身份输入；**不自动开始会话** | `test_the_journey_does_not_ask_who_you_are`（`#journey` 里没有身份输入框；`POST /api/v1/sessions` 计数为 0） |

未做：**旅程只管「诊断 → 计划」两步**（练习、评估、调整仍在别的页）；旅程里的题不能重生成（标识由内容推导，重生成拿回同一条是刻意的）；诊断页与计划页没做旅程的深链。


## 2. 这一轮计划（Day 86 起）：练习与评估并进旅程（第四期）

**方向已定**（2026-12-10，用户定案）：把「练一道」与「看评估」搬进首页旅程。三个岔路口一并定了：

- **旅程常驻四步**：诊断 → 计划 → 练一道 → 看评估；做完的步骤收成一行摘要；**「接下来」并进第三步**（同一个单元只说一次）。
- **练计划里下一个还没学会的单元**：不给输入框，不手抄知识点标识。
- **评估单列第 4 步**：判定 / 得分 / 反馈 / 逐维度（与导轨六段里的「练习」「评估」对齐）。

这改掉 **ADR-0089 §1 的「旅程排完就让位」**——交付时记进 ADR-0090，并把 ADR-0089 的那条规则标成被取代。

**已经核到的事实**（2026-12-10 实测，mock 判官）：

- 一次提交，服务端把「提交 → 评估 → 证据 → 进度」全做完（ADR-0027）——**练习与评估是一次动作的两面**；
- 答对：该点变「已学会」、掌握度估计出现、看板「下一步」前移；答错：**进度不动，但证据与掌握度估计照样留下**（证据不等于进度，ADR-0018）；
- 选择题的判定是确定性的（mock 下也产证据）；题型用**选择题**、难度 basic（ADR-0079：题型与难度由调用方决定）；
- `POST /exercises/generate`（课程范围）与 `POST /submissions` 都现成——**这一期不新增端点**（ADR-0015：同一机制不造第二个）；
- **顺手核到一个既有洞**：`POST /submissions` 现在**没有凭证校验**（无凭证提交不存在的题返回 404 而不是 401），与 ADR-0070 的表不一致。**本期不修**（改的是公开契约、会影响既有用例），记进 §3 待办，单独开一轮。

### 验收标准（十条，全部可观察）

| # | 验收标准 | 怎么验 |
| --- | -------- | ------ |
| 1 | **旅程常驻四步**：选定目标后首页上「旅程」一直在，按 诊断 → 计划 → 练一道 → 看评估 四步排开；没计划时前两步可做，有计划时前两步**收成一行摘要**、后两步可做 | `test_the_journey_keeps_going_after_the_plan`（有计划的目标 `#journey` 仍在、四步都在、1/2 步是摘要） |
| 2 | **「接下来」并进第三步**：独立的「接下来」区块不再出现；「计划里下一个还没学会的单元」这件事**只说一次**——在第三步：单元名、第几天 / 预计分钟、去会话页学它的链接、出一道练习 | `test_the_journey_step_three_carries_the_next_unit`（`#next-block` 不显示；第三步含单元名与天数 / 分钟） |
| 3 | **练的那道题对着「下一步」那个点**：不让人手填标识——旅程拿 `GET /dashboard` 的 `next_step` 去出题（`POST /exercises/generate`，选择题 / 基础难度）；**答案不外泄** | 浏览器用例断言请求里 `point_ids == [next_step.point_id]`；接口侧既有用例继续断言响应体没有 `correct_choices`（ADR-0063） |
| 4 | **作答与提交在旅程里一次走完**：选一个选项 → 提交（`POST /submissions`）→ 服务端一次做完 提交 → 评估 → 证据 → 进度（ADR-0027），页面当场拿到判定、得分、反馈 | `test_the_journey_practices_and_assesses`（提交后第 4 步出现判定 / 得分 / 反馈） |
| 5 | **评估是第 4 步**：这次的判定（对 / 错 / 判不了）、得分、反馈文本、逐维度（有评分标准时）；掌握度与进度**不在这一步重复贴数字**——它们写回导轨与「知识点」段 | 同第 4 条 + 断言「知识点」段该点更新（不另抄一份掌握度） |
| 6 | **答对往前推、答错不动进度——两种都留证据**：答对 → 该点变「已学会」、看板「下一步」换成下一个单元、掌握度估计出现；答错 → 该点仍是「未开始」，但证据与掌握度估计照样留下（分数低） | `test_a_right_answer_moves_the_plan_forward`、`test_a_wrong_answer_leaves_the_progress_alone` |
| 7 | **导轨跟着走**：练过一道之后，导轨「练习」「评估」两段变 done（有点有证据、有点有掌握度估计） | 第 6 条的两条用例都断言 `#rail li.done` 含「练习」「评估」 |
| 8 | **旅程不引入身份输入、不自动开始会话**：旅程里没有学习者 / 课程 / 目标输入框；全程不调 `POST /sessions`（会话有副作用，ADR-0081）——学习仍在会话页 | `test_the_journey_practices_without_starting_a_session`（旅程里无身份输入框；`POST /sessions` 计数为 0） |
| 9 | **mock 也能练、CI 不需要真模型**：默认 mock 客户端出选择题并判定（判定确定）；演示与 CI 都不断 | 第 4–7 条用例本身就跑在 mock 上；`test_the_mock_client_can_produce_questions` 既有用例不变 |
| 10 | **六个旧 URL 全部保留、不重定向**；诊断页、计划页仍能各自完成；**会话页仍能自己出题与提交**（次级视图，练习流程不动）；`make ci` 全绿，资源指纹与 `no-store` 继续生效 | `test_the_six_old_urls_still_work_without_redirects`（不变）+ 会话页原有用例（不变）+ `make ci` |

**硬约束（一条不少）**：静态页 + 原生脚本、无构建步骤（ADR-0062）；界面只用公开端点；答案不外泄（ADR-0063）；页面之间传上下文不靠人抄（ADR-0081）；资源地址带内容指纹（ADR-0085）；界面进 CI、真浏览器点（ADR-0076）；六个旧 URL 全部保留、不重定向（ADR-0087）；身份只问一次（ADR-0088）；**导轨六段仍是状态的唯一读法**（ADR-0087）——旅程只加动作，不再造一条状态线。

**开工方式**：按 ADR-0086 §4「代码另开一轮」——**验收标准与方案先定，代码等用户说「开工」再动**。执行计划见 `local://ui-phase-four-plan.md`（会话级文件，不入库）。

## 3. 不要回到老路

| 陷阱 | 现状证据 | 正确做法 |
| ---- | -------- | -------- |
| iCloud `Plan.md` 的逐条清单 | 原先停在 Day 66，§6 验收 46 项全未勾；2026-12-08 已补记并按证据勾选 | 逐条清单以仓库 ADR 与主题笔记为准；权威是本页 §2 |
| `docs/product/phase-5-acceptance.md` | Day 72 快照：三条未达成 | 已由 Day 73（S-2 + P5-5）、Day 74（技术总结）、Day 75（P5-7）消掉 |
| `docs/product/backlog-priority.md` | 日期 2026-12-03，T0 已空、T1/T2 等触发条件，没列界面重做 | 界面重做以本页 §2 为准；T1/T2 仍等触发条件 |
| `docs/product/roadmap.md` 的两个未勾项 | `- [ ] Agent Observability`、`- [ ] Agent 执行过程能够追踪` | 是真欠账，**不是**这一期范围，别顺手做 |
| `docs/learning/daily/*.md` | 被 `.gitignore` 忽略，换机器看不到 | 上一轮报告以本页 §1 为准 |
| 每日记录里的「明日」 | 是当时的下一步，不是权威 | 以本页 §2 为准 |
| `docs/product/ui-plan.md` §10 的讨论点 | 已在第一期定案（2026-12-08） | 不重新讨论 §10 |
| 首页学习台已经交付 | 第一期八条验收已过（Day 83） | **别重做首页**；下一轮是第三期 |
| **五页的上下文条已经交付** | 第二期十条验收已过（Day 84，见 §1 的逐条对照） | **别把身份表单加回去**；下一轮是第三期 |
| 导轨六段的状态是界面的读法 | `ui/assets/app.js` 的 `railStates` 只读 `GET /dashboard` 的既有字段 | **后端字段变了要跟着改**；不要另造一个端点来存它（ADR-0087） |
| 上下文条的目标可能只显示标识 | 两样都齐时不问 `GET /goals/{goal_id}`，拿不到目标陈述 | 这是有意的取舍（ADR-0088 §2）；**不要为了显示陈述就多发一次请求** |
| **第三期已交付** | 旅程落在首页内；诊断题由新增端点用模型生成（Day 85 已交付，见 §1 的逐条对照） | **别重做旅程**；下一轮的界面欠账在 §2 的清单里 |
| 诊断题生成器早就有了 | `core/learning/generation.py` 的 `ExerciseGenerator`（Topic 21）**现在有端点调它了**（Day 85） | **复用它，不要重写**（ADR-0079 的教训） |
| 冻结的异常挂不上 `__traceback__` | 两个生成异常改成非 frozen（Day 85）；frozen 的异常会让框架接住时直接崩 | **新增的异常别写 `frozen=True`** |
| 「自评 ↔ 判定 ↔ 依据」的映射 | `ui/assets/app.js` 导出四张表，诊断页与旅程共用 | **别在某一页里另写一份**（ADR-0015） |
| **第四期方向已定**（2026-12-10） | 旅程常驻四步、练习对象 = 计划的下一个单元、评估单列第 4 步（见 §2） | **别把旅程改回「排完让位」**；代码等用户说「开工」再动（ADR-0086 §4） |
| **`POST /submissions` 没有凭证校验**（既有洞，2026-12-10 实测） | 无凭证提交不存在的题返回 **404 而不是 401**；可 ADR-0070 的表写着它受保护（请求体 `learner_id` 要与凭证一致） | **单独开一轮修**（加 `_principal` + `_same_learner`）；**别在界面期顺手改公开契约**——既有用例本来就不带凭证 |
| 判定词表有两份 | `session.html` 自己一份 `verdictLabels`（对了 / 不对 / 判不了），`app.js` 有 `GRADING_LABELS`（对 / 错 / 判不了） | 同一事实两份词；第四期把练习搬进旅程时**顺手统一到 `app.js`**，别在旅程里再抄第三份（ADR-0015） |

## 4. 计划文件的状态

- iCloud `Agent Learning Coach Plan.md`（仓库外，不进 git）：已补 Day 67–83（§7）与 §6 验收勾选；逐条清单以仓库 ADR 与主题笔记为准。
- Day 84 的执行计划：已执行完，产物即上一轮 §1 的文件表；计划本身是会话级文件，不入库。
- Day 85 的执行计划：`local://ui-phase-three-plan.md`（会话级文件，不入库）——含验收标准、方案与验证命令；**验收标准已同步到本页并已逐条对照**（见 §1）。
- Day 86 的执行计划：`local://ui-phase-four-plan.md`（会话级文件，不入库）——含十条验收标准、方案、关键文件与验证命令；**验收标准已同步到本页 §2**。
- `docs/product/ui-plan.md`：三期全部已交付（2026-12-08 / 2026-12-09 / 2026-12-10）；**第四期已定案、待开工**（ADR-0086 §4：代码另开一轮）。

## 5. 数字怎么现查

现查命令只写在 [`docs/README.md`](../README.md) §4——同一个事实不放两处（ADR-0015）。
