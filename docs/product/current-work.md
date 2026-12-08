# 当前工作

> 更新：2026-12-08 ｜ 本页是「上一轮做到哪、这一轮做什么」的唯一权威

## 1. 上一轮报告（Day 82 · 文档的入口层与分层主线）

上一轮的范围由四个问题定下：界面只出方案、代码不动；文档做入口层并修陈旧事实；架构按分层主线重写。

交付八项：

1. 新增 `docs/README.md`——`docs/` 的入口（路由表 + 目录地图 + 数字现查命令 + 已知坏味道）。
2. `docs/architecture/architecture.md` 整篇重写（567 行 → 252 行）：四层各写「装什么、不装什么、依赖谁」，Agent 运行时与界面作为两个卫星；删掉四处过时说法（旧文档里说模型与 SQL 适配器还没交付、资源被分成五类、ADR 只有 68 条）。
3. `docs/technical-summary.md` 头部改为 Day 82 / 范围 Day 1–81，删掉快照免责段；证据行、§5 表、§7 边界表、§9 地图重算；删掉已交付的 P5-7 与 Docker 两行。
4. 新增 `docs/product/ui-plan.md`。
5. 新增 ADR `docs/architecture/decisions/0086-docs-index-and-layered-core.md` 与主题笔记 `docs/learning/topics/82-docs-index-and-layered-core.md`。
6. 两处索引自洽：ADR 索引 86 行 ↔ 86 个文件；主题笔记索引 82 行 ↔ 82 篇；删掉重复的 `0084` 行与 Day 80 行，Day 51/53 改指真笔记，删掉两份 stub 模板。
7. `docs/engineering/domain.md` 新增 §4.53；§6「未覆盖」里九条已被兑现的条目改写或删除。
8. `docs/product/roadmap.md` 与根 `README.md` 追加指向。

数字（2026-12-07 实测；2026-12-08 复核，只有用例数变了，见下）：

| 数字 | 值 |
| --- | --- |
| 源文件 | 128 |
| 测试文件 | 99 |
| 领域层模块 | 31 |
| 用例 | 2176（本地）/ 2097（CI） |
| 覆盖率 | 96%（95.99%） |
| ADR | 86 |
| 主题笔记 | 82 |
| 每日记录 | 78（本地，不入库） |
| HTTP 端点 / router | 36 / 13 |
| CI 作业 | 5 |
| Agent 评估套件 | 5（17 条用例） |

与计划的一处差异：PostgreSQL 适配器是 **18 个**（`grep -cE '^class Postgres' src/agent_learning_coach/core/storage/postgres.py`），计划里写 20。

用例数与 Day 82 报告的差异（2026-12-08 实测）：2175 → **2176**，因为本轮新增了 `docs/product/current-work.md`，`tests/test_docs_links.py` 按 Markdown 文件参数化，多出一条用例；CI 只算入库的 Markdown，同样多一条（2096 → 2097）。其余数字未变。

验证：`make ci` EXIT=0（2175 passed、95.99%）；`tests/test_docs_links.py` 313 passed；两处索引自洽；219 份入库文档全部可达；现行文档里陈旧事实零命中；提交 `fbfe5e0` + `eba2661`；CI run `47962287426` 五个作业全绿（Lint & Format / Typecheck / Test / Build / Docker (Linux)）。

本轮（2026-12-08）复核：`make ci` EXIT=0（2176 passed、95.99%，真实 PostgreSQL 18）；`tests/test_docs_links.py` 314 passed；219 份入库文档从 `docs/README.md` 全部可达；陈旧事实零命中。

未做：界面代码；`src/`、`tests/`、`examples/`、`migrations/`、`pyproject.toml` 一律未动。

## 2. 这一轮计划（Day 83 起）：界面按学习动线重做 · 第一期

范围：`docs/product/ui-plan.md` 第一期——首页学习台 + 身份只问一次 + 闭环动线；**六个页面全部保留不动**。

ui-plan §10 的四个讨论点已按默认定案（2026-12-08）：首页一屏 + 五页下钻；闭环导轨放顶栏一行；诊断与计划先留独立页（第三期再并）；六个旧 URL 全部保留可用、不重定向。

硬约束（改动必须在它们之内）：

- 静态页 + 原生脚本、无构建步骤（ADR-0062）；
- 界面只用公开端点（ADR-0062）；
- 答案不外泄（ADR-0063）；
- 页面之间传上下文不靠人抄（ADR-0081）；
- 资源地址带内容指纹（ADR-0085）；
- 界面进 CI、真浏览器点（ADR-0076）。

不需要新端点：`GET /dashboard`、`GET /learners/{id}/goals`、`POST /sessions`、`POST /submissions`、`GET /reviews/due`、`POST /tasks/{id}/confirmation`。

开工方式：先在 plan 模式写 `local://<slug>-plan.md` 并 `propose`，再动 `ui/*.html` 与 `ui/assets/app.js`；不要直接改代码。

第一期验收（八条，全部可观察）：

1. `/ui/index.html` 一屏同时给出：当前学习者（可切换）、当前目标与课程、闭环六段导轨（诊断 → 计划 → 学习 → 练习 → 评估 → 调整，标出当前段）、下一步（`next_step` 标题 + 理由 + 「开始」）、到期复习（n 个点 + 「开始复习」）、刚发生了什么（`changes` 摘要）、知识点与薄弱点。
2. 没有 `aglc.learner` / `aglc.apikey` 时首页显示登记表单；有了只显示「当前学习者 + 切换」，切换时清掉 `aglc.goal` 并回到登记。
3. 「开始」跳 `session.html?learner=&course=`，「开始复习」跳 `session.html?learner=&course=&point=`；**不自动开始会话**。
4. 六个旧 URL（`index` / `dashboard` / `diagnosis` / `plan` / `progress` / `session`）继续可用，不重定向。
5. 导轨与卡片的状态全部来自现有响应（`GET /dashboard` 的 `next_step` / `plan` / `changes` / `due_reviews` / `points` / `weaknesses` + `GET /learners/{id}/goals` 的 `status`），不新增端点、不新增字段。
6. `tests/test_ui_browser.py` 新增用例覆盖第 1–4 条；`AGLC_REQUIRE_BROWSER=1` 下必须真跑（缺浏览器就红，不许跳）。
7. 指纹机制继续生效：`app.js?v=<sha256 前 12 位>`，页面 `no-store`。
8. `make ci` 全绿。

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

## 4. 计划文件的状态

- iCloud `Agent Learning Coach Plan.md`（仓库外，不进 git）：已补 Day 67–82（§7）与 §6 验收勾选；逐条清单以仓库 ADR 与主题笔记为准。
- Day 82 的执行计划：已执行完，产物即 §1 的文件表；计划本身是会话级文件，不入库。
- `docs/product/ui-plan.md`：第一期已定案（2026-12-08）。

## 5. 数字怎么现查

现查命令只写在 [`docs/README.md`](../README.md) §4——同一个事实不放两处（ADR-0015）。
