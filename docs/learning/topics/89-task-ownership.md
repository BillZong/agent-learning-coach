# Topic: 任务的归属规则

> Day 89 ｜ Phase 5 · Productization & Delivery ｜ 主教材：—（本阶段无主教材章节） ｜ 外部参考：— ｜ 状态：已完成

## 1. Engineering Question

任务端点（提交、读、事件流、叫停、回答确认）都不验凭证——任何人都能替别人提交任务、读别人的计划提案、替别人点头。可它们**不在 ADR-0070 §5 的表上**：那张表只列「请求里带 learner_id」的端点，而任务端点是**按任务标识寻址**的。**表上没有，就没人补**。这一轮要先定归属规则，再补凭证。

## 2. Primary Reading

- 本项目 [ADR-0093](../../architecture/decisions/0093-task-ownership.md)：任务的归属规则——任务归它的「主体」的主人；
- 本项目 [ADR-0070](../../architecture/decisions/0070-api-authentication.md)：API 认证——凭证跟着学习者走；
- 本项目 [ADR-0060](../../architecture/decisions/0060-api-design.md)：薄 API——不认识 payload 的形状；
- 本项目 [ADR-0061](../../architecture/decisions/0061-async-task-api.md)：异步任务——事件是唯一权威、SSE 自己收尾；
- 本项目 [ADR-0091](../../architecture/decisions/0091-submission-authentication.md)、[ADR-0092](../../architecture/decisions/0092-learner-scoped-endpoints.md)：同类漏项的前两条。

## 3. Cross References

| 来源 | 核心观点 | 与本轮的关系 |
| --- | --- | --- |
| [ADR-0070](../../architecture/decisions/0070-api-authentication.md) §5 | 学习者作用域的端点要凭证 | **表上没有就没人补**——这次的洞就是这么来的 |
| [ADR-0060](../../architecture/decisions/0060-api-design.md) | API 不认识 payload 的形状 | **对称地，API 也不该认识 subject 的形状**——主体怎么解析主人由处理器说 |
| [ADR-0061](../../architecture/decisions/0061-async-task-api.md) | SSE 自己收尾、`Last-Event-ID` 断线重连 | 传输方式从 `EventSource` 换成 `fetch` 读流，**协议没变** |
| [ADR-0015](../../architecture/decisions/0015-learning-domain-boundaries.md) | 同一契约一处实现 | 归属规则只写一份：`TaskHandler.owner_of` |
| [ADR-0026](../../architecture/decisions/0026-persistence-baseline.md) | 只存历史不存派生值 | **不给 Task 加 learner_id 字段**——那是派生出来的，存了就要同步 |

## 4. Compare and Challenge

**归属规则放哪儿？** 三个候选：① API 里写死「主体是目标标识」；② 处理器说自己的主体怎么解析主人；③ 给 Task 加 `learner_id` 字段。选 ②：与 ADR-0060 对称（API 不认识 payload 的形状，也不该认识 subject 的形状），而且**将来加新种类不用改 API**。选 ③ 被否：**存储负载带的是全局版本号**，改 Task 的形状会顶掉所有负载的版本；主人每次解析只多一次查找。

**为什么「表上没有就没人补」是个真问题？** ADR-0070 §5 的表是**设计**，代码是**实现**，两者之间没有对账机制——于是漏了四个月（提交、目标、会话、诊断），直到有人顺着「学习者作用域的端点」逐个审。**要补的是对账，不是再写一条规则**。

**事件流的凭证怎么办？** `EventSource` 带不了 `Authorization` 头，而密钥进查询串会进日志、进历史、进 Referer（ADR-0070）。**用 `fetch` 读流**——协议不变（还是 SSE、还是 `Last-Event-ID`），只是客户端自己解析帧。代价是客户端多几十行，收益是**不引入新概念**（一次性票据要新状态、新过期、新存储）。

**这条流今天没有浏览器覆盖**——所以「改完之后它还通」没人知道。**改传输方式就要补一条真浏览器的用例**，这条规矩和「改了界面要真浏览器看一眼」是同一条。

## 5. Engineering Practice

- `core/application/tasks.py`：`TaskHandler` 协议加 `owner_of(subject)`；`TaskService.owner_of(kind, subject)` 委派给处理器（未知种类 → DomainError 422）。
- `core/application/adaptation_task.py`：自适应处理器实现 `owner_of`——**主体是目标标识** → 目标的主人（`AdaptationService.owner_of`）。
- `api/routers.py`：五个任务端点都加 `_task_principal` 守卫（先认证 → 载入任务 → 解析主人 → 比对）；`POST /tasks` 在提交前比对主体主人，**不建任务**。
- `ui/assets/app.js`：新增 `streamEvents(url, onEvent, signal)`——**用 `fetch` 读 SSE**（带 `Authorization` 头、解析 CRLF 帧）。
- `ui/plan.html`：`EventSource` 换成 `streamEvents`；本地函数改名 `subscribeEvents`（**别与导入同名**——同名会自己调自己 ✗✗）。
- 测试：`tests/test_api_auth.py` +8 条（五个端点的反向路径）；`tests/test_ui_browser.py` +1 条（计划页的调整流程真浏览器走通）；`tests/test_async_api.py` 的任务用例改成带凭证、用真目标；`examples/async_task.py` 改成**谁的事用谁的钥匙**（三个学习者三把钥匙）。

## 6. Reflection

**「表上没有」是最容易被漏的一种洞**：不是写错，是**没写**。ADR-0070 §5 的表覆盖的是「请求里带 learner_id」这一类端点，按标识寻址的（任务、会话）就不在视野里——**分类的缝隙里最容易漏东西**。

另一个：**凭证进 URL 这条路看起来最省事**（给 `EventSource` 一个查询串参数就行），但它把密钥带进了日志、历史与 Referer。**多写几十行解析帧，换一个不用新概念的方案**，值。

## 7. Output

- 代码：`core/application/tasks.py`、`core/application/adaptation_task.py`、`core/application/adaptation.py`、`api/routers.py`、`ui/assets/app.js`、`ui/plan.html`、`examples/async_task.py`。
- 测试：`tests/test_api_auth.py` +8、`tests/test_ui_browser.py` +1、`tests/test_async_api.py` 改六条、两个替身处理器补 `owner_of`。
- 文档：[ADR-0093](../../architecture/decisions/0093-task-ownership.md)、ADR-0070 §5 补注、主题笔记 89、`current-work.md` §3 台账。
