# Topic: 票据改成无状态签名票

> Day 92 ｜ Phase 5 · Productization & Delivery ｜ 主教材：—（本阶段无主教材章节） ｜ 外部参考：— ｜ 状态：已完成

## 1. Engineering Question

昨天（Day 91 / ADR-0095）的事件流票据是**有状态的**：进程内一个字典，兑换即作废。它留了一个明确的边界——**票只在签发它的那个进程里能用**。今天要回答：**多 worker 怎么用同一张票？**

## 2. Primary Reading

- 本项目 [ADR-0096](../../architecture/decisions/0096-stateless-tickets.md)：票据改成无状态签名票——多 worker 也能用；
- 本项目 [ADR-0095](../../architecture/decisions/0095-event-tickets.md)：事件流凭票开（**「只能用一次」已被本轮改写** ✓✓）；
- 本项目 [ADR-0070](../../architecture/decisions/0070-api-authentication.md)：密钥不进 URL、401 不建枚举口；
- 本项目 [ADR-0084](../../architecture/decisions/0084-docker-linux-validation.md)：健康检查要说清「数据在哪」——**同一套道理**。

## 3. Cross References

| 来源 | 核心观点 | 与本轮的关系 |
| --- | --- | --- |
| [ADR-0095](../../architecture/decisions/0095-event-tickets.md) | 票是有状态的、只能用一次 | **这一轮把「有状态」与「只能用一次」一起改掉** |
| [ADR-0070](../../architecture/decisions/0070-api-authentication.md) | 密钥不进 URL、错的样子都一个答案 | **票进 URL 仍然可以**——因为票里没有密钥 |
| [ADR-0084](../../architecture/decisions/0084-docker-linux-validation.md) | 「在内存里」和「在数据库里」不是同一个承诺 | **「共享密钥」与「进程内密钥」也不是** → `/health` 多报一个字段 |
| [ADR-0094](../../architecture/decisions/0094-api-protection-matrix.md) | 表与代码靠测试对账 | 端点数与守卫没变，**只有理由文字要改** |

## 4. Compare and Challenge

**无状态能不能既多 worker 又防重放？** 不能——**「用过没有」这件事本身就是状态** ✗✗。要防重放就要共享存储（Redis / 数据库表），那就把 ADR-0095 的问题换个地方放 ✗✗。所以这是一个**取舍**：**选多 worker，接受 60 秒窗口内的重放** ✓✓。**把取舍写明，比假装两个都要好** ✓✓。

**为什么重放的风险可控？** 三个收窄：**票里没有密钥** ✓✓（拿到票只能开一条任务的事件流）、**60 秒过期** ✓✓、**权限只到一条任务** ✓✓。**这比「一把长期密钥躺在 URL 里」小两个数量级** ✓✓。

**共享密钥从哪来？** 环境变量 `AGLC_TICKET_SECRET` ✓✓。**不给怎么办？** 每个进程随机一把 ✓✓--**单进程够用，多 worker 不行** ✗✗。**为什么不干脆不给就报错？** 那会让「忘了配」变成「起不来」 ✗✗--**可见比拦好** ✓✓--**`/health` 说清是哪种** ✓✓（Day 84 的老教训 ✓✓）。

**签名比较为什么要 `compare_digest`？** 普通 `==` 会在第一个不同的字节处短路 ✗✗--**那是给计时侧信道开门** ✗✗ ✓✓。

**换密钥会怎样？** 在途的票全废 ✓✓--**影响窗口就是 60 秒** ✓✓--**没有做轮换机制** ✗✗（**票据只活一分钟，不值得为它建一套轮换** ✓✓）✓✓。

## 5. Engineering Practice

- `api/tickets.py`（重写）：`TicketSigner`--`issue` / `redeem`；**载荷 JSON + HMAC-SHA256 签名** ✓✓；**兑换不再作废**（无状态）✓✓；**四件事错了一样都是同一个 401** ✓✓；**密钥短于 16 字节就开工报错** ✓✓。
- `api/app.py`：`AGLC_TICKET_SECRET` 环境变量 ✓✓；`create_app_with` / `create_app_with_postgres` / `create_app` / `create_app_from_env` 都透传 `ticket_secret` ✓✓；**不给就每个进程随机一把** ✓✓；**`/health` 多报 `ticket_secret`** ✓✓。
- `api/routers.py`：`_tickets()` 改回签名器 ✓✓--**接口契约没变** ✓✓（还是「先换票、再开流」 ✓✓）。
- **前端一行没改** ✓✓--**契约没变，票长一点而已** ✓✓ ✓✓。
- 测试：`tests/test_event_tickets.py` 重写（11 条）--**两个同密钥的签名器互认** ✓✓（多 worker 的核心 ✓✓）、**两个不同密钥不认** ✓✓、篡改载荷 / 篡改签名 / 过期 / 换错任务 / 未知票全 401 ✓✓、**两个应用共用仓储的端到端多 worker 用例** ✓✓（A 换票、B 开流 ✓✓）；`tests/test_async_api.py` 的「只能用一次」改成「**能再用**」（把取舍钉死 ✓✓）；`tests/test_deployment_env.py` +3 条（**health 说清共享还是 per-process** ✓✓、**短密钥报错** ✓✓）。
- 文档：ADR-0096、ADR-0095 标注被改写、`api.md` §5、`domain.md` §4.60、README 与 compose 的部署说明、**保护范围表的两行理由** ✓✓。

## 6. Reflection

**「有状态」与「一次性」是两件事**——昨天的设计把它们绑在一起了（一次性要状态）✓✓。**今天拆开：签名让多 worker 能用，代价是丢掉一次性** ✓✓--**绑在一起的时候，只会觉得「换个实现」，看不见真正的取舍** ✗✗ ✓✓。

**边界要能被看见**——单进程假设写在 ADR 里不够 ✗✗--**运维在 `/health` 里一眼看到 `per-process` 才是真的能看见** ✓✓ ✓✓。

**被改写的决定要标在旧 ADR 上**——Day 91 标了 Day 89 的「被否方案」，今天标 Day 91 的「只能用一次」 ✓✓--**否则下一个人会照着旧文字实现** ✗✗ ✓✓。

## 7. Output

- 文档：ADR-0096、ADR-0095 标注、`api.md` §5、`domain.md` §4.60、README、compose、保护范围表。
- 测试：`tests/test_event_tickets.py`（重写 11 条）、`tests/test_async_api.py`、`tests/test_deployment_env.py`。
- 代码：`api/tickets.py`（重写）、`api/app.py`、`api/routers.py`。
