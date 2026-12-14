# 学习领域（Learning Domain）

> 状态：生效
> 对应代码：`src/agent_learning_coach/core/learning/`
> 决策依据：[ADR-0015](../architecture/decisions/0015-learning-domain-boundaries.md)、
> [ADR-0016](../architecture/decisions/0016-knowledge-representation.md)、
> [ADR-0017](../architecture/decisions/0017-learning-goal-modeling.md)、
> [ADR-0018](../architecture/decisions/0018-learning-progress.md)、
> [ADR-0019](../architecture/decisions/0019-domain-review.md)、
> [ADR-0020](../architecture/decisions/0020-diagnostic-assessment.md)、
> [ADR-0021](../architecture/decisions/0021-structured-generation.md)、
> [ADR-0023](../architecture/decisions/0023-diagnostic-assessment.md)、
> [ADR-0024](../architecture/decisions/0024-learning-planning.md)、
> [ADR-0025](../architecture/decisions/0025-plan-versioning.md)、
> [ADR-0026](../architecture/decisions/0026-persistence-baseline.md)、
> [ADR-0027](../architecture/decisions/0027-application-services.md)、
> [ADR-0028](../architecture/decisions/0028-document-ingestion.md)、
> [ADR-0029](../architecture/decisions/0029-chunking-strategy.md)、
> [ADR-0030](../architecture/decisions/0030-retrieval-filtering-and-index.md)

本文是学习领域模型的接入说明：**有哪些对象**、**怎么用**、**边界在哪**。

## 1. 核心契约

五个独立聚合，一个聚合内部的值对象结构，其余是值对象：

| 类型 | 分类 | 关键内容 |
| ---- | ---- | ---- |
| `Learner` | 实体 | `id`、`name`、`background`、`preferences`；`rename()` |
| `Course` | 实体（聚合根） | `id`、`title`、`structure` |
| `KnowledgeStructure` | 值对象 | `points`、`relations`；路径与归因查询 |
| `KnowledgePoint` | 实体（结构内） | `id`、`title`、`summary` |
| `KnowledgeRelation` | 值对象 | `kind`（`requires` / `part_of`）、`source`、`target` |
| `LearningGoal` | 实体（关联聚合） | `id`、`learner_id`、`course_id`、`statement`、`outcomes`、`requirements`、`time_window`、`daily_effort`、`prerequisites`、`transitions` |
| `LearningProgress` | 实体（关联聚合） | `learner_id`、`course_id`、`points`；知识点级学习状态 |
| `Diagnosis` | 实体 | `id`、`learner_id`、`goal_id`、`verdicts`、`evidence`；一次诊断活动 |
| `LearnerId` / `CourseId` / `GoalId` / `KnowledgePointId` / `DiagnosisId` | 值对象 | 非空、无首尾空白；不同类型不相等 |
| `TimeWindow` / `DailyEffort` / `CapabilityRequirement` / `GoalTransition` | 值对象 | 目标的时间范围、每日投入、能力要求、状态迁移 |
| `PointProgress` / `PointTransition` | 值对象 | 某个知识点的学习进度与状态迁移 |
| `DiagnosticExercise` / `DiagnosticSubmission` / `DiagnosticEvidence` / `DiagnosticVerdict` | 值对象 | 诊断题、作答、证据、判定 |
| `ExerciseRequest` / `ExerciseSchema` | 值对象 | 出题请求、模型输出结构 |
| `ExerciseGenerator` | 生成适配器 | 调用模型、校验、产出 `DiagnosticExercise` |
| `Grader` / `ExactMatchGrader` | 判官协议与实现 | 判定一次作答对错 |
| `AssessmentResult` / `DegradationReport` | 值对象 | 评估结果与降级报告 |
| `LearningUnit` | 值对象 | 一个学习单元——一个知识点 |
| `CourseDocument` | 实体 | 课程文档——材料在课程里的记录（含知识点关联） |
| `DocumentKind` | 值对象 | 材料种类：讲义 / 习题 / 代码 / 笔记本 / 参考资料 / 其它 |
| `LearningPlan` / `DailyLoad` / `PlanOverload` | 值对象 | 学习计划、每天负载、超载报告 |
| `EffortEstimator` / `UniformEffort` | 估时协议与实现 | 估算一个知识点要学多久 |
| `PlanVersion` | 实体 | 计划的一个版本：内容快照 + 依据 + 差异 + 理由 |
| `PlanBasis` / `PlanDelta` | 值对象 | 生成依据、与上一版的差异 |

知识结构的查询：

| 方法 | 回答 |
| ---- | ---- |
| `order()` | 先学什么：`requires` 拓扑序，并列按声明顺序 |
| `entry_points()` | 哪些点可以开始：没有前置 |
| `prerequisites_of(id)` | 直接前置，按声明顺序 |
| `prerequisite_closure(id)` | 全部传递前置，按学习顺序——**补课顺序** |
| `dependent_closure(id)` | 全部传递后继，按学习顺序——**影响范围** |
| `parent_of(id)` / `children_of(id)` | 主题层级（`part_of`） |
| `point(id)` | 按 id 取知识点（不存在时抛错） |

目标的查询：

| 方法 | 回答 |
| ---- | ---- |
| `status` | 当前状态——由迁移历史派生 |
| `is_active` / `is_terminal` | 是否进行中 / 是否已终态 |
| `knowledge_point_ids` | 目标绑定的知识点，按声明顺序 |
| `points_for(outcome)` | 支撑某条学习结果的知识点 |
| `outcomes_for(point_id)` | 某个知识点支撑的学习结果 |
| `time_window.has_passed(now)` | 时间范围是否已过（调用方传入「现在」） |

目标的迁移：

| 方法 | 迁移 |
| ---- | ---- |
| `bind_requirements(requirements)` | 草稿 → 草稿：绑定能力要求 |
| `activate(at=, reason=)` | 草稿 → 进行中（必须已绑定能力要求） |
| `suspend(at=, reason=)` | 进行中 → 已暂停 |
| `resume(at=, reason=)` | 已暂停 → 进行中 |
| `achieve(at=, reason=)` | 进行中 → 已达成 |
| `abandon(at=, reason=)` | 草稿 / 进行中 / 已暂停 → 已放弃 |
| `expire(at=, reason=)` | 进行中 / 已暂停 → 已过期（必须有时间范围） |

进度的查询：

| 方法 | 回答 |
| ---- | ---- |
| `state_of(point_id)` | 某知识点的学习状态（没记录过 = 未开始） |
| `points_in_state(state)` | 处于某状态的知识点 |
| `learned_points()` | 已学会的知识点 |
| `point(point_id)` | 按 id 取进度（没记录过 = `None`） |

知识点状态的迁移（每条边只有一个操作语义）：

| 方法 | 迁移 | 含义 |
| ---- | ---- | ---- |
| `start(at=, reason=)` | 未开始 → 学习中 | 开始学 |
| `assess(at=, reason=)` | 未开始 → 已学会 | **诊断判定已有基础** |
| `complete(at=, reason=)` | 学习中 → 已学会 | 学完并验证 |
| `review(at=, reason=)` | 已学会 → 学习中 | 复习 |

跨聚合的进度查询：

| 函数 | 回答 |
| ---- | ---- |
| `goal_completion(progress, goal)` | 目标要求几个点，学会几个——**结构性完成度**，不是「目标是否达成」 |
| `ready_points(progress, structure)` | 现在可以开始学哪些点 |
| `blocked_points(progress, structure)` | 哪些点还动不了（前置没学会） |
| `check_progress_against_course(progress, course)` | 跨聚合一致性检查：课程一致、知识点存在、**前置封闭性** |

**进度与目标必须配对**：`goal_completion` 要求两者属于**同一学习者**且**同一
门课**，否则抛 `DomainError`——别人的进度算不出这个目标的完成度（ADR-0019
§2）。

诊断的查询：

| 方法 | 回答 |
| ---- | ---- |
| `verdict_for(point_id)` | 某知识点的判定（会 / 不会 / 未判定） |
| `known_points()` / `gap_points()` / `undetermined_points()` | 各类判定的知识点 |
| `has_full_coverage(goal)` | **准入条件**：目标要求的每个知识点都有判定 |
| `missing_points(goal)` | 目标要求里未被诊断覆盖的知识点 |

跨聚合的诊断查询：

| 函数 | 回答 |
| ---- | ---- |
| `diagnosis_plan(diagnosis, goal)` | 准入结论：`is_sufficient`、`teachable`（要教的内容）、`undecided`（不知道的内容）、`coverage_ratio` |
| `assess_diagnosis(exercises, submissions, grader)` | 评估结果：判定、证据与降级报告 |
| `generate_plan(goal, structure, progress)` | 学习计划：单元、每天负载、超载报告 |
| `start_plan(goal, structure, progress, ...)` | 开一份**全新计划**（版本 1，新计划线） |
| `revise_plan(versions, goal, structure, progress, ...)` | 在同一份计划上产生下一个版本 |
| `plan_versions(versions, plan_id=..., goal_id=...)` | 查计划版本（按计划线分组、组内按版本号） |
| `current_plan_version(versions, plan_id=... / goal_id=...)` | 当前的计划版本 |

**判定与证据必须一致**：判定 k2 不能拿 k1 的证据当依据——构造期就拒绝
（ADR-0023）。

**汇总规则**：一个知识点的所有证据**全部答对**才算「会」；有一道答错就是「不会」；
没有证据或只有「判不了」的证据，是「未判定」。

**降级与错误是两件事**：

| 情况 | 处理 |
| ---- | ---- |
| 映射缺失（题目没声明考点） | **降级**：不判定、保留证据、报告 |
| 判不了（开放题无参考答案） | **降级**：判「未判定」、保留证据、报告 |
| 判定与依据不一致 | **错误**：构造期拒绝 |
| 作答引用不存在的题目 | **错误**：拒绝 |
| 题目标识重复 | **错误**：拒绝 |

前者是「信息不全」（正常结果），后者是「信息矛盾」（数据坏了）。

**计划范围** = （目标要求的知识点 ∪ 它们的前置闭包）− 已经学会的知识点。

**计划顺序** = 知识结构的拓扑序限制到计划范围内——依赖是硬约束，前置一定排在
后继之前。

**排不下要报告，不能少排**：超载时计划仍包含全部单元，并给出 `PlanOverload`。

**目标的前置（`goal.prerequisites`）不进计划范围**，只被报告——它是「开始这个
目标前必须已经会」的前提条件，不是学习内容。

**单元与知识点一一对应**：完成一个单元就能直接回写一个知识点的进度。

**计划版本**：`PlanId` 区分「同一计划的修订」（同一计划线，版本号 +1）与「全
新计划」（新计划线，版本号从 1 开始）。**同一计划线内按版本号排序，不按时间**
——版本号是领域分配的序号，时间由调用方传入，可能补录或乱序。

**每一版都带依据、差异与理由**：依据记的是**输入**（目标、生成时已学会的知识点、
参考的诊断、课程结构指纹），差异记的是**排程变化**（新增、移除、重排），理由必
填。

**判定是三态**（`known` / `gap` / `unknown`）：「测了不会」与「根本没测」在计划
生成上完全不同——前者是要教的内容，后者是不知道的内容。混为一谈会让计划重复教
已经会的东西。

**「会」与「不会」必须带依据**（`basis`）与理由（`reason`）——没有依据的断言
不可审计。

### 题目生成

`ExerciseGenerator.generate(request)` 出题，两层校验：

| 层 | 校验什么 | 失败 |
| -- | -------- | ---- |
| **结构层**（`ExerciseSchema`） | 字段齐全、类型正确、长度合理（题面 ≥ 8 字符） | 带反馈重试 |
| **领域层**（`DiagnosticExercise` 构造） | 题目针对目标知识点、难度符合要求 | 带反馈重试 |

**两种失败要分开**：

| 失败 | 处理 | 理由 |
| ---- | ---- | ---- |
| 题目不合格 | 带反馈重试（`max_attempts`，默认 2） | 换一次输出可能就对了 |
| 调用失败（超时、限流） | 直接上抛 `ExerciseGenerationError`，**不重试** | 重试不会让超时变好 |

**不合格的题目不外流**：`generate()` 只有两种结局——返回合格题目，或抛错。没有
「返回一道题但质量存疑」的第三种可能。

**失败信息分「摘要」与「细节」两档**（ADR-0022）：喂给模型的是**摘要**（它要
知道的是「哪个字段、为什么」），排查问题时用**细节**（含厂商原始条目、输入值）。
**原始错误始终保留**——摘要是视图，不是替代品：

| 位置 | 内容 | 消费者 |
| ---- | ---- | ------ |
| `LLMParseError.field_errors` | 原始条目 + 归一化字段 | 程序逻辑 |
| `LLMParseError.summary` / `.detail` | 摘要 / 摘要 + 原始条目 | 模型 / 人 |
| `ExerciseGenerationError.message` / `.detail` | 同上 | 调用方 / 排查 |

`DiagnosticExercise` 的三个字段：

| 字段 | 为什么必须有 |
| ---- | ------------ |
| `expected_answer` | 没有可判定的标准答案，题目只是一段文字 |
| `difficulty` | 同一知识点可出不同难度的题；难度是**题目**的属性 |
| `rationale` | 让题目可被审阅：「为什么用这道题考这个点」有答案 |

**学习状态与任务状态是两套东西**：`LearningState`（`not_started` /
`in_progress` / `learned`）描述学习者对概念的认知；运行时的 `TaskStatus` 描述
一次执行的一个步骤。知识点没有「跳过」，也没有「受阻」状态——被阻塞是派生
结果（前置没学会），详见 [ADR-0018](../architecture/decisions/0018-learning-progress.md)。

两个桥：

| 函数 | 作用 |
| ---- | ---- |
| `to_goal_spec(goal)` | `LearningGoal` → `GoalSpec`，交给 `core.agent` 规划 |
| `check_goal_against_course(goal, course)` | 跨聚合一致性检查，返回 `GoalIssue` 列表 |

## 2. 快速上手

```python
from agent_learning_coach.core.agent import OutcomePlanner
from agent_learning_coach.core.learning import (
    CapabilityRequirement,
    Course,
    CourseId,
    DailyEffort,
    Diagnosis,
    DiagnosisId,
    DiagnosticSubmission,
    DiagnosticVerdict,
    GoalId,
    KnowledgePoint,
    KnowledgePointId,
    KnowledgeRelation,
    KnowledgeStructure,
    LearnerId,
    LearningGoal,
    LearningProgress,
    TimeWindow,
    assess_diagnosis,
    blocked_points,
    check_goal_against_course,
    current_plan_version,
    diagnosis_plan,
    generate_plan,
    goal_completion,
    plan_versions,
    ready_points,
    revise_plan,
    start_plan,
    to_goal_spec,
)


def kp(point_id: str, title: str) -> KnowledgePoint:
    return KnowledgePoint(id=KnowledgePointId(point_id), title=title)


structure = KnowledgeStructure(
    points=(kp("k1", "函数与作用域"), kp("k2", "闭包"), kp("t1", "语言基础")),
    relations=(
        KnowledgeRelation(
            kind="requires",
            source=KnowledgePointId("k2"),
            target=KnowledgePointId("k1"),
        ),
        KnowledgeRelation(
            kind="part_of",
            source=KnowledgePointId("k2"),
            target=KnowledgePointId("t1"),
        ),
    ),
)
course = Course(id=CourseId("course-js-core"), title="JavaScript 核心", structure=structure)

order = structure.order()  # k1, t1, k2
closure = structure.prerequisite_closure(KnowledgePointId("k2"))  # k1

# 目标：先草稿，诊断后绑定知识点，再激活
goal = LearningGoal(
    id=GoalId("goal-closures"),
    learner_id=LearnerId("learner-1"),
    course_id=course.id,
    statement="掌握 JavaScript 闭包",
    outcomes=("说清闭包捕获了什么", "能写出一个闭包例子"),
    time_window=TimeWindow(start=date(2026, 11, 24), end=date(2027, 1, 24)),
    daily_effort=DailyEffort(minutes_per_day=90),
    prerequisites=(KnowledgePointId("k1"),),
)
goal = goal.bind_requirements(
    (CapabilityRequirement(point_id=KnowledgePointId("k2"), outcome="能写出一个闭包例子"),),
)
goal = goal.activate(at=time.time(), reason="诊断完成")

issues = check_goal_against_course(goal, course)  # ()
draft = await OutcomePlanner().plan(to_goal_spec(goal))

# 进度：按（学习者 × 课程）归属，按知识点组织
progress = LearningProgress(learner_id=LearnerId("learner-1"), course_id=course.id)
progress = progress.assess(KnowledgePointId("k1"), at=time.time(), reason="诊断已掌握")
progress = progress.start(KnowledgePointId("k2"), at=time.time(), reason="开始学闭包")

progress.state_of(KnowledgePointId("k2"))  # 'in_progress'
ready_points(progress, structure)  # 接下来能学哪些
blocked_points(progress, structure)  # 哪些还动不了
goal_completion(progress, goal)  # 目标完成度（结构性）

# 诊断：判定学习者已经会哪些知识点
diagnosis = Diagnosis(
    id=DiagnosisId("diagnosis-1"),
    learner_id=LearnerId("learner-1"),
    goal_id=goal.id,
    verdicts=(
        DiagnosticVerdict(
            point_id=KnowledgePointId("k1"),
            verdict="known",
            reason="答对作用域与捕获的定义",
            evidence=(
                DiagnosticEvidence(
                    exercise=DiagnosticExercise(
                        id="e1",
                        prompt="闭包是什么？",
                        point_id=KnowledgePointId("k1"),
                    ),
                    submission=DiagnosticSubmission(exercise_id="e1", answer="…"),
                    grading="correct",
                    point_id=KnowledgePointId("k1"),
                ),
            ),
        ),
    ),
)
diagnosis.has_full_coverage(goal)  # 准入：目标要求的每个点都有判定
diagnosis_plan(diagnosis, goal).teachable  # 要教的内容

# 评估：作答 → 判定 + 证据 + 降级报告
result = assess_diagnosis(exercises, submissions, ExactMatchGrader())
result.verdict_for(KnowledgePointId("k1"))  # 会 / 不会 / 未判定
result.degradation.unmapped_evidence  # 映射缺失的证据（保留但不判定）

# 计划：目标 + 知识结构 + 进度 → 学习计划
plan = generate_plan(goal, structure, progress)
plan.units  # 学习单元，按依赖顺序
plan.days  # 每天的负载
plan.overload  # 时间超载报告（装得下时为空）

# 版本：全新计划 → 修订 → 查询
version = start_plan(
    goal,
    structure,
    progress,
    plan_id=PlanId("plan-1"),
    version_id=PlanVersionId("plan-1-v1"),
    reason="初次规划",
    at=now,
)
next_version = revise_plan(
    [version],
    goal,
    structure,
    progress,
    version_id=PlanVersionId("plan-1-v2"),
    reason="学习者掌握了 k1",
    at=now + 1,
)
plan_versions([version, next_version], goal_id=goal.id)  # 按计划线分组、组内按版本号
current_plan_version([version, next_version], goal_id=goal.id)  # 当前版本
```

完整可运行示例：

- `uv run python examples/learning_domain.py`——聚合边界与不变量
- `uv run python examples/knowledge_structure.py`——关系、路径、归因
- `uv run python examples/learning_goal.py`——目标状态机、约束、绑定与交接
- `uv run python examples/learning_progress.py`——进度归属、状态机、派生查询
- `uv run python examples/learning_diagnosis.py`——三态判定、准入条件、与进度的衔接
- `uv run python examples/learning_assessment.py`——映射、汇总、降级、判官
- `uv run python examples/learning_planning.py`——范围、依赖顺序、时间约束、超载
- `uv run python examples/learning_plan_versioning.py`——修订 vs 全新计划、依据、
  查询与当前版本
- `uv run python examples/learning_persistence.py`——形状、往返、乐观锁、不变量，
  以及进度「整体重建 vs 增量更新」的成本实测
- `uv run python examples/application_workflow.py`——编排、矛盾、取舍与幂等
- `uv run python examples/document_ingestion.py`——格式、部分成功、幂等、关联与归属
- `uv run python examples/chunking_strategy.py`——按类型选策略、元数据随切片走、
  锁不变量而非数字
- `uv run python examples/material_retrieval.py`——过滤语义、top-k 与阈值的归属、
  索引方案的选择
- `uv run python examples/exercise_generation.py`——两层拦截、带反馈重试、不外流
- `uv run python examples/learning_review.py`——四个聚合协同走一遍
- `uv run python examples/learning_plan.py`——领域目标 → 计划闭环

## 3. 不变量

违反时抛 `DomainError`，消息说明哪里不对。**校验只在构造时发生**，因此拿到
手的对象一定自洽。

| 对象 | 不变量 | 错误信息示例 |
| ---- | ---- | ---- |
| 所有 id | 非空、无首尾空白 | `标识不能包含首尾空白：' c1'` |
| `KnowledgeStructure` | 知识点 id 唯一 | `知识点 id 重复：k1` |
| `KnowledgeStructure` | 关系端点存在 | `requires 关系引用了不存在的知识点：k9` |
| `KnowledgeRelation` | 不自指 | `知识点 k1 的 requires 关系不能指向自身` |
| `KnowledgeStructure` | 关系不重复 | `重复的关系：requires k1 -> k2` |
| `KnowledgeStructure` | `requires` 无环 | `requires 依赖成环：k1 -> k2 -> k1` |
| `KnowledgeStructure` | `part_of` 一子一父 | `知识点 k1 有多个 part_of 父节点：t1、t2` |
| `KnowledgeStructure` | `part_of` 无环 | `part_of 层级成环：a -> b -> a` |
| `LearningGoal` | 陈述非空、至少一条结果 | `目标「掌握闭包」至少要有一条可验证的学习结果` |
| `LearningGoal` | 能力要求的结果出自 `outcomes` | `能力要求的结果「另一个结果」不在目标的学习结果中：…` |
| `LearningGoal` | 同一（知识点, 结果）只有一条能力要求 | `同一目标对知识点 k2 的结果「…」只能有一条能力要求` |
| `LearningGoal` | 前置条件不重复 | `前置条件不能重复` |
| `LearningGoal` | 迁移历史不断链 | `目标 g1 的迁移历史断链：期望来源状态为进行中，实际为草稿` |
| `LearningGoal` | 迁移历史不含非法迁移 | `目标 g1 的迁移历史包含非法迁移：已达成 -> 已放弃` |
| `LearningGoal` | 终态不可回退 | `目标 g1 状态为已达成，不能再变更为已放弃` |
| `LearningGoal` | 激活前必须已绑定能力要求 | `目标 g1 还没绑定任何能力要求，不能进入进行中状态` |
| `LearningGoal` | 激活后不能再改绑定 | `目标 g1 状态为进行中，不能再绑定能力要求` |
| `LearningGoal` | 没有时间范围不能过期 | `目标 g1 没有时间范围，不存在过期` |
| `TimeWindow` | 结束晚于开始 | `目标时间范围的结束日期 2026-01-01 必须晚于开始日期 2026-03-01` |
| `DailyEffort` | 分钟数为正 | `每日投入时间必须是正整数分钟：0` |
| `GoalTransition` | 理由非空 | `状态迁移理由不能为空` |
| `LearningProgress` | 同一知识点只有一条进度 | `同一个知识点只能有一条学习进度` |
| `PointProgress` | 迁移历史不断链 | `知识点 k1 的学习状态历史断链：期望来源状态为学习中，实际为未开始` |
| `PointProgress` | 迁移历史不含非法迁移 | `知识点 k1 的学习状态包含非法迁移：学习中 -> 未开始` |
| `PointTransition` | 理由非空 | `学习状态迁移理由不能为空` |
| 知识点状态 | 每条边只有一个操作语义 | `知识点 k1 的学习状态为未开始，不能变更为学习中：只有已学会的知识点才能复习` |
| `Diagnosis` | 同一知识点只有一条判定 | `同一个知识点只能有一条诊断判定` |
| `DiagnosticVerdict` | 「会」与「不会」必须有依据 | `知识点 k1 判为已掌握，但没有给出依据` |
| `DiagnosticVerdict` | 给了依据就要说明种类 | `知识点 k1 的判定给了依据，但没有说明依据种类` |
| `DiagnosticVerdict` | 理由非空 | `诊断判定理由不能为空` |
| `DiagnosticExercise` | 题面非空 | `诊断题面不能为空` |
| `DiagnosticExercise` | 难度合法 | `诊断题难度必须是 basic / intermediate / advanced 之一：'trivial'` |
| `DiagnosticSubmission` | 答案非空 | `作答内容不能为空` |
| `DiagnosticVerdict` | 判定与证据一致 | `知识点 k2 的判定引用了指向 k1 的依据，判定与依据不一致` |
| `assess_diagnosis` | 作答引用存在的题目 | `作答引用了不存在的诊断题：e9` |
| `assess_diagnosis` | 题目标识唯一 | `诊断题标识重复：e1` |
| `LearningUnit` | 标题与理由非空 | `学习单元在计划里的理由不能为空` |
| `LearningUnit` | 估时为正整数 | `学习单元的预计时长必须是正整数分钟：0` |
| `LearningPlan` | 一个知识点一个单元 | `学习计划里知识点 k1 出现了多个单元` |
| `LearningPlan` | 依赖在计划内 | `学习单元 k3 依赖的知识点 k9 不在计划内` |
| `LearningPlan` | 后继不排在前置之前 | `学习单元 k3 排在了它的前置 k2 之前` |
| `PlanVersion` | 版本号为正整数 | `计划版本号必须是从 1 开始的正整数：0` |
| `PlanVersion` | 理由非空 | `计划版本的改动理由不能为空` |
| `PlanVersion` | 首版不带差异 | `首个计划版本没有上一版，因此不能带差异` |
| `revise_plan` | 版本属于同一条计划线 | `修订需要同一条计划线的版本，收到 2 条` |
| `revise_plan` | 版本号不重复 | `同一计划线内的版本号不能重复` |

