# Topic: Memory Integration

> Day 36 ｜ Phase 2 · AI Tutor ｜ 主教材：—（本阶段无主教材章节） ｜ 外部参考：RegulaTutor（arXiv:2610.13399）——「找得到不等于该用」、有界的检索视图、记录的生命周期与解读的生命周期分开管；LongTutor（ACL 2026）——长历史教学的效果拆成 Evidence / Diagnosis / Teaching 三段来测；DeepTutor（arXiv:2604.26962）——两条上下文线与细粒度轨迹 ｜ 状态：已完成

## 1. Engineering Question

Learner Profile、Mastery 与历史学习记录如何进入 Tutor 上下文，而不至于淹没当前学习目标？

## 2. Primary Reading

- Book: —（本阶段无主教材章节）
- Chapter / Section: —
- 核心观点：
  - **「找得到不等于该用」**：检索回答「有哪些」，教学需要「这一轮该带哪些」 ✓✓。
  - **有界的检索视图**：累积的学习者信息与送进这一次调用的上下文要分开 ✓✓。
  - **记录的生命周期与解读的生命周期分开管**：过去的错误仍是有效观察，但学习者
    已经克服之后还去补这个错误就不合适了 ✓✓✓。
  - **长历史教学要分三段测**：Evidence（证据找没找到）、Diagnosis（据此的判断对不对）、
    Teaching（教得好不好） ✓✓✓。

## 3. Cross References

| 来源 | 核心观点 | 与本项目的关系 |
|---|---|---|
| RegulaTutor（arXiv:2610.13399） | 有界的检索视图；找得到不等于该用；解读会过期 | 直接支撑「**记忆召回是取舍不是检索**」与「**过期判定**」 ✓✓ |
| LongTutor（ACL 2026） | 长历史教学分 Evidence / Diagnosis / Teaching 三段测 | 本阶段只管前两段；第三段由 Day 33 / 34 的评估集负责 ✓✓ |
| DeepTutor（arXiv:2604.26962） | 静态知识 + 动态学习者记忆两条线 | 沿用：材料一条线、学习者上下文一条线 ✓ |
| 本项目 ADR-0034 | 上下文分段 + 固定优先级 + 先丢整段 + 如实报告 | 上下文从五段变八段，规则不变 ✓✓ |
| 本项目 ADR-0037 | 历史进转录、状态进上下文 | 延续：跨会话的历史进上下文，会话内的对话进转录 ✓✓ |
| 本项目 ADR-0015 | 不变量只在内存校验；写入路径必须复用 | 画像是**记忆的视图**，不另存一份 ✓✓ |
| 本项目 ADR-0025 | 计划版本化 | 不涉及 ✓ |
| 本项目 Topic 43 / 44（未做） | 掌握度量化 | 本日只做**接口**，量化留给它们 ✓✓ |

## 4. Compare and Challenge

- **不同资料有哪些一致观点？**
  上下文要**有界**；历史要**挑**而不是全带；**记录与解读的生命周期要分开**；证据
  找到 ≠ 教得好。
- **哪些观点存在分歧？**
  - **相关性怎么判**。RegulaTutor 用「Evidence Resolution Loop」——让模型按需要
    检索、引用、扩展 ✓；本项目用**确定性规则**（作用域 + 状态）✓。分歧来自
    **成本与确定性**：本项目还没有记忆向量化，且规则可测 ✓✓。
  - **要不要 CAMM 解读**。RegulaTutor 用认知 / 情感 / 元认知 / 动机四类过程把证据
    解释成教学策略 ✓；本项目**不做** ✓——那是 Phase 4 自适应学习的事 ✓✓。
- **分歧来自应用场景、设计目标还是技术演进？**
  主要来自**阶段**：本项目还在「把上下文带对」，没到「据此改教法」 ✓✓。
