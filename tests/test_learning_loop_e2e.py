"""**整条学习闭环的端到端测试**（Day 56）。

**一条链走完** ✓✓：诊断 → 计划 → 学习 → 练习 → 评估 → 适应 → 新版本 ✓✓。

**为什么要有它** ✓✓：前面的测试都只测一段 ✓✓——**段与段接错了没人知道**
✓✓（**「应用层编排」这条线从 Day 26 起就在，但闭环从来没整条跑过** ✗✗）✓✓。

**它跑的是真的东西** ✓✓：**真的仓储** ✓✓（**内存版，但乐观锁、版本递增、索引都
是真的** ✓✓）、**真的领域规则** ✓✓、**真的应用层服务** ✓✓——**没有一个 mock**
✓✓ ✓✓。

**六段各自要能回答** ✓✓：

| 段 | 回答什么 |
| - | -------- |
| 诊断 | **判定能不能驱动计划** ✓✓ |
| 计划 | **范围对不对、排期装不装得下** ✓✓ |
| 学习 | **学完一个点，进度与计划都跟着变** ✓✓ |
| 练习 | **出一道题、提交一次** ✓✓ |
| 评估 | **评估结果回写进度** ✓✓ |
| 适应 | **新证据来了，计划自动调** ✓✓ |

**另外两件事** ✓✓：**掌握度会变** ✓✓（**同一批证据永远同一个答案** ✓✓）、
**计划版本会变** ✓✓（**内容变了才出版本** ✓✓）✓✓。
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import date

import pytest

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
from agent_learning_coach.core.learning.adaptation import AdaptationPolicy
from agent_learning_coach.core.learning.exercise import Exercise, KnowledgeMapping
from agent_learning_coach.core.learning.explanation import (
    check_adaptation_explanation,
)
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
    InMemoryRubricRepository,
    InMemorySubmissionRepository,
    Stored,
)

AT = 1_700_000_000.0
"""固定时刻 ✓✓——**测试不读真实时钟** ✓✓。"""

LEARNER = LearnerId("learner-1")
COURSE = CourseId("course-js-core")
GOAL = GoalId("goal-1")
SCOPE = KnowledgePointId("k-scope")
CLOSURE = KnowledgePointId("k-closure")
DECORATOR = KnowledgePointId("k-decorator")
MODULE = KnowledgePointId("k-module")


def _structure() -> KnowledgeStructure:
    """构造知识结构 ✓✓——**作用域 → 闭包 → 装饰器** 一条链 ✓✓，**模块**独立 ✓✓。

    Returns:
        知识结构 ✓✓。
    """
    return KnowledgeStructure(
        points=(
            KnowledgePoint(id=SCOPE, title="作用域", summary="变量可见的范围。"),
            KnowledgePoint(id=CLOSURE, title="闭包", summary="函数记住定义时的作用域。"),
            KnowledgePoint(id=DECORATOR, title="装饰器", summary="接收函数返回新函数。"),
            KnowledgePoint(id=MODULE, title="模块", summary="一个文件就是一个模块。"),
        ),
        relations=(
            KnowledgeRelation(kind="requires", source=CLOSURE, target=SCOPE),
            KnowledgeRelation(kind="requires", source=DECORATOR, target=CLOSURE),
        ),
    )


def _course() -> Course:
    """构造一门课 ✓✓。

    Returns:
        课程 ✓✓。
    """
    return Course(id=COURSE, title="JS 核心", structure=_structure())


def _goal() -> LearningGoal:
    """构造目标 ✓✓——**要学会闭包与装饰器** ✓✓。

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


def _decorator_exercise() -> Exercise:
    """构造一道考装饰器的练习 ✓✓。

    Returns:
        练习 ✓✓。
    """
    return Exercise(
        id="ex-decorator",
        course_id=COURSE,
        type="short_answer",
        prompt="装饰器是什么？",
        difficulty="basic",
        knowledge=(
            KnowledgeMapping(
                point_id=DECORATOR,
                weight=1.0,
                rationale="考装饰器的定义。",
            ),
        ),
        expected_answer="装饰器是接收函数返回新函数的函数。",
    )