## 4. 边界

```text
core.learning.domain      实体、值对象、知识结构（不认识模型 / 工具 / 运行时）
        ↑
core.learning.goal        目标状态机、结构化约束、能力要求
        ↑
core.learning.progress    学习进度：知识点级状态与派生查询
        ↑
core.learning.diagnosis   诊断：三态判定与准入条件
        ↑
core.learning.generation  出题适配器：调用模型、两层校验、带反馈重试
        ↑
core.learning.consistency 跨聚合一致性检查（领域服务）
        ↑
core.learning.bridge      to_goal_spec → GoalSpec
        ↓
core.agent                 计划、反思、运行时（不认识学习领域）
```

| 规则 | 原因 |
| ---- | ---- |
| 跨聚合只按 id 引用 | 双向引用必须双写；双写等于两份事实 |
| `Learner` 不持有目标列表 | 「这个学习者有哪些目标」是查询，不是聚合状态 |
| `Learner` 不持有进度 | 画像是「学习者是谁」，进度是「学到了哪」；变化频率差几个数量级 |
| `LearningGoal` 独立聚合 | 它有自己的生命周期；多目标并行合法 |
| `LearningProgress` 独立聚合 | 进度按（学习者 × 课程）分片；同一事实不按目标重复存 |
| 进度绑知识点不绑任务 | 任务可跳过、可重建，知识点身份稳定；掌握与否不由步骤完成度回答 |
| 诊断是独立聚合 | 诊断是一次**活动**（可多次），进度是**当前状态**；两者不共享状态 |
| 判定与进度靠应用层衔接 | 跨聚合写会破坏「一次事务只改一个聚合」；`assess()` 已预留接口 |
| 领域层给「覆盖完整」而非「精度够」 | 覆盖是**集合问题**（可判定），精度是经验问题（需实证） |
| 无效题目在生成层拦截 | 坏题会污染判定；生成层是唯一能重试修好的地方 |
| 结构层与领域层不合并 | 结构层可被其他生成场景复用；领域层只属于学习领域 |
| 题目不合格重试，调用失败不重试 | 重试不会让超时变好，只会把一次限流放大成 N 次 |
| 重试把失败原因回喂给模型 | 模型要能看见自己错在哪，重试才有意义 |
| 不合格题目不外流 | 交出去之后下游就没有理由再怀疑它，判定会把它当依据 |
| 映射由题目声明，不由评估推断 | 推断出的映射无法审计；「为什么判定这个点会」要能回答 |
| 映射缺失可表达（`point_id` 可空） | 外部题库、历史题、跨课程题确实不知道考点；靠约定藏起来会让降级无处落地 |
| 判定交给判官协议 | 精确匹配是一种实现，LLM 判官是另一种（Topic 41）；换判官不改领域模型 |
| 作答只承载事实 | 「对错」是判断，可被随手填成 True；它属于判官与证据 |
| 汇总从严（全对才算会） | 诊断的目的是找出要补的地方；宽松汇总会跳过真正没学会的知识点，而知识点有先修依赖 |
| 「判不了」是一等状态 | 算作答错会凭空制造知识缺口，算作答对会掩盖缺口 |
| 降级不抛异常 | 映射缺失是诊断的**正常结果**，不是失败；矛盾才是失败 |
| 单元与知识点一一对齐 | 进度、判定、依赖都以知识点为单位；粒度不对齐，进度就写不回去 |
| 范围带上前置闭包 | 不带闭包的计划**执行不了**——目标要求 k3，而 k3 依赖 k1、k2 |
| 目标的前置只报告 | 它是「开始这个目标前必须已经会」的前提，不是学习内容 |
| 范围由目标与进度决定 | 诊断是判断不是事实；两份事实之间的选边是应用层的事（ADR-0020） |
| 依赖顺序是硬约束 | 知识点有先修依赖，跳过一处会让后面全部塌掉 |
| 排不下要报告 | 悄悄丢掉内容会让「要补的地方」凭空消失——同 ADR-0023 的宽松汇总 |
| 没有每日投入就不排期 | 硬排「第 0 天装下全部内容」是假精度 |
| 估时可替换 | 领域层定义「需要估什么」，不规定「怎么估」（同 `Grader`） |
| 领域模型带 `to_dict` / `from_dict` | 映射放在外面，领域模型才干净——同 `bridge.py` |
| 负载不带版本号 | 领域形状已经变过两次；不认识的版本必须**明确拒绝**，不能猜 |
| 存派生状态（目标状态、知识点状态） | 它们由迁移历史派生；存两份就要同步两处，而两处会漂移 |
| 写入时校验就够 | 只在写时校验，数据库仍能绕过——**读时再校验一次**，非法数据出不来领域层 |
| 进度逐知识点存行 | 领域层是整块替换；存储粒度更细就要引入 diff 机制，那是第二份真相 |
| 每张表各写一套乐观锁 | 两个实现对同一次并发必须给出同样答案——规则只写一处 |
| 诊断与进度不一致时「信诊断」 | 领域模型没有「已学会 → 未开始」这条边——**信诊断不是可选项** |
| 矛盾时停下来报错 | 进度是事实、诊断是一次测量；带着矛盾继续规划并报告，比停下来合理 |
| 领域层自动同步诊断到进度 | 跨聚合写（ADR-0015）；ADR-0020 已把衔接定为应用层的动作 |
| 多份诊断按标识排序 | 标识的字典序不是时间——诊断是活动，活动要有时间（`at`） |
| 计划冲突也重试 | 重试要基于**新的基线**重算，得先重读当前计划——那是调用方的决策 |
| 计划每次都出新版本 | 空版本不回答「变了没有」，只在历史里堆噪音，还让人怀疑是不是出了 bug |
| 现在就加「来源版本」字段 | `revise_plan` 的基线恒等于 number-1——冗余；等回滚 / 并发合并出现时再加 |
| 课程文档放进 `Course` 聚合 | 导入一份材料就要重写整门课（ADR-0015 的「一次事务一个聚合」） |
| 课程文档与 RAG 文档合成一个类型 | 两边形状与生命周期不同（切片 vs 文档），合成会让两边都别扭 |
| 导入失败就整批回滚 | 一份坏文件毁掉整个课程库；但**前置条件错误**（课程不存在）除外 |
| 静默跳过失败的文件 | 静默的部分成功比整批失败更糟——它让人以为材料齐了 |
| 重新导入时覆盖知识点关联 | 「重导一遍更新教材」会静默清空教师之前标的关联 |
| 自动关联知识点 | 判断「这份材料讲哪个点」要模型打分（Topic 46）；本主题只提供显式关联 |
| 正文也套用「不允许首尾空白」 | 那条规则是给标识符与短标签的；文件末尾通常有换行，正文要按原样保存 |
| 所有材料用同一种切分策略 | 定长切代码会拦腰截断；递归切代码也不对——段落不是代码的语义单元 |
| 为每种语言写一个代码切分器 | 结构由正则给出，换语言改正则即可；识别不出来退回兜底 |
| 测试锁住具体参数 | 数字会随模型与语料变化；锁数字只会让改动变成「改测试」 |
| 过滤一律等值匹配 | 知识点关联是数组——等值匹配永远匹配不上，「教 k1 时检索」根本做不到 |
| 过滤语义由调用方约定 | 同一份 `filters` 里标量与序列语义不同；由值的类型隐式决定更省事 |
| 存储层自己决定 top-k 与阈值 | 「讲一个知识点要几份材料」是业务判断，不是存储层的默认 |
| 写死 HNSW 索引 | 语料小的时候精确扫描召回 100%；索引方案是部署决策，应是配置项 |
| 阈值在应用层筛 | 等于把全部向量拉回内存——与「过滤下推」是同一条原则的两面 |
| 用 `PlanId` 区分修订与全新计划 | 少了它，「重新规划」既像新版本又像新计划——无法判定的区分等于没有区分 |
| 目标不充当计划线 | 同一目标可以先后有两条计划线（换了一条学习路径） |
| 排序按版本号，不按时间 | 时间由调用方传入，可能补录、乱序；让它决定顺序，「谁是当前版本」就变成了猜 |
| 跨计划线用时间比 | 两条线之间没有共同序号，只能比「哪条更近」 |
| 依据记输入，不记输出 | 输出已在版本里；依据的价值是「当时已经会了什么」 |
| 差异只比排程，不比措辞 | 标题与理由是解释不是排程；比了它们，「这一版变了吗」永远答不上来 |
| 首版没有差异 | 没有上一版，就不存在差异 |
| 关系外置在结构里 | 关系是结构的事实；放在点上会让改一条边复制一个点 |
| `requires` 与 `part_of` 分开 | 一个决定「能不能开始」，一个决定「归到哪个主题」 |
| 实体不可变 | 历史与审计不能被原地改掉；对象可安全传递 |
| 状态由迁移历史派生 | 状态与历史不能各说一套 |
| 领域层不读时钟 | 「现在几点」是外部事实，由应用层传入 |
| 方向单一 | 领域模型可以脱离 LLM / 工具单独测试 |

### 保证责任的三档

「目标约束该由领域层还是应用层保证」的答案：**按判断需要什么数据分三档**。

| 档位 | 判断依据 | 落在哪里 | 例子 |
| ---- | -------- | -------- | ---- |
| 聚合内自洽 | 只看目标自己的数据 | `goal.py` 构造时校验 | 时间范围自洽、投入为正、结果出自 `outcomes` |
| 跨聚合一致 | 需要另一个聚合的**已有数据** | `consistency.py` 领域服务 | 引用的知识点是否存在于目标课程中 |
| 依赖外部事实 | 需要时钟、掌握度、学习证据 | **应用层** | 是否过期、前置是否已掌握、是否真的达成 |

领域服务**只报告不一致，不替调用方做决定**：

```python
issues = check_goal_against_course(goal, course)
for issue in issues:
    print(issue.code, issue.message)
# unknown_requirement_point 目标 g1 的能力要求引用了课程 c1 中不存在的知识点：k9
```

## 4.1 持久化

学习领域层**不碰存储**：领域模型保持纯函数与不可变对象，不认识数据库、文件或网络
（ADR-0015）。存储相关的三样东西在 `core/storage/`：

| 层 | 位置 | 内容 |
| -- | ---- | ---- |
| 形状 | `core/storage/codecs.py` | 领域对象 ↔ JSON 兼容的负载字典 |
| 协议 | `core/storage/protocols.py` | 仓储端口 + `Stored` 记录 + 乐观锁规则 |
| 实现 | `core/storage/memory.py` | 进程内实现（测试也用它） |

```python
from agent_learning_coach.core.storage import Stored, goal_to_dict, goal_from_dict

payload = goal_to_dict(goal)  # 带 schema_version 的 JSON 兼容负载
same = goal_from_dict(payload)  # 解码会重跑领域层的不变量
saved = await repository.save(Stored(value=goal, revision=0))  # revision 0 = 新建
```

三条规则：

1. **负载带 `schema_version`**——领域形状已经变过两次；不认识的版本**明确拒绝**，
   不半懂半猜。
2. **只存历史，不存派生状态**——目标状态与知识点学习状态都由迁移历史派生。
3. **乐观锁**——每条记录带 `revision`；写入时携带的版本必须等于库里的当前版本，
   否则抛 `ConflictError`。规则只写在 `ensure_writable` 一处，内存实现与未来的
   SQL 适配器共用。**冲突是事实**：重新读、重新合并、再写，是应用层的事。

PostgreSQL 的 schema 在 `migrations/0001_learning_domain.sql`（一行一聚合：身份与
外键用列，内层形状用 JSONB，CHECK 约束把两者绑死）。**SQL 适配器已实现**
（ADR-0071 ✓✓--`core/storage/postgres.py` ✓✓）。详见
[ADR-0026](../architecture/decisions/0026-persistence-baseline.md)。

## 4.2 应用层（用例编排）

**领域层回答「什么是真的」，应用层回答「现在做什么」。** Phase 1 的领域层全是纯函
数，不读、不写、不串联——顺序、冲突、落库时机都留给应用层（ADR-0027）。

```python
from agent_learning_coach.core.application import LearningWorkflow

workflow = LearningWorkflow(
    goals=goals,
    progresses=progresses,
    diagnoses=diagnoses,
    plans=plans,
    courses=courses,
)
result = await workflow.diagnose_and_plan(goal_id, at=now, reason="初次诊断后规划")
result.sync.applied  # 同步进进度的点
result.sync.conflicts  # 诊断与进度的矛盾
result.plan_version  # 落库后的计划版本
result.plan_written  # 内容没变时为 False——不产生空版本
```

三条规则：

1. **先写进度，后写计划**——计划是从进度算出来的，反过来写会写出一份「依据是假的」
   计划；这个顺序还让重试是幂等的。
2. **矛盾按领域模型允许的迁移处置**：诊断说不会、进度说已学会 → **保留进度并报告**
   ——领域模型没有「已学会 → 未开始」这条边（ADR-0018），所以「信诊断」根本不是
   一个可选项。
3. **写边界是「两次独立的聚合写」**，不是跨聚合事务；中间失败会留下半更新状态，
   重跑是安全的。
4. **幂等**：进度内容没变就不写；计划内容没变就**不产生新版本**——空版本是噪音，
   它不回答「计划变了没有」（`delta` 已经回答了）。

多份诊断取**最新**的一份（按诊断的 `at`）；给了 `diagnosis_id` 就用它。

## 4.3 课程文档摄取

**课程文档**是材料在课程里的记录：内容、来源、种类、属于哪门课、覆盖哪些知识点。
它是**独立实体**（不是 ``Course`` 聚合的一部分）——导入一份材料不该重写整门课。

```python
from agent_learning_coach.core.application import DocumentRequest, ingest_course_documents

report = await ingest_course_documents(
    [DocumentRequest(source="notes.md", point_ids=(KnowledgePointId("k1"),))],
    course,
    repository=documents,
)
report.imported  # 新导入的
report.updated  # 内容变了被覆盖的
report.unchanged  # 内容没变没重写的
report.failed  # 没进来的与原因
report.issues  # 一致性问题（关联了不存在的知识点）
```

四条规则：

1. **部分成功，失败必须进报告**——一份坏文件不该毁掉整个课程库；但**静默的部分
   成功比整批失败更糟**，所以失败清单在报告里。
2. **幂等**——文档 id 由来源推导，重复导入是覆盖；内容没变就不写。
3. **知识点关联不会被顺手抹掉**——重新导入只更新材料本身；关联的语义是「不改 /
   清空 / 设置」三种。
4. **材料属于一门课**——同一份材料导入到另一门课会被拒绝并报告。

支持的格式：纯文本、Markdown、代码、PDF（PyMuPDF）、Jupyter 笔记本。Word 不做
（依赖在 notebook 组，且还没验证有需求）。详见
[ADR-0028](../architecture/decisions/0028-document-ingestion.md)。

## 4.4 切分策略

**每类材料有它自己的语义单元**，一刀切的策略总有一半材料是错的。

| 材料类型 | 切分器 | 语义单元 |
|---|---|---|
| 讲义 | `RecursiveChunker` | 段落 / 句子 |
| 习题 | `ExerciseChunker` | 一道题（含答案说明） |
| 代码 | `CodeChunker` | 一个顶层定义 |
| 笔记本 | `RecursiveChunker` | 单元 |
| 参考资料 | `FixedSizeChunker` | 固定长度 |

```python
from agent_learning_coach.core.rag import default_chunking_policy

chunks = default_chunking_policy().split(to_rag_document(course_document))
```

**课程元数据跟着切片走**：切片带上 `kind` / `course_id` / `point_ids`，检索时才能
按课程与知识点过滤。**材料只解析一次**，课程侧与 RAG 侧共用。

**测试锁不变量，不锁数字**（ADR-0029）：代码不切断顶层定义、习题不切断一道题、
切片不超上限、切片 id 可复现、切分是幂等——数字会变，不变量不会。

## 4.5 材料检索

**学习领域的「教 k1」翻译成检索层的过滤条件**——这是两个领域之间的接缝。

```python
from agent_learning_coach.core.application import MaterialQuery, MaterialSearch

hits = await search.search(
    MaterialQuery(query="闭包是什么", point_ids=(KnowledgePointId("k1"),), top_k=3),
)
```

**过滤语义由值的类型决定**：标量 → 等于；序列 → **包含任一**。序列语义是必需的——
知识点关联（`point_ids`）是数组，等值匹配永远匹配不上（`->>` 对数组取出的是数组的
**文本**）。

**top-k 与阈值由应用层决定**：两者都是业务判断（「要几份材料」「低于多少分就不算相
关」）。存储层与检索层只执行——它们提供默认值，但**默认值不是决策**。

**索引方案是部署决策**：`none`（语料小，精确扫描召回 100%）/ `hnsw`（默认）/
`ivfflat`（写入极少、内存紧张）。详见
[ADR-0030](../architecture/decisions/0030-retrieval-filtering-and-index.md)。

## 4.6 Tutor 上下文（Day 32）

**这一轮把哪些东西送进模型**——上下文工程关心的是「送哪些 token」，不是「怎么说」。

```python
from agent_learning_coach.core.application import TutorContextBuilder, TutorContextRequest

context = TutorContextBuilder(max_tokens=2000).build(
    TutorContextRequest(
        question="闭包为什么能记住外部变量？",
        profile=profile,
        goal=goal,
        progress=progress,
        citations=citations,
    ),
)
```

五段，**固定优先级**（数字越小越重要）：

| 优先级 | 段 | 说明 |
| ------ | -- | ---- |
| 0 | question | 丢了就没有回答对象——**永远不丢** |
| 1 | materials | 教学依据（Day 31 的引用指向它们） |
| 2 | goal | 教学要朝它走 |
| 3 | progress | 学习者现在在哪 |
| 4 | profile | 水平与偏好——最锦上添花 |

**取舍是先丢整段，再谈截断**：预算不够时按优先级丢**整段**，而不是把每段截成半截
——**半截的目标陈述比没有目标更糟**（模型会照着半个目标教学）。

**丢了什么看得见**：`context.dropped_names` 记着被丢的段——「为什么这次请求变短了」
有答案。

**对话历史不在这里**：那是运行时的转录；本模块只管**教学状态与依据**（与
「存储与呈现分离」同一个原则）。

**登记簿可共享**：上下文里的 `[1]` 与检索工具给的是同一段文字——模型引用的标记与
Day 31 校验器查的标记因此对得上。

详见 [ADR-0034](../architecture/decisions/0034-tutor-context-priority.md)。

## 4.7 直接教学（Day 33）

**教学的结构**：讲解 + 分步示例 + 引用声明 + 下一步引导问题。

```python
from agent_learning_coach.core.application import DirectTeacher, TeachingRequest

turn = await DirectTeacher(client=client).teach(
    TeachingRequest(question="闭包是什么？", context=context_request),
)
```

**指令的每一段都对应一条研究结论**（worked example effect，Sweller & Cooper 1985；
Renkl；MIT Teaching + Learning Lab）：

| 指令要求 | 研究结论 |
| -------- | -------- |
| 示例**分步** | 分步示范比让学习者自己试错学得更多（认知负荷） |
| 每个示例配**引导问题** | 被动阅读会抵消效果（self-explanation） |
| 示例**表面不同、核心相同** | 只记表面会失效 |
| 按水平**调整支持强度** | expertise reversal：熟练者该做练习而不是看示范 |
| 指出一个**常见错误** | 错例 + 对比正例比只给正例更有效 |

**门禁查两处引用**：正文里的行内标记 `[1]`，以及 `citations` 字段里的**声明**——
声明也是承诺 ✓✓。

**教学评估量的是机制**：讲解 / 示例 / 下一步齐不齐、示例带不带引导问题、引用
声明与实际材料对不对得上、能不能过门禁。**不量「讲得好不好」**——那要人评。

详见 [ADR-0035](../architecture/decisions/0035-direct-teaching.md)。

## 4.8 苏格拉底式教学（Day 34）

**引导被拆成三段**（GuideEval，Liu et al.，Findings of EMNLP 2026）：

| 阶段 | 问什么 | 实现 |
| ---- | ------ | ---- |
| Assessment | 学习者现在是什么状态？ | `SocraticAssessment.understanding`（困惑 / 部分对 / 答对） |
| Orchestration | 下一步该换哪种策略？ | `next_step`（追问 / 提示 / 揭示 / 下一个） |
| Elicitation | 怎么问才能引出真正的反思？ | `SocraticQuestion`（问题 + 提示） |

**「用苏格拉底式的语气问问题」不等于「在引导」**——GuideEval 的实测结论是：现有 LLM
在学习者困惑时**常常给不出有效的适应性支架** ✓。引导的核心是**听完之后的判断与
调整** ✓。

**模式切换是业务判断**：

```python
from agent_learning_coach.core.application import choose_next_mode

decision = choose_next_mode(assessment)
# decision.mode == "direct"  ← 学习者问不动了，切回直接教学
```

**苏格拉底式是手段不是目的**——学习者明确说「直接告诉我」就切回直接教学 ✓。

**提问必须带提示方向**——不给答案，但必须给出路 ✓（没有提示，学习者卡住只能干等）。

详见 [ADR-0036](../architecture/decisions/0036-socratic-guidance.md)。

## 4.9 学习会话（Day 35）

**两种「会话」不是一回事**：

