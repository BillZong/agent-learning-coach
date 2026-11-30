# 练习与评估回顾（Day 37–41）· Week 7 Review

> 日期：2026-11-30 ｜ 范围：Week 7 · Practice & Assessment（Day 37–41）
> 依据：Plan.md（Week 7、Phase 3 Acceptance）、OKR.md（KR2.5、KR2.6、KR2.8）、ADR-0039～0044、仓库现状

**这次回顾回答三个问题**：既定的计划兑现了多少？遗留有多少？Phase 3 现在到哪了？

**结论速览**

| 维度 | 结论 |
| ---- | ---- |
| Plan.md Day 37–41 | **40 项全部兑现**（Day 37 的 8、Day 38 的 7、Day 39 的 7、Day 40 的 8、Day 41 的 10） |
| Plan.md Phase 3 Acceptance | **6 条里 2 条达成、2 条部分达成、2 条未达成**（生成 ✓✓、评估 ✓✓、依据 ✓✓ 达成；提交与生成**接线未做** ✓✓；Mastery ✓✓ 与薄弱点 ✓✓ 未达成） |
| OKR | **KR2.5（Assessment）三条全部达成** ✓✓✓——可以关掉 ✓✓；KR2.6（Learner Modeling）与 KR2.8（端到端闭环）**未开始** ✓✓ |
| ADR | ADR-0039～0044 已接受（**6 篇** ✓✓） |
| 遗留 | Day 37–41 共 **21 条**：**已关闭 6**；**有前置条件 8**；**需要决策 7** |
| 复盘新发现 | **1 个真 bug**：题目标识漏了课程作用域 → 两门课同题会串（已修 ✓✓，Day 38 收尾 ✓✓） |

**一句话总结**：**Phase 3 的「造题—作答—评估—依据」这一段已经成形且可复现** ✓✓——但**它还没有接到学习者身上** ✓✓：**没有人在调用生成器** ✓✓，**没有评估结果回写掌握度** ✓✓，**闭环仍然是断的** ✓✓✓。本阶段交付的是**机制**，不是**效果** ✓✓（与 Week 6 同一句结论 ✓✓，但断口更靠后 ✓✓）。

---

## 1. Plan.md 对照（Day 37–41）

### Day 37 · Exercise Design（8 项，全部兑现）

| 计划项 | 状态 | 证据 |
| ------ | ---- | ---- |
| 研究 Assessment Design | ✅ | Topic 37；ADR-0039 |
| 研究练习题类型 | ✅ | ADR-0039（四种类型 = 「谁来判」的四种 ✓） |
| 研究 Rubric 基础 | ✅ | ADR-0039（结构分类与评估层级 ✓） |
| 定义 Exercise | ✅ | `core/learning/exercise.py`：`Exercise` 实体 ✓ |
| 定义 Exercise Type | ✅ | choice / short_answer / code / open ✓ |
| 定义 Difficulty | ✅ | basic / intermediate / advanced ✓（**两份词表合并成一份** ✓） |
| 定义 Exercise Knowledge Mapping | ✅ | `KnowledgeMapping`（带权重 ✓、权重和为 1 ✓） |
| 建立 Exercise Schema | ✅ | 构造期类型一致性校验 ✓✓；`migrations/0004_exercises.sql`（**真实库验证** ✓） |

### Day 38 · Exercise Generation（7 项，全部兑现）

| 计划项 | 状态 | 证据 |
| ------ | ---- | ---- |
| 研究 Structured Exercise Generation | ✅ | ADR-0040（题型与考点由调用方给 ✓） |
| 研究题目生成质量控制 | ✅ | ADR-0040（**三道质量闸** ✓✓：泄露答案 / 选项重复 / 难度不符 ✓） |
| 实现 Exercise Generator | ✅ | `core/learning/exercise_generation.py` ✓ |
| 实现题目 Schema Validation | ✅ | `PracticeExerciseSchema`（结构层 ✓） |
| 实现知识点关联 | ✅ | 考点与权重由请求给 ✓✓；模型只写理由 ✓✓ |
| 实现题目持久化 | ✅ | 协议 / codec / 内存实现 / `migrations/0004` ✓ |
| 建立题目质量测试集 | ✅ | `tests/data/practice_exercise_cases.json`（10 条 ✓✓，三层覆盖 ✓✓） |

### Day 39 · Submission Modeling（8 项，全部兑现）

