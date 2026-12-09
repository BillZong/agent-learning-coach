# 当前工作

> 更新：2026-12-09 ｜ 本页是「上一轮做到哪、这一轮做什么」的唯一权威

## 1. 上一轮报告（Day 84 · 五页的只读上下文条）

上一轮的范围由 `docs/product/ui-plan.md` §8 定下：第二期只做**其余五页的身份表单改成只读上下文条、去掉重复的「接下来」区块**。**首页不动**（第一期已交付，见 §3）。

交付六项：

1. `src/agent_learning_coach/ui/assets/app.js` 末尾加五个导出：`hasCredential`（学习者与密钥两样都有）、`resolveContext`（地址参数优先，其次 `aglc.goal`；**只在缺学习者或课程时才问 `GET /goals/{goal_id}`**）、`renderContext`、`renderNoCredential`、`switchLearner`（清三样、跳回学习台）。**模块顶层不碰 DOM**——`tests/test_ui.py` 用 node 直接 `import` 这个文件。原有导出一个都没改、没删。
2. 五个页面（`diagnosis` / `plan` / `progress` / `session` / `dashboard`）各加一段**逐字相同**的上下文条标记（当前学习者 / 目标 / 课程 + 「回学习台」+ 「刷新」+ 「切换」）与一个同构的 `start()`；**身份输入框（`#learner-id` / `#course-id` / `#goal-id` / `#load`）全部删掉**。**会话页的 `#point-id` 留着**——学哪个点是学习者选的，不是身份。**正文藏进 `#page-body`，没凭证时整块隐藏且不发任何请求**。
3. 诊断 / 计划 / 会话三页底部的**静态「接下来」整块删掉**（连同 `#progress-link` 与 `refreshProgressLink`）；**进度页与看板的 `#next-step` 是数据段，两个都留着**。**闭环六段导轨只在首页**，五页靠上下文条上的「回学习台」回去。
4. `src/agent_learning_coach/ui/assets/app.css` 补一条 `[hidden] { display: none !important; }`——**`.actions` 是 `display: flex`，它盖掉了 `hidden` 属性**。
5. `tests/test_ui_browser.py` 改八处（四个助手 + 四条用例）、补七个用例（五页上下文条、无凭证隐藏、切换回学习台、静态「接下来」没了、导轨只在首页、坏凭证说人话、刷新会重新加载），新增进页助手 `_open_with_context`（**先回学习台，它会记住目标**）。
6. 新增 ADR `docs/architecture/decisions/0088-ui-context-bar.md` 与主题笔记 `docs/learning/topics/84-ui-context-bar.md`；两处索引各追加一行。`docs/engineering/domain.md` 新增 §4.55 并改 §4.35.1；`docs/architecture/architecture.md` 六页表补上下文说明；`docs/product/ui-plan.md` §8 第二期标「已交付」；`docs/product/demo-guide.md` 六页表与三步说明；`examples/seed_demo.py` 的打印说明。

数字（2026-12-09 实测）：

| 数字 | 值 |
| --- | --- |
| 源文件 | 128 |
| 测试文件 | 99 |
| 领域层模块 | 31（`core/learning/` 下不含 `__init__.py`） |
| 收集到的用例 | 2194（其中界面 24 条） |
| 全量本地 | 2151 passed、43 skipped（**含真浏览器**，`AGLC_REQUIRE_BROWSER=1`） |
| `make ci` | **EXIT=0**（fmt-check / lint / typecheck / test-cov / eval / build） |
| 界面用例 | 24（`tests/test_ui_browser.py`） |
| 覆盖率 | 94.82%（缺 694 行 / 13408 行） |
| ADR | 88（索引 88 行） |
| 主题笔记 | 84（索引 84 行） |
| HTTP 端点 / router | 36 / 13 |

与上一轮（Day 83）报告的差异：

- **收集到的用例 2183 → 2194**（+11）：**界面用例 +7**（本轮新增七条），**`tests/test_docs_links.py` +4**（它按 Markdown 文件参数化——本轮新增 ADR-0088、主题笔记 84、本地每日记录 `docs/learning/daily/day-084.md`，以及仓库根的 `DAY_84_PLAN.md`）。
- **全量本地 2140 → 2151 passed**：+11，与上面收集数的变化一致。
- **领域层模块 31**、**源文件 128**、**测试文件 99**：**本轮没动 `core/`** ✓✓--**这三个数字没变** ✓✓。
- **覆盖率 94.82%，与上一轮持平**（同样缺 694 行 / 13408 行）：本轮改的全是 `ui/**` 与 `tests/**`——**`--cov=agent_learning_coach` 只量 Python**，Python 侧一行没动 ✓✓。

验证（2026-12-09 实测）：

- `AGLC_REQUIRE_BROWSER=1 uv run --frozen --group dev --group browser pytest -q tests/test_ui_browser.py` → **24 passed**（无 skip，Chromium 真跑）；
- `AGLC_REQUIRE_BROWSER=1 uv run --frozen --group dev --group browser pytest -q` → **2151 passed、43 skipped**（43 条是 PostgreSQL 契约用例，本机没有 `AGLC_TEST_DSN`）；
- `make ci` → **EXIT=0**（fmt-check / lint / typecheck / test-cov / eval / build）；
- `make test-cov` → **2151 passed、43 skipped、94.82%**（覆盖率闸门 90% 过）。

