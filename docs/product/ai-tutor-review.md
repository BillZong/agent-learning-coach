# AI Tutor 与记忆回顾（Day 32–36）· Week 6 Review

> 日期：2026-11-29 ｜ 范围：Week 6 · AI Tutor & Memory（Day 32–36）
> 依据：Plan.md（Week 6、Phase 2 Acceptance）、OKR.md（KR3.x）、ADR-0034～0038、仓库现状

**这次回顾回答三个问题**：既定的计划兑现了多少？遗留有多少？Phase 2 能不能关？

**结论速览**

| 维度 | 结论 |
| ---- | ---- |
| Plan.md Day 32–36 | **48 项全部兑现**（Day 32 的 10、Day 33 的 10、Day 34 的 9、Day 35 的 9、Day 36 的 10） |
| Plan.md Phase 2 Acceptance | **7 条里 6 条达成**；1 条**部分达成**（「根据学习者情况调整教学内容与方式」——本阶段保证「该带的带上了」，教法自适应属 Phase 4） |
| OKR | KR3.1–3.4 达成；**KR3.5（教学效果的量化提升）未达成**——本阶段交付的是**机制**，不是效果 |
| ADR | ADR-0034～0038 已接受（5 篇） |
| 遗留 | Day 32–36 共 12 条：**已关闭 3**（R-9 ～ R-12）；**有前置条件 6**；**需要决策 3** |
| 复盘新发现 | **1 个真 bug**：过期判定排在作用域匹配之后 → 已学会的知识点的「弱点」记忆仍被带上（规则顺序也是设计） |

**一句话总结**：**Phase 2 的机制齐了——上下文装得齐、引用守得住、多轮接得上；但「带对上下文」与「教得好」之间还隔着一条没有跨过去的河**（RegulaTutor 的实测：Evidence +13.2 分、Diagnosis +11.6 分，**Teaching 只 +0.2 分** ✓）。本阶段交付的是**让上下文正确**，效果要等 Phase 3 的练习与评估来量 ✓✓。

---

## 1. Plan.md 对照（Day 32–36）

### Day 32 · Context Engineering（10 项，全部兑现）

| 计划项 | 状态 | 证据 |
| ------ | ---- | ---- |
| 研究 Context Engineering | ✅ | [ADR-0034](../architecture/decisions/0034-tutor-context-priority.md)；Topic 32 |
| 研究 Prompt Construction | ✅ | ADR-0034 |
| 研究上下文优先级 | ✅ | ADR-0034（固定优先级 + 先丢整段） |
| 实现 Tutor Context Builder | ✅ | `core/application/tutor_context.py`：`TutorContextBuilder` + 八段 |
| 集成 Learner Profile | ✅ | Day 32 留字段，**Day 36 接上**（从长期记忆现算 ✓） |
| 集成 Learning Goal | ✅ | `core/learning/goal.py` + 上下文目标段 ✓ |
| 集成 Learning Progress | ✅ | `core/learning/progress.py` + 上下文进度段 ✓ |
| 集成 Knowledge Retrieval | ✅ | Day 30 的检索 + Day 36 的材料段 ✓ |
| 编写 Context Tests | ✅ | `tests/test_tutor_context.py`（**Day 36 扩到八段 ✓**） |
| 交付 Tutor Context Builder | ✅ | ADR-0034 |

### Day 33 · Direct Teaching（10 项，全部兑现）

| 计划项 | 状态 | 证据 |
| ------ | ---- | ---- |
| 研究教学内容生成 | ✅ | Topic 33 |
| 研究解释、示例和渐进式讲解 | ✅ | ADR-0035 |
| 实现 Direct Teaching Prompt | ✅ | `core/application/teaching.py`：`DIRECT_TEACHING_INSTRUCTIONS` |
| 实现结构化教学输出 | ✅ | `TeachingOutput` / `TeachingExample`（Pydantic ✓） |
| 实现知识点讲解 | ✅ | `TeachingOutput.explanation` |
| 实现示例生成 | ✅ | `TeachingExample`（分步 + 钩子问题 ✓） |
| 验证 RAG Citation | ✅ | Day 31 的门禁（`check_grounding` ✓） |
| 建立 Teaching Evaluation Cases | ✅ | `TeachingCase` + `load_teaching_cases` + `evaluate_teaching` |
| 交付 Direct Teaching Mode | ✅ | ADR-0035；`examples/direct_teaching.py` |
| （Day 31 的收尾）完成 Week 5 Review | ✅ | [`rag-engineering-review.md`](./rag-engineering-review.md) |

### Day 34 · Socratic Teaching（9 项，全部兑现）

