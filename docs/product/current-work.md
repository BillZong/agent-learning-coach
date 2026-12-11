# 当前工作

> 更新：2026-12-10 ｜ 本页是「上一轮做到哪、这一轮做什么」的唯一权威

## 1. 上一轮报告（Day 91 · 事件流凭票开）

范围由用户直接指定（2026-12-10）：**任务端点的事件流换成前端票据方案**——**推翻 Day 89 的「fetch 读流」**（ADR-0093 曾把「票据」列在被否方案里）。**验收标准在下面逐条列出。**

交付五项：

1. **票据夹**（`api/tickets.py`，新）：`TicketStore.issue` / `redeem`——**兑换即作废**（先 pop 再校验 ✓✓）、**60 秒过期** ✓✓、**只换一条任务的事件流** ✓✓、**三种错同一个 401** ✓✓（不建枚举口 ✓✓）；票面 `token_urlsafe(32)`，**不带任何身份信息** ✓✓；签发时顺手清过期票 ✓✓。
2. **两步端点**：`POST /tasks/{task_id}/events/ticket`（`_task_principal`——**换票那一步照样验归属** ✓✓）+ `GET /tasks/{task_id}/events?ticket=`（`_ticket_principal`——**先验票 401，再看任务 404** ✓✓）。顺手删掉已无人用的 `_ensure_task_exists` ✓✓。
3. **前端回到 `EventSource`**：`app.js` 的 `streamEvents` 改成「先 `api()` 换票、再 `new EventSource`」；新增 `TASK_EVENT_KINDS` / `QUIESCENT_EVENT_KINDS`；**删掉手写的帧解析** ✓✓。计划页不再用 `AbortController`——到收尾种类由 helper 关流 ✓✓。
4. **测试**：`tests/test_event_tickets.py`（新，5 条，假时钟 ✓✓）、`tests/test_async_api.py` 改事件流用例 + 3 条新的、`tests/test_api_auth.py` 换成「换票也要凭证」+「没票开不了流」；`docs/architecture/api-protection.md` 多一行、守卫名单 +1——**对账测试继续绿** ✓✓。
5. **文档**：ADR-0095（含**单进程假设**与「票为什么能进 URL 而密钥不能」✓✓）、ADR-0093 标注被推翻 ✓✓、`api.md` §5、`domain.md` §4.59、`architecture.md` 端点数 36 → 40 ✓✓。

验收八条逐条对照：

| # | 验收标准 | 结果 |
| --- | -------- | ---- |
| 1 | 事件流凭票开：没票 401、有票 200，`Last-Event-ID` 续传照旧 | ✓ `test_the_event_stream_needs_a_ticket`、`test_event_stream_reports_the_whole_lifecycle`、`test_event_stream_resumes_from_the_last_event_id` |
| 2 | 换票要凭证：没凭证 / 别人的任务 401，自己的 200 + `{ticket, expires_at}` | ✓ `test_minting_a_ticket_for_another_learners_task_is_401`、`test_minting_a_ticket_for_your_own_task_works`（store 层） |
| 3 | 票一次性：同一张票第二次 401 | ✓ `test_a_ticket_can_only_be_used_once`（HTTP）+ 单测 |
| 4 | 票绑定任务：A 的票开 B 的流 401 | ✓ `test_a_ticket_is_bound_to_its_task` |
| 5 | 票会过期 | ✓ `test_a_ticket_expires`（假时钟，11 秒后） |
| 6 | 票面不带身份 | ✓ `test_a_ticket_carries_no_identity` |
| 7 | 前端回到 `EventSource`：计划页调整流程真浏览器走通、**没有失败请求** | ✓ `test_the_plan_page_adjusts_a_plan_through_the_event_stream`（**401 会记进 `screen.failures`** ✓✓） |
| 8 | 表与对账跟上；`make ci` 全绿；密钥不进 URL | ✓ 40 个端点、事件流那行守卫改成 `_ticket_principal`；`make ci` EXIT=0 |

数字（2026-12-10 实测）：

| 项 | 数 |
| --- | --- |
| 源文件 | 130（**+1**：`api/tickets.py`） |
| 测试文件 | 102（**+1**：`tests/test_event_tickets.py`） |
| 领域层模块 | 31（**未变**——票据是传输层，不进领域层 ✓✓） |
| HTTP 端点 / router | **40** / 13（**+1**：换票端点） |
| 收集到的用例 | 2270 |
| 全量本地 | 2227 passed、43 skipped |
| 覆盖率 | 95%（缺 696 行 / 13596 行；分母 +65：票据夹与两条端点） |
| ADR | 95（索引 95 行） |
| 主题笔记 | 91（索引 91 行） |
| 每日记录 | 87 |

与上一轮（Day 90）报告的差异：

- **收集到的用例 2258 → 2270（+12）**：票据单测 +5、异步接口 +3、鉴权 +1、文档链接 +3（ADR-0095、主题笔记 91、day-091.md）。
- **全量本地 2215 → 2227 passed（+12）**、43 skipped 未变。
- **源文件 129 → 130**、**测试文件 101 → 102**、**HTTP 端点 39 → 40**、**ADR 94 → 95**、**主题笔记 90 → 91**、**每日记录 86 → 87**。
- 领域层模块 31、router 13 未变。

验证（最后一次改动之后跑的）：

- `make ci` → **EXIT=0**；**2227 passed、43 skipped**；覆盖率 **95%**
- `pytest tests/test_event_tickets.py` → **5 passed**
- `pytest tests/test_async_api.py tests/test_api_auth.py tests/test_event_tickets.py` → **59 passed**
- `AGLC_REQUIRE_BROWSER=1 … pytest tests/test_ui_browser.py` → **35 passed**
- `uv run --frozen --group dev pytest tests/test_docs_links.py` → **342 passed**
- `examples/async_task.py` 实跑 → 换票 → 开流 → 重连（再换票）全通