| 计划项 | 状态 | 证据 |
| ------ | ---- | ---- |
| 研究 Submission Workflow | ✅ | Topic 39（自动评测流水线的通行形状 ✓✓） |
| 研究异步评估流程 | ✅ | ADR-0042（提交与评估是两段 ✓✓） |
| 定义 Submission | ✅ | `core/learning/submission.py` ✓ |
| 实现 Answer Submission | ✅ | `SubmittedAnswer`（选项 / 文本 ✓✓） |
| 实现 Submission Persistence | ✅ | 协议 / codec / 内存实现 / `migrations/0005` ✓ |
| 实现 Submission Status | ✅ | 四条状态 + **合法转移写死在领域层** ✓✓ |
| 实现重复提交处理 | ✅ | **按「有没有新信息」处理** ✓✓（幂等 ✓ / 新尝试 ✓ / 并发重算 ✓） |

### Day 40 · Rubric Design（8 项，全部兑现）

| 计划项 | 状态 | 证据 |
| ------ | ---- | ---- |
| 研究 Rubric-based Assessment | ✅ | ADR-0043（rubric 质量框架的 12 条准则 ✓✓） |
| 研究 Deterministic Evaluation | ✅ | ADR-0043（**可复现是评估的第一条底线** ✓✓） |
| 研究规则评分与模型评分的区别 | ✅ | ADR-0043 / ADR-0044（**每次同一个结果** ✓✓ vs 可能每次不同 ✓✗） |
| 定义 Rubric | ✅ | `core/learning/rubric.py` ✓（维度 + 档位 + 权重 + **知识点指向** ✓✓） |
| 实现 Rule-based Evaluator | ✅ | `evaluate_rubric` ✓✓（标记规则 ✓✓） |
| 实现评分结果结构化 | ✅ | `RubricEvaluation` / `CriterionEvaluation` ✓✓ |
| 实现错误分类 | ✅ | missing / incorrect / incomplete ✓✓ |
| 编写评分规则测试 | ✅ | `tests/test_learning_rubric.py`（29 个 ✓✓） |

### Day 41 · LLM-as-a-Judge（10 项，全部兑现）

| 计划项 | 状态 | 证据 |
| ------ | ---- | ---- |
| 研究 LLM-as-a-Judge | ✅ | Topic 41；ADR-0044（arXiv:2411.15594 综述 ✓✓） |
| 阅读相关评估研究 | ✅ | 位置偏差 ✓✓、冗长偏差 ✓✓、自我偏好 ✓✓、pointwise 一致性低于 pairwise ✓✓ |
| 研究 Judge Bias 和一致性 | ✅ | ADR-0044 §研究 ✓✓（**逐条打分的一致性代价被明确接受** ✓✓） |
| 实现 LLM Judge | ✅ | `core/learning/judge.py`：`LLMRubricJudge` ✓✓ |
| 实现结构化评分结果 | ✅ | `JudgeSchema` ✓✓；与规则评分**同一种结果** ✓✓ |
| 实现评估依据 | ✅ | **依据逐字来自作答** ✓✓；有分就要有据 ✓✓ |
| 对比 Rule Evaluator 与 LLM Judge | ✅ | `compare_evaluations` ✓✓（比较档位 ✓✓） |
| 记录评分分歧案例 | ✅ | `tests/data/judge_cases.json`（5 条 ✓✓，两个方向都覆盖 ✓✓） |
| 编写 Judge Evaluation Cases | ✅ | `tests/test_judge_dataset.py`（17 个 ✓✓） |
| 完成 Week 7 Review | ✅ | 本文 ✓ |

## 2. OKR 对照

| KR | 内容 | 状态 |
| -- | ---- | ---- |
| **KR2.5** ✓✓ | Exercise Generator + Submission ✓✓ | ✅ Day 38 / 39 |
| | **Rubric + Rule-based Evaluation + LLM Judge** ✓✓ | ✅ Day 40 / 41 ✓✓ |
| | 评估结果能提供**评分依据与反馈** ✓✓ | ✅ 反馈（Day 40 ✓）+ 依据（Day 41 ✓） |
| **KR2.6** ✓✓ | Mastery Record ✓✓ / Estimated vs Confidence ✓✓ / Assessment Evidence ✓✓ / 薄弱点 ✓✓ | ❌ **未开始**——Day 42–45 ✓✓ |
| **KR2.8** ✓✓ | Diagnose → Plan → Learn → Practice → Evaluate → Adapt **闭环** ✓✓ | ❌ **未闭环**——**练习 → 评估 → 回写这一段还没接上** ✓✓ |

**KR2.5 可以关掉** ✓✓✓——它的三条都兑现了 ✓✓。

## 3. ADR 对照