| 计划项 | 状态 | 证据 |
| ------ | ---- | ---- |
| 研究 Socratic Method | ✅ | Topic 34；ADR-0036 |
| 研究引导式提问策略 | ✅ | ADR-0036（三阶段：探问 → 脚手架 → 揭示 ✓） |
| 实现 Socratic Teaching Prompt | ✅ | `SOCRATIC_TEACHING_INSTRUCTIONS` + `QUESTION_INSTRUCTIONS` |
| 实现提问与追问 | ✅ | `SocraticTeacher.ask` |
| 实现回答理解 | ✅ | `SocraticTeacher.assess` → `SocraticAssessment` |
| 实现教学模式切换 | ✅ | `choose_next_mode` / `choose_mode_for_request` |
| 对比两种教学模式的效果 | ✅ | `ModeComparison` + `examples/socratic_teaching.py` |
| 交付 Socratic Teaching Mode | ✅ | ADR-0036 |
| 编写评估用例 | ✅ | `SocraticCase` + `evaluate_socratic` |

### Day 35 · Learning Session（9 项，全部兑现）

| 计划项 | 状态 | 证据 |
| ------ | ---- | ---- |
| 研究对话 Session 管理 | ✅ | Topic 35；ADR-0037 |
| 研究长期学习上下文 | ✅ | DeepTutor（arXiv:2604.26962）：两条上下文线 + 细粒度轨迹 ✓ |
| 定义 Learning Session | ✅ | `core/learning/session.py`：`LearningSession` + `LearningMessage` |
| 实现 Session Persistence | ✅ | `LearningSessionRepository` + codec + 内存实现 + `migrations/0003_learning_sessions.sql`（**真实库验证 ✓**） |
| 实现 Message Persistence | ✅ | 同上（消息是会话的内层列表 ✓） |
| 实现 Session History | ✅ | `LearningSession.history(limit)` ✓ |
| 实现 Session Context Loading | ✅ | `LearningSessionService.load` ✓ |
| 编写多轮对话测试 | ✅ | `tests/test_learning_session.py`（20 个 ✓） |
| 交付 Learning Session Module | ✅ | ADR-0037；`examples/learning_session.py` |

### Day 36 · Memory Integration（10 项，全部兑现）

| 计划项 | 状态 | 证据 |
| ------ | ---- | ---- |
| 回顾 Memory 设计 | ✅ | `core/memory/`（Store 协议 + 两个实现 + Manager + Policy + Profile ✓） |
| 研究个性化学习上下文 | ✅ | RegulaTutor（arXiv:2610.13399）、LongTutor（ACL 2026）、DeepTutor ✓ |
| 集成 Learner Profile | ✅ | `MemoryRetriever` 从语义记忆现算画像 ✓（ADR-0038） |
| 集成 Mastery Record 接口 | ✅ | `MasterySource` **协议** + `ProgressMasterySource` ✓ |
| 集成历史学习记录 | ✅ | 上下文 `history` 段（跨会话 ✓） |
| 实现必要的 Memory Retrieval | ✅ | `MemoryRetriever`——四条确定性取舍规则 + 报告 ✓ |
| 验证上下文相关性 | ✅ | `tests/test_tutor_memory.py`（20 个 ✓）+ 取舍报告 ✓ |
| 编写 Tutor E2E Tests | ✅ | `tests/test_tutor_e2e.py`（12 个 ✓） |
| 交付 AI Tutor v1 | ✅ | `core/application/tutor.py`：`TutorService` ✓；`examples/ai_tutor.py` ✓；ADR-0038 |
| 完成 Week 6 Review | ✅ | 本文件 ✓ |

## 2. OKR 对照

| KR | 状态 | 证据 |
| -- | ---- | ---- |
| KR3.1 教学上下文装配 | 达成 | ADR-0034 + 八段上下文 ✓ |
| KR3.2 直接教学与苏格拉底式教学 | 达成 | ADR-0035 / ADR-0036 + 两套评估用例 ✓ |
| KR3.3 学习会话与持久化 | 达成 | ADR-0037 + 真实 PostgreSQL schema ✓ |
| KR3.4 学习者上下文接入 | 达成 | ADR-0038（画像 / 掌握度 / 历史 / 相关记忆 ✓） |
| KR3.5 教学效果的量化提升 | **未达成** | 本阶段只交付**机制**；效果度量属 Phase 3 的练习与评估 ✓✓ |

## 3. ADR 对照

| ADR | 主题 | 状态 |
| -- | ---- | ---- |
| [0034](../architecture/decisions/0034-tutor-context-priority.md) | Tutor 上下文的分段与优先级 | 已接受 |
| [0035](../architecture/decisions/0035-direct-teaching.md) | 直接教学模式 | 已接受 |
| [0036](../architecture/decisions/0036-socratic-guidance.md) | 苏格拉底式引导 | 已接受 |
| [0037](../architecture/decisions/0037-learning-session.md) | 学习会话与运行会话分开 | 已接受 |
| [0038](../architecture/decisions/0038-learner-context-integration.md) | 学习者上下文的接入 | 已接受 |

## 4. 遗留问题台账（Phase 2 · Tutor）

编号延续 [RAG 工程回顾](rag-engineering-review.md) 的 §4 台账（R 系列）。