| | 运行会话（`core.agent.session`） | 学习会话（`core.learning.session`） |
| -- | ------------------------------ | ---------------------------------- |
| 是什么 | 一次 Agent 运行的状态快照 | 学习者与教练跨多回合的对话 |
| 目的 | **恢复那个运行** | **让下一轮知道上一轮聊了什么** |
| 存哪 | 运行时会话 | 学习会话（独立实体） |

**逐条记录，不做会话摘要**——摘要会让「学习者怎么想错的」这条证据消失 ✓✓。

**会话是有界的**：`focus_point_id` 必填，换主题就开新会话 ✓（这样「这次学了什么」
才是有意义的单位 ✓）。

**上下文装载时历史与状态分开**：

| 装到哪里 | 装什么 |
| -------- | ------ |
| 运行时转录 | 会话历史（最近 N 条） |
| 教学上下文 | 画像 / 目标 / 进度 / 材料 |

混在一起的后果是「教学上下文里塞了十轮闲聊」，预算被聊天吃光、知识点反而被裁掉 ✓。

```python
from agent_learning_coach.core.application import LearningSessionService, SessionTurn

service = LearningSessionService(repository=repository)
session = await service.start(learner_id=..., course_id=..., focus_point_id=...)
session = await service.append_turn(
    session,
    SessionTurn(learner_message="闭包是什么？"),
    coach_message="闭包是函数加上它定义时的环境[1]。",
    coach_citations=("1",),
)
loaded = await service.load(session.session_id, question="那作用域呢？")
```

持久化沿用 Day 25 的形状（`Stored[T]` + 乐观锁 ✓）；PostgreSQL schema 见
`migrations/0003_learning_sessions.sql`（已在真实 PostgreSQL 18 上验证 ✓）。

详见 [ADR-0037](../architecture/decisions/0037-learning-session.md)。

## 4.10 掌握度接口（Day 36）

**掌握度是进度的那一面**：进度说「这个点学到哪一步了」，掌握度说「这个点掌握到
什么程度、凭什么这么说」✓。

```python
from agent_learning_coach.core.application import MasteryRecord, ProgressMasterySource

source = ProgressMasterySource(progresses=progress_repository)
records = await source.mastery(
    learner_id=learner_id,
    course_id=course_id,
    points=(focus_point, *prerequisites),
)
```

- **`MasterySource` 是协议** ✓——量化模型（概率、等级、连续掌握）属于 Topic 43 /
  44 ✓；接口是换实现的接缝 ✓✓。
- **`certainty` 为 `None` 表示「没有量化模型」**，不是「确信度为 0」 ✓✓。
- **依据来自迁移历史**：每条迁移的 `reason` 就是一条依据 ✓——「为什么变成现在
  这样」本来就在进度里 ✓✓。
- **只问相关的那几个点**（焦点 + 前置闭包） ✓——全表进上下文就是淹没目标的
  开始 ✓。

详见 [ADR-0038](../architecture/decisions/0038-learner-context-integration.md)。

## 4.11 练习（Day 37）

**练习与诊断题不是一回事** ✓：

| | 诊断题 | 练习 |
| -- | ------ | ---- |
| 目的 | 判定「会不会」 | 练习 + 评估 + 计入掌握度 |
| 判定 | 二元（对 / 错 / 无法判定） | rubric 分项评分（Day 39–40） |
| 考点 | **可空**（映射缺失是一等状态，ADR-0023） | **必填** |
| 身份 | 值对象 | 实体（有 id、有课程归属） |

**四种类型** ✓——**类型的差别是「谁来判」的差别** ✓：

| 类型 | 判定方式 | 专属字段 |
| ---- | -------- | -------- |
| `choice` 选择题 | 完全自动 | 选项 + 正确选项 |
| `short_answer` 简答题 | 文本匹配，匹配不了要判官 | 参考答案 |
| `code` 编程题 | 跑测试 | 语言 + 代码骨架 |
| `open` 开放题 | 判官 + rubric | 无 |

**考点映射带权重** ✓——权重是「这道题的分有多少归这个点」 ✓，**权重之和为 1** ✓。

**类型专属字段不能越界** ✓——选择题不能带参考答案、开放题不能有标准答案 ✓✓
（**同一个事实只放一处**，ADR-0015 的同一条理由 ✓）。矛盾在**构造期**被拒绝 ✓。

```python
from agent_learning_coach.core.learning import (
    Exercise,
    ExerciseChoice,
    KnowledgeMapping,
)

exercise = Exercise(
    id="ex-1",
    course_id=CourseId("course-js-core"),
    type="choice",
    prompt="闭包是什么？",
    difficulty="basic",
    knowledge=(KnowledgeMapping(point_id=KnowledgePointId("k-closure"), weight=1.0),),
    choices=(ExerciseChoice(id="a", text="函数加上它定义时所处的环境"),),
    correct_choices=("a",),
)
```

持久化沿用 Day 25 的形状（`Stored[T]` + 乐观锁 ✓）；`ExerciseRepository` 与
诊断题的 `DiagnosticExerciseRepository` **分开** ✓；PostgreSQL schema 见
`migrations/0004_exercises.sql`（已在真实 PostgreSQL 18 上验证 ✓）。

详见 [ADR-0039](../architecture/decisions/0039-exercise-model.md)。

## 4.12 练习生成（Day 38）

**三件事由调用方给，不交给模型** ✓✓：

| 给什么 | 谁给 | 为什么 |
| ------ | ---- | ------ |
| **题型** ✓ | 调用方 ✓ | 类型的差别是「谁来判」的差别 ✓✓——产品决策 ✓ |
| **考点与权重** ✓ | 调用方 ✓ | 考点与权重是**给定的事实** ✓✓ |
| **难度** ✓ | 调用方 ✓ | 难度是出题时的选择 ✓（ADR-0037 ✓） |

**模型负责**：题面、类型专属内容、**每个考点的出题理由** ✓✓（理由取决于这道
具体的题，只有出题的人知道 ✓✓）。

**题目标识由内容推导** ✓✓——同样的内容永远是同一道题 ✓✓（重复生成是覆盖，不是
追加 ✓✓；哈希用 SHA-256 ✓✓——内置 `hash()` 的进程种子不同 ✓✓）。

**三道质量闸** ✓✓（拦住「格式对、业务成立、但这道题废了」的题 ✓✓）：

| 闸 | 拦什么 |
| -- | ------ |
| **题面不泄露答案** ✓ | 题面里写出正确选项 / 参考答案 ✓✓ |
| **选项互不重复** ✓ | 两个选项文字一样——没法判 ✓✓ |
| **难度与请求一致** ✓ | 模型给了另一档难度 ✓ |

**重试边界**：结构失败与领域失败都**带反馈重试** ✓✓；**调用失败（超时、限流）
不重试，直接上抛** ✓✓——重试不会让超时变好 ✓✓；重试耗尽即失败，**不合格题目
绝不外流** ✓✓（ADR-0021 ✓✓）。

```python
from agent_learning_coach.core.application import PracticeService
from agent_learning_coach.core.learning import (
    ExercisePointBrief,
    PracticeExerciseGenerator,
    PracticeExerciseRequest,
)

service = PracticeService(
    generator=PracticeExerciseGenerator(client=client),
    repository=repository,
)
result = await service.generate(
    PracticeExerciseRequest(
        course_id=course_id,
        exercise_type="choice",
        points=(ExercisePointBrief(point_id=point_id, title="闭包"),),
        difficulty="basic",
    ),
)
```

质量测试集是**数据**：`tests/data/practice_exercise_cases.json` ✓✓（三层：结构 /
领域 / 质量闸 ✓✓）——改一条规则，测试集里立刻看得见 ✓✓。

详见 [ADR-0040](../architecture/decisions/0040-exercise-generation.md)。

## 4.13 练习的触发（Day 38 收尾 · ADR-0041）

**三个模型，三件事** ✓✓：

| 模型 | 是什么 | 归谁 |
| ---- | ------ | ---- |
| **题目**（`Exercise` ✓） | 一道可判的内容 ✓✓ | **课程** ✓✓ |
| **任务**（`PracticeTask` ✓） | 「给这个学习者的这次练习安排哪道题」 ✓✓ | 学习者 + 计划单元 ✓✓ |
| **提交**（`Submission` ✓） | 学习者**交了什么** ✓✓ | 学习者 + 任务 ✓✓（Day 39 ✓✓） |

**题目与任务分开** ✓✓——题目是**内容**（可跨学习者复用 ✓✓），任务是**安排** ✓✓；
混成一个模型，题目就得带上「谁还没做」这类**安排性质的状态** ✓✗（ADR-0015 ✓✓）。
**任务只存 `exercise_id`** ✓✓——不复制题目内容 ✓✓。

**触发时机：学习者发起时按需生成** ✓✓——**不在计划阶段批量生成** ✓✓：

- 成本与失败都按「整个计划」计，而很多单元学习者永远走不到 ✓✓；
- 批量失败会整批没有 ✓✓，按需生成失败只影响这一次 ✓✓；
- **计划说的是「学什么」，不是「练什么」** ✓✓。

**先查存量，再生成** ✓✓——同知识点、同难度、**该学习者尚未做过**的题命中就复用
✓✓（同一道题重复出现在同一个人面前，测的是记忆不是理解 ✓✓✓）。

**给学习者看的练习不含答案** ✓✓✓——`correct_choices` / `expected_answer` 在**呈现
边界**上被剥掉 ✓✓（与 Day 38 的「题面不泄露答案」同一条道理 ✓✓：**泄露了就没法
练** ✓✓；一个堵模型写的，一个堵系统递的 ✓✓）。

**编排归应用层的 `PracticeWorkflow`** ✓✓——不塞进 `LearningWorkflow` ✓✓（失败语义、
生命周期、耦合方式都不同 ✓✓）。

**任务状态由提交推导** ✓✓——不单独存状态字段 ✓✓（ADR-0015 ✓✓）。
**不做批量** ✓✓——一次一道 ✓✓（练习量属 Phase 4 的自适应策略 ✓✓）。

**实施状态**：本节定的是决策 ✓✓；`PracticeTask` 还**不存在** ✓✓；**`PracticeWorkflow`
与接线已实现** ✓✓（Day 101 更正 ✓✓）。

详见 [ADR-0041](../architecture/decisions/0041-practice-trigger.md)。

## 4.15 提交（Day 39 · ADR-0042）

**提交是「一次作答」** ✓✓——交了什么 ✓✓、什么时候交的 ✓✓、评到哪一步了 ✓✓。
**不是评估结果** ✓✓（Day 40+ ✓✓），**不是掌握度** ✓✓（Day 43–44 ✓✓）。

```python
from agent_learning_coach.core.application import SubmissionService
from agent_learning_coach.core.learning import SubmittedAnswer

service = SubmissionService(repository=repository, exercises=exercises)
submission = await service.submit(
    learner_id=learner_id,
    exercise_id="ex-closure",
    answer=SubmittedAnswer(kind="choices", choices=("a",)),
    process=("先想到了全局变量，发现不对",),
)
```

**答案只有两种形态** ✓✓：`choices`（选项）与 `text`（文本 ✓✓——简答、编程、开放
题交的都是文本 ✓✓）。**判定方式由题型决定** ✓✓（ADR-0039 ✓✓），答案形态只回答
「交的是什么」 ✓✓。

**每次尝试一条独立记录** ✓✓——`attempt` 从 1 开始 ✓✓，由服务分配 ✓✓；**「当前
答案」取序号最大的那次** ✓✓（不是「最后交的那次」 ✓✓——时钟会回拨 ✓✓）。

**重复提交按「有没有新信息」处理** ✓✓：

- **同答案 + 同过程 → 幂等** ✓✓：返回已有记录 ✓✓——**没有新信息就没有新记录**
  ✓✓（ADR-0028 ✓✓）；双击「提交」不会变成两次作答 ✓✓；
- **答案或过程不同 → 新的一次尝试** ✓✓，旧的留着 ✓✓；
- **并发提交同一次尝试 → 重读后重算** ✓✓（有界重试 ✓✓）。

**状态四条** ✓✓，合法转移写死在领域层 ✓✓（ADR-0042 §5 ✓✓）：

```
submitted ──→ evaluating ──→ evaluated
    │              │
    │              └──→ evaluation_failed ──→ evaluating
    └──→ evaluated（同步判定 ✓✓）
```

**失败必须带原因** ✓✓——只有 `evaluation_failed` 带 `error_message` ✓✓（同一个
事实只放一处 ✓✓，ADR-0015 ✓✓）。

**答案与题目的匹配在应用层做** ✓✓——规则住在领域层 ✓✓，触发住在应用层 ✓✓（提
交自己不知道自己是哪种题型的答案 ✓✓）；**校验不过就不落库** ✓✓✓。

**提交暂时不引用练习任务** ✓✓——任务模型还不存在 ✓✓，加一个指向空模型的字段只
会造出查不到的引用 ✓✗（ADR-0042 §7 ✓✓）。

**存储**：`SubmissionRepository`（协议 / codec / 内存实现 ✓✓）+ `migrations/
0005_submissions.sql` ✓✓——**已在真实 PostgreSQL 18 上验证** ✓✓（非法状态 ✓✓、
`attempt < 1` ✓✓、负载与列不一致 ✓✓、失败没原因 ✓✓、外键与唯一键 ✓✓ 全部被
拒 ✓✓）。

详见 [ADR-0042](../architecture/decisions/0042-submission-modeling.md)。

## 4.16 评分标准与规则评估（Day 40 · ADR-0043）

**Rubric = 维度 + 档位 + 权重 + 知识点指向** ✓✓：

```python
from agent_learning_coach.core.learning import (
    PerformanceLevel,
    Rubric,
    RubricCriterion,
    derive_rubric_id,
)

rubric = Rubric(
    id=derive_rubric_id(course_id, exercise_id),
    course_id=course_id,
    exercise_id=exercise_id,
    structure="analytic",
    level="output",
    criteria=(
        RubricCriterion(
            id="c1",
            name="定义说清",
            description="有没有说清闭包是什么。",
            weight=0.4,
            levels=(
                PerformanceLevel(
                    id="none", score=0.0, descriptor="提到了，但没说清", required=("闭包",)
                ),
                PerformanceLevel(
                    id="full",
                    score=1.0,
                    descriptor="说清了闭包是什么",
                    required=("闭包", "定义", "作用域"),
                ),
            ),
            point_ids=(point_id,),
        ),
    ),
)
```

**三条硬约束落在构造期** ✓✓：**权重和为 1** ✓✓（**这就是聚合规则** ✓✓——没有它
两个评分者即使每维度都一样也可能给出不同总分 ✓✓✓）；**每个维度至少指向一个知识
点** ✓✓（**构造性对齐** ✓✓——没有知识点的维度对掌握度没有贡献 ✓✓）；**档位分数
严格递增、最低档 0 分、最高档 1 分** ✓✓。

**结构三选一** ✓✓：`analytic`（3–6 维度 × 3–5 档 ✓✓，逐维度诊断 ✓✓）、
`holistic`（恰好 1 个维度 ✓✓）、`atomic`（每维度恰好 2 档 ✓✓）✓✓。

**规则评分靠标记** ✓✓——每档带 `required`（要求出现 ✓✓）与 `forbidden`（不能出现
✓✓）；**从高档往低档找第一个「要求全在、禁用全不在」的档位** ✓✓；一档都没匹配
上就落最低档并**报缺了什么** ✓✓。

**完全确定性** ✓✓——同样的标准与同样的作答，**每次同一个结果** ✓✓✓。

**错误三类** ✓✓：`missing`（该有的没有 ✓✓）/ `incorrect`（有了不该有的 ✓✓）/
`incomplete`（部分达到 ✓✓）✓✓——**能照着改** ✓✓。

**二元判定与打分制是两种结果** ✓✓：`judge_answer`（对 / 错 / **判不了** ✓✓，
`undecided` 的分数是 `None` 而不是 0 ✓✓）/ `evaluate_rubric`（逐维度 ✓✓）✓✓。
**选择题不走 rubric** ✓✓。

**与题目的双向一致性** ✓✓：维度指向的知识点 ⊆ 题目考点 ✓✓；题目考点 ⊆ 维度覆盖
✓✓（**漏了就没有诊断** ✓✓）。

**存储**：`RubricRepository`（协议 / codec / 内存实现 ✓✓）+ `migrations/
0006_rubrics.sql` ✓✓——**已在真实 PostgreSQL 18 上验证** ✓✓。

详见 [ADR-0043](../architecture/decisions/0043-rubric-design.md)。

## 4.17 LLM 判官（Day 41 · ADR-0044）

**判官补的是规则评分补不了的洞** ✓✓：规则只认标记 ✓✓，遇到「说得对但没用那些
词」的作答就判不准 ✓✓；判官读得懂 ✓✓——**代价是不可复现** ✓✓。

```python
from agent_learning_coach.core.learning import LLMRubricJudge, compare_evaluations

judge = LLMRubricJudge(client=client)
evaluation = await judge.judge(rubric, submission)  # 与规则评分同一种结果 ✓✓
divergence = compare_evaluations(rule_evaluation, evaluation)  # 分歧 ✓✓
```

**判官不可信，所以给它上枷锁** ✓✓：

| 枷锁 | 挡什么 |
| ---- | ------ |
| **档位只能从标准里选** ✓✓ | 模型自己发明分数 ✓✓（分数只有一个来源：rubric ✓✓） |
| **依据必须逐字来自作答** ✓✓ | 编造依据 ✓✓（**说「他写了原型链」，得指出哪句写了** ✓✓） |
| **有分就要有据** ✓✓ | 无依据的高分 ✓✓ |
| **不给自由文本分数** ✓✓ | 打分漂移 ✓✓ |
| **不做两两比较** ✓✓ | **位置偏差** ✓✓（没有「第一个 / 第二个」可偏 ✓✓） |
| **判官不是答题者** ✓✓ | **自我偏好** ✓✓ |

**判官与规则评分产出同一种结果** ✓✓（`RubricEvaluation` ✓✓ + `evaluator` 字段
✓✓ + `evidence` 字段 ✓✓）——这样才能比较 ✓✓。

**分歧要记下来** ✓✓：`compare_evaluations` ✓✓——**比较档位，不比较分数** ✓✓（分
数是从档位算出来的 ✓✓）。**方向很重要** ✓✓：规则偏严（假阴性 ✓✓）只是低估 ✓✓；
**规则偏松（假阳性 ✓✓）更危险** ✓✓——它会直接写进掌握度 ✓✓✓。

**判官是补充不是替代** ✓✓——**能规则判的就别用判官** ✓✓（选择题 ✓✓、精确匹配
✓✓）；判官留给开放作答 ✓✓。

详见 [ADR-0044](../architecture/decisions/0044-llm-as-a-judge.md)。

## 4.18 学习证据（Day 42 · ADR-0045）

**证据是事实，掌握度是解读** ✓✓——证据只回答四件事 ✓✓：**这次得了多少分** ✓✓、
**占多大分量** ✓✓、**什么时候** ✓✓、**来源是什么** ✓✓。

```python
from agent_learning_coach.core.application import AssessmentService
from agent_learning_coach.core.learning import evidence_from_evaluation

evidences = evidence_from_evaluation(
    evaluation,
    rubric,
    learner_id=learner_id,
    course_id=course_id,
    source="practice",  # 诊断 / 练习 ✓✓
)
```

**知识点必填** ✓✓——**没有知识点的证据对掌握度没有贡献** ✓✓（ADR-0039 ✓✓）；练习
侧的映射缺失在**出题时就被挡住** ✓✓（ADR-0040 ✓✓）。

**两类来源** ✓✓：`diagnosis`（题目**为区分「会 / 不会」设计** ✓✓）/ `practice`
（题目**为练习设计** ✓✓，可能太简单 ✓✓）——**区分度不同** ✓✓，解读时要区别对待
✓✓。

**拆分规则** ✓✓：

- **按 rubric 的评估** ✓✓：**维度分数按维度权重分给该维度指向的知识点** ✓✓——一个
  维度指向多个知识点时**均分** ✓✓；多个维度指向同一个点则**分数相加** ✓✓；
- **二元判定** ✓✓：**按题目的考点权重分** ✓✓（ADR-0039 ✓✓）；
- **判不了就不产生证据** ✓✓——**没有事实就没有证据** ✓✓。

**分数是「表现」，分量是「占比」** ✓✓——**`Σ（分数 × 分量）= 总分`** ✓✓✓，两条拆
分路径共用这一条规则 ✓✓。

**评估结果只有一个类型** ✓✓——`RubricEvaluation` 补齐了上下文（学习者 ✓✓、课程 ✓✓、
题目 ✓✓、时刻 ✓✓）✓✓，**不新建 `AssessmentResult`** ✓✓（ADR-0015 ✓✓）。

**标识由（学习者 + 提交 + 知识点）推导** ✓✓ → 重复记录是**覆盖** ✓✓；落库走**读-改
-写** ✓✓（直接带 `revision=0` 写会撞乐观锁 ✓✓）。

**存储**：`EvidenceRepository`（协议 / codec / 内存实现 ✓✓）+ `migrations/
0007_evidence.sql` ✓✓——**已在真实 PostgreSQL 18 上验证** ✓✓（知识点外键是**复合
外键** ✓✓——知识点是课程内的身份 ✓✓，ADR-0016 ✓✓）。

详见 [ADR-0045](../architecture/decisions/0045-learning-evidence.md)。

## 4.19 掌握度模型（Day 43 · ADR-0046）

**掌握度是解读，从证据现算，不落库** ✓✓——证据是事实 ✓✓（Day 42 ✓✓），掌握度是
**对证据的解读** ✓✓（ADR-0026 ✓✓）：**同一批证据永远算出同一个值** ✓✓ ✓✓。

```python
from agent_learning_coach.core.learning import estimate_mastery

estimate = estimate_mastery(evidences)  # 纯函数 ✓✓
estimate.mastery  # 掌握度（没有证据时是 None ✓✓）
estimate.evidence_ids  # 依据 ✓✓——「凭什么这么说」能查 ✓✓
```

**更新规则：Beta 后验** ✓✓：

```
成功 += 分数 × 分量
失败 += (1 − 分数) × 分量
掌握度 = (先验成功 + 成功) / (先验成功 + 先验失败 + 成功 + 失败)
```

**先验取 (1, 1)** ✓✓（均匀 ✓✓）——**副作用是刻意的** ✓✓：**一次作答不足以定论**
✓✓（全对一次 → 0.67 ✓✓；全错一次 → 0.33 ✓✓）✓✓。

**没做的** ✓✓：**guess / slip 的不对称** ✓✓（要数据校准 ✓✓，Day 46 ✓✓）、**难度
加权** ✓✓、**时间衰减** ✓✓（Day 44 ✓✓）。

**`MasteryRecord` 的四个字段各答一件事** ✓✓：`state`（学到哪一步了 ← **进度**
✓✓）、`mastery`（掌握到什么程度 ← **证据** ✓✓）、`certainty`（有多可信 ← Day 44
✓✓）、`evidence`（凭什么这么说 ← 证据标识 ✓✓）。

**`EvidenceMasterySource`** ✓✓——`MasterySource` 协议的**第二个实现** ✓✓（接口是
接缝 ✓✓，ADR-0038 ✓✓）；`ProgressMasterySource` **保留** ✓✓——两个实现，不两套
真相 ✓✓。

**评估留档** ✓✓（`AssessmentRecord` ✓✓ + `migrations/0008_assessments.sql` ✓✓）——
**评估是事实，证据是派生视图** ✓✓；两者都存是**刻意的物化** ✓✓（派生视图可重算
✓✓ → 不构成第二个事实源 ✓✓）。

详见 [ADR-0046](../architecture/decisions/0046-mastery-model.md)。

## 4.20 置信度估计（Day 44 · ADR-0047）

