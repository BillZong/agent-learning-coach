# 当前工作

> 更新：2026-12-10 ｜ 本页是「上一轮做到哪、这一轮做什么」的唯一权威

## 1. 上一轮报告（Day 86 · 练习与评估并进旅程）

上一轮的范围由 `docs/product/ui-plan.md` §8 定下：第四期把**「练一道」与「看评估」搬进首页旅程**。三个岔路口由用户定案（旅程常驻四步、「接下来」并进第三步；练计划里下一个还没学会的单元；评估单列第 4 步）。**前三期已交付**（见 §3）。

交付七项：

1. **旅程常驻四步**（`ui/index.html`）：`#journey` 不再按「有没有计划」隐藏——没计划时前两步（诊断 / 计划）可做；有计划时它们**收成一行摘要**（`#journey-plan`：「诊断已提交 · 计划第 N 版 · M 个单元 · 看完整计划」），后两步（练一道 / 看评估）出现。**ADR-0090 取代了 ADR-0089 §1 的「排完让位」**，ADR-0089 里已标注被取代。
2. **「接下来」并进第三步**：`#next-block` 整块删掉；单元名、第几天、预计分钟、「去会话页学它」都搬进第三步——**同一个单元只说一次**（ADR-0015）。
3. **练的那一道跟着计划走**：第三步拿 `lastBoard.next_step`（`kind == "unit"`）的点去 `POST /exercises/generate`（`type=choice` + `difficulty=basic`）——**不出输入框、不手抄标识**（ADR-0081）；**不新增端点**。
4. **提交与评估**：选一个选项 → `POST /submissions`（服务端一次做完 提交 → 评估 → 证据 → 进度，ADR-0027）→ 反馈存会话级变量 → `loadStation()` 刷新看板 → 第 4 步重画这次结论（判定 / 得分 / 反馈 / 逐维度）。**掌握度与进度只写回导轨与「知识点」段**。
5. **判定词表与评估渲染只有一份**：`app.js` 新增导出 `renderFeedback(node, data)`；会话页改用 `GRADING_LABELS` 与它，本地那份「对了 / 不对」删掉（ADR-0015）。
6. **样式去重**：`.choice` / `.choices` / `.criterion` / `.bar` 从 `session.html` 的内联样式搬进 `app.css`，两页共用。
7. **测试与文档**：`tests/test_ui_browser.py` 新增五条、改三条（排完计划不再让位、摘要文案、首页一屏改看第三步）；ADR-0090（+ ADR-0089 标注被取代）、主题笔记 `86-ui-journey-practice.md`、`domain.md` §4.57、`architecture.md` §4.2、`ui-plan.md` §8、`demo-guide.md`、`examples/seed_demo.py` 提示。

数字（2026-12-10 实测）：

| 数字 | 值 |
| --- | --- |
| 源文件 | 129（**未变**——这一期只碰界面与测试） |
| 测试文件 | 100 |
| 领域层模块 | 31（`core/learning/` 下不含 `__init__.py`） |
| 收集到的用例 | 2216 |
| 全量本地 | 2173 passed、43 skipped（**含真浏览器**，`AGLC_REQUIRE_BROWSER=1`） |
| `make ci` | **EXIT=0**（fmt-check / lint / typecheck / test-cov / eval / build） |
| 界面用例 | 34（`tests/test_ui_browser.py`） |
| 覆盖率 | 94.83%（缺 698 行 / 13505 行） |
| ADR | 90（索引 90 行） |
| 主题笔记 | 86（索引 86 行） |
| HTTP 端点 / router | 37 / 13（**未变**——这一期不新增端点） |

与上一轮（Day 85）报告的差异：

- **收集到的用例 2208 → 2216**（+8）：**界面用例 +5**（本轮新增五条），**`tests/test_docs_links.py` +3**（ADR-0090、主题笔记 86、本地每日记录 `docs/learning/daily/day-086.md`）。
- **全量本地 2165 → 2173 passed**：+8，与上面一致。
- **ADR 89 → 90**、**主题笔记 85 → 86**。
- **源文件 129、领域层模块 31、HTTP 端点 37、覆盖率 94.83% 都没变**——这一轮没有改 Python 源码，只改界面与测试（覆盖率的分母也照旧）。

验证（2026-12-10 实测）：

- `AGLC_REQUIRE_BROWSER=1 uv run --frozen --group dev --group browser pytest -q tests/test_ui_browser.py` → **34 passed**（无 skip，Chromium 真跑）；
- `AGLC_REQUIRE_BROWSER=1 uv run --frozen --group dev --group browser pytest -q` → **2173 passed、43 skipped**（43 条是 PostgreSQL 契约用例，本机没有 `AGLC_TEST_DSN`）；
- `make ci` → **EXIT=0**；
- `make test-cov` → **94.83%**（覆盖率闸门 90% 过）。

**验收十条逐条对照**：