未做（**明确写下来的边界**）：

- **票存在进程内**——**多 worker 部署要换方案**（ADR-0095 §单进程假设 ✓✓）；部署是一个 uvicorn 进程，所以现在成立 ✓✓。
- **「哪些事件种类算收尾」写了两处**（`app.js` 的 `QUIESCENT_EVENT_KINDS` 与任务类型的 `is_quiescent`）——**少关一次会 401，会被浏览器用例抓到** ✓✓；ADR 记了这笔账 ✓✓。
- **没有自动重连**：断了就结束，要重订就再换一张票 ✓✓（ADR-0095 §3 ✓✓）。

## 2. 这一轮计划（Day 92 起）：待定

**上一轮（Day 91）已交付**（见 §1）：事件流凭票开——**一次性、60 秒、一条任务**的票 + 原生 `EventSource`。

**这一轮做什么由用户定**。已经核到的事实：

- 界面：`docs/product/ui-plan.md` **四期全部已交付**——**再改界面按 ADR-0086 先出方案**。
- 安全：端点清单与策略**有对账测试守着**（ADR-0094）；事件流凭票开（ADR-0095）；**票是进程内的**——多 worker 要先决定换哪条路（共享存储 / 无状态签名票）。
- 欠账台账：[`docs/product/open-issues.md`](open-issues.md)。

**规矩不变**：**验收标准先定**、**界面改造先出方案**（ADR-0086 §4）、**同类漏项主动审计**（Day 87–90 连续六处 ✓✓）、**被推翻的决定要在旧 ADR 里标出来**（Day 91 ✓✓）。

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
| **第四期已交付** | 旅程常驻四步；「接下来」并进第三步；第 4 步只讲这次作答（Day 86 已交付，见 §1） | **别把旅程改回「排完让位」**；下一轮的方向在 §2 |
| **`POST /submissions` 的凭证校验补上了**（Day 87 · ADR-0091） | 之前无凭证提交不存在的题返回 **404 而不是 401**；现在没凭证 / 密钥不对 / 与请求体 `learner_id` 不一致都是 **401** | **别退回「先看资源再认证」**——那是存在性探针；也**别把「拿别人密钥提交别人」当成要拒的**（凭证就是身份，ADR-0070 §1） |
| **四条同类漏项补齐了**（Day 88 · ADR-0092） | 之前 `POST /goals`、`POST /sessions`、`GET /sessions`、`GET /diagnoses/{id}` 都是学习者的数据却不验凭证 | 补法与提交那条一样（`_principal` + `_same_learner`），**语义定的是「建目标、开会话也要先有学习者」**；**别再让表跑在代码前面**——反向路径要有用例守着 |
| **任务端点补上了**（Day 89 · ADR-0093） | 之前提交、读任务、事件流、叫停、回答确认都不验凭证 | **规则住在处理器里**（`TaskHandler.owner_of`）——**只有处理器知道自己主体的形状** ✓✓；**别再给 Task 加字段**（存储负载是全局版本号）✗✗；**事件流改用 `fetch` 读**（`EventSource` 带不了头）✓✓ |
| **课程层是有意留开的** | 建课、登记练习、生成练习、读课程、列练习、读评分标准都不验凭证 | ADR-0070 §5 明说「课程是共享材料--「谁能往课程里加题」是另一个问题」；**这是有理由的，不是漏** |
| 判定词表只有一份了 | 旅程与会话页共用 `app.js` 的 `GRADING_LABELS` 与 `renderFeedback`（Day 86 统一，会话页本地那份删了） | **别在某一页里再抄第三份**（ADR-0015） |

## 4. 计划文件的状态

- iCloud `Agent Learning Coach Plan.md`（仓库外，不进 git）：已补 Day 67–83（§7）与 §6 验收勾选；逐条清单以仓库 ADR 与主题笔记为准。
- Day 84 的执行计划：已执行完，产物即上一轮 §1 的文件表；计划本身是会话级文件，不入库。
- Day 85 的执行计划：`local://ui-phase-three-plan.md`（会话级文件，不入库）——含验收标准、方案与验证命令；**验收标准已同步到本页并已逐条对照**（见 §1）。
- Day 86 的执行计划：`local://ui-phase-four-plan.md`（会话级文件，不入库）——十条验收标准、方案与验证命令；**验收标准已同步到本页并已逐条对照**（见 §1）。
- Day 87 的修复：没有单独的计划文件（一条欠账，范围与验收标准就直接写在 §2→§1）；**验收标准已逐条对照**（见 §1）。
- Day 88 的修复：同样没有单独的计划文件（同一类欠账的收尾，范围与验收标准写在 §2→§1）；**验收标准已逐条对照**（见 §1）。
- Day 89 的定案：同样没有单独的计划文件（范围与验收标准写在 §2→§1）；**验收标准已逐条对照**（见 §1）。
- Day 90 的定案：同样没有单独的计划文件（范围与七条验收标准写在 §2→§1）；**验收标准已逐条对照**（见 §1）。
- Day 91 的定案：范围由用户直接指定（票据方案），**验收八条写在 §1 并逐条对照**；没有单独的计划文件。
- `docs/product/ui-plan.md`：**四期全部已交付**（2026-12-08 / 2026-12-09 / 2026-12-10 / 2026-12-10）——**界面按学习动线重做到此收口**；下一轮若继续改界面，按 ADR-0086 先出方案。

## 5. 数字怎么现查

现查命令只写在 [`docs/README.md`](../README.md) §4——同一个事实不放两处（ADR-0015）。