**掌握度与置信度是同一个后验的两个数** ✓✓——**均值是掌握度 ✓✓，散布是置信度**
✓✓：

```
α = 1 + Σ(分数 × 分量 × 可靠度)
β = 1 + Σ((1 − 分数) × 分量 × 可靠度)

掌握度 = α / (α + β)
置信度 = 1 − 后验标准差 / 先验标准差
```

**基准是先验本身** ✓✓——**置信度 0 = 「跟没证据一样不确定」** ✓✓，**1 = 「几乎不
可能更确定」** ✓✓；**没有另设刻度** ✓✓ ✓✓。

```python
from agent_learning_coach.core.learning import difficulty_reliability, estimate_mastery

estimate = estimate_mastery(
    evidences,
    reliability_by_exercise={"ex-hard": difficulty_reliability("advanced")},
)
estimate.mastery  # 掌握度（没有证据时是 None ✓✓）
estimate.certainty  # 置信度（没有证据时是 None ✓✓，不是 0 ✓✓）
```

**难度只影响可靠度** ✓✓（`basic` 1.0 / `intermediate` 0.7 / `advanced` 0.5 ✓✓）——
**这三个数字没有实证** ✓✓，**形状是「越难越不信」** ✓✓，**值等校准** ✓✓（Day 46
✓✓）；**IRT 的方向性没做** ✓✓。

**证据过期是策略** ✓✓——**领域层只对给它的证据负责** ✓✓，**用哪一段时间由调用方
决定** ✓✓（**半衰期参数没有实证** ✓✓）。

**重复评估** ✓✓：**存储层覆盖** ✓✓（Day 42 ✓✓）+ **领域层再挡一道** ✓✓（重复标识
直接报错 ✓✓）。

**没有「证据不足」的阈值** ✓✓——**置信度自己会说** ✓✓；**要不要据此行动是策略**
✓✓（Phase 4 ✓✓）。

详见 [ADR-0047](../architecture/decisions/0047-confidence-estimation.md)。

## 4.21 薄弱点识别（Day 45 · ADR-0048）

**薄弱点是第三层解读** ✓✓——证据是事实 ✓✓ → 掌握度与置信度是解读 ✓✓ → **薄弱点是
判断** ✓✓。**规则是纯函数** ✓✓，**不落库** ✓✓（ADR-0026 ✓✓）✓✓。

```python
from agent_learning_coach.core.learning import detect_weaknesses

weaknesses = detect_weaknesses(estimates, structure)  # 纯函数 ✓✓
weakness.explain()  # 「为什么说他弱」 ✓✓
```

**谁算薄弱** ✓✓：**有证据** ✓✓（**类型的硬约束** ✓✓）+ **掌握度低于 0.5** ✓✓
（**这条线是模型自己的中点** ✓✓——Beta(1, 1) 的均值 ✓✓，**不是产品阈值** ✓✓）+
**有置信度** ✓✓（**不可行动就不算** ✓✓）✓✓。

**紧急度 = (1 − 掌握度) × 置信度** ✓✓——**「又不会」与「我们又确信」要同时成立**
✓✓——**这个式子没有阈值** ✓✓ ✓✓。

**排序两级** ✓✓：**根因优先** ✓✓（**前置也弱的点，它的弱是症状** ✓✓，**先补前置**
✓✓）→ **紧急度降序** ✓✓ → **标识升序** ✓✓（**确定性** ✓✓）✓✓。

**不知道的前置不算阻塞** ✓✓——**我们不知道，不等于它有问题** ✓✓。

**每条判断都能解释** ✓✓：**掌握度 ✓✓、置信度 ✓✓、紧急度 ✓✓、依据（证据标识）
✓✓、阻塞它的前置 ✓✓、它卡住的下游** ✓✓ ✓✓。

详见 [ADR-0048](../architecture/decisions/0048-weakness-detection.md)。

## 4.22 评估评估与收口（Day 46 · ADR-0049）

**评估集写两套期望** ✓✓——**`expect_rule`** ✓✓（按 rubric 的标记规则推得出来 ✓✓）
与 **`expect_human`** ✓✓（人读完作答会判的 ✓✓）；**不一致的地方就是规则的偏差**
✓✓——**那不是 bug，是已知的口径** ✓✓ ✓✓。

```python
from agent_learning_coach.core.learning.assessment_evaluation import (
    evaluate_cases,
    load_assessment_cases,
)

report = evaluate_cases(load_assessment_cases(path))
report.human_agreement  # 与人工判断的一致率 ✓✓
report.false_positive_rate  # **更危险的方向** ✓✓——规则说「对」，掌握度就往上写 ✓✓
report.false_negative_rate  # 偏严 ✓✓——代价小 ✓✓
report.disagreements  # 失败案例逐条列出 ✓✓
```

**评估结果回写进度** ✓✓——**判据是 rubric 的结论，不是我们拍的阈值** ✓✓：

```python
from agent_learning_coach.core.application.assessment import sync_assessment

progress, report = sync_assessment(evaluation, rubric, progress, at=at)
```

| 评估 | 进度 | 处置 |
| ---- | ---- | ---- |
| met ✓✓ | not_started ✓✓ | **判定为已掌握** ✓✓ |
| met ✓✓ | in_progress ✓✓ | **验证通过** ✓✓ |
| 没 met ✓✓ | learned ✓✓ | **保留进度并报告矛盾** ✓✓（**一次评估不撤销「已学会」** ✓✓） |
| 没 met ✓✓ | 其他 ✓✓ | **不动** ✓✓ |

**写进度是第二次独立聚合写** ✓✓——**不是跨聚合事务** ✓✓（ADR-0027 ✓✓）✓✓。

**掌握度回归是基线，不是证明** ✓✓——**它锁形状** ✓✓，**真值要靠真实数据** ✓✓ ✓✓。

详见 [ADR-0049](../architecture/decisions/0049-assessment-evaluation.md)。

## 4.23 知识依赖分析（Day 47 · ADR-0050）

**关系模型不动** ✓✓——**Day 16 已经做完了** ✓✓（ADR-0016 ✓✓）✓✓。今天补**三个查询**
✓✓ ✓✓：

```python
from agent_learning_coach.core.learning import KnowledgeStructure

structure.direct_dependents(point_id)  # 谁**直接**依赖它 ✓✓——**出度** ✓✓
structure.dependency_depth(point_id)  # 最长前置链的长度 ✓✓——**拓扑分层** ✓✓
structure.check_relation(relation)  # 这条关系能不能加 ✓✓——**不能加给原因** ✓✓
```

**`check_relation` 与构造走同一条路** ✓✓——**真的去构造一次** ✓✓，**让构造器自己报
错** ✓✓，**原样返回错误信息** ✓✓——**规则只写一处** ✓✓，**不会出现「检查说行、构造说
不行」** ✓✗ ✓✓。

**方向钉在测试里** ✓✓——**`source` 必须先掌握 `target`** ✓✓；**写反了前置闭包会静默
空掉** ✓✓（**不报错，只是结果错** ✓✗）✓✓——**只能靠测试挡** ✓✓ ✓✓。

**前置知识约束已经在计划层** ✓✓（ADR-0024 ✓✓）✓✓——**不在依赖层再做一遍** ✓✓ ✓✓。

详见 [ADR-0050](../architecture/decisions/0050-knowledge-dependency.md)。

## 4.24 学习路径（Day 48 · ADR-0051）

**依赖是硬约束，需要程度是软目标** ✓✓——**在「前置都已排好」的候选里挑最急的**
✓✓，**不为了需要破坏依赖** ✓✓ ✓✓。

```python
from agent_learning_coach.core.learning.path import critical_path_days, order_by_priority

ordered = order_by_priority(structure, points, priority=priority)  # **大的先学** ✓✓
critical_path_days(structure, points)  # **并行也得这么多天** ✓✓
```

**计划集成** ✓✓——**不给优先级就还是老样子** ✓✓（**默认行为不变** ✓✓）：

```python
generate_plan(goal, structure, progress, priority=priority)
```

**超载报告分开说「容量」与「依赖」** ✓✓——`PlanOverload.critical_days` ✓✓ 与
`capacity_days` ✓✓：**容量不够 → 加时间** ✓✓；**依赖太深 → 并行也没用** ✓✓ ✓✓。

**不做全局最优搜索** ✓✓——**带前置约束的最优选择是 NP-hard 的** ✓✓（文献 ✓✓）——
**贪心是确定、可解释、不假装最优的答案** ✓✓ ✓✓。

详见 [ADR-0051](../architecture/decisions/0051-learning-path.md)。

## 4.25 弱点分析（Day 49 · ADR-0052）

**「没学会」用学习状态判断，不用掌握度阈值** ✓✓——**状态是记录下来的判断** ✓✓
（ADR-0018 ✓✓），**掌握度是连续估计** ✓✓（Day 43 ✓✓），**压成判定要发明阈值** ✓✓
（**阈值没有实证** ✓✓，P1-F ✓✓）✓✓。

```python
from agent_learning_coach.core.learning.remediation import (
    analyze_prerequisites,
    remedial_tasks,
)

gaps = analyze_prerequisites(states, structure, estimates=estimates)
gaps[0].blocks  # **它直接卡住谁** ✓✓
gaps[0].impact  # **传递影响多少个点** ✓✓——**修地基比修末端值** ✓✓
tasks = remedial_tasks(gaps, structure)  # **补习任务就是学习单元** ✓✓
```

**排序** ✓✓：**影响面降序** ✓✓（**先补地基** ✓✓——**跟真实 ITS 的做法一致** ✓✓），
并列按声明顺序 ✓✓ ✓✓。

**掌握度与置信度只作为依据** ✓✓——**写进理由里** ✓✓，**不参与判断** ✓✓ ✓✓。

详见 [ADR-0052](../architecture/decisions/0052-weakness-analysis.md)。

## 4.26 计划自适应（Day 50 · ADR-0053）

**「什么时候调、调什么、为什么」写进一个可查的规则** ✓✓——**不是散在调用方的 if
里** ✓✓ ✓✓。

```python
from agent_learning_coach.core.learning.adaptation import AdaptationPolicy

adaptation = AdaptationPolicy().decide(
    plan,
    structure,
    goal,
    gaps=gaps,  # **Day 49 的缺口** ✓✓
    priority=priority,  # **Day 48 的优先级** ✓✓
)
adaptation.inserted  # 插入了哪些补习单元 ✓✓
adaptation.updated  # 哪些单元的理由改了 ✓✓
adaptation.reordered  # 哪些单元换了位置 ✓✓
adaptation.reason  # **为什么这么调** ✓✓
adaptation.changed  # **没变化就不算调整** ✓✓（ADR-0025 ✓✓）
```

**只加不减** ✓✓——**「排不下要报告，不能少排」** ✓✓（ADR-0024 ✓✓）✓✓。

**理由写进单元** ✓✓——**理由变了就是内容变了** ✓✓；**差异仍然只比新增 / 移除 / 排期
与估时** ✓✓（**解释与排程分开** ✓✓，ADR-0025 ✓✓）✓✓。

**调整后的计划直接成为一个版本** ✓✓——`revise_plan(..., plan=adaptation.plan)` ✓✓
——**免得重新生成把调整冲掉** ✓✓ ✓✓。

详见 [ADR-0053](../architecture/decisions/0053-plan-adaptation.md)。

## 4.27 计划版本化核对（Day 51 · ADR-0054）

**把 ADR-0025 的每一条决策与每一条「后果」逐条对代码** ✓✓——**文档说有的，代码就要
有** ✓✓；**文档自己承认的欠账，今天要么补，要么写明谁接** ✓✓ ✓✓。

**今天补的三样** ✓✓：

```python
from agent_learning_coach.core.learning import (
    compare_versions,
    plan_change_history,
)

compare_versions(first, last)  # **任意两版都能比** ✓✓（跨线也能 ✓✓）
history = plan_change_history(versions)
history[0].summary()  # **每一行一句话说清** ✓✓
```

**版本号连续由领域层拦** ✓✓——**ADR-0025 自己记下的欠账** ✓✓（「不能跳号」没人检查
✓✓）——**序号连续是领域规则，不是调用方的自觉** ✓✓ ✓✓。

**仍然缺的** ✓✓：**清理 / 归档策略** ✗✗（**Phase 4 收口** ✓✓）、**结构性调整（改目标
范围）** ✗✗（**范围规则仍是 ADR-0024 的** ✓✓）✓✓。

详见 [ADR-0054](../architecture/decisions/0054-plan-versioning-review.md)。

## 4.28 复习调度（Day 52 · ADR-0055）

**间隔从复习历史里算出来** ✓✓——**连续记住了就拉长，忘一次退回起点** ✓✓（SM-2 的形
状 ✓✓）——**不是一张拍脑袋的全局表** ✓✓ ✓✓。

```python
from agent_learning_coach.core.learning.review import (
    due_reviews,
    review_interval,
    review_units,
)

tasks = due_reviews(learned_at=learned_at, history=history, now=now)
tasks[0].reason  # **「为什么现在该复习它」** ✓✓
review_units(tasks, structure)  # **复习任务就是学习单元** ✓✓
```

**两个参数是声明出来的约定** ✓✓——**初始间隔 1 天** ✓✓、**倍数 2** ✓✓——**没有实证**
✓✓（**和先验 (1, 1) 一样** ✓✓）；**真正的做法是拟合半衰期** ✓✓（Settles & Meeder
2016 ✓✓），**那要学习数据** ✓✓（Day 63 ✓✓）✓✓。

**复习是提取练习** ✓✓——**动作是「说出它」** ✓✓，**不是「再学一遍」** ✓✓ ✓✓。

**复习没通过 → 回到「学习中」** ✓✓——**用的正是 ``learned → in_progress`` 那条边**
✓✓（ADR-0018 ✓✓），**并给迁移加了第三个来源 `reviewed`** ✓✓（**历史要读得出「这是
复习没通过」** ✓✓）✓✓ ✓✓。

详见 [ADR-0055](../architecture/decisions/0055-review-scheduling.md)。

## 4.29 学习复盘（Day 53 · ADR-0056）

**三段结构照搬 Agent 的反思** ✓✓（ADR-0013 ✓✓）——**结论 / 判断依据 / 证据** ✓✓ ✓✓。

```python
from agent_learning_coach.core.learning.reflection import reflect

reflection = reflect(
    goal_id=goal_id,
    learner_id=learner_id,
    course_id=course_id,
    progress=progress,  # **学会了哪些** ✓✓
    estimates=estimates,  # **还弱在哪** ✓✓
    failures=failures,  # **练习为什么失败** ✓✓
    gaps=gaps,  # **下一步做什么** ✓✓
)
reflection.verdict  # **一句话的事实陈述** ✓✓
reflection.assessment  # **这段话是从哪些事实推出来的** ✓✓
reflection.evidence  # **证据标识** ✓✓——**能一路查回去** ✓✓
```

**复盘不宣称「效果」** ✓✓——**能说「学会了哪些点」** ✓✓（**那是事实** ✓✓），**不能
说「因为这个计划所以学会了」** ✓✓（**那要对照** ✗✗，**我们没有** ✗✗）✓✓。

**失败原因从评估记录里抽** ✓✓——**「没提到 / 说错了 / 说了一半」** ✓✓，**比「没掌握」具
体** ✓✓；**映射不上就说映射不上** ✓✓ ✓✓。

详见 [ADR-0056](../architecture/decisions/0056-learning-reflection.md)。

## 4.30 自适应策略（Day 54 · ADR-0057）

**触发是事实，不是阈值** ✓✓——四条 ✓✓：**证据 / 范围 / 复习 / 顺序** ✓✓ ✓✓。

```python
from agent_learning_coach.core.learning.adaptation import (
    AdaptationPolicy,
    adaptation_triggers,
    check_constraints,
    needs_confirmation,
)

triggers = adaptation_triggers(gaps=gaps, learned_now=now, learned_before=before)
violations = check_constraints(previous_plan, adapted_plan)
confirm, reason = needs_confirmation(
    violations=violations,
    goal_points_changed=...,
    time_commitments_changed=...,
)
```

**约束是可检查的，不是口号** ✓✓——**「不破坏依赖」由计划构造期强制** ✓✓（**写不出来
的计划根本构造不出来** ✓✓）✓✓。

**人工确认边界只有一条** ✓✓：**动了「承诺」就要人点头** ✓✓——**承诺 = 学什么 + 什么时候
学完** ✓✓；**顺序不算承诺** ✓✓（**只要前置在前、期限还够，顺序是排程细节** ✓✓）✓✓ ✓✓。

**只插入与重排 → 不用问** ✓✓；**移除了已承诺的点 / 目标变了 / 时间承诺变了 → 要问**
✓✓ ✓✓。

详见 [ADR-0057](../architecture/decisions/0057-adaptation-policy.md)。

## 4.31 可解释性（Day 55 · ADR-0058）

**解释只能从决策派生** ✓✓——**说辞会漂，派生不会** ✓✓ ✓✓。

```python
from agent_learning_coach.core.learning import (
    check_adaptation_explanation,
    explain_adaptation,
)

explanation = explain_adaptation(adaptation, previous_plan)
issues = check_adaptation_explanation(explanation, adaptation, previous_plan)
```

**统一形状** ✓✓：**结论** ✓✓、**判断依据** ✓✓、**证据** ✓✓、**变更明细** ✓✓——
**三段结构照搬 ADR-0013 的反思** ✓✓，**多一段明细是给机器核对的** ✓✓ ✓✓。

**带指纹** ✓✓——**由解释的全部内容算出** ✓✓（**SHA-256 推导** ✓✓）。**漂了能报
出来** ✓✓：**结论、依据、证据、明细、指纹逐项比对** ✓✓ ✓✓。

**不用模型润色** ✓✓——**领域层给的是事实与依据** ✓✓（**模型润色会把「对不上」变成
看不出来** ✗✗）✓✓。

详见 [ADR-0058](../architecture/decisions/0058-explainability.md)。

## 4.32 端到端验证与自适应用例（Day 56 · ADR-0059）

**闭环第一次整条跑通** ✓✓——**诊断 → 计划 → 学习 → 练习 → 评估 → 适应 → 新版本**
✓✓（**真的仓储、真的领域规则、真的应用层服务** ✓✓，**没有一个 mock** ✓✓）✓✓。

**应用层的自适应用例** ✓✓：

```python
from agent_learning_coach.core.application import AdaptationService

outcome = await service.adapt(goal_id, at=..., reason="按新证据调整")
outcome.written  # **内容变了才写版本** ✓✓
outcome.version  # **新版本** ✓✓
outcome.explanation  # **解释** ✓✓（Day 55 ✓✓）
outcome.needs_confirmation  # **要人点头** ✓✓（Day 54 ✓✓）
```

**确认边界在这里兑现** ✓✓——**`confirmed=False` 时不动版本** ✓✓，**`confirmed=True`
才写** ✓✓ ✓✓。

**四个核心流程问题** ✓✓（**都是「每段都对、拼起来错」的类型** ✓✓）✓✓：

| 问题 | 修法 |
| ---- | ---- |
| **范围外的缺口混进计划** ✗✗ | **`goal_scope` 抽成一处** ✓✓，**策略只采纳范围内的** ✓✓，**范围外的报告出来** ✓✓ |
| **插入的单元排在后继之后** ✗✗ | **按依赖找插入位置** ✓✓ + **依赖重新对齐** ✓✓ |
| **改理由覆盖掉「目标要求掌握」** ✗✗ | **理由是「加」不是「换」** ✓✓，**重复适应不重复加** ✓✓ |
| **版本摘要把「只改理由」说成「内容没变」** ✗✗ | **摘要额外看理由** ✓✓ ✓✓ |

详见 [ADR-0059](../architecture/decisions/0059-e2e-validation.md)。

## 4.33 API 层（Day 57 · ADR-0060）

**API 层是薄翻译层** ✓✓——**只做「HTTP ↔ 应用层用例」的翻译** ✓✓，
**业务规则在领域层、编排顺序在应用层** ✓✓（ADR-0015 ✓✓）✓✓。

**目录** ✓✓：

```
src/agent_learning_coach/
  core/          ← 框架无关的确定性内核 ✓✓
  api/           ← HTTP 边界（FastAPI）✓✓
  cli/           ← 命令行边界 ✓✓
```

**依赖方向永远是「外向内」** ✓✓——**`core` 不 import `api`，也不 import FastAPI**
✓✓（ADR-0001 原则 1、4 ✓✓）✓✓。

### 4.33.1 补上的两条路

**学习者终于能存了** ✓✓——**``learners`` 表与编解码早就在** ✓✓，
**唯独没有仓储** ✗✗ → **加 ``LearnerRepository`` 端口与内存实现** ✓✓。

**登记类用例没人做** ✗✗ → **加 ``core/application/registration.py``** ✓✓：

```python
from agent_learning_coach.core.application.registration import RegistrationService

record = await service.register_learner(name="小林", background=("有 Python 经验",))
record = await service.register_course(title="JavaScript 核心", points=..., relations=...)
record = await service.register_goal(learner_id=..., course_id=..., statement=..., outcomes=...)
record = await service.transition_goal(goal_id, action="activate", at=..., reason=...)
record = await service.record_diagnosis(goal_id=..., at=..., verdicts=...)
```

**为什么不让 API 直接写仓储** ✗✗——**那等于应用层被抄了两遍** ✗✗（ADR-0015 ✓✓）：
**跨聚合一致性谁判** ✗✗、**乐观锁的版本号谁带** ✗✗、**写几次** ✗✗——
**这些是应用层的决定** ✓✓ ✓✓。

### 4.33.2 统一错误响应

```json
{"error": {"code": "not_found", "message": "学习者 nobody 不存在", "detail": {}}}
```

| 异常 | 状态码 | ``code`` |
| ---- | ------ | -------- |
| ``RequestValidationError`` | 422 | ``validation_error`` |
| ``DomainError`` | 422 | ``domain_error`` |
| ``NotFoundError`` | 404 | ``not_found`` |
| ``WorkflowError`` | 409 | ``workflow_error`` |
| ``ConflictError`` | 409 | ``conflict`` |
| ``StarletteHTTPException`` | 原状态码 | ``http_error`` |

**「路由不存在」也用同一个形状** ✓✓——**否则客户端要写第二段解析** ✗✗ ✓✓。

**领域错误是 422 不是 400** ✓✓——**400 是「请求语法错了」** ✓✓，
**422 是「语法对，但内容不合法」** ✓✓ ✓✓。

### 4.33.3 接口清单

| 资源 | 端点 |
| ---- | ---- |
| **学习者** ✓✓ | ``POST /api/v1/learners`` ✓✓、``GET /api/v1/learners/{id}`` ✓✓ |
| **课程** ✓✓ | ``POST /api/v1/courses`` ✓✓、``GET /api/v1/courses/{id}`` ✓✓ |
| **学习目标** ✓✓ | ``POST /api/v1/goals`` ✓✓、``GET /api/v1/goals/{id}`` ✓✓、``POST /api/v1/goals/{id}/requirements`` ✓✓、``POST /api/v1/goals/{id}/transitions`` ✓✓ |
| **诊断** ✓✓ | ``POST /api/v1/goals/{goal_id}/diagnoses`` ✓✓、``GET /api/v1/diagnoses/{id}`` ✓✓ |
| **学习计划** ✓✓ | ``POST /api/v1/goals/{id}/plan`` ✓✓、``GET /api/v1/goals/{id}/plan`` ✓✓、``GET /api/v1/goals/{id}/plan/versions`` ✓✓ |

**草稿目标的「绑要求」是独立端点** ✓✓——**领域层是两步** ✓✓
（**先绑定、再激活** ✓✓；**激活后不许改绑定** ✓✓——**那是范围变更** ✓✓，
**归计划调整管** ✓✓），**合成一步就丢掉了这条区分** ✗✗ ✓✓。