- **哪些结论缺少充分证据？**
  - **规则式召回会不会漏**——一条记忆若作用域写错（写成标题而非 id），就命不中 ✓；
  - **上下文变长八段，预算取舍还够不够用**——没量过 ✓；
  - **带上上下文到底提升多少教学效果**——RegulaTutor 的数据里 Teaching 只涨 0.2
    分（Evidence +13.2、Diagnosis +11.6）✓✓✓，本项目没有对应实验 ✓。
- **哪些观点不适用于当前项目？**
  - **CAMM 与教学策略**：Phase 4 ✓；
  - **PairRoute 的离线精修**：需要轨迹数据与人工审核，超出当前规模 ✓；
  - **记忆的向量检索**：等记忆向量化 ✓。

## 5. Engineering Practice

- **实现了什么？**
  - **`core/application/mastery.py`**（新增）：`MasteryRecord`（状态 / 确信度 / 依据 /
    更新时刻）、`MasterySource` **协议**、`ProgressMasterySource`（从进度推导）、
    `MasteryView` ✓。
  - **`core/application/memory_retrieval.py`**（新增）：`MemoryRetriever` + `MemoryView`
    + `MemoryRelevance`——**取舍规则 + 取舍报告** ✓。
  - **`core/application/tutor.py`**（新增）：`TutorService` + `TutorRequest` +
    `TutorTurn`——**AI Tutor v1 的用例编排** ✓。
  - **`core/application/tutor_context.py`**（改）：新增 `mastery` / `history` /
    `notes` 三段 + `TutorContext.with_transcript` ✓。
  - **`core/application/teaching.py` / `socratic.py`**（改）：`TeachingRequest.transcript`
    ——对话历史进运行时转录 ✓。
  - **`core/application/session.py`**（改）：`get` / `transcript` 两个方法；`goal` /
    `progress` 的类型改准确 ✓。
  - **测试**：`tests/test_tutor_memory.py`（20 个）、`tests/test_tutor_e2e.py`（14 个）。
  - **示例**：`examples/ai_tutor.py`（新增）。
  - **文档**：ADR-0038、ADR 索引、`domain.md` §4.10、`memory.md` §4、roadmap、
    Topic 36、Day 36、Week 6 Review、Phase 2 验收报告。
- **为什么这样设计？**
  - **召回是取舍不是检索**——四条确定性规则 + 报告 ✓✓；
  - **过期判定排在作用域匹配之前**——学会了还拿「弱点」讲一遍，是在教一个不成立
    的解读 ✓✓✓；
  - **掌握度是接口**——量化模型属 Topic 43 / 44，换实现不改调用方 ✓✓；
  - **`certainty=None` ≠ 0**——「不知道」与「确定不会」是两件事 ✓✓；
  - **只问相关的那几个点**——全表进上下文就是淹没目标的开始 ✓；
  - **对话历史插在状态之后、问题之前**——模型先看背景，再看诉求 ✓✓；
  - **当前会话不进历史段**——历史段说的是跨会话的痕迹 ✓。
- **有哪些替代方案？**
  | 替代方案 | 结果 |
  | -------- | ---- |
  | 用文本相似度召回记忆 | 命中不稳定、不可测；要等记忆向量化 ✗ |
  | 把全部记忆塞进上下文 | 预算被记忆吃光，淹没当前目标 ✗✗ |
  | 让模型自己决定带哪些记忆 | 不可测、不可复现；且每次都要多一次模型往返 ✗ |
  | 只带画像不带原始记忆 | 丢掉「学习者怎么想错的」这条证据 ✗ |
  | 掌握度直接用进度，不做接口 | Topic 43 落地时上下文形状要跟着变 ✗✗ |
  | 上下文里同时放掌握度与进度 | 同一件事说两遍，浪费预算 ✗ |