| ADR | 决策 | 状态 |
| --- | ---- | ---- |
| [0039](../architecture/decisions/0039-exercise-model.md) | 练习——类型决定判定方式，考点映射带权重 | 已接受 |
| [0040](../architecture/decisions/0040-exercise-generation.md) | 练习生成——类型与考点由调用方给，质量闸拦住「废题」 | 已接受 |
| [0041](../architecture/decisions/0041-practice-trigger.md) | 练习的触发——学习者发起时出一道题，任务与题目分开 | 已接受 |
| [0042](../architecture/decisions/0042-submission-modeling.md) | 提交——一次作答一条记录，重复提交按「有没有新信息」处理 | 已接受 |
| [0043](../architecture/decisions/0043-rubric-design.md) | 评分标准——维度带权重指向知识点，规则评分完全确定性 | 已接受 |
| [0044](../architecture/decisions/0044-llm-as-a-judge.md) | LLM 判官——档位封闭、依据逐字、分歧要记下来 | 已接受 |

## 4. 遗留问题台账（Phase 3 · Practice & Assessment）

**已关闭 6 条** ✓✓：题目 id 的推导（Day 38 ✓✓）、rubric 的结构与评估层级（Day 40
✓✓）、评估结果模型与评估器（Day 40 / 41 ✓✓）、提交的状态机（Day 39 ✓✓）、重复
提交的处理（Day 39 ✓✓）、题目持久化与提交持久化（Day 37 / 39 ✓✓）。

**有前置条件 8 条** ✓✓：

> **2026-11-30 更新** ✓✓（Day 43 之后核对 ✓✓）：下面几条原本挂在 Day 42–43 的
> 承接**没有兑现** ✓✓——**挂上去不等于做了** ✓✓，所以改成「原挂 Day XX → 改挂
> Day YY+」 ✓✓。
>
> **最新状态见 [Week 8 Review](./week-8-review.md) §6** ✓✓（Day 46 收口时核对过
> ✓✓）——**P3-2 与 P3-3 已闭合** ✓✓ ✓✓。

| # | 问题 | 承接 |
| - | ---- | ---- |
| P3-1 ✓✓ | 练习任务模型与任务状态 | ADR-0041 §1 ✓✓；Day 40 或之后 ✓✓ |
| P3-2 ✓✓ | 提交 → 评估 → 证据 → 掌握度的回路 | Day 42（Evidence ✓✓）→ 43–44 ✓✓ |
| P3-3 ✓✓ | 评估结果回写学习进度 | Day 43–44 ✓✓ |
| P3-4 ✓✓ | 及格线 / 阈值策略 | ~~Day 43 ✓✓~~ → **Day 43 明确拒绝了阈值** ✓✓（**没有实证支撑** ✓✓）→ 改挂 **Day 44–45** ✓✓ |
| P3-5 ✓✓ | 过程层 rubric 的规则形状 | ~~Day 43 ✓✓~~ → **Day 43 没有细化过程形状** ✓✓ → 改挂 **Day 44+** ✓✓ |
| P3-6 ✓✓ | 作答过程的粒度 | ~~Day 42 ✓✓~~ → **Day 42 没有做** ✓✓ → 改挂 **Day 44+** ✓✓ |
| P3-7 ✓✓ | 客户端请求键（并发到达的两次作答） | Day 58（API 层 ✓✓） |
| P3-8 ✓✓ | 提交的清理策略 | ~~Day 43 ✓✓~~ → **Day 43 没有做** ✓✓ → 改挂 **Day 45+ / 运维** ✓✓ |

**需要决策 7 条** ✓✓：

| # | 问题 | 谁来定 |
| - | ---- | ------ |
| P3-9 ✓✓ | **规则评分的假阳性有多严重** ✓✓——它会直接写进掌握度 ✓✓ | 产品 + Day 42 的证据设计 ✓✓ |
| P3-10 ✓✓ | **没有及格线** ✓✓——总分不翻译成对错 ✓✓ | Day 43 ✓✓ |
| P3-11 ✓✓ | **题型只有四种** ✓✓（缺填空 / 判断 / 多选 ✓✓） | 产品 ✓✓ |
| P3-12 ✓✓ | **没有生成配额与覆盖策略** ✓✓ | Phase 4 ✓✓ |
| P3-13 ✓✓ | **批量生成没有事务语义** ✓✓ | Phase 4 ✓✓ |
| P3-14 ✓✓ | **rubric 的质量自检** ✓✓（12 条准则没有工具 ✓✓）+ **版本历史** ✓✓ | Day 46 ✓✓ |
| P3-15 ✓✓ | **rubric 的实施质量整层没做** ✓✓（怎么写、怎么讲给学习者 ✓✓） | 产品流程 ✓✓ |

