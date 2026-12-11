# 端点保护范围总表

> **这张表是端点清单的唯一权威** ✓✓--**表与代码靠 `tests/test_api_protection.py` 对账** ✓✓--**端点多了少了、策略变了，测试都会红** ✓✓。

**为什么要有这张表** ✓✓--ADR-0070 §5 的表只列了「请求里带 `learner_id`」的端点 ✗✗--**按标识寻址的端点不在视野里** ✗✗--**「表上没有」就没人补** ✗✗ ✓✓（Day 87–89 补的五处、今天这张表摊开又补的一处，都是这么来的 ✓✓）。

**怎么核** ✓✓--**枚举应用的全部端点**（FastAPI 新版把路由包进 `_IncludedRouter`，要递归走 `original_router.routes` ✓✓），**再从端点函数的签名里读守卫**：

```python
# eval_str 必须有：模块有 from __future__ import annotations
inspect.signature(route.endpoint, eval_str=True)
```

**判定依据是代码里的 `Depends` 守卫** ✓✓--`_principal`（学习者）、`_goal_principal`（目标）、`_session_principal`（会话）、`_task_principal`（任务）✓✓--**不是表里写的字** ✗✗（表和代码一起错、测试还绿，那就不叫对账 ✓✓）。

**「开放」的含义** ✓✓--**没有人能对它做越权的事** ✓✓--**不是「忘了保护」** ✗✗ ✓✓。**每一行开放端点都要写理由与「何时重看」** ✓✓--空着的理由就是下一个坑 ✗✗ ✓✓。

**静态资源**（`/ui/*`）不是 API 端点，不在这张表里 ✓✓。

## 总表

