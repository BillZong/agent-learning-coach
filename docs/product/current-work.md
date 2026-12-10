# 当前工作

> 更新：2026-12-10 ｜ 本页是「上一轮做到哪、这一轮做什么」的唯一权威

## 1. 上一轮报告（Day 87 · 提交作答要有凭证）

上一轮的范围由 §2 定下（2026-12-10，用户指定）：给 `POST /submissions` 补凭证校验。**ADR-0070 §5 的表里一直写着它受保护，代码里漏了**——无凭证提交返回 404 而不是 401。

交付三项：

1. **端点**（`api/routers.py`）：`submit_answer` 加 `principal: Annotated[LearnerId, Depends(_principal)]`，处理器第一句 `_same_learner(principal, LearnerId(body.learner_id))`——**复用 ADR-0070 的实现，不手写比较**（ADR-0015）。依赖在处理器之前解析：**没凭证时连「题存不存在」都不说**（401 而不是 404）。
2. **测试**（`tests/test_api_auth.py` +4）：没凭证 401 / 密钥不对 401 / 自己的凭证写别人的 `learner_id` 401 / **没凭证 + 不存在的题也是 401**。**既有调用方一条都不用改**——`tests/support.py` 的 `authenticate` 把凭证挂在客户端上、`examples/seed_demo.py` 带 `headers`、界面的 `api()` 有密钥就加头；`test_interaction_api` / `test_dashboard_api` / 界面 34 条补完校验后全绿。
3. **文档**：ADR-0091、ADR-0070 §5 补注（**同表里 `POST /goals`、`POST /sessions`、`GET /sessions` 至今仍没做**）、主题笔记 87、`current-work.md` §3 台账（那三条记成待办）。

数字（2026-12-10 实测）：

| 数字 | 值 |
| --- | --- |
| 源文件 | 129（**未变**） |
| 测试文件 | 100（**未变**） |
| 领域层模块 | 31（**未变**） |
| 收集到的用例 | 2223 |
| 全量本地 | 2179 passed、43 skipped（**含真浏览器**，`AGLC_REQUIRE_BROWSER=1`） |
| `make ci` | **EXIT=0** |
| 界面用例 | 34（**未变**） |
| 覆盖率 | 94.83%（缺 698 行 / 13506 行） |
| ADR | 91（索引 91 行） |
| 主题笔记 | 87（索引 87 行） |
| HTTP 端点 / router | 37 / 13（**未变**——这一轮只给既有端点加校验） |

与上一轮（Day 86）的差异：

- **新增 7 条用例**：鉴权 +4、`tests/test_docs_links.py` +3（ADR-0091、主题笔记 87、本地 `day-087.md`）。
- **ADR 90 → 91**、**主题笔记 86 → 87**；**覆盖率的分母 13505 → 13506**——新增的那一行被测试覆盖，缺的行数仍是 698。
- 源文件 129、测试文件 100、HTTP 端点 37 / router 13 都没变。

验证（2026-12-10 实测）：

- `pytest tests/test_api_auth.py` → **15 passed**（11 + 本轮 4 条）；
- `pytest tests/test_interaction_api.py tests/test_dashboard_api.py tests/test_api.py tests/test_ui.py tests/test_docs_links.py` → **399 passed**；
- `AGLC_REQUIRE_BROWSER=1 uv run --frozen --group dev --group browser pytest -q tests/test_ui_browser.py` → **34 passed**（无 skip）；
- `make ci` → **EXIT=0**；`make test-cov` → **94.83%**。

**验收六条逐条对照**：