**诊断的证据只引用题目** ✓✓——**题面不在请求里** ✓✓：
**题目是生成一次就固定的东西** ✓✓（ADR-0021 ✓✓），
**客户端提交题面等于允许任意题进入系统** ✗✗ ✓✓。

**响应带 ``revision``** ✓✓——**乐观锁的版本号要露给客户端** ✓✓，
**不然下次写就是静默覆盖** ✗✗ ✓✓。

详见 [ADR-0060](../architecture/decisions/0060-api-design.md)。

## 4.34 异步任务(Day 58 · ADR-0061)

**任务住在 `core/tasks/`** ✓✓--**它不是学习领域的事** ✗✗,**它只是承载学习领
域的活** ✓✓。**它也不是 `core.agent.planning` 里的那个「task」** ✗✗--**那个
是模型拆出来的待办,活在一次 run 里面** ✓✓ ✓✓。

### 4.34.1 事件是唯一权威

**任务记录里只有事件历史,没有「当前状态」字段** ✓✓--**状态是折叠出来的** ✓✓
(ADR-0026 ✓✓)✓✓。**读的时候重跑不变量** ✓✓--**事件链非法就在解码时被拒**
✓✓ ✓✓。

**七个状态** ✓✓:**``queued`` / ``running`` / ``waiting_confirmation`` /
``succeeded`` / ``failed`` / ``cancelled`` / ``rejected``** ✓✓。

**「等人确认」与「人说不」是两个状态** ✓✓--**「没答」与「明确拒绝」不是一回事**
✓✓(ADR-0009 ✓✓)✓✓。

**事件序号从 1 连续** ✓✓--**它是 SSE 的游标** ✓✓ ✓✓。

### 4.34.2 迁移表

**非法迁移在发生前被拒** ✓✓--**不能等到跑起来才崩** ✓✓。

| 从 | 可以去 |
| --- | ------ |
| ``queued`` | ``started``、``cancelled`` |
| ``running`` | ``progress``、``waiting_confirmation``、``succeeded``、``failed``、``cancelled`` |
| ``waiting_confirmation`` | ``confirmed``、``rejected``、``cancelled``、``waiting_confirmation`` |
| 终态 | **哪儿也不去** ✓✓ |

**``waiting_confirmation → waiting_confirmation``** ✓✓--**提案变了要重新问**
✓✓ ✓✓。

### 4.34.3 两段式处理器

```
prepare  --算清楚要做什么-->  要等人确认?  --> 等
                                              |
                                          人点头
                                              v
complete --把事做完--> succeeded
```

**分两段才能扛住进程重启** ✓✓--**等确认可能要等几天** ✓✓。

**确认要有对象** ✓✓--**它带指纹** ✓✓--**提案变了指纹就变** ✓✓,
**漂移了就重新问** ✓✓--**拿旧的确认去批准新的提案是不行的** ✗✗ ✓✓。

### 4.34.4 API

| 端点 | 做什么 |
| ---- | ------ |
| ``POST /api/v1/tasks`` | **提交任务** ✓✓--**202,不等它做完** ✓✓ |
| ``GET /api/v1/tasks/{task_id}`` | **读状态** ✓✓ |
| ``GET /api/v1/tasks/{task_id}/events`` | **订阅事件(SSE)** ✓✓ |
| ``POST /api/v1/tasks/{task_id}/cancel`` | **叫停** ✓✓ |
| ``POST /api/v1/tasks/{task_id}/confirmation`` | **回答确认** ✓✓--**「P4-3 学习者侧确认入口」** ✓✓ |

**SSE 自己收尾** ✓✓--**到终态,或者在等人确认,就收** ✓✓--**不挂着等一个可能
几小时后才来的人** ✗✗ ✓✓。

**断线重连靠 ``Last-Event-ID``** ✓✓--**事件 id 就是序号** ✓✓ ✓✓。

**「点头」与「说不」是两个值,不是布尔** ✓✓--**布尔分不出「还没答」与「明确拒
绝」** ✗✗ ✓✓。**拒绝必须给理由** ✓✓ ✓✓。

### 4.34.5 已知边界

- **后台任务活到进程退出** ✗✗--**``queued`` 与 ``running`` 的任务在进程重启后
  会卡住** ✗✗--**没有 worker 去捡** ✗✗。**「等人确认」的不受影响** ✓✓ ✓✓。
- **只有一种处理器** ✗✗--**诊断、计划生成还没接** ✗✗ ✓✓。
- **取消是「不再往下走」,不是「杀掉进程」** ✓✓ ✓✓。
- **没有认证、没有分页** ✗✗--**同 ADR-0060 的边界** ✗✗ ✓✓。

详见 [ADR-0061](../architecture/decisions/0061-async-task-api.md)。

## 4.35 界面(Day 59 · ADR-0062)

**界面住在 `src/agent_learning_coach/ui/`** ✓✓——**跟着包走** ✓✓，
**它不在 `core` 里** ✗✗——**`core` 是框架无关的确定性内核** ✓✓ ✓✓。

**界面是 API 的真客户端** ✓✓——**通过 HTTP 调接口** ✓✓，**不直接调应用层**
✗✗ ✓✓。

### 4.35.1 四个页面

| 页面 | 做什么 |
| ---- | ------ |
| `/ui/index.html` | **学习台** ✓✓——**一屏给出当前学习者与切换、当前目标与课程、闭环六段导轨、下一步、到期复习、刚发生了什么、知识点与薄弱点** ✓✓；**登记学习者、目标列表、新建目标、激活** ✓✓ |
| `/ui/diagnosis.html` | **诊断** ✓✓——**加题、作答、提交、看判定** ✓✓ |
| `/ui/plan.html` | **学习计划** ✓✓——**时间线、版本历史、调整与确认** ✓✓ |
| `/ui/progress.html` | **学习进度** ✓✓——**按知识点的状态与经过** ✓✓ |

**这四页之外还有会话页与看板页** ✓✓--**会话页管「学一个点」，看板页是另一屏读模型** ✓✓ ✓✓。

**三条取向** ✓✓：**先说下一步** ✓✓（**先说下一步在数据段里** ✓✓--**进度页与看板有，学习台首页有导轨** ✓✓--**诊断 / 计划 / 会话三页不再重复** ✓✓）、
**正面呈现** ✓✓（**进度是「走到哪儿了」，不是红绿表** ✓✓）、
**安静** ✓✓（**没有动效，没有对比与排行榜** ✓✓）✓✓。

### 4.35.2 界面逼出来的四个端点

**界面一用就露馅** ✗✗——**下面四个端点原本都不存在** ✗✗ ✓✓：

| 端点 | 为什么必须有 |
| ---- | ------------ |
| `GET /api/v1/learners/{id}/goals` | **不然界面只能一个一个猜目标 id** ✓✓ |
| `GET /api/v1/goals/{id}/diagnoses` | **诊断是活动，不止一份** ✓✓ |
| `GET /api/v1/goals/{id}/exercises` | **不然界面不知道有哪些题** ✓✓ |
| `GET /api/v1/progress?learner_id=&course_id=` | **不然进度页没数据** ✓✓ |

**外加一个写入缺口** ✓✓：**`POST /api/v1/goals/{id}/exercises`** ✓✓——
**题目生成要调模型** ✗✗，**而手写的题同样合法** ✓✓ ✓✓。

### 4.35.3 计划可视化

**时间线 + 依赖** ✓✓：**一天一行** ✓✓，**单元按估时在行里排开** ✓✓，
**每行写「这天排了 N 分钟，每日能装 M 分钟」** ✓✓，
**每个单元列出它的前置** ✓✓ ✓✓。

**装不装得下要看得见** ✓✓——**超载不是错误，是要人来定的事** ✓✓ ✓✓。

### 4.35.4 已知边界

- **没有登录** ✗✗——**学习者标识手填** ✓✓ ✓✓。
- **诊断题要手写** ✗✗——**生成那一档还没接** ✗✗ ✓✓。
- **界面的脚本不在 CI 的覆盖里** ✗✗——**CI 里没有浏览器** ✗✗；
  **CI 覆盖的是「界面依赖的接口契约」** ✓✓（`tests/test_ui.py` **把界面要走
  的那条流程完整走一遍** ✓✓）✓✓ ✓✓。
- **SSE 带名字的事件不会触发 `onmessage`** ✗✗——**界面必须按名字监听** ✓✓ ✓✓。

详见 [ADR-0062](../architecture/decisions/0062-learning-ui.md)。

## 4.36 学习交互(Day 60 · ADR-0063)

**会话、练习、提交、反馈这一整套早就有** ✓✓--**缺的是 API 层与界面** ✓✓。
**另外补了一段** ✓✓：**「提交 → 评估 → 证据 → 进度」这条链一直只在端到端测试
里** ✗✗--**今天放进了应用层** ✓✓ ✓✓。

### 4.36.1 「提交 → 评估 → 证据 → 进度」

**`PracticeWorkflow`** ✓✓--**只做编排** ✓✓：
**判定与评分怎么算是领域层的纯函数** ✓✓（`judge_answer` 与 `evaluate_rubric`
✓✓），**证据怎么落、进度怎么回写归 `AssessmentService`** ✓✓ ✓✓。

**两条评估路径** ✓✓--**按题型选** ✓✓：

| 题型 | 走哪条 | 产出 |
| ---- | ------ | ---- |
| **选择题** ✓✓ | `judge_answer` ✓✓ | **二元判定** ✓✓（对 / 错 / 判不了 ✓✓） |
| **文本题 + 有评分标准** ✓✓ | `evaluate_rubric` ✓✓ | **逐维度评估** ✓✓ |
| **文本题 + 没有评分标准** ✓✓ | `judge_answer` ✓✓ | **二元判定** ✓✓ |

**「判不了」是一等状态** ✓✓--**它既不是对也不是错** ✓✓，
**反馈的说法也不一样** ✓✓ ✓✓。

### 4.36.2 答案不外泄

**练习的响应体里没有正确选项,也没有参考答案** ✓✓--**把答案发给浏览器等于
把题抄在客户端** ✗✗ ✓✓。

**选项本身要给** ✓✓（**不给就没法作答** ✓✓），**「哪个是对的」不给** ✗✗ ✓✓。
**这一条有测试守着** ✓✓ ✓✓。

### 4.36.3 评分标准要看得见

**`GET /rubrics?exercise_id=`** ✓✓--**学习者看得见标准** ✓✓，
**不然判分就是黑箱** ✗✗ ✓✓。

**「用评分标准自己的话」** ✓✓--**反馈里的措辞来自 rubric** ✓✓，
**不是另编一套说法** ✓✓（ADR-0058 ✓✓）✓✓。

### 4.36.4 端点

| 端点 | 做什么 |
| ---- | ------ |
| `POST /api/v1/sessions` | **开一场会话** ✓✓--**围绕一个知识点** ✓✓ |
| `GET /api/v1/sessions/{id}` | **读会话与消息** ✓✓ |
| `GET /api/v1/sessions?learner_id=&course_id=` | **列会话** ✓✓ |
| `POST /api/v1/sessions/{id}/messages` | **问一句,答一句** ✓✓ |
| `GET /api/v1/exercises?point_id=` | **列练习** ✓✓--**不带答案** ✓✓ |
| `POST /api/v1/exercises` | **登记一道练习** ✓✓ |
| `POST /api/v1/submissions` | **提交作答,当场拿反馈** ✓✓ |
| `GET /api/v1/rubrics?exercise_id=` | **看评分标准** ✓✓ |

### 4.36.5 诊断题与练习不是一回事

| | 诊断题 | 练习 |
| - | ------ | ---- |
| 角色 | **值对象** ✓✓ | **实体** ✓✓ |
| 考点 | **可空** ✓✓（映射缺失要能表达 ✓✓） | **必填** ✓✓ |
| 判定 | **二元** ✓✓ | **rubric 分项** ✓✓ |
| 路径 | `/goals/{id}/exercises` ✓✓ | `/exercises` ✓✓ |
| 仓储 | `diagnostic_exercises` ✓✓ | `exercises` ✓✓ |

### 4.36.6 已知边界

- **教练的答复现在没有质量** ✗✗--**它由 mock 生成** ✗✗--**接真模型才有** ✗✗ ✓✓。
- **练习与评分标准要手写** ✗✗--**生成要调模型** ✗✗ ✓✓。
- **没有流式输出** ✗✗--**答复一次给全** ✗✗ ✓✓。
- **会话没有跨进程恢复** ✗✗--**它落库了** ✓✓，**「谁接着教」还没有机制** ✗✗ ✓✓。
- **界面的脚本不在 CI 的覆盖里** ✗✗--**CI 里没有浏览器** ✗✗ ✓✓。

详见 [ADR-0063](../architecture/decisions/0063-learning-interaction.md)。

## 4.37 学习看板(Day 61 · ADR-0064)

**看板不是「把五个页面并排放一起」** ✗✗--**它要回答的是「我现在该干什么」** ✓✓
（**研究里的第一条：多数看板只做了描述性分析** ✗✗）✓✓。

### 4.37.1 读模型放在应用层

**`DashboardService`** ✓✓--**把散在各处的事实凑成一屏** ✓✓：

| 段 | 是什么 | 从哪来 |
| -- | ------ | ------ |
| **进度** ✓✓ | **事实** ✓✓ | **进度仓储** ✓✓ |
| **掌握度** ✓✓ | **现算的** ✓✓ | **由证据算出** ✓✓（ADR-0026 ✓✓） |
| **薄弱点** ✓✓ | **规则的结果** ✓✓ | **领域层的规则** ✓✓ |
| **计划与变更** ✓✓ | **事实** ✓✓ | **版本仓储** ✓✓ |

**它不落库** ✓✓--**每次都按最新的事实重算** ✓✓ ✓✓。

### 4.37.2 一个端点

**`GET /api/v1/dashboard?learner_id=&course_id=&goal_id=`** ✓✓。

**目标可以不** ✓✓--**不给就只看课程级的部分** ✓✓，**计划段就没有** ✓✓--
**看板不替学习者选目标** ✗✗ ✓✓。

### 4.37.3 「接下来做什么」只有四种

| kind | 什么时候 | 说什么 |
| ---- | -------- | ------ |
| **`unit`** ✓✓ | **有计划** ✓✓ | **第一个没学会的单元** ✓✓ |
| **`weakness`** ✓✓ | **没计划但有薄弱点** ✓✓ | **根因优先的第一个** ✓✓ |
| **`done`** ✓✓ | **都学完了** ✓✓ | **「可以定下一个目标了」** ✓✓ |
| **`empty`** ✓✓ | **什么都没有** ✓✓ | **「先做一次诊断」** ✓✓ |

**「都学完了」和「还没有可说的」是两回事** ✗✗--**拿空计划冒充「都学会了」是
撒谎** ✗✗ ✓✓。

**「下一个该学哪个」要现算** ✓✓--**计划是快照,进度会往前走** ✓✓
（`next_unit(plan, learned=...)` ✓✓）✓✓。

### 4.37.4 「不知道」显示成「不知道」

**没有证据就没有掌握度** ✓✓--**界面上写「还没有练习证据」** ✓✓，**不写 0** ✗✗
（ADR-0023 ✓✓）✓✓。

**没有证据的点不算薄弱** ✓✓--**「不知道」不是「弱」** ✓✓ ✓✓。

### 4.37.5 用名字,不用标识

**`Weakness.explain(titles)`** ✓✓--**给了映射就用名字** ✓✓，**不给就用标识** ✗✗
（**别编一个** ✗✗）✓✓。

**解释里的 `**` 强调标记去掉了** ✓✓--**那是文档的写法** ✗✗，**界面是原样显示的**
✗✗ ✓✓。

### 4.37.6 顺手补上的两个缺口

1. **练习答对了,进度不动** ✗✗--**rubric 路径回写,二元判定路径不回写** ✗✗
   （**同一条规则两个实现** ✗✗）✓✓。**今天补上** ✓✓--**`assess` / `verify`**
   ✓✓，**与 rubric 路径完全一样** ✓✓ ✓✓。
2. **界面的脚本没人验** ✗✗--**看板页少了一个括号** ✗✗，**页面发得出来、测试全绿
   ** ✗✗，**但按钮点不动** ✗✗ ✓✓。**今天补上** ✓✓--**`node --check` 验每个页面
   的脚本** ✓✓（**没有 node 就跳过** ✓✓）✓✓。

### 4.37.7 已知边界

- **计划单元的理由里还是标识** ✗✗--**「它是 k2 的前置」** ✗✗--**改它要把标题一路
  穿过去** ✗✗ ✓✓。
- **诊断的证据不进掌握度估计** ✗✗--**「已学会」但「还没有练习证据」** ✗✗ ✓✓。
- **看板不预测** ✗✗--**「以后会怎样」没有证据** ✗✗（ADR-0023 ✓✓）✓✓。
- **看板没有时间维度** ✗✗--**「这一周练了多少」要另一套聚合** ✗✗ ✓✓。
- **界面仍然不在 CI 的视觉覆盖里** ✗✗--**CI 里没有浏览器** ✗✗ ✓✓。

详见 [ADR-0064](../architecture/decisions/0064-dashboard.md)。

## 4.38 Agent 评估(Day 62 · ADR-0065)

**这一节讲的是「Agent 跑得对不对」** ✓✓--**它不产生任何领域对象** ✓✓
（**评估集不落库** ✓✓--**每次跑都现算** ✓✓）✓✓。

**三层断言** ✓✓：

| 层 | 断什么 | 例子 |
| -- | ------ | ---- |
| **结果层** ✓✓ | **最后怎么样了** ✓✓ | **停止原因是 `max_steps` 不是 `completed`** ✓✓ |
| **轨迹层** ✓✓ | **怎么走到那里的** ✓✓ | **查检索用了什么关键字** ✓✓、**走了几步** ✓✓、**token 与成本** ✓✓ |
| **环境层** ✓✓ | **世界最后长什么样** ✓✓ | **模型说「记住了」——世界里到底有没有** ✓✓ |

**「订好了」不等于「订好了」** ✓✓--**结果与轨迹是两回事** ✓✓ ✓✓。

### 4.38.1 数据集按套件分组

**`evals/agent.json`** ✓✓--**五个套件** ✓✓：`runtime` ✓✓、`tool-calling` ✓✓、
`rag` ✓✓、`budget` ✓✓、`memory` ✓✓。

**不同套件跑在不同的工具集上** ✓✓--**检索的用例要真的去查语料** ✓✓
（**哈希嵌入 + 内存向量库** ✓✓--**离线且确定** ✓✓）✓✓。

### 4.38.2 轨迹可断言

**`ToolSpan` 带参数** ✓✓--**「调用了哪个工具」不够** ✓✓--**查错了关键字也是错**
✗✗ ✓✓。

**`expected_tool_calls`** ✓✓--**名字 + 参数 + 状态** ✓✓--**参数按「实际包含期望」
比** ✓✓ ✓✓。

### 4.38.3 环境可验证

**`EvalWorld`** ✓✓--**工具写进去的东西** ✓✓；**`expected_outcome`** ✓✓--**期望世界
最后长什么样** ✓✓；**每条用例前清场** ✓✓ ✓✓。

### 4.38.4 今天只有回归套件

**回归套件** ✓✓--**「它还能不能做到」** ✓✓--**17 条 / 全绿** ✓✓；
**能力套件** ✓✓--**「它能不能更强」** ✗✗--**要另设一道门** ✗✗（台账 P5-6 ✓✓）
✓✓ ✓✓。

详见 [ADR-0065](../architecture/decisions/0065-agent-evaluation.md) 与
[`evaluation.md`](./evaluation.md)。

## 4.39 学习效果指标(Day 63 · ADR-0066)

**这一节给的是「口径」** ✓✓--**不是效果证据** ✗✗ ✓✓。

**四个指标** ✓✓--**全是纯函数** ✓✓，**给定事实算出数** ✓✓，**不读时钟、不存**
✓✓（ADR-0026 ✓✓）✓✓：

| 函数 | 算什么 |
| ---- | ------ |
| `plan_completion(plan, progress)` ✓✓ | **完成率与阻塞率** ✓✓ |
| `revision_outcome(versions, progress)` ✓✓ | **重规划回退** ✓✓ |
| `estimation_error(plan, sessions)` ✓✓ | **估时误差** ✓✓ |

### 4.39.1 「移除」不算回退

**移除了一个点** ✗✗--**分两种** ✓✓：**已经学会了** ✓✓--**范围缩小是正常的** ✓✓
（ADR-0024 ✓✓）；**还没学会** ✗✗--**内容丢了** ✗✗--**那才是回退** ✗✗ ✓✓。

**还有一种与进度无关** ✗✗--**依赖被破坏** ✗✗：**某个点排到了它的前置前面** ✗✗
（**Day 56 修掉的第二个问题** ✓✓）✓✓--**只看版本就能算** ✓✓ ✓✓。

### 4.39.2 优先级不是效果指标

**优先级是依赖顺序** ✓✓（ADR-0016 ✓✓）--**规则对不对靠测试** ✓✓，
**效果好不好靠学习者** ✗✗ ✓✓ ✓✓。

### 4.39.3 一致性不等于正确性

**AACL-IJCNLP 2026 的判官可靠性审计** ✓✓：**「最一致的判官只是反复给出错误的
判词，与真值只对上 51%」** ✗✗ ✓✓--**所以本项目追的不是「让判官稳定」** ✗✗，
**是「让判词可核对」** ✓✓（**依据必须逐字来自作答** ✓✓）✓✓ ✓✓。

详见 [ADR-0066](../architecture/decisions/0066-learning-evaluation.md) 与
[`learning-evaluation-report.md`](../product/learning-evaluation-report.md)。

## 4.40 API 认证(Day 67 · ADR-0070)

**凭证跟着学习者走** ✓✓--**它是关于这个人的事实** ✓✓--**不另立聚合** ✗✗
（**那会变成「同一个事实存两处」** ✗✗）✓✓ ✓✓。

**`Learner.credential_hash`** ✓✓--**存哈希不存明文** ✗✗ ✓✓。**明文只在签发的那
一次出现** ✗✗--**丢了就重新签发** ✗✗ ✓✓。

**令牌是 `aglc.<learner_id>.<secret>`** ✓✓--**id 不是秘密** ✗✗（**路径里本来就有**
✗✗），**但省掉一次全表扫** ✓✓ ✓✓。**哈希用 PBKDF2-HMAC-SHA256 + 每学习者一个盐**
✗✗ ✓✓。

**认证是应用层的事** ✓✓--**「这把钥匙是谁的」是判断** ✗✗--**判断归应用层** ✓✓
（ADR-0015 ✓✓）✓✓；**API 层只做「Authorization 头 → 调用方」** ✓✓ ✓✓。

**不一致就是 401，不给 403** ✓✓--**分开就成了枚举口** ✗✗ ✓✓。

### 4.40.1 保护了哪些

**学习者标识直接出现在请求里的** ✓✓（8 个端点 ✓✓）与**目标作用域的** ✓✓
（**从目标与会话解析出学习者** ✓✓，11 个端点 ✓✓）✓✓--**路径感知的依赖** ✓✓，
**路由只管声明用它** ✓✓ ✓✓。

**没凭证的时候连「目标存不存在」都不说** ✓✓--**先认证，再看资源** ✓✓ ✓✓。

详见 [ADR-0070](../architecture/decisions/0070-api-authentication.md)。

---

## 4.41 SQL 适配器(Day 68 · ADR-0071)

**同一套仓储契约,两种实现** ✓✓--**内存与 PostgreSQL 跑同一批断言** ✓✓ ✓✓。