**验收十条逐条对照**：

| # | 验收 | 证据 |
| --- | ---- | ---- |
| 1 | 五页无身份输入框，代之以只读上下文条（学习者 / 目标 / 课程 + 回学习台 + 刷新 + 切换）；**会话页 `#point-id` 仍是输入框** | `test_the_five_pages_show_the_context_without_asking`（断言 `input#learner-id, input#course-id, input#goal-id, select#goal-id, #load` 计数为 0） |
| 2 | 上下文来源：地址参数优先，其次 `aglc.goal`；**齐了自动加载**，不需要点「看」 | `test_the_progress_page_reads_the_context_from_the_address`、`test_the_progress_page_also_takes_a_goal` |
| 3 | 没凭证只显示一行提示、正文隐藏、不发请求；**凭证失效（401）也回到这一行**；上下文不全显示「还没有目标」并带去学习台的链接 | `test_the_five_pages_hide_everything_without_a_credential`、`test_the_page_says_what_to_do_without_a_key`、`test_a_wrong_key_makes_a_page_say_so` |
| 4 | 五页的「切换」清三样后跳回 `/ui/index.html` | `test_switching_from_a_page_goes_back_to_the_station` |
| 5 | 诊断 / 计划 / 会话三页静态「接下来」与 `#progress-link` 删掉；**进度页与看板的 `#next-step` 都留着** | `test_the_static_next_step_blocks_are_gone` |
| 6 | 导轨只在首页；五页带「回学习台」链接 | `test_the_rail_lives_only_on_the_home_page` |
| 7 | 六个旧 URL 全部保留、不重定向 | `test_the_six_old_urls_still_work_without_redirects`（未改） |
| 8 | 标题与导航第一条统一叫「学习台」；演示指南与文档同步 | 六页导航第一条 + `index.html` 的 `<title>`；`docs/product/demo-guide.md` 六页表与三步说明已改 |
| 9 | 界面测试新增七条覆盖第 1–6 条 + 「刷新会重新加载」；`AGLC_REQUIRE_BROWSER=1` 下真跑 | 新增七条用例；上面那条命令 **24 passed、无 skip** |
| 10 | 指纹机制继续生效；`make ci` 全绿 | `tests/test_ui.py` 的指纹与 no-store 四条全绿；`make ci` EXIT=0 |

未做：**第三期**（诊断与计划并进旅程）；`src/agent_learning_coach/api/**`、`src/agent_learning_coach/core/**`、`migrations/`、`pyproject.toml` 一律未动。

## 2. 这一轮计划（Day 85 起）：界面按学习动线重做 · 第三期

范围：`docs/product/ui-plan.md` §8 的第三期——**诊断与计划并进旅程**（目标未排好时在首页内完成）。**前两期已交付**（见 §1 与 §3）。

要动的：**首页学习台**（`ui/index.html`）与**诊断页 / 计划页**的关系——诊断与计划现在是独立的两页，学习者从学习台导轨点过去、填完再回来。**第三期要回答的是**：诊断与计划要不要合成首页里的一段旅程，目标没排好时能不能在首页内做完。

方向（还没定案，**开工前先定**）：

1. **诊断与计划并进旅程**：是「诊断 → 计划」合成首页里的一个流程（选目标 → 答几题 → 看排出来的计划），还是保留独立页但由首页的导轨一路带着走。
2. **诊断题从哪儿来**：诊断页的题现在要手写（`#create-exercise`）或调模型生成；**旅程里的诊断题从哪儿来，决定了这一期的后端工作量**。
3. **没排好计划时首页显示什么**：现在首页的「下一步」在计划为空时退化成「先做一次诊断」；并进旅程之后这一段要不要变成可点的动作。

硬约束（改动必须在它们之内）：

- 静态页 + 原生脚本、无构建步骤（ADR-0062）；
- 界面只用公开端点（ADR-0062）；
- 答案不外泄（ADR-0063）；
- 页面之间传上下文不靠人抄（ADR-0081）；
- 资源地址带内容指纹（ADR-0085）；
- 界面进 CI、真浏览器点（ADR-0076）；
- **六个旧 URL 全部保留、不重定向**（ADR-0087）；
- **身份只问一次**（ADR-0088）——**别把身份表单加回任何一页**。

**验收标准要在开工前先定**——照前两期的办法写成可观察的条目（本页 §1 那十条的格式），定完再动代码。

开工方式：先在 plan 模式写 `local://<slug>-plan.md` 并 `propose`，再动 `ui/*.html` 与 `ui/assets/app.js`；不要直接改代码。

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

## 4. 计划文件的状态

- iCloud `Agent Learning Coach Plan.md`（仓库外，不进 git）：已补 Day 67–83（§7）与 §6 验收勾选；逐条清单以仓库 ADR 与主题笔记为准。
- Day 84 的执行计划：已执行完，产物即 §1 的文件表；计划本身是会话级文件，不入库。
- `docs/product/ui-plan.md`：第一期与第二期已交付（2026-12-08 / 2026-12-09），第三期待做。

## 5. 数字怎么现查

现查命令只写在 [`docs/README.md`](../README.md) §4——同一个事实不放两处（ADR-0015）。
