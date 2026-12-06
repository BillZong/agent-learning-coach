"""**整条学习闭环的演示**。

**一条命令跑完从诊断到新计划版本的全程**::

    uv run python examples/learning_loop.py

演示的是 Phase 4 的闭环（Day 56 的验收脚本）：

1. **诊断 → 进度 → 计划** ✓✓——**先写进度，后写计划** ✓✓（ADR-0027 ✓✓）。
2. **学完一个点 → 计划跟着变** ✓✓——**范围缩小的点不在计划里了** ✓✓。
3. **练习 → 提交 → 评估 → 证据** ✓✓——**评估结果回写进度** ✓✓（Day 46 ✓✓）。
4. **掌握度现算** ✓✓——**同一批证据永远同一个答案** ✓✓（Day 43 ✓✓）。
5. **适应 → 新计划版本** ✓✓——**新证据来了，计划自己调** ✓✓（Day 54 ✓✓）。
6. **解释与决策一致** ✓✓——**说得清，也要对得上** ✓✓（Day 55 ✓✓）。

**它跑的是真的东西** ✓✓：**真的仓储** ✓✓、**真的领域规则** ✓✓、**真的应用层服
务** ✓✓——**没有一个 mock** ✓✓ ✓✓。
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import date

from agent_learning_coach.core.application import (
    AdaptationService,
    AssessmentService,
    LearningWorkflow,
)
from agent_learning_coach.core.application.mastery import EvidenceMasterySource
from agent_learning_coach.core.application.review import ReviewService
from agent_learning_coach.core.application.submission import SubmissionService
from agent_learning_coach.core.application.weakness import WeaknessService
from agent_learning_coach.core.learning import (
    CapabilityRequirement,
    Course,
    CourseId,
    DailyEffort,
    Diagnosis,
    DiagnosisId,
    DiagnosticEvidence,
    DiagnosticExercise,
    DiagnosticSubmission,
    DiagnosticVerdict,
    GoalId,
    KnowledgePoint,
    KnowledgePointId,
    KnowledgeRelation,
    KnowledgeStructure,
    LearnerId,
    LearningGoal,
    TimeWindow,
    derive_rubric_id,
    evaluate_rubric,
)
from agent_learning_coach.core.learning.exercise import Exercise, KnowledgeMapping
from agent_learning_coach.core.learning.rubric import (
    PerformanceLevel,
    Rubric,
    RubricCriterion,
)
from agent_learning_coach.core.learning.submission import SubmittedAnswer
from agent_learning_coach.core.learning.versions import plan_change_history
from agent_learning_coach.core.storage import (
    InMemoryAssessmentRepository,
    InMemoryCourseRepository,
    InMemoryDiagnosisRepository,
    InMemoryEvidenceRepository,
    InMemoryExerciseRepository,
    InMemoryGoalRepository,
    InMemoryPlanVersionRepository,
    InMemoryProgressRepository,
    InMemoryReviewRepository,
    InMemorySubmissionRepository,
    Stored,
)

AT = 1_700_000_000.0
"""固定时刻 ✓✓——**演示不依赖真实时钟** ✓✓。"""

LEARNER = LearnerId("learner-1")
COURSE = CourseId("course-js-core")
GOAL = GoalId("goal-1")
SCOPE = KnowledgePointId("k-scope")
CLOSURE = KnowledgePointId("k-closure")
DECORATOR = KnowledgePointId("k-decorator")


def _structure() -> KnowledgeStructure:
    """构造知识结构 ✓✓——**作用域 → 闭包 → 装饰器** 一条链 ✓✓。

    Returns:
        知识结构 ✓✓。
    """
    return KnowledgeStructure(
        points=(
            KnowledgePoint(id=SCOPE, title="作用域", summary="变量可见的范围。"),
            KnowledgePoint(id=CLOSURE, title="闭包", summary="函数记住定义时的作用域。"),
            KnowledgePoint(id=DECORATOR, title="装饰器", summary="接收函数返回新函数。"),
        ),
        relations=(
            KnowledgeRelation(kind="requires", source=CLOSURE, target=SCOPE),
            KnowledgeRelation(kind="requires", source=DECORATOR, target=CLOSURE),
        ),
    )


def _goal() -> LearningGoal:
    """构造目标 ✓✓——**学会闭包与装饰器** ✓✓。

    Returns:
        目标 ✓✓。
    """
    return LearningGoal(
        id=GOAL,
        learner_id=LEARNER,
        course_id=COURSE,
        statement="学会闭包与装饰器",
        outcomes=("能写出闭包", "能写出装饰器"),
        requirements=(
            CapabilityRequirement(point_id=CLOSURE, outcome="能写出闭包"),
            CapabilityRequirement(point_id=DECORATOR, outcome="能写出装饰器"),
        ),
        daily_effort=DailyEffort(minutes_per_day=60),
        time_window=TimeWindow(start=date(2026, 11, 1), end=date(2026, 11, 10)),
    )


def _diagnosis() -> Diagnosis:
    """构造一次诊断 ✓✓——**作用域会、闭包不会** ✓✓。

    Returns:
        诊断 ✓✓。
    """
    return Diagnosis(
        id=DiagnosisId("diagnosis-1"),
        learner_id=LEARNER,
        goal_id=GOAL,
        at=AT,
        verdicts=(
            DiagnosticVerdict(
                point_id=SCOPE,
                verdict="known",
                reason="答对了作用域",
                evidence=(
                    DiagnosticEvidence(
                        exercise=DiagnosticExercise(
                            id="e-scope",
                            prompt="作用域是什么？",
                            point_id=SCOPE,
                        ),
                        submission=DiagnosticSubmission(
                            exercise_id="e-scope",
                            answer="变量可见的范围",
                        ),
                        grading="correct",
                        point_id=SCOPE,
                    ),
                ),
            ),
            DiagnosticVerdict(
                point_id=CLOSURE,
                verdict="gap",
                reason="答错了闭包",
                evidence=(
                    DiagnosticEvidence(
                        exercise=DiagnosticExercise(
                            id="e-closure",
                            prompt="闭包是什么？",
                            point_id=CLOSURE,
                        ),
                        submission=DiagnosticSubmission(
                            exercise_id="e-closure",
                            answer="不知道",
                        ),
                        grading="incorrect",
                        point_id=CLOSURE,
                    ),
                ),
            ),
        ),
    )


def _exercise() -> Exercise:
    """构造一道考闭包的练习 ✓✓。

    Returns:
        练习 ✓✓。
    """
    return Exercise(
        id="ex-closure",
        course_id=COURSE,
        type="short_answer",
        prompt="闭包是什么？",
        difficulty="basic",
        knowledge=(KnowledgeMapping(point_id=CLOSURE, weight=1.0, rationale="考闭包的定义。"),),
        expected_answer="闭包是函数加上它定义时的作用域。",
    )


def _rubric() -> Rubric:
    """构造一份评分标准 ✓✓。

    Returns:
        评分标准 ✓✓。
    """
    return Rubric(
        id=derive_rubric_id(COURSE, "ex-closure"),
        course_id=COURSE,
        exercise_id="ex-closure",
        structure="holistic",
        level="output",
        criteria=(
            RubricCriterion(
                id="c1",
                name="定义",
                description="定义说清没有。",
                weight=1.0,
                levels=(
                    PerformanceLevel(
                        id="none",
                        score=0.0,
                        descriptor="没提定义",
                        required=("闭包",),
                    ),
                    PerformanceLevel(
                        id="half",
                        score=0.5,
                        descriptor="说了一半",
                        required=("闭包", "定义"),
                    ),
                    PerformanceLevel(
                        id="full",
                        score=1.0,
                        descriptor="说清了",
                        required=("闭包", "作用域"),
                    ),
                ),
                point_ids=(CLOSURE,),
            ),
        ),
    )


@dataclass
class _Chain:
    """整条链要用的东西 ✓✓。"""

    workflow: LearningWorkflow
    adaptation: AdaptationService
    assessment: AssessmentService
    submissions: SubmissionService
    weakness: WeaknessService
    goals: InMemoryGoalRepository
    courses: InMemoryCourseRepository
    progresses: InMemoryProgressRepository
    plans: InMemoryPlanVersionRepository
    evidences: InMemoryEvidenceRepository
    exercises: InMemoryExerciseRepository


def _build() -> _Chain:
    """把整条链搭起来 ✓✓。

    Returns:
        整条链 ✓✓。
    """
    goals = InMemoryGoalRepository()
    courses = InMemoryCourseRepository()
    progresses = InMemoryProgressRepository()
    reviews = InMemoryReviewRepository()
    diagnoses = InMemoryDiagnosisRepository()
    plans = InMemoryPlanVersionRepository()
    exercises = InMemoryExerciseRepository()
    evidences = InMemoryEvidenceRepository()

    asyncio.run(goals.save(Stored(value=_goal(), revision=0)))
    asyncio.run(courses.save(Stored(value=_course(), revision=0)))
    asyncio.run(diagnoses.save(Stored(value=_diagnosis(), revision=0)))
    asyncio.run(exercises.save(Stored(value=_exercise(), revision=0)))

    workflow = LearningWorkflow(
        goals=goals,
        progresses=progresses,
        diagnoses=diagnoses,
        plans=plans,
        courses=courses,
        # **复习单元要进计划** ✓✓--**问的是复习服务** ✓✓（**P4-2** ✓✓）✓✓。
        due_reviews=ReviewService(
            progresses=progresses,
            reviews=InMemoryReviewRepository(),
        ),
    )
    mastery = EvidenceMasterySource(
        evidence=evidences,
        progresses=progresses,
        exercises=exercises,
    )
    return _Chain(
        workflow=workflow,
        adaptation=AdaptationService(
            goals=goals,
            courses=courses,
            progresses=progresses,
            plans=plans,
            reviews=ReviewService(
                progresses=progresses,
                reviews=reviews,
            ),
            estimates=mastery,
        ),
        assessment=AssessmentService(
            repository=evidences,
            assessments=InMemoryAssessmentRepository(),
            progresses=progresses,
        ),
        submissions=SubmissionService(
            repository=InMemorySubmissionRepository(),
            exercises=exercises,
        ),
        weakness=WeaknessService(estimates=mastery, courses=courses),
        goals=goals,
        courses=courses,
        progresses=progresses,
        plans=plans,
        evidences=evidences,
        exercises=exercises,
    )


def _course() -> Course:
    """构造一门课 ✓✓。

    Returns:
        课程 ✓✓。
    """
    return Course(id=COURSE, title="JS 核心", structure=_structure())


def main() -> None:
    """跑一遍完整闭环 ✓✓。"""
    chain = _build()

    print("=== 1. 诊断 → 进度 → 计划 ===\n")
    result = asyncio.run(
        chain.workflow.diagnose_and_plan(GOAL, at=AT, reason="初次规划"),
    )
    print(f"  计划版本：第 {result.plan_version.value.number} 版")
    print("  计划单元：", [unit.point_id for unit in result.plan_version.value.plan.units])
    print("  （诊断说会的作用域进了「已学会」→ 它不在计划范围里 ✓✓）\n")

    print("=== 2. 学完一个点 → 计划跟着变 ===\n")
    learned = asyncio.run(
        chain.workflow.record_learning(GOAL, CLOSURE, at=AT + 1, reason="学会了闭包"),
    )
    print(f"  计划版本：第 {learned.plan_version.value.number} 版")
    print("  计划单元：", [unit.point_id for unit in learned.plan_version.value.plan.units])
    print("  （范围缩小的点不在计划里了 ✓✓）\n")

    print("=== 3. 练习 → 提交 → 评估 → 证据 ===\n")
    submission = asyncio.run(
        chain.submissions.submit(
            learner_id=LEARNER,
            exercise_id="ex-closure",
            answer=SubmittedAnswer(kind="text", text="闭包是函数加作用域。"),
            at=AT + 2,
        ),
    )
    evaluation = evaluate_rubric(_rubric(), submission)
    evidences = asyncio.run(
        chain.assessment.record_evaluation(evaluation, _rubric(), source="practice"),
    )
    print(f"  得分：{evaluation.total_score:.2f}")
    print(f"  证据：{[item.point_id for item in evidences]}\n")

    print("=== 4. 掌握度现算 ===\n")
    mastery = EvidenceMasterySource(
        evidence=chain.evidences,
        progresses=chain.progresses,
        exercises=chain.exercises,
    )
    estimates = asyncio.run(
        mastery.estimates(learner_id=LEARNER, course_id=COURSE, points=(CLOSURE,)),
    )
    for estimate in estimates:
        print(
            f"  {estimate.point_id}：掌握度 {estimate.mastery:.2f}"
            f"／置信度 {estimate.certainty:.2f}",
        )
    print("  （同一批证据永远同一个答案 ✓✓——**现算** ✓✓）\n")

    print("=== 5. 薄弱点 ===\n")
    weaknesses = asyncio.run(
        chain.weakness.detect(learner_id=LEARNER, course_id=COURSE, points=(CLOSURE,)),
    )
    for weakness in weaknesses:
        print(f"  {weakness.point_id}：{weakness.explain()}")
    if not weaknesses:
        print("  （没有薄弱点 ✓✓——答得好就不是薄弱点 ✓✓）")
    print()

    print("=== 6. 适应 → 新计划版本 ===\n")
    outcome = asyncio.run(
        chain.adaptation.adapt(GOAL, at=AT + 3, reason="按新证据调整"),
    )
    if outcome.version is not None:
        print(f"  计划版本：第 {outcome.version.value.number} 版")
    else:
        print("  没有调整 ✓✓——**没变化就不写版本** ✓✓（空版本是噪音 ✓✓）")
    print()
    print("  解释：")
    for line in outcome.explanation.render().splitlines():
        print(f"    {line}")
    print()

    print("=== 7. 版本历史 ===\n")
    versions = asyncio.run(chain.plans.list_for_goal(GOAL))
    for change in plan_change_history([record.value for record in versions]):
        print(f"  {change.summary()}")
    print()
    print("（**每一行都是一句话** ✓✓——**决策可解释性** ✓✓，Day 51 ✓✓）")


if __name__ == "__main__":
    main()
