# Topic: 降级报告怎么端到学习者眼前

> Day 98 | Phase 5 · Productization & Delivery | 主教材:-(本阶段无主教材章节) | 外部参考:- | 状态:已完成

## 1. Engineering Question

台账 **P1-E**:**降级报告的处置策略没人定** ✗——「补题、忽略还是人工处理」✓✓。
核对时发现更硬的一件事:**报告在领域层算出来了,但 API 边界把它丢了** ✗✗——`DegradationReport`
不进 `DiagnosisResponse`,**学习者根本看不到** ✗✗。

**「报告了」与「有人看见」是两件事** ✓✓。这一轮回答:**谁看、谁决定、报告怎么到眼前** ✓✓。

## 2. Key Findings

### 2.1 证据全在,降级只是读法

`Diagnosis` 保留了全部证据 ✓✓(ADR-0023 ✓✓:映射缺失的作答也是事实 ✓✓)--
**降级不需要另存** ✓✓,从证据现推 ✓✓。证据里已经带着「哪道题没对上考点」✓✓,
`is_mapped` 与 `grading` 两个字段就够 ✓✓。

### 2.2 一处实现,两边共用

推导收进 `degradation_report()` ✓✓(`core/learning/diagnosis.py` ✓✓),`Diagnosis.degradation()`
与 `assess_diagnosis` 共用 ✓✓--**诊断实体与诊断评估不会算出不一样的降级** ✓✓ ✓✓。

### 2.3 补题不能自动做

**自动补题会让「这一次的诊断」变成「另一道题的诊断」** ✗✗--学习者不知道自己
答的是哪一道 ✗✗,判定的依据变了也不知道 ✗✗。**补题是显式动作** ✓✓,入口已有 ✓✓
(`POST /goals/{goal_id}/exercises/generate` ✓✓)。

### 2.4 「人工处理」就是「看到报告」

**没有别的形** ✓✓:报告到眼前 ✓✓(诊断响应带 `degradation` ✓✓、诊断页说人话 ✓✓),
**要不要补题由学习者决定** ✓✓。「忽略」不需要代码 ✓✓--**不点就是忽略** ✓✓。

## 3. Mental Model

| 谁 | 做什么 |
| --- | --- |
| 系统 | **不判定、不计入、报出来** × 三条底线(前两条在 ADR-0023 ✓✓) |
| 学习者 | **看到报告** ✓✓;**要不要补题是他的决定** ✓✓ |
| 补题 | **显式动作** ✓✓(入口已有 ✓✓) |
| 忽略 | **什么都不做** ✓✓--不点就是忽略 ✓✓ |

## 4. Verification

- `tests/test_api.py::test_a_diagnosis_shows_what_it_could_not_judge` ✓✓:映射缺失的证据
  在响应里被数出来 ✓✓,`undecided` 不跟着涨 ✓✓。
- `tests/test_ui_browser.py::test_the_diagnosis_page_shows_what_it_could_not_judge` ✓✓:
  真浏览器里诊断页说「1 道题没对上考点」「没有计入判定」✓✓。
- `tests/test_learning_assessment.py` ✓✓:降级报告换家后语义没变 ✓✓。

## 5. 未决问题

- **降级项要不要也进看板** ✗✗--今天只在诊断页 ✓✓(看板是课程级 ✓✓,降级是单次诊断的 ✓✓);
- **「一共降级过几次」** 需要另一套聚合 ✗✗--**今天是逐次的** ✓✓。

## 6. Reflection

**「报告了」不等于「有人看见」** ✓✓--这一轮修的就是这个差别 ✓✓。
**把处置策略写进 ADR 之前,先问「报告到不到眼前」** ✓✓--不然定的策略没人执行 ✓✓。

## 7. Output

- 决定:[ADR-0100](../../architecture/decisions/0100-degradation-policy.md)。
- 台账:**P1-E 结清** ✓✓--**其余 6 条「部分」推到「明确推迟」** ✓✓(理由与重估时点都写了 ✓✓)。
- 代码:`core/learning/diagnosis.py`、`api/schemas.py`、`ui/diagnosis.html`。
