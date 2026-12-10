# Topic: 学习者作用域的端点都要凭证

> Day 88 ｜ Phase 5 · Productization & Delivery ｜ 主教材：—（本阶段无主教材章节） ｜ 外部参考：— ｜ 状态：已完成

## 1. Engineering Question

Day 87 补 `POST /submissions` 时顺手审计出：ADR-0070 §5 的表里还有三条学习者作用域的端点**代码里没有校验**——`POST /goals`、`POST /sessions`、`GET /sessions`。**任何人都能给任意学习者建目标、替他们开会话、列出他们的会话**。补这三条时，先要回答一个问题：**建目标、开会话要不要求先有学习者？**

补完再审计一遍，发现第四条：`GET /diagnoses/{diagnosis_id}`——**诊断里有学习者的作答与判定**，读它也不需要凭证。

## 2. Primary Reading

- 本项目 [ADR-0092](../../architecture/decisions/0092-learner-scoped-endpoints.md)：建目标、开会话、列会话也要凭证——三条同类漏项补齐；
- 本项目 [ADR-0091](../../architecture/decisions/0091-submission-authentication.md)：提交作答的凭证校验（同一类漏项的第一条）；
- 本项目 [ADR-0070](../../architecture/decisions/0070-api-authentication.md)：API 认证——凭证跟着学习者走（§5 的保护范围表）；
- 本项目 [ADR-0015](../../architecture/decisions/0015-learning-domain-boundaries.md)：同一个契约一处实现。

## 3. Cross References

| 来源 | 核心观点 | 与本轮的关系 |
| --- | --- | --- |
| [ADR-0070](../../architecture/decisions/0070-api-authentication.md) §5 | 学习者作用域的端点要凭证 | 这三条就在那张表上；补完表与代码一致 |
| [ADR-0070](../../architecture/decisions/0070-api-authentication.md) §3 | 不一致就是 401 | 不区分「凭证错」与「不是你的」 |
| [ADR-0015](../../architecture/decisions/0015-learning-domain-boundaries.md) | 同一契约一处实现 | 复用 `_principal` / `_same_learner` |
| [ADR-0091](../../architecture/decisions/0091-submission-authentication.md) | 先认证再看资源 | 401 而不是 404/422，不泄露存在性 |
| [ADR-0062](../../architecture/decisions/0062-learning-ui.md) | 界面只用公开端点、`api()` 统一加头 | 界面调用方不用改 |
| [ADR-0027](../../architecture/decisions/0027-application-services.md) | 建目标/开会话也是用例编排 | 认证加在 API 层，应用层不感知 |

## 4. Compare and Challenge

**「匿名建目标」存不存在？** 不存在。目标得挂在某个学习者名下，会话也是。所以补法不是「给匿名创建开个口子再认领」——认领需要一个凭证，那等于一开始就要有；中间态的目标还会没有主人。

**为什么先补语义再补代码？** 因为「谁能建」决定了补法：**要求凭证**与**允许匿名**是两条完全不同的路。先把语义定下来，代码只是把它写出来；反过来先改代码，等于用实现替产品做决定。

**为什么一次补三条而不是一天一条？** 同一张表、同一类漏项、同一个补法。分三次补就是把同一件事做三遍，而且中间态会留下「表里三条红、一条绿」的更难看的样子。

**认证是「客户端默认头」级别的事**：`tests/support.py` 的 `authenticate` 一次设置、处处生效；`examples/api_service.py` 之前没挂，这轮补上了。**新增示例要记得挂**，否则第一个写请求就 401——这不是「又一处漏」，是「脚本也要像个客户端」。

## 5. Engineering Practice

- `api/routers.py`：`register_goal`、`start_session` 加 `principal` 依赖 + `_same_learner(principal, LearnerId(body.learner_id))`；`list_sessions` 同上（查询参数）；`read_diagnosis` 也加——**但它直接比对诊断自己的 `learner_id`**，不用绕道目标去解析主人。
- `examples/api_service.py`：登记学习者之后 `client.headers["Authorization"] = f"Bearer {api_key}"`。
- `tests/test_api_auth.py` 新增九条：三条端点各两条（没凭证 → 401、替别人 → 401），请求体里的课程/知识点都用**编造的标识**，验证「先认证再看资源」；读诊断三条（没凭证 / 别人的 / 自己的）。
- 既有测试一条没改：它们都在建目标/开会话之前 `authenticate` 过。

## 5.1 审计到哪里为止

**剩下的端点分两类**：**课程层**（建课、登记练习、生成练习、读课程、列练习、读评分标准）——ADR-0070 §5 明说「课程是共享材料--「谁能往课程里加题」是另一个问题」，是**有意留开的**，不是漏；**任务层**（提交任务、读任务、事件流、叫停、回答确认）——`Task.subject` 是自由字符串、**API 层不认识它的形状**（ADR-0060），**「任务归谁」还没定义**，要保护得先定规则，单独一轮。

**分清「漏了」与「有意留开」很重要**：前者要补，后者要写清理由与触发条件——否则下一个读表的人（和我）又要重新审一遍。

## 6. Reflection

**「表里有、代码里没有」是会过期的账**：Day 67 写 ADR-0070 时的表是「设计」，代码是「实现」，两者之间没有测试守着对账——于是漏了四个月。**补法只有两种：要么让测试走反向路径，要么让表从代码生成**。这里选了前者（反向用例），因为后者要改文档生成流程，代价更大。

另外：**一次补一类，比一天补一条更省事**——语义定一次、实现复用一个、台账清空一格。

## 7. Output

- 代码：`src/agent_learning_coach/api/routers.py`（三个端点的依赖与比对）、`examples/api_service.py`（先认证）。
- 测试：`tests/test_api_auth.py` +6 条；后端 424 条与界面 34 条在补完后全绿。
- 文档：[ADR-0092](../../architecture/decisions/0092-learner-scoped-endpoints.md)、ADR-0070 §5 补注（**表与代码一致**）、ADR-0091 的未做项标注已补、`current-work.md` §3 台账（同类漏项已清空）。