**驱动是 psycopg 3** ✓✓--**异步** ✓✓--**跟应用的事件循环是同一套** ✓✓--**连接
池不用跨线程** ✓✓ ✓✓。**它只在存储层惰性导入** ✗✗--**领域层与应用层连
``import psycopg`` 都没有** ✓✓ ✓✓。

### 4.41.1 契约测试是「答案必须一样」的证据

**`tests/test_storage_contract.py`** ✓✓--**39 条** ✓✓--**每个用例跑两遍** ✓✓--
**内存一遍,真实 PostgreSQL 18 一遍** ✓✓ ✓✓。

**没有数据库时整体跳过** ✗✗--**默认的测试套件不依赖数据库** ✓✓--**离线、确定、
快** ✓✓ ✓✓。

**不用 SQLite 代替** ✗✗--**它的类型系统、约束与并发语义都跟 PostgreSQL 不一样**
✗✗--**用它验过的 SQL 不能信** ✗✗ ✓✓。

### 4.41.2 乐观锁只有一个规则

**版本号 0 表示还没存过** ✓✓--**两个实现共用** ✓✓ ✓✓。

**SQL 那边用 `SELECT ... FOR UPDATE`** ✓✓--**没有它,两个并发写会都读到同一个版
本号** ✗✗ ✓✓。

**并发建同一条记录时,唯一约束是裁判** ✗✗--**SQL 那边把唯一约束冲突翻译成
`ConflictError`** ✓✓--**内存实现没有这个竞态,SQL 有** ✗✗--**两个实现对同一个
情况给出同一个答案** ✓✓ ✓✓。

### 4.41.3 负载带 schema_version,解码重跑领域层不变量

**不认识的版本明确拒绝** ✓✓--**不当成最新版本读** ✗✗ ✓✓。

**解码时重跑领域层的不变量** ✓✓--**只守写的一端,数据库就是可以绕过守门人的入
口** ✗✗--**读时再构造一次领域对象,非法数据出不来领域层** ✗✗ ✓✓ ✓✓。

**存储粒度** ✓✓--**聚合内部用 JSONB,聚合之间用列** ✓✓--**外键与索引用列** ✓✓
--**CHECK 约束把列与负载绑死** ✓✓ ✓✓。

**PostgreSQL 的坑** ✓✓--**CHECK 约束在表达式为 NULL 时放行** ✗✗--**所有
payload 检查必须用 COALESCE** ✗✗ ✓✓。

### 4.41.4 连接池跟着应用的生命周期走

**`create_app_with_postgres(dsn)`** ✓✓--**应用开时开池,应用关时关池** ✓✓ ✓✓。

**池绑在事件循环上** ✗✗--**换个循环用它会超时** ✗✗ ✓✓。

**API 层只做「HTTP ↔ 应用层」的翻译** ✓✓--**仓储盒子是 API 层的形状** ✓✓--
**存储层不该知道 API 怎么装配** ✓✓ ✓✓。

**「数据活过进程重启」是单独验的** ✓✓--**起一个应用写进去,再起一个应用读回来**
✓✓--**两个应用之间没有共享内存** ✓✓ ✓✓。

详见 [ADR-0071](../architecture/decisions/0071-sql-adapter.md)。

---

## 4.42 复习记录(Day 68 · ADR-0072)

**「哪些点该复习了」这个问题,以前答不出来** ✗✗--**间隔是从复习历史算出来的**
✓✓--**历史没了,间隔就没了依据** ✗✗--**复习退化成「到点就复习」** ✗✗ ✓✓。

**`ReviewRecord`** ✓✓--**一次复习的事实** ✓✓--**什么时候复习的、这次记住了没**
✓✓ ✓✓。

**`ReviewHistory`** ✓✓--**这些事实的集合** ✓✓--**身份是 `(learner_id, course_id)`
这一对** ✓✓--**和进度一个形状** ✓✓（ADR-0018 ✓✓）✓✓。

**「间隔」不在历史里** ✓✓--**间隔是算出来的** ✓✓（ADR-0015 ✓✓）✓✓。

**重试不造新事实** ✓✓--**同一个点、同一时刻的复习只记一条** ✓✓--**``append``
自己判** ✓✓ ✓✓。

### 4.42.1 服务在应用层

**领域层仍是纯函数** ✓✓--**``review_interval`` 与 ``due_reviews`` 一个都没变**
✓✓ ✓✓。

**`ReviewService`** ✓✓--**两个方法** ✓✓：

| 方法 | 做什么 |
| ---- | ------ |
| ``record`` | 记一次复习并落库 ✓✓ |
| ``due`` | 从进度与历史算出该复习哪些点 ✓✓ |

**候选是「当前已学会」的点** ✓✓--**复习没通过退回「学习中」,它不再是候选** ✓✓
✓✓。

**「这次算不算通过」是调用方的判定** ✓✓--**服务只记事实** ✓✓ ✓✓。

**「现在」由调用方传入** ✓✓--**领域层与应用层都不读时钟** ✓✓（ADR-0053 ✓✓）✓✓。

**两个端点** ✓✓--**`POST /api/v1/reviews` 与 `GET /api/v1/reviews/due`** ✓✓--
**都要凭证** ✓✓--**凭证与请求里的学习者不一致是 401,不给 403** ✓✓ ✓✓。

详见 [ADR-0072](../architecture/decisions/0072-review-history-persistence.md)。

---

## 4.43 到期复习接进自适应(Day 69 · ADR-0073)

**触发要问出来,不是塞进来** ✓✓--**`AdaptationService` 不再接受「到期的复习」这个
参数** ✓✓--**它自己去问** ✓✓ ✓✓。

### 4.43.1 窄端口

**`DueReviewSource`** ✓✓--**在应用层** ✓✓--**形状是 ``due(learner_id, course_id,
*, now)``** ✓✓。

**为什么是端口** ✓✓--**「今天该复习哪些点」是一个问题** ✓✓，**问它的不止一家**
✓✓--**自适应是一家** ✓✓，**看板是一家** ✓✓ ✓✓。

**`ReviewService` 满足这个协议** ✓✓--**它就是按这个形状写的** ✓✓ ✓✓。

**跟 `MasteryEstimateSource` 同一个路子** ✓✓ ✓✓。

### 4.43.2 问谁、什么时候问

**问的是「目标的学习者在目标的那门课」** ✓✓--**复习是「这个人在这门课上」的事**
✓✓--**不按目标问就是问错了人** ✗✗ ✓✓。

**「现在」由调用方给** ✓✓--**领域层与应用层都不读时钟** ✓✓（ADR-0053 ✓✓）✓✓。
**`preview()` 因此多了 `at`** ✓✓ ✓✓。

### 4.43.3 「没调整」也要说清为什么

**领域层那句提前返回跳过了触发的计算** ✗✗--**改成先算触发,再判断要不要调整**
✓✓ ✓✓。

**有到期的复习也是一个事实** ✓✓--**它要报出来** ✓✓--**「计划内容没变」不等于
「什么事实都没有」** ✗✗ ✓✓。

**计划内容确实没变** ✓✓--**复习任务还没排进计划** ✗✗--**那是 P4-2** ✗✗--
**只报,不排** ✓✓ ✓✓。

### 4.43.4 「不需要确认」不等于「不需要做」

**任务流今天在「不需要确认」时直接说完成** ✗✗--**调整被悄悄丢掉了** ✗✗ ✓✓。

**`prepare` 说「要不要等人」，`complete` 做** ✓✓--**不用人点头时 `complete` 照样把
事做完** ✓✓--**副作用只在「做」那一段** ✓✓ ✓✓。

**不用人点头时 `confirmed` 给 `False`** ✓✓--**万一现在又需要确认了就不写** ✓✓--
**宁可少写，不可乱写** ✓✓ ✓✓。

### 4.43.5 「没有进度」是答案,不是错误

**`ReviewService.due()` 读不到进度时返回空** ✓✓--**没学会就没有可复习的** ✓✓。

**抛错会让「问一句到期没有」变成「炸掉」** ✗✗--**自适应会问这个问题** ✓✓--
**它问的时候学习者可能还没开始学** ✓✓ ✓✓。

详见 [ADR-0073](../architecture/decisions/0073-due-reviews-into-adaptation.md)。

## 4.44 看板接上到期复习(Day 70 · ADR-0074)

**看板问的是同一个问题** ✓✓--**`DashboardService` 持有 `DueReviewSource`** ✓✓--
**跟自适应问的是同一个端口** ✓✓ ✓✓。

### 4.44.1 时刻由调用方给

**`view(now=…)`** ✓✓--**`now` 不给就不问** ✓✓--**那一段是「不知道」,不是
「没有到期」** ✓✓。

**怎么区分** ✓✓--**响应里两个字段** ✓✓:

| 字段 | 含义 |
| ---- | ---- |
| `due_reviews` | 到期该复习的点 ✓✓--**按到期时刻排** ✓✓ ✓✓ |
| `reviews_at` | **算它们的时刻** ✓✓--**为空 = 没问过** ✓✓ ✓✓ |

**`reviews_at` 为空而列表空 = 不知道** ✗✗--**`reviews_at` 有值而列表空 = 真的
没有到期** ✓✓ ✓✓。

**为什么不给就降级而不是报错** ✓✓--**看板是多段的一屏** ✓✓--**一段答不了不
等于整屏作废** ✓✓ ✓✓。

### 4.44.2 看板不替计划重排

**到期复习出现了,「下一步」仍然是计划里第一个没学会的单元** ✓✓。

**复习排在计划前面要先回答「复习单元占不占每日投入」** ✗✗--**那是 P4-2**
✗✗--**看板不发明这条规则** ✗✗--**而且计划与看板给出两个不同顺序就是同一个
事实放两处** ✗✗（ADR-0015 ✓✓）✓✓ ✓✓。

### 4.44.3 `/reviews/due` 的 `now` 变成必填

**同一个问题不能有两个答案** ✗✗--**看板说「没给时刻 = 不知道」,那个端点原来
默认 0 = 「什么都不到期」** ✗✗ ✓✓。

**两个端点的差别是有的** ✓✓--**看板是多段的一屏** ✓✓--**一段答不了就降级那一
段** ✓✓；**`/reviews/due` 整个请求就是那个问题** ✓✓--**答不了就该拒绝** ✓✓--
**422** ✓✓ ✓✓。

详见 [ADR-0074](../architecture/decisions/0074-dashboard-due-reviews.md)。

## 4.45 界面带上凭证(Day 70 · ADR-0075)

**密钥在登记那一刻收下,之后一直带着** ✓✓--**存在 `localStorage`** ✓✓--**请求
头在 `ui/assets/app.js` 的 `api()` 里加** ✓✓--**一处** ✓✓--**六个页面都走它**
✓✓ ✓✓。

**401 要说清楚下一步怎么办** ✓✓--**错误后面跟一句「这个浏览器没有那个学习者
的密钥,请到「学习台」页登记一次」** ✓✓ ✓✓。

**不新增重签发端点** ✗✗--**「拿学习者标识换钥匙」的端点等于任何人都能顶替那个
学习者** ✗✗--**标识不是凭证** ✗✗ ✓✓。

**所以这个浏览器只能操作它自己登记过的学习者** ✓✓--**换一个人就得重新登记**
✓✓--**这是「密钥只给一次」的直接后果** ✓✓ ✓✓。

**回归有测试了** ✓✓--**真的跑一遍 `api()`** ✓✓--**看它有没有带上那个头** ✓✓--
**不是测源码里有没有那个词** ✗✗ ✓✓。

详见 [ADR-0075](../architecture/decisions/0075-ui-credentials.md)。

## 4.46 界面进 CI(Day 71 · ADR-0076)

**用真浏览器点** ✓✓--**Playwright + 无头 Chromium** ✓✓--**真的 HTTP** ✓✓--**真的
点** ✓✓--**真的看渲染出来的文字** ✓✓ ✓✓。

### 4.46.1 浏览器是单独的依赖组

**`browser` 组** ✓✓--**默认的 `dev` 组不背这个依赖** ✗✗--**要跑界面测试的人才
装它** ✓✓--**跟 `notebook` 组一个道理** ✓✓ ✓✓。

**浏览器本体不在依赖里** ✗✗--**它要单独下** ✓✓--**CI 那一步是 ``playwright
install --with-deps chromium``** ✓✓ ✓✓。

### 4.46.2 CI 里缺浏览器就红,不能跳

| 场景 | 行为 |
| ---- | ---- |
| **本地没装浏览器组** ✓✓ | **跳过** ✓✓--**不挡住没装的人** ✓✓ ✓✓ |
| **CI（``AGLC_REQUIRE_BROWSER=1``）** ✓✓ | **失败** ✗✗--**跳过等于 CI 里又没有界面覆盖** ✗✗ ✓✓ |

### 4.46.3 **失败的请求算失败**

**页面自己抛的** ✓✓（``pageerror`` ✓✓）**与请求失败的** ✓✓（``4xx`` / ``5xx``
✓✓）--**401 也在里面** ✗✗ ✓✓。

**只看 JS 报错会漏掉 Day 70 那个洞** ✗✗--**401 是「成功的响应」** ✗✗--**页面
只是把它显示成一条错误** ✗✗--**脚本没报错** ✗✗ ✓✓。

### 4.46.4 测试的是**用户走的那条路**

**登记学习者是在浏览器里点的** ✓✓--**不是直接调 API 塞一个学习者进去** ✗✗--
**凭证是登记那一刻给的** ✓✓--**界面得自己接住它并带上** ✓✓--**这条链路断了，
测试就红** ✓✓ ✓✓。

详见 [ADR-0076](../architecture/decisions/0076-ui-in-ci.md)。

## 4.47 登录界面与对话的访问控制(Day 73 · ADR-0077)

**登录 = 粘贴那把密钥** ✓✓--**没有用户名与密码** ✗✗--**令牌是自包含的** ✗✗
（ADR-0070 ✓✓）✓✓。

### 4.47.1 `GET /learners/me`

**凭证对应哪个学习者，由服务端说** ✓✓--**界面不问令牌的格式** ✗✗ ✓✓。

| 情形 | 结果 |
| ---- | ---- |
| **没有凭证** ✗✗ | **401** ✗✗ ✓✓ |
| **钥匙不对** ✗✗ | **401** ✗✗--**不告诉你它是谁** ✗✗ ✓✓ |
| **钥匙对** ✓✓ | **200 与那个学习者** ✓✓ ✓✓ |

**它必须声明在 `/learners/{learner_id}` 前面** ✗✗--**否则「me」会被当成一个
学习者标识** ✗✗--**FastAPI 按声明顺序匹配** ✗✗ ✓✓。

### 4.47.2 **先问再存**

**登录时先拿手里那把去问「我是谁」** ✓✓--**问成了才存** ✓✓。

**先存再问的话** ✗✗--**一把错的密钥就把原来那个学习者顶掉了** ✗✗--**而学习者
不知道自己被顶掉了** ✗✗--**界面上还显示着「当前学习者：某某」** ✗✗ ✓✓。

**所以 `api()` 多了一个 `key` 选项** ✓✓--**这一次要用哪把钥匙，由这一次自己说**
✓✓ ✓✓。

### 4.47.3 登出

**服务端不认「登出」** ✗✗--**令牌是自包含的** ✗✗--**撤销要靠重签发** ✗✗
（ADR-0070 ✓✓）✓✓。

**但界面得能走人** ✓✓--**把这把密钥从这台机器上抹掉** ✓✓ ✓✓。

### 4.47.4 完整对话的访问控制(S-2)

**会话接口给的就是整段对话** ✗✗--**它没有脱敏** ✗✗--**靠的是「只有主人能
读」** ✗✗--**有测试守着** ✓✓--**别人的凭证读别人的会话是 401** ✗✗--**404 与
401 一样** ✗✗ ✓✓。

**Agent 轨迹今天没有 HTTP 端点** ✗✗--**那条暴露面还不存在** ✗✗--**将来要有
的话必须按学习者限制** ✗✗ ✓✓。

详见 [ADR-0077](../architecture/decisions/0077-login-and-conversation-access.md)。

## 4.48 练习的生成入口(Day 75 · ADR-0079)

**P5-7：机制有、端点无** ✗✗--**生成器早就有了** ✓✓--**但没人调它** ✗✗ ✓✓。

### 4.48.1 `POST /exercises/generate`

**它调用 `PracticeService.generate`** ✓✓--**不重新实现出题** ✗✗ ✓✓。

| 情形 | 结果 |
| ---- | ---- |
| **新建的题** ✓✓ | **201** ✓✓ ✓✓ |
| **同内容已经有了** ✓✓--**标识由内容推导** ✓✓ | **200** ✓✓--**拿回同一条** ✓✓ ✓✓ |
| **课程里没有那个知识点** ✗✗ | **404** ✗✗ ✓✓ |
| **模型没能产出合格的题** ✗✗ | **422** ✗✗--**质量闸拦下的** ✗✗ ✓✓ |

**考点从课程里取** ✓✓--**标题与摘要是课程侧的事实** ✓✓--**模型只写理由** ✓✓
✓✓。

### 4.48.2 题型与难度由调用方给

**模型不替它选** ✓✓--**「什么题」是产品决定** ✓✓--**「这道题怎么写」才是模型
的事** ✓✓ ✓✓。

**难度必须与题目一致** ✓✓--**不一致会被质量闸拦下** ✓✓--**端点不绕过它** ✓✓ ✓✓。

### 4.48.3 mock 也要会出题

**演示不能有一条永远是坏的路** ✗✗--**所以 mock 也会答出题请求** ✓✓。

**它读请求里写明的事实** ✓✓--**难度、题型、考点数** ✓✓--**读不懂就报错** ✗✗
--**格式变了要让演示立刻坏掉** ✗✗ ✓✓。

### 4.48.4 界面上的入口在会话页

**会话页本来就是「做一道练习」的地方** ✓✓--**加一个「出一道练习」就在那儿**
✓✓--**生成完就刷新列表** ✓✓ ✓✓。

详见 [ADR-0079](../architecture/decisions/0079-exercise-generation-entry.md)。

## 4.49 看板上的复习要能直接开始(Day 77 · ADR-0081)

**看板说了「现在该做什么」** ✓✓--**却没说「怎么开始做」** ✗✗ ✗✗。

### 4.49.1 每一条到期复习都是链接

**指向会话页** ✓✓--**参数带上学习者、课程与知识点** ✓✓--**到了那一页，三个框
都是填好的** ✓✓ ✓✓。

**链接不是按钮** ✓✓--**它跳到另一个页面** ✓✓--**按钮假装是动作，链接才是跳转**
✓✓ ✓✓。

### 4.49.2 会话页从地址读参数

**`?learner=&course=&point=`** ✓✓--**跟诊断页与计划页读 `?goal=` 是一个路子**
✓✓--**页面之间传上下文不要靠人抄** ✓✓ ✓✓。

**学习者那一栏兜底用本地记住的那个** ✓✓--**不给参数时不用重新填** ✓✓ ✓✓。

### 4.49.3 不自动开始会话

**点了链接只是把页面打开** ✓✓--**会话是有副作用的** ✗✗--**它建记录、它让教练
答一句** ✗✗--**自动开始就是替学习者做了决定** ✗✗--**学习者自己点「开始会话」**
✓✓ ✓✓。

### 4.49.4 不再把目标标识当知识点标识

**那个字段是知识点** ✗✗--**目标标识跟它不是一个东西** ✗✗--**填错了比空着更糟**
✗✗--**空着** ✓✓ ✓✓。

详见 [ADR-0081](../architecture/decisions/0081-review-link-and-params.md)。

## 4.50 复习任务排进计划(Day 79 · ADR-0083)

**P4-2 消了** ✓✓--**到期该复习的点进计划了** ✓✓--**排在最前面** ✓✓--**到期的事
先做** ✓✓ ✓✓。

### 4.50.1 单元有两种：学与复习

**`LearningUnit.kind`** ✗✗--**`learn`（默认）与 `review`** ✗✗ ✓✓--**别的种类构
造期就拒** ✗✗ ✗✗ ✓✓。

**它决定三件事** ✗✗ ✗✗：

| 它决定 | 为什么 |
| ------ | ------ |
| **排期占不占每日投入** ✓✓ | **复习也要时间** ✓✓ |
| **算不算「下一个该做的」** ✓✓ | **复习的点早就学会了** ✗✗ ✗✗ |
| **范围规则管不管它** ✓✓ | **复习的点按定义在范围外** ✗✗ ✗✗ |

**理由里写「复习」不够** ✗✗ ✗✗--**理由是解释不是排程** ✗✗ ✗✗（ADR-0025 §5
✓✓）--**差异不比理由** ✗✗ ✗✗ ✓✓。

### 4.50.2 范围规则有明确的例外

**「计划范围 = 目标要求的点 ∪ 前置闭包 − 已学会」** ✗✗ ✗✗（ADR-0024 §3 ✓✓）--
**它管的是「要学什么」** ✗✗ ✗✗ ✓✓。

**复习单元不在这条规则里** ✗✗ ✗✗--**它的来源不是目标，是复习历史** ✗✗ ✗✗ ✓✓
--**但它不扩大目标范围** ✗✗ ✗✗ ✓✓。

### 4.50.3 复习单元没有依赖

**它不等任何东西** ✗✗ ✗✗--**它的前置早就学会了** ✗✗ ✗✗ ✓✓--**「复习 k2 要先复
习 k1」是说不通的** ✗✗ ✗✗ ✗✗ ✓✓--**顺序由到期时刻决定** ✗✗ ✗✗ ✓✓。

### 4.50.4 依据记全输入

**`PlanBasis`** ✗✗ ✗✗--**到期复习的点、时间窗口、每日投入** ✗✗ ✗✗--**漏记一个就
是「计划不可复现」** ✗✗ ✗✗ ✓✓（**P4-9 一并消** ✓✓）✓✓。

### 4.50.5 差异要比出种类

**同一个知识点从「学」变成「复习」，是内容变了** ✗✗ ✗✗--**不比它，差异就会说「没
变」** ✗✗ ✗✗ ✗✗ ✓✓。

详见 [ADR-0083](../architecture/decisions/0083-review-in-plan.md)。

## 4.51 部署真的用上数据库(Day 80 · ADR-0084)

**部署的数据活过容器重启** ✓✓--**以前跑的是内存仓储** ✗✗ ✗✗--**容器一停数据就没
了** ✗✗ ✗✗ ✓✓。

### 4.51.1 部署按环境变量走

**`AGLC_DATABASE_DSN`** ✗✗ ✗╗--**给了就用 PostgreSQL** ✓✓--**不给就用内存仓储** ✓✓ ✓✓。

**它不猜** ✗✗ ✗╗--**两条路都在明处** ✓✓--**连接串是秘密，不该在命令行里** ✗✗ ✗╗ ✓✓ ✓✓。

```python
from agent_learning_coach.api.app import create_app_from_env

app = create_app_from_env()  # **看环境变量决定仓储** ✓✓
```

### 4.51.2 健康检查说得出数据在哪

**`GET /health`** ✗╗ ✗╗--**`{"status": "ok", "storage": "postgres", "ticket_secret":
"per-process", "ticket_rotation": "none"}`** ✗╗ ✗╗ ✓✓--**后两个字段是票据密钥与
轮换的状态** ✓✓（ADR-0096 ✓✓、ADR-0097 ✓✓）✓✓。

**「在内存里」和「在数据库里」不是同一个承诺** ✗╗ ✗╗ ✗╗ ✗╗--**运维该一眼看出来** ✗╗
✗╗ ✗╗ ✗╗ ✓✓ ✓✓。

### 4.51.3 一个脚本，CI 与本地跑同一件事

