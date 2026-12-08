# 当前工作

> 更新：2026-12-08 ｜ 本页是「上一轮做到哪、这一轮做什么」的唯一权威

## 1. 上一轮报告（Day 83 · 首页学习台）

上一轮的范围由 `docs/product/ui-plan.md` §8 定下：第一期只做**首页学习台**——首页一屏给出整个闭环、身份只问一次、**六个页面全部保留不动**。

交付六项：

1. `src/agent_learning_coach/ui/index.html` 整页重写为学习台：身份卡（无凭证出登记表单 / 有凭证出「当前学习者 + 切换」）→ 学习台（目标选择 + 课程 + 闭环六段导轨 + 下一步 + 到期复习 + 刚发生了什么 + 知识点 + 薄弱点）→ 目标列表 → 建课折叠区 → 新建目标折叠区。**`#logout` 删除**——「切换」是唯一的出口。
2. `src/agent_learning_coach/ui/assets/app.js` 末尾加三个导出：`sessionHref`（会话页链接）、`RAIL_SEGMENTS`（六段顺序）、`railStates`（六段状态 done / current / todo）。**模块顶层不碰 DOM**——`tests/test_ui.py` 用 node 直接 `import` 这个文件。原有导出一个都没改、没删。
3. `src/agent_learning_coach/ui/assets/app.css` 追加导轨样式（`#rail` / `.rail-step`），用现成变量，无动效、无新配色；指纹机制按 mtime 自动覆盖。
4. `tests/test_ui_browser.py` 改三处（`_make_course` 的折叠区选择器按标识点；两条登录用例改用「切换」，错的密钥现在断言「没有被存下」）、补四个用例（一屏、身份只问一次、链接不自动开始会话、六个旧 URL 不重定向），新增 `_seed_station` 造数助手。
5. 新增 ADR `docs/architecture/decisions/0087-ui-home-station.md` 与主题笔记 `docs/learning/topics/83-ui-home-station.md`；两处索引各追加一行。
6. `docs/engineering/domain.md` 新增 §4.54；`docs/product/ui-plan.md` §8 第一期标「已交付」；`docs/product/demo-guide.md` 首页那一行改成学习台的说明。

数字（2026-12-08 实测）：

| 数字 | 值 |
| --- | --- |
| 源文件 | 128 |
| 测试文件 | 99 |
| 领域层模块 | 31（`core/learning/` 下不含 `__init__.py`） |
| 收集到的用例 | 2183（其中界面 17 条） |
| 全量本地 | 2140 passed、43 skipped（**含真浏览器**，`AGLC_REQUIRE_BROWSER=1`） |
| `make ci` | 2140 passed、43 skipped（界面那 17 条真跑） |
| 界面用例 | 17（`tests/test_ui_browser.py`） |
| 覆盖率 | 94.82%（缺 694 行 / 13408 行） |
| ADR | 87（索引 87 行） |
| 主题笔记 | 83（索引 83 行） |
| HTTP 端点 / router | 36 / 13 |

与上一轮（Day 82）报告的差异：

- **收集到的用例 2176 → 2183**（+7）：**界面用例 +4**（本轮新增四条），**`tests/test_docs_links.py` +3**（它按 Markdown 文件参数化——本轮新增 ADR-0087、主题笔记 83，以及本地每日记录 `docs/learning/daily/day-083.md`；每日记录被 `.gitignore` 忽略，不入库，但测试扫的是工作区里的文件）。
- **全量本地 2140 passed** 与 Day 82 记的 2176 不可直接比：Day 82 那次的 2176 是**收集到的用例数**（含被跳过的 PostgreSQL 契约用例），今天的 2140 是**实际跑过的**条数。
- **领域层模块 31**（`core/learning/` 下不含 `__init__.py`）：**本轮没动 `core/`** ✓✓--**这个数字没变** ✓✓。
- **覆盖率 95.99% → 94.82%**：**这不是回归**——`--cov=agent_learning_coach` 只量 Python，**本轮改的三个文件（`index.html` / `app.js` / `app.css`）根本不在测量范围里**；实测基线（`git stash -u` 后同一条命令）是缺 696 行 / 94.81%，本轮缺 694 行 / 94.82%——**两行之差是 `docs/` 与 `tests/` 的连带变化**，**没有下降**。

验证（2026-12-08 实测）：

- `AGLC_REQUIRE_BROWSER=1 uv run --frozen --group dev --group browser pytest -q tests/test_ui_browser.py` → **17 passed**（无 skip，Chromium 真跑）；
- `uv run --frozen --group dev pytest -q tests/test_ui.py tests/test_docs_links.py` → **325 passed**（含 `test_every_page_script_parses` 与指纹 / no-store 四条）；
- `make ci` → **EXIT=0**（fmt-check / lint / typecheck / test-cov / eval / build，2140 passed、43 skipped、94.82%）；
- 全量本地（含真浏览器）→ **2140 passed、43 skipped**（43 条是 PostgreSQL 契约用例，本机没有 `AGLC_TEST_DSN`）。

**验收八条逐条对照**（`docs/product/current-work.md` 上一版 §2）：