## 5. 复盘发现的问题（已修）

- **题目标识漏了课程作用域** ✓✓——**内容相同不等于同一道题** ✓✓：两门课可以有字
  面相同的一道题 ✓✓，标识混了会怎样？**一道课会拿到另一道课的题** ✓✗。已修 ✓✓
  （哈希输入加入 `course_id` ✓✓ + 跨课程回归用例 ✓✓）。
- **档位「最低档 = 0 分」的语义在文档里说得不准** ✓✓——最低档其实表示「**只达到
  最低限度**」 ✓✓（而不是「什么都没做到」 ✓✓）；已统一措辞 ✓✓（领域层报错信息 ✓✓、
  ADR-0043 ✓✓、Topic 40 ✓✓、数据集描述 ✓✓）。

## 6. 工程质量指标

| 指标 | Week 7 结束时的值 |
| ---- | ---------------- |
| 测试 | **1276 passed**（Day 36 的 1115 → +161 ✓✓） |
| 覆盖率 | **96.35%**（门槛 90% ✓✓） |
| 静态检查 | `ruff format --check` ✓✓ / `ruff check` ✓✓ / `mypy`（196 个源文件 ✓✓）全绿 ✓✓ |
| 示例 | **39 个全部跑通** ✓✓（新增 6 个 ✓✓） |
| PostgreSQL schema | **6 条迁移** ✓✓，**全部在真实 PostgreSQL 18 上验证** ✓✓ |
| ADR | **6 篇** ✓✓（ADR-0039～0044 ✓✓） |
| 质量测试集 | **3 份数据驱动测试集** ✓✓（练习生成 ✓✓、判官分歧 ✓✓、诊断题 ✓✓——沿用 Day 21 ✓✓） |

## 7. 仍然待 Day 42 及之后

- **Day 42 · Evidence-based Assessment**：学习证据的数据模型 ✓✓——**这是把评估结果
  变成掌握度的唯一通道** ✓✓✓；
- **Day 43 · Mastery Model**：掌握度量化 ✓✓；
- **Day 44 · Confidence**：估计的掌握度与置信度分开 ✓✓；
- **Day 45 · Weakness Detection**：薄弱点识别 ✓✓；
- **Day 46 · Assessment Evaluation**：**真实模型的评估与阈值收口** ✓✓——**P3-9
  「假阳性有多严重」在这里才有答案** ✓✓；
- **接线仍在后面** ✓✓：`PracticeTask` ✓✓、`PracticeWorkflow` ✓✓、呈现边界剥掉答案
  ✓✓（ADR-0041 的实施清单 ✓✓）。

## 8. Phase 3 验收状态

| 验收条目 | 状态 | 依据 |
| -------- | ---- | ---- |
| 用户能够生成练习 | **部分达成** ✓✓ | 生成能力有 ✓✓（Day 38 ✓✓）；**触发与落库的接线未做** ✓✓（ADR-0041 ✓✓） |
| 用户能够提交答案 | **部分达成** ✓✓ | 模型与服务有 ✓✓（Day 39 ✓✓）；**没有学习者侧的入口** ✓✓ |
| 系统能够评估答案 | ✅ | 规则评分 ✓✓ + LLM 判官 ✓✓（Day 40 / 41 ✓✓） |
| 系统能够给出反馈和评分依据 | ✅ | 反馈（Day 40 ✓✓）+ **依据逐字来自作答** ✓✓（Day 41 ✓✓） |
| 系统能够更新 Mastery Record | ❌ | Day 43–44 ✓✓ |
| 系统能够识别薄弱知识点 | ❌ | Day 45 ✓✓ |

**Phase 3 不能关** ✓✓——但**前四条里的两条已经达成** ✓✓，剩下的一半是**接线**与
**证据回写** ✓✓。

## 相关文档

- [Phase 2 验收](./phase-2-acceptance.md)、[Phase 1 验收](./phase-1-acceptance.md)、
  [Phase 0 验收](./phase-0-acceptance.md)
- [AI Tutor 与记忆回顾（Week 6）](./ai-tutor-review.md) ✓✓
- [路线图](./roadmap.md)、[PRD](./prd.md)、[遗留问题台账](./open-issues.md) ✓✓
- 架构决策记录：[ADR-0039](../architecture/decisions/0039-exercise-model.md) ～
  [ADR-0044](../architecture/decisions/0044-llm-as-a-judge.md) ✓✓