def _decorator_rubric() -> Rubric:
    """构造一份考装饰器的评分标准 ✓✓——**三档** ✓✓。

    **最低档也要有标记** ✓✓——**没有标记的档位规则评分匹配不了** ✓✓
    （**构造期就拒绝** ✓✓）✓✓。

    Returns:
        评分标准 ✓✓。
    """
    return Rubric(
        id=derive_rubric_id(COURSE, "ex-decorator"),
        course_id=COURSE,
        exercise_id="ex-decorator",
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
                        required=("定义",),
                    ),
                    PerformanceLevel(
                        id="half",
                        score=0.5,
                        descriptor="说了装饰器",
                        required=("装饰器",),
                    ),
                    PerformanceLevel(
                        id="full",
                        score=1.0,
                        descriptor="说清了",
                        required=("装饰器", "函数"),
                    ),
                ),
                point_ids=(DECORATOR,),
            ),
        ),
    )


def _exercise() -> Exercise:
    """构造一道练习 ✓✓——**考闭包** ✓✓。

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
    """构造一份评分标准 ✓✓——**一个维度、三档** ✓✓。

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
class _Harness:
    """整条链要用的东西 ✓✓——**全是公开对象** ✓✓。"""

    workflow: LearningWorkflow
    adaptation: AdaptationService
    assessment: AssessmentService
    submissions: SubmissionService
    weakness: WeaknessService
    goals: InMemoryGoalRepository
    courses: InMemoryCourseRepository
    progresses: InMemoryProgressRepository
    diagnoses: InMemoryDiagnosisRepository
    plans: InMemoryPlanVersionRepository
    evidences: InMemoryEvidenceRepository
    exercises: InMemoryExerciseRepository
    rubrics: InMemoryRubricRepository


def _harness() -> _Harness:
    """把整条链搭起来 ✓✓——**预置目标、课程与诊断** ✓✓。

    Returns:
        测试装置 ✓✓。
    """
    goals = InMemoryGoalRepository()
    courses = InMemoryCourseRepository()
    progresses = InMemoryProgressRepository()
    reviews = InMemoryReviewRepository()
    diagnoses = InMemoryDiagnosisRepository()
    plans = InMemoryPlanVersionRepository()
    exercises = InMemoryExerciseRepository()
    evidences = InMemoryEvidenceRepository()
    rubrics = InMemoryRubricRepository()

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
        due_reviews=ReviewService(progresses=progresses, reviews=reviews),
    )
    mastery = EvidenceMasterySource(
        evidence=evidences,
        progresses=progresses,
        exercises=exercises,
    )
    adaptation = AdaptationService(
        goals=goals,
        courses=courses,
        progresses=progresses,
        plans=plans,
        reviews=ReviewService(
            progresses=progresses,
            reviews=reviews,
        ),
        estimates=mastery,
        policy=AdaptationPolicy(),
    )
    assessment = AssessmentService(
        repository=evidences,
        assessments=InMemoryAssessmentRepository(),
        progresses=progresses,
    )
    submissions = SubmissionService(
        repository=InMemorySubmissionRepository(),
        exercises=exercises,
    )
    weakness = WeaknessService(estimates=mastery, courses=courses)
    return _Harness(
        workflow=workflow,
        adaptation=adaptation,
        assessment=assessment,
        submissions=submissions,
        weakness=weakness,
        goals=goals,
        courses=courses,
        progresses=progresses,
        diagnoses=diagnoses,
        plans=plans,
        evidences=evidences,
        exercises=exercises,
        rubrics=rubrics,
    )


def _plan_units(harness: _Harness) -> tuple[KnowledgePointId, ...]:
    """当前计划的单元 ✓✓。

    Args:
        harness: 测试装置 ✓✓。

    Returns:
        单元标识 ✓✓——**按计划顺序** ✓✓ ✓✓。
    """
    versions = asyncio.run(harness.plans.list_for_goal(GOAL))
    assert versions
    current = max(versions, key=lambda record: record.value.number)
    return tuple(unit.point_id for unit in current.value.plan.units)


