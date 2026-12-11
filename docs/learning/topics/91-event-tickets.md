# Topic: 事件流凭票开

> Day 91 ｜ Phase 5 · Productization & Delivery ｜ 主教材：—（本阶段无主教材章节） ｜ 外部参考：— ｜ 状态：已完成

## 1. Engineering Question

任务事件的推送走 SSE。**浏览器原生的 `EventSource` 发不了 `Authorization` 头**——而**密钥不能进查询串**（会进日志、进历史、进 Referer）。Day 89 的答案是「前端改用 `fetch` 读流」；**Day 91 用户改主意**：换回 `EventSource`，用**一次性票据**。**票凭什么比密钥安全？**

## 2. Primary Reading

- 本项目 [ADR-0095](../../architecture/decisions/0095-event-tickets.md)：事件流凭票开——把 `EventSource` 还回来；
- 本项目 [ADR-0093](../../architecture/decisions/0093-task-ownership.md)：任务端点补凭证时把「票据」列为被否方案（**现已被推翻**）；
- 本项目 [ADR-0070](../../architecture/decisions/0070-api-authentication.md)：密钥不进 URL、401 不建枚举口；
- 本项目 [ADR-0094](../../architecture/decisions/0094-api-protection-matrix.md)：端点保护范围总表与对账测试。

## 3. Cross References

| 来源 | 核心观点 | 与本轮的关系 |
| --- | --- | --- |
| [ADR-0093](../../architecture/decisions/0093-task-ownership.md) | 任务归它的主体的主人 | **换票那一步照样走 `_task_principal`**——归属规则一点没变 |
| [ADR-0070](../../architecture/decisions/0070-api-authentication.md) | 密钥不进 URL | 进 URL 的是**票**，不是密钥——**票为什么可以，要说得出来** |
| [ADR-0094](../../architecture/decisions/0094-api-protection-matrix.md) | 表与代码靠测试对账 | 多一个端点、换一个守卫，**表与测试一起改** |
| [ADR-0061](../../architecture/decisions/0061-async-task-api.md) | 事件是唯一权威、SSE 自己收尾 | 收尾的种类决定前端什么时候关流 |

## 4. Compare and Challenge

**票为什么可以进 URL，密钥不行？** 三个差别：**票只用一次**（重放一定 401）、**60 秒过期**、**只换一条任务的事件流**。密钥是**长期的、全量的**——它进 URL 等于把整个账号交出去。**泄漏窗口与权限范围决定了可接受性**，不是「字符串都敏感」这种笼统说法。

**为什么不做无状态签名票？** 一次性要状态——无状态票能被重放。为一条几十秒的传输凭据引入签名密钥与轮换，代价不成比例；**进程内一个字典够用**（部署是单进程）。

**单进程假设要不要写出来？** 要。**票存在进程内就意味着多 worker 时一张票只在签发它的进程里能用**——这不是「应该没问题」，是**明确的边界**，写进 ADR，扩多进程时得换方案。

**前端怎么知道什么时候关流？** 服务端在**终态或 `waiting_confirmation`** 收尾；`EventSource` 会把「服务端关连接」当成断线而**自动重连**——**票已经用掉了，重连就是 401**。所以前端**到收尾种类就 `close()`**。**两处各写一份「哪些种类算收尾」**（服务端的 `is_quiescent` 与前端常量）——**这是同一事实的两处**，测试盯不住；缓解是**多关一次不会错，少关一次会 401**（会被浏览器用例抓到）。

## 5. Engineering Practice

- `api/tickets.py`（新）：`TicketStore`——`issue` / `redeem`（兑换即作废、60 秒、任务绑定）、签发时清过期票；**不透明随机串**，不带任何身份信息。
- `api/routers.py`：`POST /tasks/{task_id}/events/ticket`（`_task_principal` 守卫）+ `_ticket_principal`（先验票、再看任务）——事件流路由的守卫换成票据；**删掉已无人用的 `_ensure_task_exists`**。
- `api/app.py`：`app.state.tickets = TicketStore()`——**和 `Services` 一样挂在应用状态上**，整个进程一份。
- `ui/assets/app.js`：`streamEvents` 改成「先换票、再 `EventSource`」；新增 `TASK_EVENT_KINDS` / `QUIESCENT_EVENT_KINDS`；**删掉手写的帧解析**（`parseEventFrame`）。
- `ui/plan.html`：订阅不再用 `AbortController`——到收尾种类由 helper 关流。
- 测试：`tests/test_event_tickets.py`（5 条，假时钟：一次性、过期、任务绑定、未知票、票面无身份）；`tests/test_async_api.py` 的事件流用例改成先换票 + 三条新的（没票 401、重复用 401、换错任务 401）；`tests/test_api_auth.py` 换成「换票也要凭证」+「没票开不了流」。
- `docs/architecture/api-protection.md`：多一行端点，事件流那行的守卫改成 `_ticket_principal`；`tests/test_api_protection.py` 的守卫名单 +1——**对账测试继续绿**。

## 6. Reflection

**「被否的方案」不是终审** ——用户在 Day 91 推翻 Day 89 的判断，**代码要跟着改，ADR 也要把推翻写清楚**（ADR-0093 那条加了标注）。**没写的推翻，下一个人会把它当还成立**。

**票不是「另一个密钥」** ——它的安全性来自**一次性 + 短时 + 窄范围**；把它说成「密钥换个名字」就说不清为什么能进 URL 而密钥不能。

**手写协议解析的成本** ——`fetch` 读流要自己切帧、自己对 CRLF、自己派发命名事件；`EventSource` 把这些都做了，**代价换成一次换票请求**。**这次换回来的不只是几行代码，是「不必维护一个 SSE 解析器」**。

## 7. Output

- 文档：ADR-0095、ADR-0093 标注被推翻、`docs/engineering/api.md` §5、`docs/architecture/api-protection.md`、`domain.md` §4.59。
- 测试：`tests/test_event_tickets.py`、`tests/test_async_api.py`、`tests/test_api_auth.py`、`tests/test_api_protection.py`。
- 代码：`api/tickets.py`、`api/app.py`、`api/routers.py`、`api/schemas.py`、`ui/assets/app.js`、`ui/plan.html`、`examples/async_task.py`。