| # | 验收 | 证据 |
| --- | ---- | ---- |
| 1 | 没有凭证提交 → **401** | `test_submitting_without_a_credential_is_401` |
| 2 | 凭证无效 → **401** | `test_submitting_with_a_wrong_key_is_401` |
| 3 | 自己的凭证 + 请求体里别人的 `learner_id` → **401** | `test_submitting_for_another_learner_is_401` |
| 4 | 凭证对、学习者对 → **照旧 201**，反馈不变 | `test_submitting_an_answer_returns_feedback`（逻辑未改）+ 界面 34 条 |
| 5 | **先认证再看资源**：没凭证 + 不存在的题也是 401 | `test_submitting_an_unknown_exercise_without_a_credential_is_401` |
| 6 | **界面照旧能练**（提交自动带凭证） | `test_the_journey_practices_and_assesses`、`test_the_journey_practices_without_starting_a_session` 等 34 条真浏览器用例 |

未做：`POST /goals`、`POST /sessions`、`GET /sessions` 三处同类漏项（记进 §3，单独一轮）；界面那几项欠账见 §2。

## 2. 这一轮计划（Day 88 起）：待定

**上一轮已交付**（见 §1）。这一轮做什么**尚未定**——**先由用户定方向**。已经清楚的事：

- **三条同类漏项**：`POST /goals`、`POST /sessions`、`GET /sessions` 在 ADR-0070 §5 的表里写着受保护，代码里没有——**补法与 Day 87 相同**（`_principal` + `_same_learner`），但要先定语义：**创建目标要不要先有学习者**（现在是：有凭证才能建，请求体里的 `learner_id` 必须是自己）。
- **界面欠账**：调整（改计划）还没有首页内的对应动作；诊断页 / 计划页 / 会话页没有深链到旅程的某一步；旅程第 4 步的评估是**会话级状态**——刷新就没了（持久的掌握度与证据在导轨与「知识点」段）。
- **硬约束不变**：静态页 + 原生脚本、无构建步骤（ADR-0062）；界面只用公开端点；答案不外泄（ADR-0063）；页面之间传上下文不靠人抄（ADR-0081）；资源地址带内容指纹（ADR-0085）；界面进 CI、真浏览器点（ADR-0076）；六个旧 URL 全部保留（ADR-0087）；身份只问一次（ADR-0088）；导轨六段是状态的唯一读法（ADR-0087）；**学习者作用域的端点要凭证**（ADR-0070——Day 87 补齐了提交那一条）。

**约定**：同样**先写验收标准再动代码**；界面改造按 ADR-0086 先出方案。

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
| **同一类漏项还有三处**（2026-12-10 审出） | `POST /goals`、`POST /sessions`、`GET /sessions` 在 ADR-0070 §5 的表里写着受保护，代码里没有 | **单独开一轮修**；先定「创建目标要不要先有学习者」的语义 |
| 判定词表只有一份了 | 旅程与会话页共用 `app.js` 的 `GRADING_LABELS` 与 `renderFeedback`（Day 86 统一，会话页本地那份删了） | **别在某一页里再抄第三份**（ADR-0015） |

## 4. 计划文件的状态

- iCloud `Agent Learning Coach Plan.md`（仓库外，不进 git）：已补 Day 67–83（§7）与 §6 验收勾选；逐条清单以仓库 ADR 与主题笔记为准。
- Day 84 的执行计划：已执行完，产物即上一轮 §1 的文件表；计划本身是会话级文件，不入库。
- Day 85 的执行计划：`local://ui-phase-three-plan.md`（会话级文件，不入库）——含验收标准、方案与验证命令；**验收标准已同步到本页并已逐条对照**（见 §1）。
- Day 86 的执行计划：`local://ui-phase-four-plan.md`（会话级文件，不入库）——十条验收标准、方案与验证命令；**验收标准已同步到本页并已逐条对照**（见 §1）。
- Day 87 的修复：没有单独的计划文件（一条欠账，范围与验收标准就直接写在 §2→§1）；**验收标准已逐条对照**（见 §1）。
- `docs/product/ui-plan.md`：**四期全部已交付**（2026-12-08 / 2026-12-09 / 2026-12-10 / 2026-12-10）——**界面按学习动线重做到此收口**；下一轮若继续改界面，按 ADR-0086 先出方案。

## 5. 数字怎么现查

现查命令只写在 [`docs/README.md`](../README.md) §4——同一个事实不放两处（ADR-0015）。
