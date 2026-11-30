"""评估链路的端到端测试（Day 46）。

**一条链走完** ✓✓：题目 → 提交 → 评估 → 证据 → 掌握度 → 薄弱点 ✓✓。

**为什么要有它** ✓✓：前面的测试都只测一段 ✓✓——**段与段接错了没人知道**
✓✓。**这条链就是 Phase 3 的机制** ✓✓——**它通了，机制就有了** ✓✓ ✓✓。
"""

from __future__ import annotations

import asyncio

import pytest

from agent_learning_coach.core.application.assessment import AssessmentService
from agent_learning_coach.core.application.mastery import EvidenceMasterySource
from agent_learning_coach.core.application.submission import SubmissionService
from agent_learning_coach.core.application.weakness import WeaknessService
from agent_learning_coach.core.learning.domain import (
    Course,
    CourseId,
    KnowledgePoint,
    KnowledgePointId,
    KnowledgeRelation,
    KnowledgeStructure,
    LearnerId,
)
from agent_learning_coach.core.learning.evaluation import evaluate_rubric
from agent_learning_coach.core.learning.exercise import (
    Exercise,
    KnowledgeMapping,
)
from agent_learning_coach.core.learning.rubric import (
    PerformanceLevel,
    Rubric,
    RubricCriterion,
    derive_rubric_id,
)
from agent_learning_coach.core.learning.submission import SubmittedAnswer
from agent_learning_coach.core.storage import (
    InMemoryAssessmentRepository,
    InMemoryCourseRepository,
    InMemoryEvidenceRepository,
    InMemoryExerciseRepository,
    InMemoryProgressRepository,
    InMemorySubmissionRepository,
    Stored,
)

LEARNER = LearnerId("l1")
COURSE = CourseId("course-js-core")
CLOSURE = KnowledgePointId("k-closure")
SCOPE = KnowledgePointId("k-scope")


def _exercise() -> Exercise:
    """构造一道题 ✓✓。

    Returns:
        题目 ✓✓。
    """
    return Exercise(
        id="ex-closure",
        course_id=COURSE,
        type="short_answer",
        prompt="什么是闭包？",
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
                    PerformanceLevel(id="none", score=0.0, descriptor="只提到", required=("闭包",)),
                    PerformanceLevel(
                        id="basic",
                        score=0.5,
                        descriptor="说了一半",
                        required=("闭包", "定义"),
                    ),
                    PerformanceLevel(
                        id="full",
                        score=1.0,
                        descriptor="说清了",
                        required=("闭包", "定义", "作用域"),
                    ),
                ),
                point_ids=(CLOSURE,),
            ),
        ),
    )


def _course() -> Course:
    """构造一门课——**「作用域」是「闭包」的前置** ✓✓。

    Returns:
        课程 ✓✓。
    """
    return Course(
        id=COURSE,
        title="JS 核心",
        structure=KnowledgeStructure(
            points=(
                KnowledgePoint(id=CLOSURE, title="闭包", summary="函数加作用域。"),
                KnowledgePoint(id=SCOPE, title="作用域", summary="变量可见的范围。"),
            ),
            relations=(KnowledgeRelation(kind="requires", source=CLOSURE, target=SCOPE),),
        ),
    )


def _chain() -> tuple[AssessmentService, WeaknessService, SubmissionService]:
    """把整条链搭起来 ✓✓。

    Returns:
        (评估服务, 薄弱点服务, 提交服务) ✓✓。
    """
    exercise_repository = InMemoryExerciseRepository()
    asyncio.run(exercise_repository.save(Stored(value=_exercise(), revision=0)))
    course_repository = InMemoryCourseRepository()
    asyncio.run(course_repository.save(Stored(value=_course(), revision=0)))
    evidence_repository = InMemoryEvidenceRepository()
    progress_repository = InMemoryProgressRepository()
    assessment = AssessmentService(
        repository=evidence_repository,
        assessments=InMemoryAssessmentRepository(),
        progresses=progress_repository,
    )
    submissions = SubmissionService(
        repository=InMemorySubmissionRepository(),
        exercises=exercise_repository,
    )
    weakness = WeaknessService(
        estimates=EvidenceMasterySource(
            evidence=evidence_repository,
            progresses=progress_repository,
            exercises=exercise_repository,
        ),
        courses=course_repository,
    )
    return assessment, weakness, submissions


