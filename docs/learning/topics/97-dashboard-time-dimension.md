# Topic: 看板的时间维度

> Day 97 ｜ Phase 5 · Productization & Delivery ｜ 主教材：—（本阶段无主教材章节） ｜ 外部参考：— ｜ 状态：已完成

## 1. Engineering Question

台账上 **P5-3「看板没有时间维度」** ✗✗--**它问的是「我最近有没有进步」** ✗✗。**时间维度要什么形状？** 不画图（ADR-0064 ✓✓）、不加新存储（ADR-0026 ✓✓）--**还能是什么？**

## 2. Primary Reading

- 本项目 [ADR-0099](../../architecture/decisions/0099-dashboard-time-dimension.md)：看板的时间维度——掌握度曲线现算，不加存储；
- 本项目 [ADR-0064](../../architecture/decisions/0064-dashboard.md)：**只用两种徽标，不画图** ✓✓；
- 本项目 [ADR-0023](../../architecture/decisions/0023-diagnostic-assessment.md) 与 [ADR-0046](../../architecture/decisions/0046-mastery-model.md)：「不知道」是一等状态 ✓✓、掌握度是解读 ✓✓。

## 3. Cross References

| 来源 | 核心观点 | 与本轮的关系 |
| --- | --- | --- |
| [ADR-0064](../../architecture/decisions/0064-dashboard.md) | 整个看板只用两种徽标 | **曲线不能画** ✓✓--**所以是一句话** ✓✓ |
| [ADR-0026](../../architecture/decisions/0026-persistence-baseline.md) | 解读现算、不落库 | **证据已经是历史** ✓✓--**曲线现算** ✓✓--**不新增真相** ✓✓ |
| [ADR-0046](../../architecture/decisions/0046-mastery-model.md) | 掌握度是对证据的解读 | **曲线是解读的解读** ✓✓--**纯函数** ✓✓ |
| [ADR-0023](../../architecture/decisions/0023-diagnostic-assessment.md) | 「不知道」不是 0 | **没有证据 → 空曲线** ✓✓--**不是一条零线** ✗✗ ✓✓ |

## 4. Compare and Challenge

**「时间维度」到底是什么？** 我先想过几种 ✗✗：**存一份掌握度历史** ✗✗（新增状态 ✗✗--**证据已经是历史** ✓✓）、**按天聚合成一条课程级曲线** ✗✗（**「哪一天」是维度不是事实** ✗✗--**证据的时刻就是事实** ✓✓）、**用进度迁移当时间轴** ✗✗（**进度记的是「学到哪一步」，不是掌握程度** ✗✗）✓✓。

**最后选的是：每个知识点一条掌握度曲线** ✓✓--**每一步是「截至那一刻」的估计** ✓✓（**前缀估计** ✓✓）✓✓--**不是变化量** ✗✗--**两个样本能直接比** ✓✓ ✓✓。

**为什么前缀估计是对的？** **掌握度是证据的解读** ✓✓--**截至那一刻的证据给出截至那一刻的解读** ✓✓--**天然地就是一条曲线** ✓✓--**不需要额外造历史** ✓✓ ✓✓。

**曲线和当前估计会不会打架？** 不会 ✓✓--**同一个函数、同一批证据** ✓✓--**最后一个样本就是当前估计** ✓✓--**看板上的两处说的是同一件事** ✓✓ ✓✓。（这条是设计时就盯着的：**两处不一致比没有更糟** ✗✗ ✓✓）

**没有数据怎么显示？** **空** ✓✓--**不是 0、不是一条平线** ✗✗（ADR-0023 ✓✓）✓✓--**「不知道」是一等状态** ✓✓ ✓✓。

**不画图怎么表达？** **一句话** ✓✓--**「练了 N 次 · 最近什么时候 · 比上次高了/低了/一样」** ✓✓--**全是事实，没有推测** ✓✓ ✓✓。

**一个诚实的缺点**：**空列表分不出「没给来源」与「没有证据」** ✗✗--**所以要么给来源，要么不给** ✗✗--**这里选了后者** ✓✓（**部署里给了来源** ✓✓）✓✓--**这个缺点写进了 ADR** ✓✓。

## 5. Engineering Practice

- `core/learning/mastery.py`：**`MasterySample`** ✓✓ + **`mastery_history(evidence)`** ✓✓--**纯函数** ✓✓--**按时刻排序后逐个前缀估计** ✓✓--**没有证据就是空** ✓✓ ✓✓。
- `core/application/mastery.py`：**`MasteryHistory`** ✓✓ + **`MasteryHistorySource`** 窄端口 ✓✓ + **`EvidenceMasterySource.history`** ✓✓--**与 `estimates` 同一套口径与可靠度** ✓✓ ✓✓。
- `core/application/dashboard.py`：`DashboardPoint.history` ✓✓ + **`DashboardService.history`**（可选端口 ✓✓）--**不给就没有这一段** ✓✓ ✓✓。
- `api/schemas.py`：**`DashboardMasterySampleResponse`** ✓✓ + **`DashboardPointResponse.mastery_history`** ✓✓。
- `api/dependencies.py`：看板的曲线来源与掌握度来源**同一个对象** ✓✓--**口径天然一致** ✓✓ ✓✓。
- `ui/dashboard.html`：知识点表加一列「时间维度」 ✓✓--**一句话** ✓✓--**不画图** ✗✗ ✓✓。
- 测试：领域层 3 条（曲线形状 ✓✓、按时刻排序 ✓✓、空 ✓✓）、接口层 2 条（**曲线带在响应里** ✓✓、**末样本 = 当前估计** ✓✓、**没有证据就没有曲线** ✓✓）、浏览器 1 条（**「练了 2 次 · 比上次高了」** ✓✓）✓✓。
- 文档：ADR-0099 ✓✓、`ui-plan.md` §8 第五期 ✓✓（**ADR-0086 §4：界面改造先出方案** ✓✓）、`domain.md` §4.63 ✓✓、**台账 P5-3 结清** ✓✓ ✓✓。

## 6. Reflection

**「时间维度」最容易被做成一个图** ✗✗--**图好看，但它把「估计」画成了「事实曲线」** ✗✗--**而掌握度本来就是解读** ✓✓。**一句话反而更诚实** ✓✓--**它说「练了 2 次、最近一次比上次高了」，没说「你的能力在上升」** ✗✗ ✓✓。

**时间维度的本质是「多一个口径」，不是「多一张表」** ✓✓--**前缀估计这个做法把「历史」从存储问题变成了计算问题** ✓✓ ✓✓。

**今天这条是从台账里长出来的** ✗✗--**P5-3 在台账上躺了多久？** ✗✗--**Day 96 把它核对成「部分」，今天补齐** ✓✓--**「过一遍台账」不是 paperwork，是**真的会把欠账变成活** ✓✓ ✓✓。

## 7. Output

- 文档：ADR-0099、`ui-plan.md` §8 第五期、`domain.md` §4.63、台账 P5-3 结清 ✓✓、主题笔记 97 ✓✓、`current-work.md` ✓✓、技术总结数字 ✓✓。
- 测试：领域层 3 条、接口层 2 条、浏览器 1 条 ✓✓。
- 代码：`core/learning/mastery.py`、`core/application/mastery.py`、`core/application/dashboard.py`、`api/schemas.py`、`api/dependencies.py`、`ui/dashboard.html` ✓✓。
