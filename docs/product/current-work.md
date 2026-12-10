# 当前工作

> 更新：2026-12-10 ｜ 本页是「上一轮做到哪、这一轮做什么」的唯一权威

## 1. 上一轮报告（Day 89 · 任务的归属规则）

上一轮的范围由 §2 定下（2026-12-10，用户指定）：给任务端点定归属规则，再补凭证。**上一轮审出来**：任务端点都不验凭证，而任务里装的是学习者的计划与提案。

交付四项：

1. **规则住在处理器里**（`core/application/tasks.py`）：`TaskHandler` 协议长出 `owner_of(subject)`；`TaskService.owner_of(kind, subject)` 委派给处理器（未知种类 → 422）。**API 不认识主体的形状** ✓✓--与 ADR-0060 对称 ✓✓。
2. **自适应处理器实现它**（`core/application/adaptation_task.py`）：它的主体是**目标标识** → 目标的主人（`AdaptationService.owner_of`）。**不给 `Task` 加字段** ✓✓--存储负载是全局版本号 ✓✓--主人每次从主体解析 ✓✓。
3. **五个端点补凭证**（`api/routers.py`）：`_task_principal` 守卫（先认证 → 载入任务 → 解析主人 → 比对）；`POST /tasks` 在提交前比对主体主人——**不能替别人提交任务** ✗✗（401，**而且不建任务** ✓✓）。
4. **事件流也带凭证，而凭证只在头里**：`app.js` 新增 `streamEvents`（**`fetch` 读 SSE** ✓✓--`EventSource` 带不了 `Authorization` 头 ✗✗）；计划页的 `EventSource` 换成它。**协议没变** ✓✓（还是 SSE、还是 `Last-Event-ID`）✓✓。

数字（2026-12-10 实测）：

| 数字 | 值 |
| --- | --- |
| 源文件 | 129（**未变**） |
| 测试文件 | 100（**未变**） |
| 领域层模块 | 31（**未变**） |
| 收集到的用例 | 2247 |
| 全量本地 | 2203 passed、43 skipped（**含真浏览器**，`AGLC_REQUIRE_BROWSER=1`） |
| `make ci` | **EXIT=0** |
| 界面用例 | 35（`tests/test_ui_browser.py`） |
| 覆盖率 | 94.85%（缺 696 行 / 13531 行） |
| ADR | 93（索引 93 行） |
| 主题笔记 | 89（索引 89 行） |
| HTTP 端点 / router | 37 / 13（**未变**——这一轮只给既有端点加校验） |

与上一轮（Day 88）报告的差异：

- **新增 15 条用例**：鉴权 +8、界面 +1（计划页的调整流程）、`tests/test_async_api.py` 的六条任务用例改成带凭证用真目标、两个替身处理器补 `owner_of`（**协议的一部分，替身也得守** ✓✓）。
- **ADR 92 → 93**、**主题笔记 88 → 89**；**覆盖率分母 13510 → 13531**。
- 源文件 129、测试文件 100、HTTP 端点 37 / router 13 都没变。

验证（2026-12-10 实测）：

- `pytest tests/test_api_auth.py` → **32 passed**（24 + 本轮 8 条）；
- `pytest tests/test_async_api.py tests/test_tasks.py tests/test_adaptation_task.py tests/test_adaptation_reviews.py` → **64 passed**；
- `AGLC_REQUIRE_BROWSER=1 uv run --frozen --group dev --group browser pytest -q tests/test_ui_browser.py` → **35 passed**（无 skip）；
- `make ci` → **EXIT=0**；`make test-cov` → **94.85%**；
- `uv run --frozen --group dev python examples/async_task.py` → 三个学习者三把钥匙，全流程走通 ✓✓。

**验收八条逐条对照**：

| # | 验收 | 证据 |
| --- | ---- | ---- |
| 1 | **规则住在处理器里**（API 不认识主体的形状） | `TaskHandler.owner_of` + `TaskService.owner_of`；八条新用例都经它 |
| 2 | **五个端点都要凭证** | 八条新用例：提交 / 读 / 事件流 / 叫停 / 确认 × 没凭证 / 别人的 / 自己的 |
| 3 | **不能替别人提交任务，而且不建任务** | `test_submitting_a_task_for_another_learners_goal_is_401`（**计划版本数前后一样** ✓✓） |
| 4 | **SSE 也要凭证，凭证只在头里** | `app.js` 的 `streamEvents` + 计划页改造；**401 会记进 `screen.failures`** ✓✓ |
| 5 | **既有客户端照旧能跑** | `examples/async_task.py` 实跑 + `tests/test_async_api.py` |
| 6 | **任务机制一点没变**（状态机、幂等键、断线重连、提案漂移） | `test_tasks.py` / `test_adaptation_task.py` / `test_async_api.py`（**逻辑未改** ✓✓） |
| 7 | **浏览器覆盖这条流** | `test_the_plan_page_adjusts_a_plan_through_the_event_stream`（**今天之前没有** ✓✓） |
| 8 | **错误要分清**：未知 kind → 422；主体不是目标 → 404 | `test_unknown_task_kind_is_rejected` + `AdaptationService.owner_of` 的 NotFoundError |

