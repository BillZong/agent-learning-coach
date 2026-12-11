# Topic: 票据密钥的轮换

> Day 93 ｜ Phase 5 · Productization & Delivery ｜ 主教材：—（本阶段无主教材章节） ｜ 外部参考：— ｜ 状态：已完成

## 1. Engineering Question

昨天（Day 92 / ADR-0096）的票据是**无状态签名票**——多 worker 互认，代价是防不住重放。那条 ADR 留了一笔账：**密钥没有轮换机制**。今天补上：**换一把密钥时，怎么不让在途的票全废？**

## 2. Primary Reading

- 本项目 [ADR-0097](../../architecture/decisions/0097-ticket-rotation.md)：票据密钥的轮换——换一把，旧的在宽限期内还认；
- 本项目 [ADR-0096](../../architecture/decisions/0096-stateless-tickets.md)：票据改成无状态签名票（**「没有轮换机制」这条账已由本轮补上** ✓✓）；
- 本项目 [ADR-0084](../../architecture/decisions/0084-docker-linux-validation.md)：健康检查要说清状态。

## 3. Cross References

| 来源 | 核心观点 | 与本轮的关系 |
| --- | --- | --- |
| [ADR-0096](../../architecture/decisions/0096-stateless-tickets.md) | 票自己带着证据，谁都能验 | **轮换要验两把密钥** ✓✓--**这就是「谁都能验」的直接后果** |
| [ADR-0084](../../architecture/decisions/0084-docker-linux-validation.md) | 「在内存里」与「在数据库里」不是同一个承诺 | **「正在轮换」与「没在轮换」也不是** ✓✓→ `/health` 多一个字段 |
| [ADR-0070](../../architecture/decisions/0070-api-authentication.md) | 密钥不进 URL | **旧密钥只验不签** ✓✓--**它连签发权都没有** ✓✓ |

## 4. Compare and Challenge

**旧密钥该不该也能签？** 不该 ✓✓--**轮换的目的就是收回旧密钥的签发权** ✗✗--**旧密钥还能签，等于没轮换** ✗✗ ✓✓。**验可以，签不行**——这是这一条设计的核心 ✓✓。

**宽限期从什么时候算起？** 从**本进程启动**算 ✓✓--**每个 worker 各自算** ✓✓--**滚动重启时，后起来的 worker 也还认旧密钥** ✓✓ ✓✓。**如果从「配置修改时间」算** ✗✗--**那要读文件时间戳** ✗✗--**配置是从环境来的，环境没有时间戳** ✗✗ ✓✓。

**默认宽限期为什么等于票据寿命？** 在途的票最多 60 秒 ✓✓--**60 秒够它们用完** ✓✓--**默认就该是最小够用的那个** ✓✓--**不够的人自己调大** ✓✓ ✓✓。

**为什么第 3 步「删掉旧钥再重启一次」不能省？** 不删的话，**下次重启宽限期又从零开始** ✗✗--**旧密钥就一直有效** ✗✗--**那就不是轮换，是永久后门** ✗✗ ✓✓。**所以 `/health` 要说 `previous-expired`** ✓✓--**提醒人去删** ✓✓ ✓✓。

**为什么不做定时自动轮换？** **自动轮换会让人不知道当前密钥是哪一把** ✗✗--**密钥必须由人管** ✗✗--**自动的东西在事故现场最说不出话** ✗✗ ✓✓。

## 5. Engineering Practice

- `api/tickets.py`：`TicketSigner` 加 `previous_secret` 与 `previous_grace_seconds` ✓✓--**新票永远用当前密钥签** ✓✓，**验票时当前密钥先试、旧密钥后试** ✓✓；`rotation_state()` 报 `none` / `previous-active` / `previous-expired` ✓✓。
- `api/app.py`：三个环境变量 ✓✓--`AGLC_TICKET_SECRET` ✓✓、`AGLC_TICKET_SECRET_PREVIOUS` ✓✓、`AGLC_TICKET_SECRET_PREVIOUS_GRACE` ✓✓；**只给旧钥不给新钥 → 开工报错** ✓✓（**那不是轮换，是没配** ✗✗）✓✓；`/health` 多报 `ticket_rotation` ✓✓。
- 测试：`tests/test_event_tickets.py` +5 条（旧钥签的票在宽限期内仍认 ✓✓、**新票旧钥不认** ✓✓、宽限期过了不认 ✓✓、状态可见 ✓✓、**旧 worker 签的票新 worker 认** ✓✓端到端）；`tests/test_deployment_env.py` +3 条 ✓✓。
- 文档：ADR-0097、ADR-0096 标注已补账、主题笔记 93、`api.md` §5、`domain.md` §4.61、README 与 compose 的轮换说明 ✓✓。

## 6. Reflection

**「换密钥」有两种做法** ✗✗：**一把一把换**（旧的立刻失效 ✓✓--**在途的票全废** ✗✗）与**两把并存一段时间**（旧的宽限期内仍认 ✓✓--**在途的票不受影响** ✓✓）✓✓。**用户要的是第二种** ✓✓--**因为它对用户无感** ✓✓。

**密钥轮换是运维动作，不是代码动作** ✓✓--**所以它的正确形态是「环境变量 + 一次滚动重启 + 一次清理」** ✓✓，**而不是新的一套机制** ✗✗ ✓✓。**代码只多做一件事：认两把钥匙** ✓✓。

**留账要记得补** ✓✓--Day 92 写下的「没有轮换机制」，Day 93 补上后**要在旧 ADR 里标注** ✓✓（Day 91 标 Day 89、Day 92 标 Day 91、今天标 Day 92 ✓✓--**三次了，这是习惯** ✓✓）✓✓。

## 7. Output

- 文档：ADR-0097、ADR-0096 标注、主题笔记 93、`api.md` §5、`domain.md` §4.61、README、compose。
- 测试：`tests/test_event_tickets.py`（+5）、`tests/test_deployment_env.py`（+3）、`tests/test_api.py`（健康检查多一个字段）。
- 代码：`api/tickets.py`、`api/app.py`。
