# Topic: 端点保护范围总表

> Day 90 ｜ Phase 5 · Productization & Delivery ｜ 主教材：—（本阶段无主教材章节） ｜ 外部参考：— ｜ 状态：已完成

## 1. Engineering Question

Day 87–89 连续补了五处同类漏项（提交、目标、会话、诊断、任务）。**它们为什么能漏四个月？** 共同点：ADR-0070 §5 的表只列「请求里带 `learner_id`」的端点，按标识寻址的不在表上——**「表上没有」就没人补**。怎么让「表」和「代码」不再各说各话？

## 2. Primary Reading

- 本项目 [ADR-0094](../../architecture/decisions/0094-api-protection-matrix.md)：端点保护范围总表——有意留开的也要写下来；
- [`docs/architecture/api-protection.md`](../../architecture/api-protection.md)：那张表本身；
- 本项目 [ADR-0070](../../architecture/decisions/0070-api-authentication.md)：API 认证——凭证跟着学习者走；
- 本项目 [ADR-0080](../../architecture/decisions/0080-docs-links-and-claims.md)：数字与清单要能当场核。

## 3. Cross References

| 来源 | 核心观点 | 与本轮的关系 |
| --- | --- | --- |
| [ADR-0070](../../architecture/decisions/0070-api-authentication.md) §5 | 学习者作用域的端点要凭证 | **那张表的分类本身就是漏的根源**——按标识寻址的不在视野里 |
| [ADR-0080](../../architecture/decisions/0080-docs-links-and-claims.md) | 没有现查命令的快照只能选择相信 | 表要有**机器核**，不能只靠人记得 |
| [ADR-0086](../../architecture/decisions/0086-docs-index-and-layered-core.md) §5 | 索引必须自洽 | 索引能对账，清单也能——**同一套思路** |
| [ADR-0015](../../architecture/decisions/0015-learning-domain-boundaries.md) | 同一个事实不放两处 | 表是唯一清单；ADR 讲决定与理由，不重复抄表 |
| [ADR-0093](../../architecture/decisions/0093-task-ownership.md) | 任务的归属规则 | 「按标识寻址」这一类刚补完，表的分类必须把它包进去 |

## 4. Compare and Challenge

**为什么是「文档页 + 测试」而不是「代码里的字典」？** 表要被读者读到（它是文档），也要被机器核到（它是清单）。**文档页 + 对账测试两头都有** ✓✓；代码里的字典读者读不到 ✗✗。

**判定「要不要凭证」为什么要从代码读？** 如果从表里的字读，**表和代码一起错、测试还绿** ✗✗——那不叫对账。**从端点函数的签名读**（`inspect.signature(..., eval_str=True)`）是精确的：**读签名不靠路由图，而靠 `Depends` 的 `dependency.__name__`** ✓✓。

**为什么不用真实请求探测？** 有副作用（建学习者、建课程），而且 422/404 会让「是不是被凭证拦下」变含糊；**签名是确定性的** ✓✓。

**「开放端点」要写「何时重看」吗？** 要。**「有意留开」是一条决定，决定有它的有效期**——课程层开放是因为「课程是共享材料」，**出现多租户/教师角色时这条理由就不成立了** ✓✓。不写重看条件，开放端点就永远没人回头看 ✗✗。

## 5. Engineering Practice

- `docs/architecture/api-protection.md`：**39 行**，每行 方法 + 路径 + 作用域 + 凭证 + 为什么 + 何时重看。**按代码枚举生成**（不手抄，避免抄错 ✓✓）。
- `tests/test_api_protection.py`（5 条）：清单一致（两条）、策略一致（一条）、开放端点有理由与重看条件（一条）、**开放端点就是那 9 个**（一条——多一个要在这里说清 ✓✓）。
- `api/routers.py`：`POST /goals/{goal_id}/exercises` 加 `_goal_principal`——**表摊开时发现的漏项** ✓✓（目标作用域的写入，之前完全开放 ✗✗）。
- `tests/test_api_auth.py` +2 条（没凭证 401 / 别人的目标 401），顺手把 `_diagnosis_id_for` 拆出 `_goal_id_for`（**造数别写两遍** ✓✓）。

## 6. Reflection

**清单摊开本身就有价值** ✓✓：这张表一生成，第五条漏项就露出来了——**不是审得多仔细，是清单摆在那儿** ✓✓。所以「对账」不只是防漂移，它还会**逼着人把整片地面看一遍** ✓✓。

另一个：**测试的证明力要验**——故意在表里加一行、删一行、把受保护端点改成「开放」，**三条都红了** ✓✓，才敢说对账是真的在核（**没验证过的测试等于没有** ✓✓）。

## 7. Output

- 文档：`docs/architecture/api-protection.md`（表）、ADR-0094、`docs/README.md` §2/§3、`engineering/domain.md` §4.58。
- 测试：`tests/test_api_protection.py`（5 条，含漂移验证）、`tests/test_api_auth.py` +2。
- 代码：`api/routers.py`（`register_exercise` 的守卫）。