| 方法 | 路径 | 作用域 | 凭证 | 为什么 / 保护方式 | 何时重看 |
| ---- | ---- | ------ | ---- | ---------------- | -------- |
| GET | `/` | 公开 | **开放** | 学习台静态页——**还没有学习者** | 出现多角色 / 多租户时 |
| POST | `/courses` | 课程 | **开放** | 课程是**共享材料**（ADR-0070 §5） | 出现「谁能改共享材料」的需求时 |
| GET | `/courses/{course_id}` | 课程 | **开放** | 同上——**读**共享材料 | 同上 |
| GET | `/dashboard` | 学习者 | 要（`_principal`） | 学习者自己的数据 | — |
| GET | `/diagnoses/{diagnosis_id}` | 学习者 | 要（`_principal`） | 学习者自己的数据 | — |
| GET | `/exercises` | 课程 | **开放** | 课程范围的练习——**读**共享材料 | 同上 |
| POST | `/exercises` | 课程 | **开放** | 登记练习——**写**共享材料 | 同上 |
| POST | `/exercises/generate` | 课程 | **开放** | 生成练习——**写**共享材料；界面只用公开端点（ADR-0079） | 同上 |
| POST | `/goals` | 学习者 | 要（`_principal`） | 学习者自己的数据 | — |
| GET | `/goals/{goal_id}` | 目标 | 要（`_goal_principal`） | 目标的主人（路径里带 goal_id） | — |
| GET | `/goals/{goal_id}/diagnoses` | 目标 | 要（`_goal_principal`） | 目标的主人（路径里带 goal_id） | — |
| POST | `/goals/{goal_id}/diagnoses` | 目标 | 要（`_goal_principal`） | 目标的主人（路径里带 goal_id） | — |
| GET | `/goals/{goal_id}/exercises` | 目标 | 要（`_goal_principal`） | 目标的主人（路径里带 goal_id） | — |
| POST | `/goals/{goal_id}/exercises` | 目标 | 要（`_goal_principal`） | 目标的主人（路径里带 goal_id） | — |
| POST | `/goals/{goal_id}/exercises/generate` | 目标 | 要（`_goal_principal`） | 目标的主人（路径里带 goal_id） | — |
| GET | `/goals/{goal_id}/plan` | 目标 | 要（`_goal_principal`） | 目标的主人（路径里带 goal_id） | — |
| POST | `/goals/{goal_id}/plan` | 目标 | 要（`_goal_principal`） | 目标的主人（路径里带 goal_id） | — |
| GET | `/goals/{goal_id}/plan/versions` | 目标 | 要（`_goal_principal`） | 目标的主人（路径里带 goal_id） | — |
| POST | `/goals/{goal_id}/requirements` | 目标 | 要（`_goal_principal`） | 目标的主人（路径里带 goal_id） | — |
| POST | `/goals/{goal_id}/transitions` | 目标 | 要（`_goal_principal`） | 目标的主人（路径里带 goal_id） | — |
| GET | `/health` | 公开 | **开放** | 健康检查——**不碰任何人的数据** | —（它不会变成有主的东西） |
| POST | `/learners` | 公开 | **开放** | **登记那一刻还没有凭证**——凭证就是它给的 | 出现「邀请制登记」时 |
| GET | `/learners/me` | 学习者 | 要（`_principal`） | 学习者自己的数据 | — |
| GET | `/learners/{learner_id}` | 学习者 | 要（`_principal`） | 学习者自己的数据 | — |
| GET | `/learners/{learner_id}/goals` | 学习者 | 要（`_principal`） | 学习者自己的数据 | — |
| GET | `/progress` | 学习者 | 要（`_principal`） | 学习者自己的数据 | — |
| POST | `/reviews` | 学习者 | 要（`_principal`） | 学习者自己的数据 | — |
| GET | `/reviews/due` | 学习者 | 要（`_principal`） | 学习者自己的数据 | — |
| GET | `/rubrics` | 课程 | **开放** | 课程范围的评分标准——**读**共享材料 | 同上 |
| GET | `/sessions` | 学习者 | 要（`_principal`） | 学习者自己的数据 | — |
| POST | `/sessions` | 学习者 | 要（`_principal`） | 学习者自己的数据 | — |
| GET | `/sessions/{session_id}` | 会话 | 要（`_session_principal`） | 会话的主人 | — |
| POST | `/sessions/{session_id}/messages` | 会话 | 要（`_session_principal`） | 会话的主人 | — |
| POST | `/submissions` | 学习者 | 要（`_principal`） | 学习者自己的数据 | — |
| POST | `/tasks` | 学习者 | 要（`_principal`） | 学习者自己的数据 | — |
| GET | `/tasks/{task_id}` | 任务 | 要（`_task_principal`） | 任务的主体主人（ADR-0093） | — |
| POST | `/tasks/{task_id}/cancel` | 任务 | 要（`_task_principal`） | 任务的主体主人（ADR-0093） | — |
| POST | `/tasks/{task_id}/confirmation` | 任务 | 要（`_task_principal`） | 任务的主体主人（ADR-0093） | — |
| GET | `/tasks/{task_id}/events` | 任务 | 要（`_ticket_principal`） | **事件流凭票开**（ADR-0096）——票用凭证换、**无状态签名**、60 秒过期 | — |
| POST | `/tasks/{task_id}/events/ticket` | 任务 | 要（`_task_principal`） | 换一张签名票据（凭票开流，ADR-0096） | — |

## 三类「开放」

**① 还没有学习者** ✓✓--`GET /`（学习台静态页）、`GET /health`（健康检查）、`POST /learners`（**凭证就是它给的** ✓✓）✓✓。

**② 课程层是共享材料** ✓✓--建课、读课、列练习、登记练习、生成练习、读评分标准 ✓✓--ADR-0070 §5 写明「课程是共享材料--「谁能往课程里加题」是另一个问题」 ✓✓--**重看条件**：出现「谁能改共享材料」的需求时（多租户 / 教师角色）✓✓。

**③ 没有第三类** ✓✓--**目标、会话、任务、诊断、学习者作用域的端点全部要凭证** ✓✓（Day 87–90 补齐 ✓✓）。

## 相关

- API 认证--凭证跟着学习者走：[ADR-0070](decisions/0070-api-authentication.md)
- 同类漏项的五次修补：[ADR-0091](decisions/0091-submission-authentication.md)、[ADR-0092](decisions/0092-learner-scoped-endpoints.md)、[ADR-0093](decisions/0093-task-ownership.md)、[ADR-0094](decisions/0094-api-protection-matrix.md)
- 数字与清单要能当场核：[ADR-0080](decisions/0080-docs-links-and-claims.md)
- 索引必须自洽：[ADR-0086](decisions/0086-docs-index-and-layered-core.md)