- **测试结果如何？**
  - `tests/test_tutor_memory.py`：20 个用例（从进度推导 / 无进度 / 非法确信度 /
    前置未学会 / 语义记忆进画像 / 作用域命中 / 作用域不命中 / **弱点过期** /
    **经历不过期** / 通用规则 / 有界 / 取舍报告 / 三段渲染 / 空段不占位 /
    **转录插在状态与问题之间**）。
  - `tests/test_tutor_e2e.py`：14 个用例（一轮教学并记录 / 上下文带齐学习者状态 /
    掌握度只取焦点 + 前置 / 材料被引用且门禁放行 / 会话落库 / 取舍报告 /
    **第二轮带上一轮** / 当前会话不进历史段 / 跨会话进历史段 / 定不出焦点就报错 /
    会话不存在就新开 / **有材料要求引用** / **没材料放宽** / 未知模式报错）。
  - 全量：**1115 passed**（+34）；`ruff` / `mypy` 全绿；三十四个示例跑通。
- **实践结果是否支持阅读材料中的观点？**
  支持：**「找得到不等于该用」** ✓✓——实现时最花心思的不是「怎么找到记忆」，而是
  「这一轮该带哪几条、凭什么丢」 ✓✓；**有界视图** ✓；**解读会过期** ✓✓（第一次
  实现把过期规则排在作用域匹配之后，测试立刻暴露——**规则顺序也是设计** ✓✓✓）。
  **修正**一条：原以为「召回」= 相似度检索 ✓；实际上**作用域 + 状态**这套
  确定性规则已经能覆盖教学场景的主要需求 ✓✓，语义召回可以等 ✓。

## 6. Reflection

1. **今天最重要的知识是什么？**
   **检索与取舍是两件事** ✓✓。RegulaTutor 那句「retrieving relevant records does
   not by itself specify how those records should guide teaching」——**找到记录只
   回答了「有哪些」，教学需要的是「这一轮带哪些、凭什么丢」** ✓✓。本项目把它落成
   四条确定性规则 + 一份取舍报告 ✓✓。
2. **哪个观点改变或修正了原来的理解？**
   原以为「记忆过期」= 时间久了就该丢（像 TTL）✓✓。实际上 RegulaTutor 讲的是
   **另一件事**：记录仍然有效（上周卡在闭包是真的），但**解读**过期了（现在还把
   闭包当弱点就不对了）✓✓✓。**记录的生命周期与解读的生命周期要分开管** ✓✓——
   这条直接推出了「已学会的知识点，它的『弱点』记忆要丢，但『上周卡住』要留」这个
   看似矛盾的规则 ✓✓✓。
3. **当前实现还有哪些局限？**
   - **规则式召回会漏**——记忆的 `scope` 写成标题而不是知识点 id 就命不中 ✓；
   - **上下文八段的预算取舍没量过** ✓；
   - **没有 CAMM 解读**——「这些证据支持什么教学决策」没有做 ✓（Phase 4 ✓）；
   - **掌握度没有量化**——`certainty` 恒为 `None` ✓（Topic 43 ✓）；
   - **记忆的写入时机仍未定**——只做了取，没做「什么时候把这次会话变成记忆」 ✓✓；
   - **教学效果没有实验**——RegulaTutor 的数据说明「带对上下文」与「教得好」之间
     还差着 CAMM 与评估迭代 ✓✓✓。

## 7. Output

- Code / PR: `core/application/mastery.py`、`core/application/memory_retrieval.py`、
  `core/application/tutor.py`；`core/application/tutor_context.py`、
  `core/application/teaching.py`、`core/application/socratic.py`、
  `core/application/session.py`（改）
- Tests: `tests/test_tutor_memory.py`（20）、`tests/test_tutor_e2e.py`（14）；
  全量 1115 passed
- ADR: [ADR-0038](../../architecture/decisions/0038-learner-context-integration.md)
- Article Notes: [memory.md](../../engineering/memory.md) §4、
  [domain.md](../../engineering/domain.md) §4.10
- Unresolved Questions:
  - 记忆的 `scope` 该不该有统一约定（现在 id 与标题都能命中焦点，但过期判定只认 id）
  - 上下文八段的预算怎么分配（按线分？DeepTutor 的做法）
  - 什么时候把一次会话变成长期记忆（写入时机）
  - 要不要做记忆的向量检索（等记忆向量化）
  - 相关性的判断要不要升级成模型判断（CAMM）
  - 教学效果怎么测（Phase 3 的练习与评估）
