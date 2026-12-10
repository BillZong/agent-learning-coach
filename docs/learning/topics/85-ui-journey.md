# Topic: 诊断与计划并进旅程

> Day 85 ｜ Phase 5 · Productization & Delivery ｜ 主教材：—（本阶段无主教材章节） ｜ 外部参考：— ｜ 状态：已完成

## 1. Engineering Question

学习台已经有了「下一步」，但目标还没排好计划时那个「下一步」只是一句话——要答一道诊断题，先得有一道题（**诊断题只能手写**），而核心层的生成器早就有了却**没有任何端点调它**。怎么把「建目标 → 有计划」这段路在首页内走完？

## 2. Primary Reading

- 本项目 [ADR-0089](../../architecture/decisions/0089-ui-journey.md)：诊断与计划并进旅程——首页内走完两步；
- [`docs/product/ui-plan.md`](../../product/ui-plan.md)：界面按学习动线重做的方案与分期；
- 本项目 [ADR-0079](../../architecture/decisions/0079-exercise-generation-entry.md)：练习的生成入口——机制有、端点无的那一条；
- 本项目 [ADR-0021](../../architecture/decisions/0021-structured-generation.md)：诊断题生成——两层校验、拦截与重试；
- 本项目 [ADR-0088](../../architecture/decisions/0088-ui-context-bar.md)：五页的只读上下文条。

## 3. Cross References

| 来源 | 核心观点 | 与本轮的关系 |
| --- | --- | --- |
| [ADR-0021](../../architecture/decisions/0021-structured-generation.md) | 生成器早就有了 | **复用它**，不重写——重写就是两份规则 |
| [ADR-0023](../../architecture/decisions/0023-diagnostic-assessment.md) | 「不知道」是一等状态 | 未判定是「这次没覆盖这个点」，不是「会」也不是「不会」 |
| [ADR-0024](../../architecture/decisions/0024-learning-planning.md) | 计划范围 = 要求的点 ∪ 前置 − 已学会 | 旅程第二步不重写范围规则，直接用 `POST /goals/{id}/plan` |
| [ADR-0027](../../architecture/decisions/0027-application-services.md) | 诊断 → 进度 → 计划是一步 | 旅程第二步就调那个端点，不在页面里拼 |
| [ADR-0062](../../architecture/decisions/0062-learning-ui.md) | 界面只用公开端点 | 旅程调的是 `POST /goals/{id}/exercises/generate`，不是内部接口 |
| [ADR-0063](../../architecture/decisions/0063-learning-interaction.md) | 答案不外泄 | 生成的题带 `expected_answer` 供自评参照，但**界面不拿它当正确答案显示** |
| [ADR-0081](../../architecture/decisions/0081-review-link-and-params.md) | 页面之间传上下文不靠人抄 | 旅程用学习台已有的上下文，**不再问一遍身份** |
| [ADR-0087](../../architecture/decisions/0087-ui-home-station.md) | 六个旧 URL 全部保留 | 诊断页与计划页降为次级视图，**不重定向** |

## 4. Compare and Challenge

**「旅程」做成新的一页还是首页内一段。** 新的一页在结构上更干净（一个 URL 一件事），但**学习者刚建完目标就被扔到另一个页面，那还是「跳出首页」**——学习的动线是连续的，**动线被打断的地方就是学习者要自己记「我刚才到哪了」的地方**。首页内一段的好处是：**走完之后首页自己变成常态**（旅程让位，「下一步」接管），学习者不用知道该去哪。

**判据是「有没有计划」还是「有没有诊断」。** 诊断完了但计划没排，旅程**还在**——第二步还没做。**旅程的判据必须是「这个目标有没有计划」**，因为旅程要回答的是「接下来做什么」，而答案是「排计划」。用「有没有诊断」当判据会让页面在诊断完成后露出一个坏掉的第二步。

**题目入库还是临时生成。** 临时生成在页面上更轻，但**提交诊断时要有依据可引**（ADR-0023：没有依据的「会」不能支撑任何判定）——**临时题在提交那一刻就消失了**。所以题目要入库。**入库的标识由内容推导**，于是「再点一次生成」拿回同一条，**第二次是 200 而不是 201**——这不是幂等性的怪癖，是「重复生成是覆盖，不是追加」的语义（与练习生成端点同一套）。

**判「会」要不要依据。** 诊断页的现行契约是「判定与判官结论都是输入」——**判「会」必须有依据**（题 + 答案 + 自评），**判「不会」不需要**（它是「没覆盖」的诚实说法），**未判定也不需要**。**旅程沿用同一套**，不因为是新手流程就放松——**放松了就是两套契约**。