| # | 验收 | 证据 |
| --- | ---- | ---- |
| 1 | 旅程常驻四步；**有计划时前两步收成摘要、后两步可做** | `test_the_journey_keeps_going_after_the_plan` + `test_the_journey_shows_up_when_the_goal_has_no_plan`（前半：没计划时前两步可做） |
| 2 | **「接下来」并进第三步**：单元名 / 天数 / 分钟 / 去会话页 / 出题，只说一次 | `test_the_journey_keeps_going_after_the_plan`（`#next-block` 计数 0；`#journey-next` 含「闭包」；`#journey-practice-meta` 非空）+ `test_the_home_page_shows_the_whole_loop_on_one_screen`（改看 `#journey-next`） |
| 3 | **题目对着 `next_step` 那个点**；答案不外泄 | `test_the_journey_practices_and_assesses`（请求 `point_ids == ["k2"]`；响应里没有 `correct_choices` / `expected_answer`） |
| 4 | **作答 → 提交 → 服务端一次走完**，当场拿到判定 / 得分 / 反馈 | `test_the_journey_practices_and_assesses`（第 4 步出现判定、「分」、「次尝试」） |
| 5 | **评估是第 4 步**；掌握度与进度不在这一步重复 | 同上（第 4 步只有这次结论）+ 第 6 条两条用例断言「知识点」段更新 |
| 6 | **答对推进、答错不动进度但留证据** | `test_a_right_answer_moves_the_plan_forward`（该点「已学会」、下一步前移）/ `test_a_wrong_answer_leaves_the_progress_alone`（仍「未开始」，但有掌握度估计） |
| 7 | **导轨「练习」「评估」两段变 done** | `test_a_right_answer_moves_the_plan_forward`（`#rail li.done` 含两段） |
| 8 | **旅程无身份输入、不自动开始会话** | `test_the_journey_practices_without_starting_a_session`（`POST /sessions` 计数 0）+ `test_the_journey_does_not_ask_who_you_are` |
| 9 | **mock 也能练**（判定确定） | 上面四条练习用例都跑在 mock 上 |
| 10 | **六个旧 URL 全保留**；会话页仍能自己出题提交；`make ci` 全绿 | `test_the_six_old_urls_still_work_without_redirects`（未改）+ `test_the_session_page_can_generate_an_exercise`（未改）+ `make ci` |

未做：**调整（改计划）还没有首页内的对应动作**；诊断页 / 计划页 / 会话页没有深链到旅程的某一步；**旅程第 4 步的评估是会话级状态**——刷新就没了（持久的掌握度与证据在导轨与「知识点」段）；**`POST /submissions` 仍没有凭证校验**（记进 §3，单独开一轮）。


## 2. 这一轮计划（Day 87 起）：待定

**第四期已交付**（见 §1）。`docs/product/ui-plan.md` §8 的四期全部完成——**界面按学习动线重做的方案到此收口**。

这一轮做什么**尚未定**——**先由用户定方向**。下面只列**已经清楚的事**：

- **界面四条线都在**：学习台（ADR-0087）、五页上下文条（ADR-0088）、首页内旅程（ADR-0089）、练习与评估并进旅程（ADR-0090）。**六段导轨仍然是全局的那条线**（ADR-0087）；**旅程只管动作**（ADR-0090 §1）。
- **还没做完的界面欠账**：调整（改计划）还没有首页内的对应动作；诊断页 / 计划页 / 会话页没有深链到旅程的某一步；旅程第 4 步的评估是**会话级状态**——刷新就没了（持久的掌握度与证据在导轨与「知识点」段）。
- **一个既有洞**：`POST /submissions` 没有凭证校验（无凭证提交不存在的题返回 **404 而不是 401**），与 ADR-0070 的表不一致——**单独开一轮修**（加 `_principal` + `_same_learner`，并把既有不带凭证的用例一起改）。
- **硬约束不变**：静态页 + 原生脚本、无构建步骤（ADR-0062）；界面只用公开端点；答案不外泄（ADR-0063）；页面之间传上下文不靠人抄（ADR-0081）；资源地址带内容指纹（ADR-0085）；界面进 CI、真浏览器点（ADR-0076）；**六个旧 URL 全部保留、不重定向**（ADR-0087）；**身份只问一次**（ADR-0088）；**导轨六段是状态的唯一读法**（ADR-0087）。

**约定**：这一轮同样**先写验收标准再动代码**，并按 ADR-0086 的规矩**界面改造先出方案**（`docs/product/ui-plan.md` 续写或新开一篇）。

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
| **`POST /submissions` 没有凭证校验**（既有洞，2026-12-10 实测） | 无凭证提交不存在的题返回 **404 而不是 401**；可 ADR-0070 的表写着它受保护（请求体 `learner_id` 要与凭证一致） | **单独开一轮修**（加 `_principal` + `_same_learner`）；**别在界面期顺手改公开契约**——既有用例本来就不带凭证 |
| 判定词表只有一份了 | 旅程与会话页共用 `app.js` 的 `GRADING_LABELS` 与 `renderFeedback`（Day 86 统一，会话页本地那份删了） | **别在某一页里再抄第三份**（ADR-0015） |

## 4. 计划文件的状态

- iCloud `Agent Learning Coach Plan.md`（仓库外，不进 git）：已补 Day 67–83（§7）与 §6 验收勾选；逐条清单以仓库 ADR 与主题笔记为准。
- Day 84 的执行计划：已执行完，产物即上一轮 §1 的文件表；计划本身是会话级文件，不入库。
- Day 85 的执行计划：`local://ui-phase-three-plan.md`（会话级文件，不入库）——含验收标准、方案与验证命令；**验收标准已同步到本页并已逐条对照**（见 §1）。
- Day 86 的执行计划：`local://ui-phase-four-plan.md`（会话级文件，不入库）——十条验收标准、方案与验证命令；**验收标准已同步到本页并已逐条对照**（见 §1）。
- `docs/product/ui-plan.md`：**四期全部已交付**（2026-12-08 / 2026-12-09 / 2026-12-10 / 2026-12-10）——**界面按学习动线重做到此收口**；下一轮若继续改界面，按 ADR-0086 先出方案。

## 5. 数字怎么现查

现查命令只写在 [`docs/README.md`](../README.md) §4——同一个事实不放两处（ADR-0015）。