**`scripts/docker_check.sh`** ✗╗ ✗╗--**验四件事** ✓✓：**镜像起得来** ✓✓、**迁移跑过
了** ✓✓、**数据在数据库里** ✓✓、**数据活过重启** ✓✓ ✓✓。

**`make docker-check`** ✗╗ ✗╗--**本地能自己跑** ✓✓ ✓✓。

**CI 的 Docker (Linux) 作业调的就是它** ✗╗ ✗╗--**两处各写一遍就会有一处忘了改**
✗╗ ✗╗ ✗╗ ✗╗ ✓✓ ✓✓。

### 4.51.4 「数据活过重启」真的验

**登记一个人 → 重启容器 → 再读回来** ✗╗ ✗╗--**读不回来就是没持久化** ✗╗ ✗╗ ✗╗ ✗╗ ✓✓。

**这正是验收标准里「核心业务状态能够持久化」那句** ✗╗ ✗╗ ✗╗ ✗╗--**以前它在测试
里成立，在部署里没人验** ✗╗ ✗╗ ✗╗ ✗╗ ✓✓ ✓✓。

详见 [ADR-0084](../architecture/decisions/0084-docker-linux-validation.md)。

## 4.52 界面页面之间要带上下文(Day 81 · ADR-0085)

**页面之间传上下文不要靠人抄** ✓✓--**ADR-0081 定的规矩** ✓✓--**这一条补上了
剩下没做到的地方** ✓✓ ✓✓。

### 4.52.1 进度的身份是「（学习者, 课程）」这一对

**ADR-0018 定下的** ✓✓--**所以进度页就认这一对** ✓✓--**``?learner=`` 与
``?course=``** ✓✓ ✓✓。

**也认 ``?goal=``** ✓✓--**目标正好带着这一对** ✓✓（``GoalResponse`` 有
``learner_id`` 与 ``course_id`` ✓✓）--**计划页只有目标标识** ✓✓--**问目标一
次就够** ✓✓ ✓✓。

**参数齐了自动加载** ✓✓--**「点进去看到的是空的」就是死胡同** ✗✗ ✓✓。

### 4.52.2 链接带上页面已经知道的上下文

| 从哪来 | 带什么 | ✓✓ |
| ------ | ------ | -- |
| **「学习台」页的「看进度」** | **那一对** | ✓✓ |
| **会话页的上下文条** | **跟着地址参数走**（Day 84 起：会话页与计划页的手动「进度页」链接已删） | ✓✓ |

**导航栏的链接不带** ✓✓--**导航是「我要看谁的」** ✓✓--**内容里的链接是「接着
刚才的事」** ✗✗--**两者不是一回事** ✗✗ ✓✓。

### 4.52.3 资源地址带内容指纹

**``/ui/assets/app.js?v=8fb0310a9bd7``** ✓✓--**指纹按文件内容算** ✓✓--**内
容变了地址就变** ✓✓--**浏览器一定重新取** ✓✓ ✓✓。

**只发 ``Cache-Control`` 治不了** ✗✗--**URL 没变，浏览器压根不问服务器**
✗✗--**它手上那个旧条目照样能用** ✗✗ ✗✗。

### 4.52.4 页面不许被条件请求

**静态文件服务按磁盘上的文件算 ``ETag``** ✗✗--**命中就直接回 304** ✗✗--**而
改写发生在那之后** ✗✗--**浏览器继续用那份没有指纹的旧 HTML** ✗✗--**指纹白加
了** ✗✗ ✗✗。

**所以条件请求头在进服务之前就摘掉** ✓✓--**页面每次都拿全文** ✓✓ ✓✓。

**页面 ``no-store``** ✓✓--**资源 ``immutable`` 缓存一年** ✓✓--**地址里有指纹，
缓存得住** ✓✓ ✓✓。

详见 [ADR-0085](../architecture/decisions/0085-ui-context-and-assets.md)。

---

## 4.53 文档的入口层与分层主线(Day 82 · ADR-0086)

这一轮**没有新的领域规则**。补的是文档自己的入口层：`docs/README.md` 是 `docs/` 的唯一入口（路由表 + 目录地图 + 数字怎么现查 + 已知的坏味道）；架构文档按四层重写，每层写「装什么、不装什么、依赖谁」；技术总结里的数字当天重算，并给每一类数字配一条现查命令（命令集中在 `docs/README.md` §4）。

**§6「未覆盖」里九条已经被兑现的条目这次改掉了**——留着比不写更坏，它让读的人以为还没做。

详见 [ADR-0086](../architecture/decisions/0086-docs-index-and-layered-core.md)。

---

## 4.54 首页学习台(Day 83 · ADR-0087)

这一轮**没有新的领域规则**——**后端已经够用** ✓✓。改的是**「先看哪一屏」与「身份怎么带」** ✓✓（`docs/product/ui-plan.md` §3 的结论）✓✓。

### 4.54.1 导轨六段的状态怎么算

**六段各自的状态全部从 `DashboardResponse` 现算** ✓✓--**不新增端点、不新增字段** ✓✓ ✓✓。算法在 `ui/assets/app.js` 的 `railStates` ✓✓--**纯函数，模块顶层不碰 DOM** ✓✓（`tests/test_ui.py` 用 node 直接 `import` 那个文件）✓✓。

| 段 | done 的判据 | 依据 |
| --- | --- | --- |
| 诊断 | `plan.plan.diagnosis_id` 非空 **或** 有知识点不是「未开始」 | 诊断会把判定同步进进度（ADR-0027 ✓✓） |
| 计划 | `board.plan` 非空 | 有计划版本 ✓✓ |
| 学习 | 有计划，且 `next_step.kind != "unit"` **或** `next_step.unit_kind != "learn"` | 复习单元、薄弱点、学完了、什么都没有都算学完 ✓✓ |
| 练习 | 有知识点 `point.evidence` 非空 | 依据是练习留下的 ✓✓ |
| 评估 | 有知识点 `point.mastery` 非空 | **「不知道」不是 0** ✓✓（ADR-0023 ✓✓） |
| 调整 | `board.changes` 多于一个版本 | **首版不算调整** ✓✓ |

**`current` 是第一个没做完的段** ✓✓；六段都做完就没有 current ✓✓。

**这些状态是界面的读法，不是领域事实** ✗✗--**后端字段变了，六段的判定要跟着改** ✗✗ ✓✓。

### 4.54.2 `now` 必给，`reviews_at` 为空是「不知道」

**首页请求看板时必须给 `now`** ✓✓--**不给就没有到期复习那一段** ✗✗--**那一段说的是「不知道」，不是「没有到期」** ✓✓（ADR-0023 ✓✓）✓✓。**时刻由浏览器给** ✓✓--**跟其它 `at` 同一个来源** ✓✓ ✓✓。

**复习那段的两种空** ✓✓--**`reviews_at` 为空是「没问过」** ✗✗--**`reviews_at` 有值而列表空是「真的没有到期」** ✓✓--**界面必须分得清** ✓✓ ✓✓。

### 4.54.3 身份卡两种形态

- **没有 `aglc.learner` 或没有 `aglc.apikey`** → 出登记表单（登记学习者 / 用密钥登录）；
- **两样都有** → 只显示「当前学习者 + 切换」。

**「切换」清掉 `aglc.learner` / `aglc.apikey` / `aglc.goal` 并回到登记** ✓✓--**目标也清掉** ✓✓--**记住的目标属于那个学习者** ✗✗--**换了人就不该还指着它** ✗✗ ✓✓。

**登录先问再存** ✓✓--**手里那把先去问 `/learners/me`** ✓✓--**问成了才存** ✓✓--**一把错的密钥不能被存成当前学习者** ✓✓（ADR-0077 ✓✓）✓✓。

### 4.54.4 旧 URL 不重定向

**六个页面全部保留** ✓✓--`/ui/index.html`、`/ui/dashboard.html`、`/ui/diagnosis.html`、`/ui/plan.html`、`/ui/progress.html`、`/ui/session.html` ✓✓--**重定向了就是「旧地址没了」** ✗✗--**演示指南与 CI 都在点这些地址** ✗✗ ✓✓。

**「开始」与「开始复习」不自动开始会话** ✓✓--**会话有副作用** ✗✗--**建记录、教练答一句** ✗✗--**自动开始是替学习者做决定** ✗✗ ✓✓（ADR-0081 ✓✓）✓✓。**「开始复习」带知识点**（复习要练哪一个点是定下来的），**「开始」不带**（要学哪个点由学习者挑） ✓✓ ✓✓。

详见 [ADR-0087](../architecture/decisions/0087-ui-home-station.md)。

---

## 4.55 五页的只读上下文条(Day 84 · ADR-0088)

这一轮**没有新的领域规则** ✓✓--**后端已经够用** ✓✓。改的是**「身份怎么带」与「页面底部那块样板话」** ✓✓。

### 4.55.1 上下文条是只读的

诊断、计划、进度、会话、看板五页的身份输入框全部删掉，换成一条**只读上下文条**：当前学习者、目标、课程 + 「回学习台」链接 + 「刷新」+ 「切换」。

**只读** ✓✓--**它显示上下文，不接受改写** ✓✓--**改身份是「切换」，改目标是回学习台选** ✓✓ ✓✓。

**会话页的「知识点」仍然是输入框** ✓✓--**学哪个点是学习者选的，不是身份** ✓✓ ✓✓。

### 4.55.2 上下文解析规则

**地址参数优先** ✓✓（`?goal=` / `?learner=` / `?course=` ✓✓），**其次 `aglc.goal`** ✓✓--**目标带着学习者与课程** ✓✓（ADR-0085 ✓✓）✓✓。

**只在缺学习者或课程时才问 `GET /goals/{goal_id}`** ✓✓--**两样都有就不多发一次请求** ✓✓--**代价是这时拿不到目标陈述** ✗✗--**上下文条显示目标标识** ✓✓ ✓✓。

**上下文齐了自动加载** ✓✓--**不需要点「看」** ✓✓ ✓✓。

**目标不见了（404）就清掉 `aglc.goal`** ✓✓--**别让它一直指着空气** ✓✓--**401 冒上去** ✓✓--**页面要说人话** ✓✓ ✓✓。

### 4.55.3 没有凭证就只留一行提示

**没有 `aglc.learner` 或没有 `aglc.apikey` 时** ✓✓--**五页只显示「还没有登录——去学习台登记」与一个指向 `/ui/index.html` 的链接** ✓✓--**正文藏起来，不发任何请求** ✓✓--**没凭证去请求只会拿到一串 401** ✗✗ ✓✓。

**上下文不全（如没有目标）时** ✓✓--**正文也藏起来** ✓✓--**显示「还没有目标——去学习台建一个目标」，这行里也带一个去学习台的链接** ✓✓ ✓✓。

**凭证失效（401）也回到第一行提示** ✓✓--**页面另有错误条说明「凭证无效，去登记一次」** ✓✓--**坏凭证也得留得下出口** ✗✗ ✓✓。

### 4.55.4 「切换」清三样

五页的「切换」清掉 `aglc.learner` / `aglc.apikey` / `aglc.goal` 并跳回 `/ui/index.html` ✓✓--**目标也清** ✓✓--**记住的目标属于那个学习者** ✗✗ ✓✓。

**首页那一份是就地重绘、五页这一份跳回首页** ✓✓--**同一个语义，两种落点** ✓✓--**不实现两遍就地重绘** ✓✓ ✓✓。

### 4.55.5 静态「接下来」删掉，数据段留着

**诊断 / 计划 / 会话三页底部那块静态「接下来」整块删掉** ✓✓--**连同 `#progress-link` 一起删** ✓✓。

**进度页与看板的 `#next-step` 是数据段** ✓✓--**`GET /progress` 与 `GET /dashboard` 现算的事实** ✓✓--**两个都保留** ✓✓--**判据是「它是不是这一页算出来的东西」，不是长像** ✓✓ ✓✓。

**闭环六段导轨只在首页** ✓✓--**五页的上下文条带「回学习台」链接** ✓✓ ✓✓。

详见 [ADR-0088](../architecture/decisions/0088-ui-context-bar.md)。

---

## 4.56 诊断与计划并进旅程(Day 85 · ADR-0089)

### 4.56.1 旅程什么时候出现

**判据是「目标有没有计划」** ✓✓--**不是「有没有诊断」** ✓✓--**诊断完了但计划没排，旅程还在** ✓✓（第二步还没做 ✓✓）✓✓。

**排好计划后旅程让位** ✓✓--**首页回到「下一步」的常态** ✓✓--**导轨「诊断」「计划」两段变 done、「学习」段成为 current** ✓✓--**这三段是界面现算的读法** ✓✓（ADR-0087 ✓✓）✓✓。

### 4.56.2 诊断题生成端点的契约

**新增 `POST /api/v1/goals/{goal_id}/exercises/generate`** ✓✓--**复用核心层既有的 `ExerciseGenerator`** ✓✓（Topic 21 ✓✓）✓✓--**领域层一行没改** ✓✓。

| 情形 | 结果 |
| ---- | ---- |
| 只认目标主人 | 别人的目标 → **401** ✓✓（ADR-0070 ✓✓） |
| `point_ids` 不给 | **覆盖目标要求的全部点** ✓✓--**诊断是给目标服务的** ✓✓ |
| 给了 `point_ids` | **每个点必须在目标的要求里、也在课程里** ✓✓--**否则 404** ✓✓ |
| 同内容再生成一次 | **200 而不是 201** ✓✓--**标识由内容推导** ✓✓--**重复生成是覆盖，不是追加** ✓✓ |
| 模型调不通 | **503 + `generation_failed`** ✓✓--**有意义的错误，不是空壳 500** ✓✓ |

### 4.56.3 旅程里的判定是学习者自评

**沿用诊断页的现行契约** ✓✓（ADR-0020 / ADR-0023 ✓✓）--**判定与判官结论都是输入** ✓✓。

| 判定 | 要依据吗 |
| ---- | -------- |
| 会 | **要** ✓✓--**没有依据的「会」不能支撑判定** ✓✓（ADR-0023 ✓✓） |
| 不会 | 不要 ✓✓--**它是「没覆盖」的诚实说法** ✓✓ |
| 未判定 | 不要 ✓✓--**一等状态** ✓✓--**既不是「会」也不是「不会」** ✓✓ |

**依据是「题 + 答案 + 自评」** ✓✓--**诊断题要入库** ✓✓--**临时生成的题在提交那一刻就没了** ✓✓--**证据要能引** ✓✓ ✓✓。

### 4.56.4 诊断 → 进度 → 计划是一步

**旅程第二步调现有的 `POST /goals/{id}/plan`** ✓✓--**它内部取最新诊断、同步进度、再排计划** ✓✓（ADR-0027 ✓✓）✓✓。

**判「会」的点不进计划范围** ✓✓，**判「不会」与未判定的进** ✓✓（ADR-0024 ✓✓）--**旅程不重写范围规则** ✓✓ ✓✓。

### 4.56.5 旅程不引入身份输入，不自动开始会话

**身份只问一次** ✓✓（ADR-0088 ✓✓）--**旅程里没有学习者 / 课程 / 目标输入框** ✓✓--**它用的是学习台已有的上下文** ✓✓。

**旅程不自动开始会话** ✓✓--**会话有副作用** ✓✓（建记录、教练答一句 ✓✓）--**自动开始就是替学习者做决定** ✓✓（ADR-0081 ✓✓）✓✓。

### 4.56.6 生成异常不能是 frozen dataclass

**异常要能挂 `__traceback__`** ✓✓--**框架接住异常时会给它挂调用栈** ✓✓--**frozen 会让那一步直接崩** ✓✓--**于是「模型挂了」变成一个看不懂的 500** ✓✓。

**`ExerciseGenerationError` 与 `PracticeExerciseGenerationError` 都改成非 frozen** ✓✓--**这不是领域规则的改动** ✓✓--**是「异常必须能带调用栈」这条 Python 约束** ✓✓--**顺带修好了既有的练习生成端点** ✓✓ ✓✓。

详见 [ADR-0089](../architecture/decisions/0089-ui-journey.md)。

---

## 4.57 练习与评估并进旅程(Day 86 · ADR-0090)

### 4.57.1 旅程常驻四步

**首页的「旅程」在选定目标后一直在** ✓✓--按 **诊断 → 计划 → 练一道 → 看评估** 排开 ✓✓。

| 情形 | 旅程长什么样 |
| ---- | ------------ |
| 没有计划 | 前两步可做（出诊断题 / 排计划），后两步不出现 |
| 有计划 | 前两步**收成一行摘要**（诊断已提交 · 计划第 N 版 · M 个单元 · 看完整计划），后两步可做 |

**「排完让位」不再成立** ✓✓--练习与评估只发生在计划之后，旅程要是走了它们就没地方做 ✓✓（ADR-0090 取代 ADR-0089 §1 ✓✓）。

**状态仍然只在六段导轨上读** ✓✓（ADR-0087 ✓✓）--**旅程只管动作** ✓✓--**不另造一条状态线** ✓✓。

### 4.57.2 「接下来」并进第三步

原来的「接下来」块（单元名、第几天、预计分钟、去会话页）**整块并进旅程第三步** ✓✓--**同一个单元只说一次** ✓✓（ADR-0015 ✓✓）。

「去会话页学它」的链接**只带学习者与课程** ✓✓--**不自动开始会话** ✓✓（ADR-0081 ✓✓）✓✓。

### 4.57.3 练的那一道跟着计划走

**不出输入框** ✓✓--第三步拿看板的 `next_step`（`kind == "unit"`）那个点去 `POST /exercises/generate`：

| 参数 | 值 | 为什么 |
| ---- | -- | ------ |
| `point_ids` | `[next_step.point_id]` | **计划里的下一个单元** ✓✓--不让人手抄标识 ✓✓（ADR-0081） |
| `type` | `choice` | **判定确定** ✓✓--mock 下也产证据 ✓✓（ADR-0079 ✓✓） |
| `difficulty` | `basic` | 由调用方定 ✓✓（ADR-0079 ✓✓） |

**不新增端点** ✓✓--复用现有的出题与提交（ADR-0015 ✓✓）✓✓。

### 4.57.4 评估是第 4 步，只讲这次作答

**一次提交，服务端把「提交 → 评估 → 证据 → 进度」全做完** ✓✓（ADR-0027 ✓✓）--第 4 步显示：判定（对 / 错 / 判不了）、得分、反馈、逐维度 ✓✓。

**掌握度与进度不在第 4 步重复贴** ✗✗--**它们写回导轨与「知识点」段** ✓✓（ADR-0015 ✓✓）✓✓。

**没作答就空态** ✓✓--**不假装有结论** ✓✓。

### 4.57.5 答对推进、答错留证据

| 作答 | 进度 | 证据与掌握度估计 | 导轨 |
| ---- | ---- | ---------------- | ---- |
| 对 | **该点变「已学会」** ✓✓--看板「下一步」前移 ✓✓ | 估计出现（偏高）✓✓ | 「练习」「评估」变 done |
| 错 | **不动** ✓✓--还是「未开始」✓✓ | **照样留下** ✓✓--估计偏低 ✓✓ | 「练习」「评估」也变 done |

**证据不等于学会** ✓✓（ADR-0018 ✓✓）--「练过了」与「学会了」是两件事 ✓✓。

### 4.57.6 答案不外泄、判定词表只有一份

出题响应里**没有 `correct_choices` / `expected_answer`** ✓✓（ADR-0063 ✓✓）--界面只渲染选项文字 ✓✓。

判定词表（`GRADING_LABELS`）与反馈渲染（`renderFeedback`）**由旅程与会话页共用** ✓✓--会话页自己那份「对了 / 不对」删掉 ✓✓（ADR-0015 ✓✓）✓✓。

详见 [ADR-0090](../architecture/decisions/0090-ui-journey-practice.md)。

---

## 4.58 端点保护范围总表(Day 90 · ADR-0094)

### 4.58.1 表是唯一权威

[`docs/architecture/api-protection.md`](../architecture/api-protection.md) **每个端点一行** ✓✓--**方法 + 路径 + 作用域 + 要不要凭证 + 为什么 / 保护方式 + 何时重看** ✓✓。

**开放端点必须写理由与「何时重看」** ✓✓--**空着的理由就是下一个坑** ✗✗--**「忘了保护」与「有意留开」必须分得开** ✓✓。

### 4.58.2 表与代码靠测试对账

`tests/test_api_protection.py` **枚举应用的全部端点** ✓✓，**从端点函数的签名里读守卫** ✓✓，再与表逐行核对 ✓✓：

| 漂移 | 会不会红 |
| ---- | -------- |
| 代码里有、表里没有（新端点忘了进表） | **红** ✓✓ |
| 表里有、代码里没有（端点删了） | **红** ✓✓ |
| 表说「要凭证」而代码没有守卫 | **红** ✓✓ |
| 表说「开放」而代码有守卫 | **红** ✓✓ |
| 开放端点没写理由或重看条件 | **红** ✓✓ |

**判定从代码读，不是从表里的字读** ✗✗--**否则表和代码一起错、测试还绿** ✗✗ ✓✓。

### 4.58.3 开放端点只有 9 个

| 类别 | 端点 | 理由 | 何时重看 |
| ---- | ---- | ---- | -------- |
| 还没有学习者 | `GET /`、`GET /health`、`POST /learners` | 静态页、健康检查、**凭证就是它给的** ✓✓ | 多角色 / 邀请制登记 |
| 课程层 | 建课、读课、列练习、登记练习、生成练习、读评分标准 | **课程是共享材料** ✓✓（ADR-0070 §5） | 出现「谁能改共享材料」的需求时 |

**目标、会话、任务、诊断、学习者作用域的端点全部要凭证** ✓✓（Day 87–90 补齐 ✓✓）。

### 4.58.4 表一摊开就露出的漏项

`POST /goals/{goal_id}/exercises`（登记诊断题）**是目标作用域的写入却完全开放** ✗✗--**任何人都能给别人的目标登记诊断题** ✗✗--**已加 `_goal_principal`** ✓✓。

**把清单摊开，洞就露出来了** ✓✓--**对账不只是防漂移，它逼着人把整片地面看一遍** ✓✓。

详见 [ADR-0094](../architecture/decisions/0094-api-protection-matrix.md)。

---

## 4.59 事件流凭票开(Day 91 · ADR-0095)

### 4.59.1 两步：先换票，再开流

| 步骤 | 端点 | 凭什么 | 谁验归属 |
| ---- | ---- | ------ | -------- |
| ① 换票 | `POST /tasks/{task_id}/events/ticket` | **`Authorization` 头**（`_task_principal`） | **这一步验** ✓✓ |
| ② 开流 | `GET /tasks/{task_id}/events?ticket=...` | **一次性票据**（`_ticket_principal`） | 票在签发时绑好（任务 + 换票人）✓✓ |

**密钥本身始终不进 URL** ✓✓——**进 URL 的是票** ✓✓（ADR-0070 ✓✓）✓✓。

### 4.59.2 票的性质

| 性质 | 值 | 为什么 |
| ---- | -- | ------ |
| 形式 | 不透明随机串（`token_urlsafe(32)`） | **不带学习者、不带任务标识** ✓✓ |
| 次数 | **一次** | **兑换即作废** ✓✓——**重放一定 401** ✓✓ |
| 有效期 | **60 秒** | **换完马上就用** ✓✓——余量给慢网络 ✓✓ |
| 范围 | **一条任务的事件流** | 换别的任务 401 ✓✓ |
| 存在哪 | **进程内字典** | 一次性要状态 ✓✓——**多进程要换方案** ✗✗（ADR-0095 §单进程假设 ✓✓）✓✓ |

**三种错同一个答案**（无效 / 过期 / 不是这条任务）✓✓——**不分开** ✓✓（ADR-0070 §3 ✓✓）。