def test_the_whole_chain_carries_one_answer_to_a_weakness() -> None:
    """**一条链走完** ✓✓：提交 → 评估 → 证据 → 掌握度 → 薄弱点 ✓✓ ✓✓。"""
    assessment, weakness, submissions = _chain()

    submission = asyncio.run(
        submissions.submit(
            learner_id=LEARNER,
            exercise_id="ex-closure",
            answer=SubmittedAnswer(kind="text", text="闭包是函数加作用域。"),
        ),
    )
    evaluation = evaluate_rubric(_rubric(), submission)
    evidences = asyncio.run(
        assessment.record_evaluation(evaluation, _rubric(), source="practice"),
    )

    assert len(evidences) == 1
    assert evidences[0].point_id == CLOSURE

    weaknesses = asyncio.run(
        weakness.detect(learner_id=LEARNER, course_id=COURSE, points=(CLOSURE,)),
    )

    assert len(weaknesses) == 1
    assert weaknesses[0].point_id == CLOSURE
    assert weaknesses[0].mastery < 0.5
    assert weaknesses[0].certainty is not None
    assert weaknesses[0].evidence == (evidences[0].id,)


def test_a_good_answer_does_not_show_up_as_a_weakness() -> None:
    """**答得好 → 不是薄弱点** ✓✓——**评估结果真的会改变结论** ✓✓ ✓✓。"""
    assessment, weakness, submissions = _chain()

    submission = asyncio.run(
        submissions.submit(
            learner_id=LEARNER,
            exercise_id="ex-closure",
            answer=SubmittedAnswer(
                kind="text",
                text="闭包的定义是函数加上它定义时的作用域。",
            ),
        ),
    )
    evaluation = evaluate_rubric(_rubric(), submission)
    asyncio.run(assessment.record_evaluation(evaluation, _rubric(), source="practice"))

    weaknesses = asyncio.run(
        weakness.detect(learner_id=LEARNER, course_id=COURSE, points=(CLOSURE,)),
    )

    assert weaknesses == ()


def test_the_same_answer_twice_does_not_count_twice() -> None:
    """**同答案同过程是幂等的** ✓✓——**证据不会被数两次** ✓✓ ✓✓。"""
    assessment, weakness, submissions = _chain()

    for _ in range(2):
        submission = asyncio.run(
            submissions.submit(
                learner_id=LEARNER,
                exercise_id="ex-closure",
                answer=SubmittedAnswer(kind="text", text="闭包是函数加作用域。"),
            ),
        )
        evaluation = evaluate_rubric(_rubric(), submission)
        asyncio.run(assessment.record_evaluation(evaluation, _rubric(), source="practice"))

    weaknesses = asyncio.run(
        weakness.detect(learner_id=LEARNER, course_id=COURSE, points=(CLOSURE,)),
    )

    assert len(weaknesses) == 1
    assert len(weaknesses[0].evidence) == 1


def test_the_evidence_and_the_weakness_agree_on_the_point() -> None:
    """**证据落在哪个点，薄弱点就在哪个点** ✓✓——**点的作用域没串** ✓✓ ✓✓。"""
    assessment, weakness, submissions = _chain()

    submission = asyncio.run(
        submissions.submit(
            learner_id=LEARNER,
            exercise_id="ex-closure",
            answer=SubmittedAnswer(kind="text", text="闭包是函数加作用域。"),
        ),
    )
    evaluation = evaluate_rubric(_rubric(), submission)
    evidences = asyncio.run(
        assessment.record_evaluation(evaluation, _rubric(), source="practice"),
    )

    weaknesses = asyncio.run(
        weakness.detect(
            learner_id=LEARNER,
            course_id=COURSE,
            points=(CLOSURE, SCOPE),
        ),
    )

    assert [item.point_id for item in weaknesses] == [CLOSURE]
    assert SCOPE not in {item.point_id for item in weaknesses}
    assert evidences[0].point_id == CLOSURE


def test_the_chain_is_reproducible() -> None:
    """**同样的输入，同样的结论** ✓✓——**整条链是确定的** ✓✓ ✓✓。"""
    first_chain = _chain()
    second_chain = _chain()

    for assessment, _weakness, submissions in (first_chain, second_chain):
        submission = asyncio.run(
            submissions.submit(
                learner_id=LEARNER,
                exercise_id="ex-closure",
                answer=SubmittedAnswer(kind="text", text="闭包是函数加作用域。"),
            ),
        )
        evaluation = evaluate_rubric(_rubric(), submission)
        asyncio.run(assessment.record_evaluation(evaluation, _rubric(), source="practice"))

    first = asyncio.run(
        first_chain[1].detect(learner_id=LEARNER, course_id=COURSE, points=(CLOSURE,)),
    )
    second = asyncio.run(
        second_chain[1].detect(learner_id=LEARNER, course_id=COURSE, points=(CLOSURE,)),
    )

    assert first == second