**异常要不要 frozen。** 两个生成异常原本是 `@dataclass(frozen=True)`。**frozen 的异常挂不上 `__traceback__`**——框架接住异常时会给它挂调用栈，那一步直接崩，于是「模型挂了」变成一个看不懂的 500。**这不是领域规则的改动**，是「异常必须能带调用栈」这条 Python 约束。**顺带修好了既有的练习生成端点**（同一个坑）。

**旅程要不要顺手把会话也开了。** 不要。**会话有副作用**（建记录、教练答一句），**自动开始就是替学习者做决定**（ADR-0081）。**旅程只管「诊断 → 计划」这两步**——练习、评估、调整仍在别处，六段导轨仍然是全局的那条线。

## 5. Engineering Practice

本轮七件事：

1. **新应用层服务 `core/application/diagnosis_questions.py`**：`DiagnosticQuestionService` 编排「读目标 → 读课程 → 取点 → 调生成器 → 按内容推导的标识落库」。**领域层一行没改**。
2. **新端点 `POST /api/v1/goals/{goal_id}/exercises/generate`**：只认目标主人（401）；`point_ids` 不给就覆盖目标要求的全部点；点不在要求里 / 不在课程里 → 404；同内容不重复入库（200 而非 201）；模型调不通 → 503 + `generation_failed`。
3. **mock 客户端加诊断题分支**：按请求的难度与知识点出题，**题面必须提到那个知识点名**——领域层校验会查这一点（ADR-0021 的两层校验），mock 出不来就是 mock 坏了。
4. **两个生成异常改成非 frozen** + `api/errors.py` 补 `PracticeExerciseGenerationError` 的处理器（503）。
5. **首页长出「旅程」区块**：第一步（出题 → 答题 → 自评 → 提交诊断）、第二步（排计划 → 概要 + 「看完整计划」链接）。**旅程用学习台已有的上下文**，没有身份输入框。
6. **`tests/test_ui_browser.py` 补五条用例**（旅程出现 / 每点一题 / 提交诊断 / 排计划 / 不问身份不建会话），`tests/test_diagnosis_questions_api.py` 新建六条接口用例。
7. **收口文档**：ADR-0089、本篇主题笔记、`docs/engineering/domain.md` §4.56、`docs/architecture/architecture.md`、`docs/product/ui-plan.md` §8、`docs/product/demo-guide.md`、`docs/product/current-work.md` 的交接。

## 6. Reflection

1. **「机制有、端点无」是一个会传染的洞。** 核心层的 `ExerciseGenerator` 从 Topic 21 起就在那儿等着，**八年过去没人调它**——于是诊断页只能让人手写题。**空缺不在核心层，在接上它的那一层**。ADR-0079 补过一次同样的洞（练习生成），**今天补的是同一个洞的另一半**。**机制写完就该配一条端点**，否则它只是一段没人跑过的代码。
2. **自评的语义在两处要一致。** 诊断页与旅程各有一套「会 / 不会 / 未判定」的提交逻辑，**它们必须共用同一份映射**（判定 ↔ 自评 ↔ 依据）。今天把映射放进 `ui/assets/app.js` 让两页共用（ADR-0015）——**否则改一处就漂一处**，而漂了的表现是「诊断页能提交、旅程提交就报 422」。
3. **「模型调不通」要有一个能看懂的回答。** 冻结异常那个坑让 500 变成空壳——**空壳 500 会让人以为是自己写错了**。**有意义的错误**（503 + 「模型没能产出合格的题目」）把责任指对了地方。
4. **验收标准里最容易漏的是「让位」。** 「旅程完成前出现」好测，「旅程完成后**消失**」难测——**因为它是一个状态而不是一个动作**。测法是等看板重画完（`GET /dashboard` 的新事实）再断言，**不是等按钮点完**。

## 7. Output

- Code / PR: `src/agent_learning_coach/core/application/diagnosis_questions.py`（新）、`api/{routers,schemas,dependencies,errors,app}.py`（新端点与 mock）、`core/learning/{generation,exercise_generation}.py`（异常非 frozen）、`ui/index.html`（旅程区块）、`ui/assets/app.{js,css}`、`tests/{test_ui_browser.py,test_diagnosis_questions_api.py}`
- Tests: 新增五条界面用例 + 六条接口用例；`AGLC_REQUIRE_BROWSER=1` 下 29 条界面用例全绿无 skip
- ADR: [0089](../../architecture/decisions/0089-ui-journey.md)
- Article Notes: [`docs/product/ui-plan.md`](../../product/ui-plan.md)、[`docs/engineering/domain.md`](../../engineering/domain.md) §4.56
