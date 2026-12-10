# ADR-0092: 建目标、开会话、列会话也要凭证--三条同类漏项补齐

- 状态:已接受
- 日期:2026-12-10

## 背景

ADR-0070 §5 的表里列着 `POST /goals`、`POST /sessions`、`GET /sessions` 三个**学习者作用域**的端点。Day 87 补 `POST /submissions` 时审计出：**这三条代码里同样没有校验**——`_principal` 依赖缺席，请求体或查询里的 `learner_id` 写谁就是谁。

后果：**任何人都能给任意学习者建目标、替他们开会话、列出他们的会话**（会话记录里是完整的对话内容）。

## 决策

### 1. 三条一起补，补法与 Day 87 相同

| 端点 | 保护方式 |
| ---- | -------- |
| `POST /goals` | `_principal` + `_same_learner(principal, LearnerId(body.learner_id))` |
| `POST /sessions` | 同上（请求体里的 `learner_id`） |
| `GET /sessions` | 同上（**查询参数**里的 `learner_id`） |

### 2. 先定语义：建目标、开会话也要先有学习者

**没有「匿名建目标」这条路**：目标与会话都得挂在某个学习者名下，请求里的 `learner_id` 必须就是凭证对应的那个人。**这决定了补法**——不是「给匿名创建开个口子再认领」，而是「创建本来就需要一个已经存在的学习者」。

### 3. 先认证再看资源

依赖在处理请求体与查询参数之前解析：没凭证时**连「课程在不在」「知识点在不在」都不说**（401 而不是 404 / 422）。

### 4. 调用方跟上

`examples/api_service.py` 建目标前挂上凭证（它之前没挂）；其余调用方本来就带——`tests/support.py` 的 `authenticate`、`examples/async_task.py` 的 `client.headers`、界面的 `api()`。

## 后果

- 好处：**ADR-0070 §5 的表现在与代码一致**；目标、会话与会话列表不再能被别人代建代读。
- 代价：不带凭证的客户端会从 201 / 200 变成 401；仓库内调用方都已带凭证（测试与示例各一处已补）。
- 代价（一条提醒）：**认证是「客户端默认头」级别的行为**——新增示例或脚本要记得先挂 `Authorization`，否则第一次写请求就 401。

## 被否掉的方案

- **只补 `POST /goals`，sessions 两条再说**——同一张表、同一类漏项，分开补就是把同一件事做三遍。
- **允许匿名建目标再「认领」**——认领需要一个凭证，那就等于一开始就要有；而且中间态的目标没有主人。
- **在处理器里手写比较**——`_principal` 与 `_same_learner` 已经在那儿，写第二份就是两套实现（ADR-0015）。
- **给 `GET /sessions` 只校验「学习者存在」不校验「是不是你」**——会话记录里有对话，那正是要挡住的东西。

## 接入说明

见 [ADR-0070](0070-api-authentication.md) §5 的补注与 [`docs/product/current-work.md`](../../product/current-work.md) §3 台账（**同类漏项已清空**）。
学习笔记见 [`docs/learning/topics/88-goal-and-session-authentication.md`](../../learning/topics/88-goal-and-session-authentication.md)。

## 相关

- API 认证--凭证跟着学习者走：[ADR-0070](0070-api-authentication.md)
- 提交作答的凭证校验（同一类漏项的第一条）：[ADR-0091](0091-submission-authentication.md)
- 同一个契约一处实现：[ADR-0015](0015-learning-domain-boundaries.md)
- 界面只用公开端点、`api()` 统一加头：[ADR-0062](0062-learning-ui.md)
- 提交 → 评估 → 证据 → 进度是一步：[ADR-0027](0027-application-services.md)
