# ADR-0091: 提交作答要有凭证--补上 ADR-0070 漏掉的那一条

- 状态:已接受
- 日期:2026-12-10

## 背景

ADR-0070 定了「学习者作用域的端点要凭证」，§5 的表里明确列了 `POST /submissions`（**请求体里的 `learner_id` 要与凭证一致**）。

**但代码里没有这条校验**：`submit_answer` 没有 `_principal` 依赖，**请求体写谁就替谁交作业、记谁的说法与进度**。2026-12-10 实测：没有凭证提交一个**不存在的题**，返回 **404 而不是 401**——连「先认证再看资源」都没做到，顺带成了一个存在性探针。

同一次审计出同一类漏项：**`POST /goals`、`POST /sessions`、`GET /sessions` 在 ADR-0070 的表里也写着受保护，代码里同样没有**。本轮只修 `POST /submissions`（用户指定），其余三条记进台账。

**它没被既有测试发现，是测试形状的问题**：接口测试都用一个登录过的客户端（`tests/support.py` 的 `authenticate` 一次设置，处处生效），于是「没有凭证」这条路径根本没人走。

## 决策

### 1. `POST /submissions` 加 `_principal` + `_same_learner`

- 没有凭证、凭证无效 → **401**；
- 凭证与请求体里的 `learner_id` 不一致 → **401**（不给 403，分开就成了枚举口，ADR-0070 §3）；
- 一致 → 照旧 201，反馈内容不变。

### 2. 不新写比较逻辑

复用 `_principal` 与 `_same_learner`（ADR-0070 的实现）——**同一个契约不写第二份**（ADR-0015）。

### 3. 先认证再看资源

依赖在处理器之前解析：**没凭证时连「题存不存在」都不说**（401 而不是 404）。

### 4. 界面的调用方不用改

`app.js` 的 `api()` 一直会在有密钥时带上 `Authorization` 头；首页旅程与会话页的练习都照旧（**凭证就是身份**，见下面「被否掉的方案」）。

## 后果

- 好处：证据、进度与提交记录**不再能被别人代写**；错误码与 ADR-0070 的表对齐；「404 还是 401」不再是探针。
- 代价：**任何不带凭证调用 `POST /submissions` 的客户端会从 201 变成 401**。仓库里的调用方本来就带凭证（`tests/support.py` 的 `authenticate`、`examples/seed_demo.py` 的 `headers`、界面里的 `api()`）；外部客户端要跟着改。
- 代价（未做）：`POST /goals`、`POST /sessions`、`GET /sessions` 三处同类漏项仍在台账上（`docs/product/current-work.md` §3）——**Day 88 已一起补齐**，见 [ADR-0092](0092-goal-and-session-authentication.md)。

## 被否掉的方案

- **在处理器里手写「没凭证就 401」**——两套实现迟早漂移；依赖已经在那儿。
- **顺带把三条同类漏项一起修**——改动面比用户指定的大，而且要先定「创建目标要不要先有学习者」这类语义；记进台账，单独一轮。
- **区分「凭证错」与「凭证不是这个学习者的」**——分开就是枚举口（ADR-0070 §3）。
- **拿别人的凭证提交别人的 `learner_id` 也拒掉**——**凭证就是身份**：持有某人的密钥就等于他是那个人（ADR-0070 §1）。能拒的只有「凭证与请求里的学习者不一致」这一种。

## 接入说明

见 [ADR-0070](0070-api-authentication.md) §5 的补注与 [`docs/product/current-work.md`](../../product/current-work.md) §3 台账。
学习笔记见 [`docs/learning/topics/87-submission-authentication.md`](../../learning/topics/87-submission-authentication.md)。

## 相关

- API 认证--凭证跟着学习者走：[ADR-0070](0070-api-authentication.md)
- 提交 → 评估 → 证据 → 进度是一步：[ADR-0027](0027-application-services.md)
- 同一个契约一处实现：[ADR-0015](0015-learning-domain-boundaries.md)
- 检查先行、误报的检查等于没有检查：[ADR-0080](0080-docs-links-and-claims.md)