### 4.59.3 前端：到收尾就关流

**`EventSource` 把「服务端关连接」当成断线** ✗✗——**会自动重连** ✗✗，**而票已经用掉了** ✗✗，**那会是一个 401** ✗✗ ✓✓。所以前端**到收尾种类就 `close()`** ✓✓：`waiting_confirmation` / `succeeded` / `failed` / `rejected` / `cancelled` ✓✓。

**断开就结束** ✓✓：被拒（`readyState === CLOSED`）→ reject ✓✓；连接断了（`CONNECTING`）→ resolve ✓✓——**要重订就再调一次**（换一张新票）✓✓。

### 4.59.4 表与对账

`docs/architecture/api-protection.md` 多一行（换票端点 ✓✓）、事件流那行的守卫改成 `_ticket_principal` ✓✓；`tests/test_api_protection.py` 的守卫名单 +1 ✓✓——**端点清单与策略仍然有机器核** ✓✓。

详见 [ADR-0095](../architecture/decisions/0095-event-tickets.md)。

---

## 4.60 票据改成无状态签名票(Day 92 · ADR-0096)

### 4.60.1 为什么改

**有状态的票只在签发它的那个进程里能用** ✗✗--**多个 worker 时，一张票开到另一个
worker 就是 401** ✗✗（ADR-0095 §单进程假设 ✗✗）✓✓。**票自己带着证据** ✓✓--**哪个
worker 都能验** ✓✓ ✓✓。

### 4.60.2 票的形状

    <载荷的 base64url>.<签名的 base64url>

**载荷**是 JSON ✓✓--**任务标识、换票的人、过期时刻、一段随机数** ✓✓；**签名是
HMAC-SHA256** ✓✓--**密钥不进票** ✗✗ ✓✓。

### 4.60.3 验票只看四件事

| 看什么 | 不对就 |
| ------ | ------ |
| 签名（`hmac.compare_digest` ✓✓） | 401 |
| 载荷读得出来吗 | 401 |
| 过没过期（60 秒） | 401 |
| 是不是给这条任务的 | 401 |

**四种错同一个答案** ✓✓--**分开就是枚举口** ✗✗（ADR-0070 §3 ✓✓）✓✓。

### 4.60.4 密钥与可见性

**`AGLC_TICKET_SECRET`** ✓✓--**所有 worker 同一把** ✓✓；**不给就每进程随机一把**
✗✗（**单进程够用** ✓✓）✓✓--**`/health` 多报一个字段** ✓✓：`ticket_secret` 是
`shared` 还是 `per-process` ✓✓--**「共享密钥」与「进程内密钥」不是同一个承诺**
✗✗--**运维该一眼看出来** ✓✓（Day 84 的老教训 ✓✓）✓✓。

**密钥太短就开工报错** ✓✓（至少 16 字节 ✓✓）✓✓。

### 4.60.5 代价

**防不住重放** ✗✗--**同一张票在 60 秒内能反复开流** ✗✗--**范围只有一条任务的事件
流** ✓✓--**换来的多 worker** ✓✓（ADR-0096 §后果 ✓✓）✓✓。

详见 [ADR-0096](../architecture/decisions/0096-stateless-tickets.md)。

---

## 4.61 票据密钥的轮换(Day 93 · ADR-0097)

### 4.61.1 三把变量各管一件事

| 变量 | 作用 |
| ---- | ---- |
| `AGLC_TICKET_SECRET` | **当前密钥**--**签票用它** ✓✓ |
| `AGLC_TICKET_SECRET_PREVIOUS` | **正在退役的旧密钥**--**只验不签** ✓✓ |
| `AGLC_TICKET_SECRET_PREVIOUS_GRACE` | **宽限期（秒）**--**默认 60** ✓✓ |

**旧密钥没有签发权** ✓✓--**不然轮换就白做了** ✗✗ ✓✓。

### 4.61.2 宽限期从本进程启动算起

**每个 worker 各自算** ✓✓--**滚动重启时后起来的 worker 也还认旧密钥** ✓✓ ✓✓。

**默认宽限期 = 票据寿命** ✓✓--**够在途的票用完** ✓✓；**滚动重启慢就得调大** ✓✓ ✓✓。

### 4.61.3 三步轮换

①**新钥进当前、旧钥进 previous** ✓✓ → ②**滚动重启**（宽限期盖住整个滚动过程 ✓✓）
→ ③**宽限期过了把旧钥从环境里删掉，再重启一次** ✓✓--**不删的话下次重启宽限期又重来**
✗✗--**旧密钥就一直有效** ✗✗ ✓✓。

**只配旧钥不配新钥 → 开工报错** ✗✗ ✓✓（**那不是轮换，是没配** ✗✗）✓✓。

### 4.61.4 看得见

`/health` 的 `ticket_rotation` ✓✓：`none` ✓✓、`previous-active`（还在宽限期内）✓✓、
`previous-expired`（**该删环境变量了**）✓✓ ✓✓。

详见 [ADR-0097](../architecture/decisions/0097-ticket-rotation.md)。

---

## 4.62 旧密钥到点自动作废(Day 94 · ADR-0098)

### 4.62.1 死期是绝对时刻

| 变量 | 作用 |
| ---- | ---- |
| `AGLC_TICKET_SECRET` | **当前密钥**--**签票用它** ✓✓ |
| `AGLC_TICKET_SECRET_PREVIOUS` | **正在退役的旧密钥**--**只验不签** ✓✓ |
| `AGLC_TICKET_SECRET_PREVIOUS_EXPIRES_AT` | **死期（epoch 秒）**--**绝对时刻** ✓✓ |

**不再有「宽限期（相对秒数）」** ✗✗--**相对值会被每次重启重新计时** ✗✗--**忘了删
环境变量就等于留后门** ✗✗ ✓✓。

### 4.62.2 到点就死，而且重启复活不了

**所有 worker 按同一个时刻收手** ✓✓--**死期在配置里，不在进程里** ✓✓ ✓✓。

**过了死期，进程不再认旧密钥，并把它从内存里忘掉** ✓✓--**自动** ✓✓ ✓✓。

**重启读到的还是那个已经过去的时刻** ✗✗--**旧密钥一启动就是死的** ✓✓✓✓。

**给了旧密钥却没给死期 → 开工报错** ✗✗ ✓✓（**否则它永远有效** ✗✗）✓✓。

### 4.62.3 第三步变成清理

**轮换三步** ✓✓：①**新钥、旧钥、死期都写进配置** ✓✓ → ②**滚动重启** ✓✓ →
③**到期旧钥自动作废** ✓✓--**不用再重启、不用再删** ✓✓--**环境变量里那份留着也无害**
✓✓（**它已经死了** ✓✓），**清掉是清理** ✓✓ ✓✓。

详见 [ADR-0098](../architecture/decisions/0098-ticket-expiry.md)。

---

## 4.63 看板的时间维度(Day 97 · ADR-0099)

### 4.63.1 曲线是纯函数

| 函数 | 在哪 | 干什么 |
| ---- | ---- | -------- |
| `mastery_history(evidence)` ✓✓ | `core/learning/mastery.py` ✓✓ | **按时刻排序，逐个前缀给一次估计** ✓✓--**纯函数** ✓✓ |
| `MasteryHistorySource.history(...)` ✓✓ | `core/application/mastery.py` ✓✓ | **窄端口** ✓✓--**看板不自己算曲线** ✗✗ ✓✓ |
| `DashboardService.history` ✓✓ | `core/application/dashboard.py` ✓✓ | **可选端口** ✓✓--**不给就没有这一段** ✓✓ ✓✓ |

### 4.63.2 三个不变量

1. **最后一个样本就是当前估计** ✓✓--**两处不会打架** ✓✓ ✓✓；
2. **没有证据 → 空曲线** ✓✓--**不是一条零线** ✗✗（ADR-0023 ✓✓）✓✓；
3. **曲线是解读不是事实** ✓✓--**证据才是历史** ✓✓--**不加存储** ✓✓（ADR-0026 ✓✓）✓✓。

### 4.63.3 界面上是一句话

**「练了 N 次 · 最近什么时候 · 比上次高了/低了/一样」** ✓✓--**全是事实** ✓✓--
**不画图** ✗✗（ADR-0064 ✓✓）✓✓。

详见 [ADR-0099](../architecture/decisions/0099-dashboard-time-dimension.md)。

## 4.64 降级的处置策略（Day 98 · ADR-0100）

**降级不是失败** ✓✓——**它是一次诊断的正常结果** ✓✓（ADR-0023 ✓✓）——**但「报告了」
与「有人看见」是两件事** ✗✗。

**三条底线** ✓✓：**不判定** ✓✓、**不计入掌握度** ✓✓、**报出来** ✓✓。
前两条在领域层 ✓✓；第三条今天补上 ✓✓——**诊断响应带 `degradation`** ✓✓、**诊断页说人话** ✓✓。

**报告不落库** ✓✓：`Diagnosis` 保留全部证据 ✓✓（映射缺失的作答也是事实 ✓✓）——**降级是
一个读法** ✓✓，`Diagnosis.degradation()` 现推 ✓✓。**一处实现** ✓✓：`degradation_report()`
由诊断实体与诊断评估共用 ✓✓。

| 项 | 回答 |
| -- | ---- |
| 谁处置 | **系统守三条底线** ✓✓；**学习者看到报告** ✓✓，**补题是他的显式动作** ✓✓ |
| 报告在哪 | **诊断响应** ✓✓ + **诊断页** ✓✓ |
| 忽略怎么办 | **不点就是忽略** ✓✓——**不需要一条代码路径** ✓✓ |

详见 [ADR-0100](../architecture/decisions/0100-degradation-policy.md)。

## 4.65 谁维护课程知识结构（Day 99）

**依赖边（`requires`）不是系统推断出来的** ✗✗--**调用方给** ✓✓（`POST /courses`
的关系 ✓✓）--**系统只校验，不编** ✓✓ ✓✓。

| 项 | 回答 |
| -- | ---- |
| **谁写依赖边** | **课程作者 / 导入方** ✓✓--**系统不推断依赖** ✓✓ |
| **环** | **已有校验** ✓✓--**`KnowledgeStructure` 的不变量** ✓✓（`core/learning/domain.py` ✓✓） |
| **过长的链** | **不造阈值** ✓✓--**长链不是错，只是长** ✓✓（**没有实证的阈值比没有更糟** ✗✗，同 P0-A ✓✓） |
| **与学习数据矛盾的边** | **明确推迟** ✓✓--**要真实学习数据** ✗✗（同 M-1 / P4-7 ✓✓） |

**回看依赖边** ✓✓--**跟学习数据走** ✓✓：**某个点反复导致阻塞** ✗✗--**那条边可能
过强** ✗✗--**但这要真实学习者** ✗✗ ✓✓。

详见 [ADR-0101](../architecture/decisions/0101-one-plan-line-per-goal.md) 之外的
台账行 **P1-C** ✓✓。

---

## 5. 设计取舍

| 替代方案 | 为什么不选 |
| ---- | ---- |
| 状态作为字段存储 | 会与迁移历史各说一套；派生让不一致无法表达 |
| 自由文本约束（`kind` + `text`） | 无法校验，也无法参与计算；只能给模型看 |
| 一个「时间」约束同时含范围与投入 | 两者独立变化：范围决定还剩多久，投入决定每天能学多少 |
| 目标级「难度」字段 | 难度是知识点的属性（课程侧）；复制到目标会让同一知识点在不同目标下难度不同 |
| 能力要求另立学习结果 | 同一件事两份说法，映射给规划器会变成重复任务 |
| 绑定知识点进 `GoalSpec` | `GoalSpec` 是领域无关契约；单元与知识点的对齐由领域侧按单元映射完成（ADR-0024） |
| 引用完整性交给应用层 | 它只需要另一个聚合对象，是纯函数，可以留在领域层；真正要上移的是「是否过期」「是否已掌握」 |
| 一致性问题抛异常 | 一次检查可能发现多个问题，逐个抛异常只让调用方看到第一个 |
| 目标与知识点合并成一个聚合 | 知识点属于课程；合并会让加载一门课拉起所有目标 |
| 进度挂进 `Learner` | 画像与进度变化频率差几个数量级；且多目标会互相污染 |
| 进度按目标分片 | 同一门课的知识点状态会在多个目标间重复——同一事实存两份 |
| 复习记录并进进度 | 复习「通过了」不产生状态迁移，进度里没有它；间隔就永远算不出来 |
| 复习记录一行一条 | 领域层是整块替换；拆细就得引入 diff 机制——不是这个阶段该付的代价 |
| SQL 实现用 ORM | 那样就成了「ORM 与手写」两个东西，不再是同一套契约的两种实现 |
| 到期复习由调用方塞进自适应 | 塞进去的就是编的；触发必须来自事实 |
| 到期复习排进计划（今天没做） | 复习单元要占每日投入吗、要排在前面吗——这是 P4-2 的结构性决定 |
| 看板自己算到期复习 | 间隔是从复习历史算出来的；看板自己算就是把复习规则抄一遍——同一个事实放两处 |
| 看板的 `now` 默认成当前时间 | 时间戳全是客户端给的；服务端读时钟就是混两个钟，到期会算错 |
| 看板的 `now` 默认成 0 | 「什么都不到期」是把「不知道」说成「没有」——跟掌握度那一段是同一个原则 |
| 到期复习顶替看板的「下一步」 | 要先定「复习单元占不占每日投入」；今天没有证据支持任何一边（P4-2） |
| 给到期复习单开一个端点 | 看板要的是「一致的一屏」；分两次请求，两段数据来自两个时刻 |
| `/reviews/due` 的 `now` 保持可选 | 同一个问题不能有两个答案；整个请求就是那个问题，答不了就该拒绝（422） |
| 新增「用学习者标识换密钥」的端点 | 标识不是凭证；任何人都能拿着别人的标识顶替他 |
| 把密钥放进 URL | URL 会进日志、进浏览器历史、进 Referer |
| 用 jsdom 测界面 | 它不发请求；Day 70 那个洞在它是绿的 |
| 用 node 加 puppeteer 测界面 | 一条 JS 工具链；这个项目没有构建步骤，也不想有 |
| 把 playwright 放进默认依赖 | 每个装 dev 的人都要背 50MB 的包，而且还得单独下浏览器 |
| CI 里没有浏览器就跳过 | 那等于 CI 里又没有界面覆盖——要补的就是这个 |
| 界面测试只断言 JS 报错 | 401 是「成功的响应」；页面只是把它显示出来 |
| 界面测试只断言「页面能打开」 | 页面能打开不等于页面有数据——Day 70 那个洞就是这么漏的 |
| 让界面从密钥里拆学习者标识 | 那是令牌的内部格式；格式一改界面就坏 |
| 先存密钥再问「我是谁」 | 错的密钥会把原来那个学习者顶掉，而学习者不知道 |
| 保留「切换到已有学习者」 | 没有密钥它什么也做不了——没有用的入口 |
| 给会话加脱敏 | 「限制访问比脱敏更对」；脱敏会毁掉对话本身的用途 |
| 让出题端点自己选题型与难度 | 那是产品决定；模型不替它选 |
| 生成时顺便落一条证据 | 题目还没作答，那不是证据 |
| mock 的出题写成固定的题 | 难度与考点数对不上，质量闸会拦下来 |
| 界面上不放「出一道练习」 | 「机制有、端点无」只是换了个地方 |
| 看板直接开始会话 | 会话有副作用；自动开始是替学习者做决定 |
| 把目标标识继续当知识点标识用 | 那是错的；空的比错的好 |
| 用 localStorage 传知识点 | 那是「上一次看的」；地址里的才是「这一次要看的」 |
| 在看板里加一个「开始复习」按钮 | 按钮假装是动作；它其实是跳转 |
| 进度绑计划任务 | 任务可跳过、可重建；任务完成不等于掌握概念 |
| 学习状态复用 `TaskStatus` | 任务状态描述「一个步骤」，学习状态描述「对概念的认知」；知识点没有「跳过」 |
| 知识点设「受阻」状态 | 被阻塞是结构事实（前置没学会），存成状态就要同步更新所有下游点 |
| 单列「已有知识」概念 | 它就是迁移序列的第一条；单列会让同一事实存两份 |
| 进度进 `GoalSpec` | `GoalSpec` 是领域无关契约；进度是领域侧的观测事实，不是规划输入 |
| 判定只用二态 | 「不会」要同时表示「测了不会」与「没测过」，计划会把没测过的点重复教 |
| 判定不带依据 | 没有依据的「会」不可审计；事后查不出为何跳过这个知识点 |
| 诊断自动同步进度 | 跨聚合写会破坏「一次事务只改一个聚合」；衔接是应用层的动作 |
| 准入条件交给应用层判断 | 「覆盖完整」是**集合问题**，可由领域层判定；「精度够不够」才需实证 |
| 诊断持有进度 | 同一事实两份副本；本项目已因此吃过三次亏 |
| 计划单元覆盖多个知识点 | 回写进度时无法确定「这个单元算掌握了哪个点」——粒度不对齐，进度就写不回去 |
| 计划只含目标要求的点 | 目标要求 k3 而 k3 依赖 k1、k2 时，不带闭包的计划执行不了 |
| 目标的前置也放进计划 | 它是「开始这个目标前必须已经会」的前提，不是学习内容；补前置属于另一个目标 |
| 计划范围由诊断决定 | 诊断是判断不是事实；两份事实之间选边是应用层的事（ADR-0020） |
| 排不下就少排几个 | 丢掉单元会让「要补的地方」凭空消失——同 ADR-0023 反对的宽松汇总 |
| 没有每日投入也硬排一天 | 假精度：看起来有日程，其实没有信息量 |
| 估时写死在领域层 | 领域层定义「需要估什么」，不规定「怎么估」——同 `Grader`、`LLMClient` |

## 6. 未覆盖

- **负载的版本迁移**：负载带 `schema_version`，解码拒绝不认识的版本——这是刻意
  的（明确失败优于半懂半猜），但**迁移工具还没做**。领域形状改过两次，两次都靠
  「还没有真实数据」侥幸过去；有了真实数据这条路要补（ADR-0026）。
- **掌握程度的量化**：进度仍是三档状态（未开始 / 学习中 / 已学会），但**掌握度
  已经能量化**——`core/learning/mastery.py` 的 `estimate_mastery` 给出连续估计
  （`EstimatedMastery`），`difficulty_reliability` 给难度可靠度。仍欠的是**校准**：
  先验 (1,1) 与三档难度可靠度都没有实证。
- **复习调度**：复习调度已实现（`core/learning/review.py` 的 `ReviewRecord` /
  `ReviewHistory` / `ReviewTask` / `review_interval` / `due_reviews`，ADR-0055）。
  仍欠的是**间隔参数没有实证**（初始 1 天、倍数 2）。
- **题目与仓储的连接**：题目已有 SQL 适配器（`PostgresExerciseRepository` /
  `PostgresDiagnosticExerciseRepository`）。仍欠的是题目上的 `point_id` 建不了
  外键——知识点身份是课程内的（ADR-0016），而题目不记属于哪门课。
- **题目质量的强判断**：生成层只做**弱检查**（题面是否出现知识点实词），挡得住
  完全跑题，挡不住「相关但角度偏了」。后者需要模型打分或人工审阅（Topic 46）。
- **LLM 判官**：LLM 判官已有（`core/learning/judge.py` 的 `LLMRubricJudge` /
  `JudgeSchema` / `JudgeCriterionOutput` / `JudgeError`）。仍欠的是它**不可回归**
  ——不能当门禁，只能当评估。
- **证据的多种类型**：自述与外部证据尚无采集流程，`EvidenceKind` 目前只有 `exercise`
  真正在用；证据类型与置信权重留给 Topic 42。
- **诊断阈值**：一个知识点出几道题才算判准，尚无实证依据（Topic 46；台账
  `open-issues.md` §2.2）。
- **掌握程度与薄弱点**：薄弱点判定已有（`core/learning/weakness.py` 的
  `detect_weaknesses` / `Weakness`）。仍欠的是**判定口径的实证**（相对目标要求
  还是绝对阈值）。
- **部分覆盖的折中**：领域层的准入条件是「覆盖完整」。目标要求很多知识点时，
  「部分覆盖 + 保守假设」是应用层策略，领域层目前没有给这个口子。
- **目标与知识点的跨课程身份**：知识点仍以课程为边界，全局身份待定（ADR-0016 §7；
  台账 `open-issues.md` §4）。
- **计划的内容**：计划单元只有标题、理由、估时——「这个单元具体怎么学」要由
  应用层或模型补上（Phase 2 的 AI Tutor）。领域层给结构，内容由生成层给。
- **估时的实证依据**：默认 30 分钟/知识点没有数据支撑，会让排期看起来精确而
  实际不准。真实估时应来自学习数据（Topic 46；台账 `open-issues.md` §2.2）。
- **从 URL 导入**：只支持文件路径；抓网页没做。
- **过滤的取反与 all-of**：「排除某类材料」「同时覆盖 k1 与 k2」现在做不到，需要更
  丰富的过滤表达式。
- **文档的历史版本**：重复导入是覆盖，材料的历史不保留（计划版本有历史，材料没有）。
- **证据的时间戳**：`AssessmentEvidence` 有 `at`；`DiagnosticEvidence` 只有题目、
  作答、判定与知识点，没有 `at`——「哪份诊断更新」仍只能靠 `Diagnosis.at`。
- **多诊断并发时的合并**：冲突重试是「以最新进度为基准重新同步」，不是「合并两个
  进度」；两次同步基于不同诊断时，先到的那次会被覆盖。
- **SQL 适配器与迁移工具**：适配器已写（`core/storage/postgres.py`，18 个仓储）。
  **迁移执行器已写**（`core/storage/migrator.py`，Day 102 ✓✓--**版本表 + 增量升级**
  ✓✓，[ADR-0103](../architecture/decisions/0103-schema-migration-path.md) ✓✓）--**旧负载
  迁移工具仍然没有** ✗✗--**回滚也没有** ✗✗（台账 P0-I ✓✓）✓✓。
- **复习安排**：复习单元进计划了（ADR-0083，Day 79）——**但它的估时与间隔仍
  然没有实证** ✗✗，**要真实学习数据** ✗✗ ✓✓。
- **复习调度与计划调整**：目标状态 `suspended` / `expired` 领域层有迁移边、
  `POST /goals/{id}/transitions` 也暴露了，但目前没有产品侧强需求驱动（界面上
  没有暂停或过期一个目标的入口）。

## 7. 验证

```bash
uv run --group dev pytest -q tests/test_learning_domain.py tests/test_knowledge_structure.py \
  tests/test_learning_goal.py tests/test_learning_progress.py tests/test_learning_diagnosis.py \
  tests/test_learning_assessment.py tests/test_learning_planning.py \
  tests/test_learning_plan_versioning.py tests/test_learning_persistence.py \
  tests/test_application_workflow.py tests/test_document_ingestion.py \
  tests/test_retrieval_filtering.py tests/test_learning_workflow.py
uv run python examples/learning_domain.py    # 聚合边界与拒绝演示
uv run python examples/knowledge_structure.py # 路径、补课顺序、影响范围
uv run python examples/learning_goal.py      # 状态机、约束、绑定与交接
uv run python examples/learning_progress.py  # 进度归属、状态机、派生查询
uv run python examples/learning_review.py    # 四个聚合协同走一遍
uv run python examples/learning_plan.py      # 领域目标 → 计划闭环
```

`tests/test_learning_workflow.py` 是**集成测试**：它让四个聚合一起动，验证协作
（一致性检查真的被调用、完成度算对、终态行为正确、进度与目标必须配对），不重复
单聚合测试已覆盖的不变量（ADR-0019 §5）。