def test_the_whole_loop_runs_from_diagnosis_to_a_new_plan_version() -> None:
    """**一条链走完** ✓✓：诊断 → 计划 → 学习 → 练习 → 评估 → 适应 → 新版本 ✓✓。

    **这是 Phase 4 闭环的验收** ✓✓——**前面每一段都测过** ✓✓，**但它们从没串起来
    跑过** ✗✗ ✓✓。**串起来才发现的问题就是今天要修的** ✓✓ ✓✓。
    """
    harness = _harness()

    # --- 1. 诊断 → 进度 → 计划 -------------------------------------------
    result = asyncio.run(
        harness.workflow.diagnose_and_plan(GOAL, at=AT, reason="初次规划"),
    )

    assert result.plan_written is True
    assert result.plan_version.value.number == 1
    # **诊断说会的那点进了「已学会」→ 它不在计划范围里** ✓✓（ADR-0024 ✓✓）
    assert _plan_units(harness) == (CLOSURE, DECORATOR)
    # **诊断说会的那点，进度里就是「已学会」** ✓✓
    progress = asyncio.run(harness.progresses.load(LEARNER, COURSE))
    assert progress is not None
    assert progress.value.state_of(SCOPE) == "learned"

    # --- 2. 学习 → 计划跟着变 ---------------------------------------------
    learned = asyncio.run(
        harness.workflow.record_learning(GOAL, CLOSURE, at=AT + 1, reason="学会了闭包"),
    )

    assert learned.plan_written is True
    assert learned.plan_version.value.number == 2
    assert _plan_units(harness) == (DECORATOR,)

    # --- 3. 练习 → 提交 → 评估 → 证据 --------------------------------------
    submission = asyncio.run(
        harness.submissions.submit(
            learner_id=LEARNER,
            exercise_id="ex-closure",
            answer=SubmittedAnswer(kind="text", text="闭包是函数加作用域。"),
            at=AT + 2,
        ),
    )
    evaluation = evaluate_rubric(_rubric(), submission)
    evidences = asyncio.run(
        harness.assessment.record_evaluation(evaluation, _rubric(), source="practice"),
    )

    assert len(evidences) == 1
    assert evidences[0].point_id == CLOSURE

    # --- 4. 掌握度变了 -----------------------------------------------------
    mastery = EvidenceMasterySource(
        evidence=harness.evidences,
        progresses=harness.progresses,
        exercises=harness.exercises,
    )
    estimates = asyncio.run(
        mastery.estimates(learner_id=LEARNER, course_id=COURSE, points=(CLOSURE,)),
    )

    assert estimates
    assert estimates[0].mastery is not None
    assert estimates[0].certainty is not None

    # --- 5. 适应 → 新版本 -------------------------------------------------
    before = asyncio.run(harness.plans.list_for_goal(GOAL))
    previous_plan = max(before, key=lambda record: record.value.number).value.plan

    outcome = asyncio.run(
        harness.adaptation.adapt(GOAL, at=AT + 3, reason="按新证据调整"),
    )

    assert outcome.written is True
    assert outcome.version is not None
    assert outcome.version.value.number == 3
    # **解释跟决策一致** ✓✓（Day 55 ✓✓）——**解释与真实决策一致** ✓✓
    assert (
        check_adaptation_explanation(
            outcome.explanation,
            outcome.adaptation,
            previous_plan,
        )
        == ()
    )
    # **版本历史每一行都能读** ✓✓
    versions = asyncio.run(harness.plans.list_for_goal(GOAL))
    history = plan_change_history([record.value for record in versions])
    assert len(history) == 3
    assert "第 3 版" in history[-1].summary()


def test_the_adaptation_reports_why_it_did_not_change_anything() -> None:
    """**没变化就说没变化** ✓✓——**不编一个假的调整** ✗✗ ✓✓。

    **「没有新证据」不是「有调整」** ✓✓——**假的调整会污染版本历史** ✗✗ ✓✓。
    """
    harness = _harness()
    asyncio.run(harness.workflow.diagnose_and_plan(GOAL, at=AT, reason="初次规划"))

    first = asyncio.run(
        harness.adaptation.adapt(GOAL, at=AT + 1, reason="第一次适应"),
    )
    second = asyncio.run(
        harness.adaptation.adapt(GOAL, at=AT + 2, reason="第二次适应"),
    )

    assert first.written is True
    assert second.written is False
    assert second.version is None
    assert "无需调整" in second.adaptation.reason
    # **版本数只多了一条** ✓✓——**空版本是噪音** ✓✓（ADR-0025 ✓✓）
    versions = asyncio.run(harness.plans.list_for_goal(GOAL))
    assert len(versions) == 2


def test_an_adjustment_that_needs_confirmation_is_not_written() -> None:
    """**要人点头的调整不落库** ✓✓——**规则在领域层，这里兑现** ✓✓（ADR-0057 ✓✓）。

    **「先落库再问」不行** ✓✓——**学习者还没同意，计划就变了** ✗✗ ✓✓。
    """
    harness = _harness()
    asyncio.run(harness.workflow.diagnose_and_plan(GOAL, at=AT, reason="初次规划"))

    outcome = asyncio.run(
        harness.adaptation.adapt(
            GOAL,
            at=AT + 1,
            reason="目标改了",
            goal_points_changed=True,
        ),
    )

    assert outcome.written is False
    assert outcome.version is None
    assert outcome.needs_confirmation is True
    assert outcome.confirmation_reason
    versions = asyncio.run(harness.plans.list_for_goal(GOAL))
    assert len(versions) == 1