| # | 验收 | 证据 |
| --- | ---- | ---- |
| 1 | 首页一屏给出六段导轨、下一步、到期复习、刚发生了什么、知识点与薄弱点 | `test_the_home_page_shows_the_whole_loop_on_one_screen`（6 段 / 2 done / 3 todo / current 含「学习」） |
| 2 | 身份只问一次；切换时清掉 `aglc.goal` 并回到登记 | `test_the_home_page_asks_who_you_are_only_once` |
| 3 | 「开始」跳 `session.html?learner=&course=`；「开始复习」带 `point=`；**不自动开始会话** | `test_the_home_links_start_the_session_without_starting_it` |
| 4 | 六个旧 URL 继续可用、不重定向 | `test_the_six_old_urls_still_work_without_redirects` |
| 5 | 状态全部来自现有响应，不新增端点、不新增字段 | `ui/assets/app.js` 的 `railStates` 只读 `board` 的既有字段；**`src/agent_learning_coach/api/**` 与 `core/**` 一律未动** |
| 6 | 界面测试新增用例覆盖第 1–4 条；`AGLC_REQUIRE_BROWSER=1` 下真跑 | 新增 4 条用例；上面那条命令 17 passed、**无 skip** |
| 7 | 指纹机制继续生效 | `tests/test_ui.py` 的指纹与 no-store 四条 325 passed 里全绿 |
| 8 | `make ci` 全绿 | EXIT=0 |

未做：**第二期**（五页的身份表单改成只读上下文条、去掉重复的「接下来」区块）与**第三期**（诊断与计划并进旅程）；`src/agent_learning_coach/api/**`、`src/agent_learning_coach/core/**`、`migrations/`、`pyproject.toml` 一律未动。

## 2. 这一轮计划（Day 84 起）：界面按学习动线重做 · 第二期

范围：`docs/product/ui-plan.md` §8 的第二期——**其余五页的身份表单改成只读上下文条、去掉重复的「接下来」区块**。**首页不动**（第一期已交付，见 §3）。

要动的五页：`diagnosis.html`、`plan.html`、`progress.html`、`session.html`、`dashboard.html`。它们的现状是**各挂一张全量六页导航，外加一个「接下来」区块**，而身份已经在 `localStorage` 里（ADR-0081）——**表单只是再问一遍**。

方向（还没定案，开工前先定）：

1. **身份表单 → 只读上下文条**：显示「当前学习者：<id>」+「切换」，没有凭证时才出表单；上下文从地址参数与 `localStorage` 读，不让人手抄。
2. **去掉重复的「接下来」区块**：每页底下那句「接下来做什么」与首页学习台的导轨重复——**同一个顺序不能放两处**（ADR-0015）；要么删掉，要么改成指向首页的链接。
3. **导航栏怎么办**：ui-plan §10 讨论点 ② 定的是「闭环导轨放顶栏一行」——第二期要不要把导轨也搬上那五页的顶栏，还是只留首页，**这一条要在开工前定**。

硬约束（改动必须在它们之内）：

- 静态页 + 原生脚本、无构建步骤（ADR-0062）；
- 界面只用公开端点（ADR-0062）；
- 答案不外泄（ADR-0063）；
- 页面之间传上下文不靠人抄（ADR-0081）；
- 资源地址带内容指纹（ADR-0085）；
- 界面进 CI、真浏览器点（ADR-0076）；
- **六个旧 URL 全部保留、不重定向**（ADR-0087）。

**验收标准要在开工前先定**——照第一期的办法写成可观察的条目（`docs/product/current-work.md` 上一版 §2 那八条的格式），定完再动代码。

开工方式：先在 plan 模式写 `local://<slug>-plan.md` 并 `propose`，再动 `ui/*.html` 与 `ui/assets/app.js`；不要直接改代码。

## 3. 不要回到老路

| 陷阱 | 现状证据 | 正确做法 |
| ---- | -------- | -------- |
| iCloud `Plan.md` 的逐条清单 | 原先停在 Day 66，§6 验收 46 项全未勾；2026-12-08 已补记并按证据勾选 | 逐条清单以仓库 ADR 与主题笔记为准；权威是本页 §2 |
| `docs/product/phase-5-acceptance.md` | Day 72 快照：三条未达成 | 已由 Day 73（S-2 + P5-5）、Day 74（技术总结）、Day 75（P5-7）消掉 |
| `docs/product/backlog-priority.md` | 日期 2026-12-03，T0 已空、T1/T2 等触发条件，没列界面重做 | 界面重做以本页 §2 为准；T1/T2 仍等触发条件 |
| `docs/product/roadmap.md` 的两个未勾项 | `- [ ] Agent Observability`、`- [ ] Agent 执行过程能够追踪` | 是真欠账，**不是**第一期范围，别顺手做 |
| `docs/learning/daily/*.md` | 被 `.gitignore` 忽略，换机器看不到 | 上一轮报告以本页 §1 为准 |
| 每日记录里的「明日」 | 是当时的下一步，不是权威 | 以本页 §2 为准 |
| `docs/product/ui-plan.md` 曾是提案 | 头部已改为「第一期已定案」（2026-12-08） | 不重新讨论 §10 |
| 首页学习台已经交付 | 第一期八条验收已过（Day 83，见 §1 的逐条对照） | **别重做首页**；下一轮是第二期 |
| 导轨六段的状态是界面的读法 | `ui/assets/app.js` 的 `railStates` 只读 `GET /dashboard` 的既有字段 | **后端字段变了要跟着改**；不要另造一个端点来存它（ADR-0087） |

## 4. 计划文件的状态

- iCloud `Agent Learning Coach Plan.md`（仓库外，不进 git）：已补 Day 67–83（§7）与 §6 验收勾选；逐条清单以仓库 ADR 与主题笔记为准。
- Day 83 的执行计划：已执行完，产物即 §1 的文件表；计划本身是会话级文件，不入库。
- `docs/product/ui-plan.md`：第一期已交付（2026-12-08），第二期与第三期待做。

## 5. 数字怎么现查

现查命令只写在 [`docs/README.md`](../README.md) §4——同一个事实不放两处（ADR-0015）。