| # | 问题 | 来源 | 状态 / 插入点 |
| - | ---- | ---- | -------- |
| **R-1** | **教学效果的量化提升没有度量** | 本次复盘 | **需要决策**——Phase 3 的练习与评估（Day 37–42）接手 ✓✓ |
| **R-2** | **上下文八段的预算分配没有依据**（先丢整段够不够） | T-32 | **有前置条件**——等真实语料与真实会话长度（Day 41 前后） |
| **R-3** | **记忆的写入时机未定**（会话结束时？每 N 轮？） | T-10 的遗留 | **需要决策**——与 Phase 4 的自适应策略一起定 ✓ |
| **R-4** | **记忆的 `scope` 没有统一约定**（id 还是标题） | 本次复盘 | **有前置条件**——等记忆词表扩展时一起定（Phase 4） |
| **R-5** | **相关性的判断只到规则层**（没有 CAMM 解读） | 本次复盘 | **有前置条件**——Phase 4 的自适应学习 ✓✓ |
| **R-6** | **记忆没有向量检索**（靠作用域命中） | 本次复盘 | **有前置条件**——等记忆向量化（Phase 3 的练习数据先要向量化 ✓） |
| **R-7** | **掌握度没有量化**（`certainty` 恒为 `None`） | T-18 | **有前置条件**——Day 43（Mastery Model）✓✓ |
| **R-8** | **会话记录变大后的存储成本没量** | T-35 | **有前置条件**——真实使用才知道 ✓ |
| **R-9** | **上下文里的「进度」段与「掌握度」段职责重叠** | 本次复盘 | **已关闭**——Tutor 只传掌握度（ADR-0038 §4）✓ |
| **R-10** | **`MemoryManager.profile` 的口径比 Tutor 宽**（情节记忆也进画像桶） | 本次复盘 | **已关闭**——不是缺陷（用途不同），Tutor 走自己的口径（ADR-0038 补充说明）✓ |
| **R-11** | **引用标记的登记簿跨会话不共享**（每轮新建则标记漂移） | 本次复盘 | **已关闭**——`TutorService.registry` 是服务级的，一份登记簿 ✓ |
| **R-12** | **模型不引用材料时的门禁策略**（`require_citation` 默认 False） | T-33 | **已关闭**——Tutor 默认 `require_citation=True` ✓✓ |

## 5. 复盘发现的问题（已修）

1. **过期判定排在作用域匹配之后** ✓✓——「闭包」既是焦点又已学会，作用域匹配先命中，
   于是「闭包是弱点」这条**已经过期的解读**仍被带进上下文 ✓。修复：把过期判定
   提到作用域匹配**之前** ✓✓（`core/application/memory_retrieval.py` 的 `_judge`）。
   **规则顺序也是设计** ✓✓✓——这不是代码风格问题，是**语义**问题 ✓。
2. **`LearningSessionService.load` 的 `goal` / `progress` 用了 `object` + `type: ignore`**
   ✓✓——两个 `# type: ignore` 把类型检查关掉了 ✓。修复：改成 `LearningGoal` /
   `LearningProgress` ✓。
3. **`focus_point_id` 为空串的会话**——Day 35 的实现里焦点是必填的 ✓，而 Tutor
   的第一版草稿用 `KnowledgePointId("")` 兜底 ✓✓——那会被领域层拒绝（`require_text`）
   ✓。修复：定不出焦点就**明确报错**，不兜底 ✓✓。

## 6. 工程质量指标

| 指标 | 数值 | 说明 |
| ---- | ---- | ---- |
| 测试 | **1115 passed** | `uv run pytest`（含真实 PostgreSQL 的 pgvector 用例 ✓） |
| 静态检查 | ruff + mypy 全绿 | `make check`；mypy 覆盖 88 个源文件 ✓ |
| ADR | 38 篇 | `docs/architecture/decisions/`；Phase 2 新增 0034–0038 ✓ |
| 可运行示例 | 34 个 | `examples/`，全部无凭证可跑 ✓ |
| 新增测试 | 34 个 | `tests/test_tutor_memory.py`（20）+ `tests/test_tutor_e2e.py`（14 ✓） |

## 7. 仍然待 Day 37 及之后

- **Phase 3 · Practice & Assessment**（Day 37–42）：练习生成、提交建模、评分标准、
  **掌握度模型**（Day 43–44）✓✓——R-1 与 R-7 在那里收口 ✓。
- **Phase 4 · Adaptive Learning**（Day 45–56）：**R-3 / R-5**（自适应策略、CAMM
  解读）在那里收口 ✓✓。
- **Phase 5 · Productization**（Day 57–66）：API、可靠性、安全、文档与演示 ✓。

## 8. Phase 2 验收

见 [Phase 2 阶段验收](phase-2-acceptance.md) ✓——**机制层面通过**，效果层面留给
Phase 3 ✓✓。

## 相关文档

- [Phase 2 阶段验收](phase-2-acceptance.md)
- [RAG 工程回顾（Day 27–31）· Week 5 Review](rag-engineering-review.md)
- [路线图](roadmap.md)、[MVP 定义](mvp.md)
- [ADR-0034](../architecture/decisions/0034-tutor-context-priority.md) ～
  [ADR-0038](../architecture/decisions/0038-learner-context-integration.md)