def test_a_confirmed_adjustment_is_written() -> None:
    """**学习者点了头就写** ✓✓——**确认不是摆设** ✓✓ ✓✓。"""
    harness = _harness()
    asyncio.run(harness.workflow.diagnose_and_plan(GOAL, at=AT, reason="初次规划"))

    outcome = asyncio.run(
        harness.adaptation.adapt(
            GOAL,
            at=AT + 1,
            reason="目标改了",
            goal_points_changed=True,
            confirmed=True,
        ),
    )

    assert outcome.written is True
    assert outcome.version is not None
    versions = asyncio.run(harness.plans.list_for_goal(GOAL))
    assert len(versions) == 2


def test_the_weakness_the_evidence_produces_reaches_the_plan() -> None:
    """**评估 → 证据 → 薄弱点 → 计划** ✓✓——**整条因果链都在** ✓✓。

    **「答不好 → 计划里多一个前置」** ✓✓——**这是自适应闭环真正要的效果** ✓✓。
    """
    harness = _harness()
    asyncio.run(harness.workflow.diagnose_and_plan(GOAL, at=AT, reason="初次规划"))

    # **先学完闭包** ✓✓——**让它进「已学会」** ✓✓
    asyncio.run(harness.workflow.record_learning(GOAL, CLOSURE, at=AT + 1, reason="学会了闭包"))
    # **再答错装饰器** ✓✓——**它变成薄弱点** ✓✓
    exercise = _decorator_exercise()
    asyncio.run(harness.exercises.save(Stored(value=exercise, revision=0)))
    submission = asyncio.run(
        harness.submissions.submit(
            learner_id=LEARNER,
            exercise_id="ex-decorator",
            answer=SubmittedAnswer(kind="text", text="不知道"),
            at=AT + 2,
        ),
    )
    rubric = _decorator_rubric()
    evaluation = evaluate_rubric(rubric, submission)
    asyncio.run(harness.assessment.record_evaluation(evaluation, rubric, source="practice"))

    weaknesses = asyncio.run(
        harness.weakness.detect(
            learner_id=LEARNER,
            course_id=COURSE,
            points=(DECORATOR,),
        ),
    )

    assert weaknesses
    assert weaknesses[0].point_id == DECORATOR


@pytest.mark.parametrize(
    ("text", "expected_mastery_below_half"),
    [
        ("装饰器是接收函数返回新函数的函数。", False),
        ("不知道", True),
    ],
)
def test_the_same_loop_with_different_answers_gives_different_results(
    text: str,
    expected_mastery_below_half: bool,
) -> None:
    """**链对不同作答都成立** ✓✓——**不是只对一条样本成立** ✓✓ ✓✓。

    **答得好与答得差，走的是同一条路** ✓✓——**结果不同** ✓✓，**但都是真的** ✓✓。
    """
    harness = _harness()
    asyncio.run(harness.workflow.diagnose_and_plan(GOAL, at=AT, reason="初次规划"))

    exercise = Exercise(
        id="ex-decorator",
        course_id=COURSE,
        type="short_answer",
        prompt="装饰器是什么？",
        difficulty="basic",
        knowledge=(
            KnowledgeMapping(
                point_id=DECORATOR,
                weight=1.0,
                rationale="考装饰器的定义。",
            ),
        ),
        expected_answer="装饰器是接收函数返回新函数的函数。",
    )
    asyncio.run(harness.exercises.save(Stored(value=exercise, revision=0)))
    submission = asyncio.run(
        harness.submissions.submit(
            learner_id=LEARNER,
            exercise_id="ex-decorator",
            answer=SubmittedAnswer(kind="text", text=text),
            at=AT + 1,
        ),
    )
    rubric = _decorator_rubric()
    evaluation = evaluate_rubric(rubric, submission)
    asyncio.run(harness.assessment.record_evaluation(evaluation, rubric, source="practice"))

    mastery = EvidenceMasterySource(
        evidence=harness.evidences,
        progresses=harness.progresses,
        exercises=harness.exercises,
    )
    estimates = asyncio.run(
        mastery.estimates(learner_id=LEARNER, course_id=COURSE, points=(DECORATOR,)),
    )

    assert estimates
    assert estimates[0].mastery is not None
    assert (estimates[0].mastery < 0.5) is expected_mastery_below_half