def test_an_undecided_judgement_produces_no_evidence() -> None:
    """**判不了就没有证据** ✓✓——**链上最关键的一环** ✓✓（ADR-0023 ✓✓）。

    **判不了不能折算成「没掌握」** ✓✓——**否则一次瞎猜会写进学习者档案** ✓✓。
    """
    assessment, weakness, submissions = _chain()

    submission = asyncio.run(
        submissions.submit(
            learner_id=LEARNER,
            exercise_id="ex-closure",
            answer=SubmittedAnswer(kind="text", text="闭包是函数加作用域。"),
        ),
    )
    evaluation = evaluate_rubric(_rubric(), submission)
    undecided = evaluation.__class__(
        learner_id=evaluation.learner_id,
        course_id=evaluation.course_id,
        exercise_id=evaluation.exercise_id,
        at=evaluation.at,
        submission_id=evaluation.submission_id,
        rubric_id=evaluation.rubric_id,
        total_score=0.0,
        criteria=(),
        feedback=(),
        evaluator=evaluation.evaluator,
    )
    asyncio.run(assessment.record_evaluation(undecided, _rubric(), source="practice"))

    weaknesses = asyncio.run(
        weakness.detect(learner_id=LEARNER, course_id=COURSE, points=(CLOSURE,)),
    )

    assert weaknesses == ()


def test_the_chain_writes_the_assessment_back_to_the_progress() -> None:
    """**评估结果回写进度** ✓✓——**闭环的回头路** ✓✓ ✓✓。

    **这是 Phase 3 最后一块拼图** ✓✓：**练习 → 评估 → 证据 → 掌握度 → 薄弱点**
    ✓✓，**再加上这一条回头路** ✓✓，**闭环才真的闭上** ✓✓ ✓✓。
    """
    assessment, weakness, submissions = _chain()
    progresses = assessment.progresses
    assert progresses is not None

    submission = asyncio.run(
        submissions.submit(
            learner_id=LEARNER,
            exercise_id="ex-closure",
            answer=SubmittedAnswer(
                kind="text",
                text="闭包的定义是函数加上它定义时的作用域。",
            ),
        ),
    )
    evaluation = evaluate_rubric(_rubric(), submission)
    asyncio.run(assessment.record_evaluation(evaluation, _rubric(), source="practice"))

    record = asyncio.run(progresses.load(LEARNER, COURSE))
    assert record is not None
    point = record.value.point(CLOSURE)
    assert point is not None
    assert point.state == "learned"

    # **掌握度与进度不矛盾** ✓✓——**答得好就不是薄弱点** ✓✓
    weaknesses = asyncio.run(
        weakness.detect(learner_id=LEARNER, course_id=COURSE, points=(CLOSURE,)),
    )
    assert weaknesses == ()


def test_the_weakness_can_be_explained() -> None:
    """**判断要能解释** ✓✓——**依据能一路查回去** ✓✓ ✓✓。"""
    assessment, weakness, submissions = _chain()

    submission = asyncio.run(
        submissions.submit(
            learner_id=LEARNER,
            exercise_id="ex-closure",
            answer=SubmittedAnswer(kind="text", text="闭包是函数加作用域。"),
        ),
    )
    evaluation = evaluate_rubric(_rubric(), submission)
    asyncio.run(assessment.record_evaluation(evaluation, _rubric(), source="practice"))

    text = asyncio.run(weakness.explain(learner_id=LEARNER, course_id=COURSE, points=(CLOSURE,)))

    assert "闭包" in text
    assert "掌握度" in text
    assert "依据" in text


@pytest.mark.parametrize(
    ("text", "expected_weakness"),
    [
        ("闭包是函数加作用域。", True),
        ("闭包的定义是函数加上作用域。", False),
    ],
)
def test_the_chain_handles_both_answers(text: str, expected_weakness: bool) -> None:
    """**链对不同作答都成立** ✓✓——**不是只对一条样本成立** ✓✓ ✓✓。

    **答得弱的进薄弱点，答得好的不进** ✓✓——**评估结果真的改变结论** ✓✓ ✓✓。
    """
    assessment, weakness, submissions = _chain()

    submission = asyncio.run(
        submissions.submit(
            learner_id=LEARNER,
            exercise_id="ex-closure",
            answer=SubmittedAnswer(kind="text", text=text),
        ),
    )
    evaluation = evaluate_rubric(_rubric(), submission)
    asyncio.run(assessment.record_evaluation(evaluation, _rubric(), source="practice"))

    weaknesses = asyncio.run(
        weakness.detect(learner_id=LEARNER, course_id=COURSE, points=(CLOSURE,)),
    )

    assert len(weaknesses) == (1 if expected_weakness else 0)