未做：**端点清单与代码的对账**还欠着（课程层是**有意留开**的，ADR-0070 §5 ✓✓）；界面欠账见 §2。

## 2. 这一轮计划（Day 90 起）：端点保护范围总表--有意留开的也要写下来

**范围**（2026-12-10 用户指定）：把**有意留开的端点**列成一张表。**上一轮欠下的**：「端点清单与代码的对账还欠着——课程层是有意留开的，**但『有意留开的』没有列成一张表**，下一个人还得重新审一遍」✓✓。

### 已经核到的事实（2026-12-10 实测）

**39 个端点，29 个要凭证，10 个开放** ✓✓。开放的那 10 个分三类：

| # | 端点 | 为什么开放 |
| --- | ---- | ---------- |
| 1 | `GET /` | 学习台静态页 ✓✓--**还没有学习者** ✗✗ ✓✓ |
| 2 | `GET /health` | 健康检查 ✓✓--**不碰任何人的数据** ✓✓ ✓✓ |
| 3 | `POST /learners` | **登记那一刻还没有凭证** ✓✓--**凭证就是它给的** ✓✓ ✓✓ |
| 4 | `POST /courses` | 课程是共享材料 ✓✓（ADR-0070 §5）✓✓ |
| 5 | `GET /courses/{course_id}` | 同上 ✓✓ |
| 6 | `GET /exercises` | 课程范围的练习 ✓✓--**读共享材料** ✓✓ |
| 7 | `POST /exercises` | 同上（登记练习）✓✓ |
| 8 | `POST /exercises/generate` | 同上（生成练习）✓✓--**界面只用公开端点** ✓✓（ADR-0079）✓✓ |
| 9 | `GET /rubrics` | 课程范围的评分标准 ✓✓ |
| 10 | **`POST /goals/{goal_id}/exercises`** | **← 这条是漏项** ✗✗--**路径里有 goal_id，是目标作用域的写入，却完全开放** ✗✗--**任何人都能给别人的目标登记诊断题** ✗✗ ✓✓ |

**第 10 条是这张表的第一个收获** ✓✓--**把清单摊开，洞就露出来了** ✓✓--**这就是「对账」的价值** ✓✓。

**怎么枚举（留给新会话的命令）** ✓✓--**FastAPI 新版把路由包进 `_IncludedRouter`** ✗✗--**要递归走 `original_router.routes`** ✓✓；**判定「要不要凭证」要读端点函数的签名** ✓✓--**`inspect.signature(route.endpoint, eval_str=True)`** ✓✓（**`eval_str` 必须有**：模块有 `from __future__ import annotations`，注解是字符串 ✗✗）--**再从 `param.annotation.__metadata__` 里取 `Depends.dependency.__name__`** ✓✓（**`param.default` 在 Annotated 风格下是空的** ✗✗）。落在 `_principal` / `_goal_principal` / `_session_principal` / `_task_principal` 四个守卫上，就算「要凭证」 ✓✓。

### 验收标准（七条，全部可观察）

| # | 验收标准 | 怎么验 |
| --- | -------- | ------ |
| 1 | **有一张表**：每个端点一行--**方法 + 路径 + 作用域 + 要不要凭证 + 理由 + 何时重看** | `docs/architecture/api-protection.md` |
| 2 | **表与代码对账**：新增测试枚举应用的**全部**端点，逐一与表核对--**端点清单一致、策略一致**（端点多了少了都红） | `tests/test_api_protection.py` |
| 3 | **「要凭证」的判定不是靠读文档**--**测试从代码里读**（端点函数的 `Depends` 守卫），**不是靠表里的字** ✗✗ | 同上（守卫名取自代码：`_principal` / `_goal_principal` / `_session_principal` / `_task_principal`） |
| 4 | **漏项补上**：`POST /goals/{goal_id}/exercises` 加 `_goal_principal`--**目标作用域的写入要凭证** ✓✓（ADR-0070 §5）✓✓ | `tests/test_api_auth.py` +1 条（无凭证 401 / 别人的目标 401） |
| 5 | **表里的理由与 ADR-0070 §5 一致**：课程层是**有意留开的**，不是漏；**理由与「何时重看」都要写** ✓✓ | 表里每条开放端点都有理由与重看条件 |
| 6 | **文档与索引自洽**：`docs/README.md` 的目录地图加这一页；ADR-0094 + 主题笔记 90 + 索引 | `tests/test_docs_links.py` |
| 7 | **既有行为不变**：29 个受保护端点的行为一字不改；`make ci` 全绿 | 全量 |

**硬性配套**：**表是唯一的清单** ✓✓--**代码与表对账靠测试** ✓✓--**不靠人记得** ✓✓（ADR-0080 的老教训 ✓✓）。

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
- `docs/product/ui-plan.md`：**四期全部已交付**（2026-12-08 / 2026-12-09 / 2026-12-10 / 2026-12-10）——**界面按学习动线重做到此收口**；下一轮若继续改界面，按 ADR-0086 先出方案。

## 5. 数字怎么现查

现查命令只写在 [`docs/README.md`](../README.md) §4——同一个事实不放两处（ADR-0015）。
