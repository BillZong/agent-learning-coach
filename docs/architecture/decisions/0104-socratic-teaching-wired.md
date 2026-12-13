# ADR-0104: 苏格拉底式教学接进产品——那个被收掉的选项回来了

- 状态:已接受
- 日期:2026-12-13

## 背景

台账 **P0-H**:**苏格拉底式教学没有接线** ✗✗。

**核对到的事实** ✓✓：

1. **能力在** ✓✓--`TutorService` 的 `socratic` 是可选注入点 ✓✓--`SocraticTeacher`
   （Day 34 ✓✓）能提问、也能理解回答并决定下一步 ✓✓；
2. **生产装配没传** ✗✗--`api/dependencies.py` 只装了 `DirectTeacher` ✗✗；
3. **于是那个选项会 500** ✗✗--`api/schemas.py` 允许 `mode="socratic"` ✗✗--
   **请求走到 `raise ValueError("未配置苏格拉底式教学")`** ✗✗--**而
   `api/errors.py` 没有 `ValueError` 的 handler** ✗✗--**结果是 500** ✗✗ ✗✗。

**Day 101 的处置** ✓✓：**删掉那个兑现不了的选项** ✓✓（`Literal["direct"]` ✓✓）--
**不留骗人的接口** ✓✓ ✓✓。

**Day 102 把线接上** ✓✓--**选项因此回来** ✓✓。

## 决策

### 1. 生产装配传上那个注入点

`api/dependencies.py` 的 `TutorService(...)` 多传一个
`socratic=SocraticTeacher(client=llm)` ✓✓。

**与直接教学共用同一个模型客户端与同一套上下文装配** ✓✓--**模式只决定指令**
✓✓（Day 33 的设计 ✓✓）--**这不是第二套教学** ✗✗ ✓✓。

### 2. `mode` 的两个选项都兑现得了

`api/schemas.py` 改回 `Literal["direct", "socratic"]` ✓✓。

**「接口上有个选项但兑现不了」是最坏的一种** ✗✗--**它比没有那个选项更糟** ✗✗--
**没有只是缺功能** ✗✗--**有了却 500 是骗人** ✗✗ ✓✓。

### 3. mock 也要会问

**mock 客户端按指令分派** ✓✓--**苏格拉底式的请求要的是「一个问题」** ✓✓--**不是
一段讲解** ✗✗--**给了讲解结构，那一问就是空的** ✗✗--**学习者收到一条空消息**
✗✗ ✗✗。

**这一条是 Day 75 的教训** ✓✓--**「mock 也要会出题」** ✓✓--**否则演示里那条路永远
是坏的** ✗✗ ✓✓。

### 4. 界面上要选得到

**会话页加「怎么教」** ✓✓--**两个选项** ✓✓--**会话标签上写清这一场是哪种** ✓✓。

**端点接上了不算「产品里有」** ✗✗--**界面上选得到才算** ✗✗ ✓✓。

## 后果

- **苏格拉底式教学在产品里存在了** ✓✓--**API 与界面都选得到** ✓✓--**教练回的是
  一个问题** ✓✓ ✓✓；
- **那个选项不再会 500** ✓✓--**Day 101 那条 422 断言改成端到端用例** ✓✓--
  **测试跟着决定走，不是决定跟着测试走** ✗✗ ✓✓；
- **回答的理解与下一步仍然没有接线** ✗✗--`TutorService._teach` 的苏格拉底分支只调
  `ask` ✗✗--**`SocraticTeacher.assess` 与 `choose_next_mode` 在生产里没有调用方**
  ✗✗--**所以一场苏格拉底式会话是「每轮问一个问题」** ✗✗--**不会判断学习者答得
  对不对、也不会决定该给提示还是该推进** ✗✗--**登记为台账 P0-J** ✗✗ ✓✓。

## 相关文档

- 装配：[`api/dependencies.py`](../../../src/agent_learning_coach/api/dependencies.py) ✓✓
- 能力：[`core/application/socratic.py`](../../../src/agent_learning_coach/core/application/socratic.py) ✓✓
- 界面：[`ui/session.html`](../../../src/agent_learning_coach/ui/session.html) ✓✓
- 台账：[`open-issues.md`](../../product/open-issues.md) 的 **P0-H** 与 **P0-J** ✓✓
- 上一步：[ADR-0102](0102-confirmation-fingerprint.md)、[Day 101 收掉选项的记录](../../product/current-work.md) ✓✓
