# Topic: 提交作答要有凭证

> Day 87 ｜ Phase 5 · Productization & Delivery ｜ 主教材：—（本阶段无主教材章节） ｜ 外部参考：— ｜ 状态：已完成

## 1. Engineering Question

ADR-0070 定了「学习者作用域的端点要凭证」，§5 的表里明明列着 `POST /submissions`。可代码里没有这条校验——**请求体写谁，就替谁交作业、记谁的证据与进度**。为什么一条写在 ADR 里的规则能漏四个月，又怎么补？

## 2. Primary Reading

- 本项目 [ADR-0091](../../architecture/decisions/0091-submission-authentication.md)：提交作答要有凭证——补上 ADR-0070 漏掉的那一条；
- 本项目 [ADR-0070](../../architecture/decisions/0070-api-authentication.md)：API 认证——凭证跟着学习者走（§5 的保护范围表）；
- 本项目 [ADR-0027](../../architecture/decisions/0027-application-services.md)：提交 → 评估 → 证据 → 进度是一次服务端动作；
- 本项目 [ADR-0015](../../architecture/decisions/0015-learning-domain-boundaries.md)：同一个契约一处实现。

## 3. Cross References

| 来源 | 核心观点 | 与本轮的关系 |
| --- | --- | --- |
| [ADR-0070](../../architecture/decisions/0070-api-authentication.md) §3 | 不一致就是 401，不给 403 | 分开就成了枚举口；这里照做 |
| [ADR-0070](../../architecture/decisions/0070-api-authentication.md) §5 | 先认证，再看资源 | 没凭证时连「题在不在」都不说 |
| [ADR-0015](../../architecture/decisions/0015-learning-domain-boundaries.md) | 同一契约一处实现 | 复用 `_principal` 与 `_same_learner`，不手写比较 |
| [ADR-0080](../../architecture/decisions/0080-docs-links-and-claims.md) | 误报的检查等于没有检查 | 测试形状不对（都用登录过的客户端）就永远抓不到「没凭证」这条路 |
| [ADR-0076](../../architecture/decisions/0076-ui-in-ci.md) | 真浏览器里点一遍 | 界面自动带 `Authorization`，这轮补完仍 34 条全绿 |

## 4. Compare and Challenge

**「凭证就是身份」**：拿别人的密钥提交别人的 `learner_id` 是**允许**的——持有密钥就等于他是那个人。能拒的只有「凭证与请求里的学习者不一致」。这一点决定了测试怎么写：不能把「别人凭证 + 别人 id」当成应拒的用例。

**为什么测试没抓到？** 接口测试用一个 `authenticate(client, key)` 把凭证挂在客户端默认头上——**一次设置，处处生效**。于是所有用例都「带了凭证」，**「没凭证」那条路没人走过**。**认证本身要单独测**：ADR-0070 当年就是这么做的，这次只是补上提交那一条。

**为什么不顺手把 `POST /goals`、`POST /sessions`、`GET /sessions` 一起修？** 它们同样在 ADR-0070 的表里没做。但改动面会牵到目标与会话的用例，而且要先定「创建目标要不要先有学习者」这类语义——记进台账，单独一轮。

**为什么用依赖而不是在处理器里判断？** 依赖已经在那儿，写第二份比较就是两套实现（迟早漂移）；依赖还会在处理请求体之前跑，顺带拿到「先认证再看资源」。

## 5. Engineering Practice

- `api/routers.py` 的 `submit_answer` 加 `principal: Annotated[LearnerId, Depends(_principal)]`，处理器第一句 `_same_learner(principal, LearnerId(body.learner_id))`。
- `tests/test_api_auth.py` 新增四条：没凭证 401、乱写的密钥 401、自己的凭证写别人的 `learner_id` 401、**没凭证 + 不存在的题也是 401**（先认证再看资源）。
- 既有调用方不用改：`tests/support.py` 的 `authenticate`、`examples/seed_demo.py` 的 `headers`、界面里 `api()` 的自动加头。

## 6. Reflection

**一条规则写在 ADR 的表里，不等于代码里有它**——表是给人看的，代码要靠测试守。而**测试的形状决定了它能抓到什么**：「所有用例都登录」会让「没凭证」这条路永远不被执行；这类**反向路径**要专门写一条。

## 7. Output

- 代码：`src/agent_learning_coach/api/routers.py`（`submit_answer` 的依赖与比对）。
- 测试：`tests/test_api_auth.py` +4 条；`test_interaction_api` / `test_dashboard_api` / 界面 34 条在补完校验后全绿。
- 文档：[ADR-0091](../../architecture/decisions/0091-submission-authentication.md)、[ADR-0070](../../architecture/decisions/0070-api-authentication.md) §5 补注、`current-work.md` §3 台账（另三条同类漏项）。
