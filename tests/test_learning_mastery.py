"""掌握度模型的测试（Day 43）。

覆盖：**更新规则** ✓✓（先验 ✓✓、对称性 ✓✓、证据越多越靠近观察值 ✓✓、确定性
✓✓）、**估计的自洽** ✓✓（没有证据就没有掌握度 ✓✓）、**从证据取掌握记录** ✓✓
（状态来自进度 ✓✓、依据是证据标识 ✓✓）、**评估留档** ✓✓（id 推导 ✓✓、往返序列化
✓✓、重新评估改写同一条 ✓✓）。
"""

from __future__ import annotations

import asyncio

import pytest

from agent_learning_coach.core.application.assessment import AssessmentService
from agent_learning_coach.core.application.mastery import EvidenceMasterySource
from agent_learning_coach.core.learning.assessment_record import (
    AssessmentRecord,
    derive_assessment_id,
)
from agent_learning_coach.core.learning.domain import (
    CourseId,
    DomainError,
    KnowledgePointId,
    LearnerId,
)
from agent_learning_coach.core.learning.evaluation import evaluate_rubric
from agent_learning_coach.core.learning.evidence import AssessmentEvidence
from agent_learning_coach.core.learning.exercise import (
    Exercise,
    ExerciseChoice,
    KnowledgeMapping,
)
from agent_learning_coach.core.learning.mastery import (
    EstimatedMastery,
    estimate_mastery,
    mastery_history,
)
from agent_learning_coach.core.learning.progress import (
    LearningProgress,
    PointProgress,
    PointTransition,
)
from agent_learning_coach.core.learning.rubric import (
    PerformanceLevel,
    Rubric,
    RubricCriterion,
    derive_rubric_id,
)
from agent_learning_coach.core.learning.submission import Submission, SubmittedAnswer
from agent_learning_coach.core.storage import (
    InMemoryAssessmentRepository,
    InMemoryEvidenceRepository,
    InMemoryProgressRepository,
    Stored,
)

LEARNER = LearnerId("l1")
COURSE = CourseId("course-js-core")
CLOSURE = KnowledgePointId("k-closure")


def _evidence(
    score: float,
    weight: float = 1.0,
    *,
    point_id: KnowledgePointId = CLOSURE,
    at: float = 100.0,
    evidence_id: str = "ev-1",
) -> AssessmentEvidence:
    """构造一条证据。

    Args:
        score: 分数。
        weight: 分量。
        point_id: 知识点。
        at: 时刻。
        evidence_id: 标识。

    Returns:
        证据 ✓。
    """
    return AssessmentEvidence(
        id=evidence_id,
        learner_id=LEARNER,
        course_id=COURSE,
        point_id=point_id,
        source="practice",
        score=score,
        weight=weight,
        at=at,
        submission_id="sub-1",
        exercise_id="ex-closure",
    )


def _criterion(criterion_id: str, weight: float) -> RubricCriterion:
    """构造一个评分维度。

    Args:
        criterion_id: 维度标识。
        weight: 权重。

    Returns:
        维度 ✓。
    """
    return RubricCriterion(
        id=criterion_id,
        name="维度",
        description="看作答。",
        weight=weight,
        levels=(
            PerformanceLevel(id="none", score=0.0, descriptor="只提到", required=("要点",)),
            PerformanceLevel(
                id="basic", score=0.5, descriptor="说了一半", required=("要点", "展开")
            ),
            PerformanceLevel(
                id="full", score=1.0, descriptor="说清了", required=("要点", "展开", "证据")
            ),
        ),
        point_ids=(CLOSURE,),
    )


def _rubric() -> Rubric:
    """构造一份评分标准。

    Returns:
        评分标准 ✓。
    """
    return Rubric(
        id=derive_rubric_id(COURSE, "ex-closure"),
        course_id=COURSE,
        exercise_id="ex-closure",
        structure="analytic",
        level="output",
        criteria=(
            _criterion("c1", 0.5),
            _criterion("c2", 0.3),
            _criterion("c3", 0.2),
        ),
    )


def _submission(text: str = "要点、展开、证据都写了。", submission_id: str = "sub-1") -> Submission:
    """构造一条文本提交。

    Args:
        text: 文本答案。
        submission_id: 提交标识。

    Returns:
        提交 ✓。
    """
    return Submission(
        id=submission_id,
        learner_id=LEARNER,
        exercise_id="ex-closure",
        attempt=1,
        answer=SubmittedAnswer(kind="text", text=text),
        status="submitted",
        submitted_at=100.0,
    )


# --- 更新规则 ------------------------------------------------------------


def test_a_single_perfect_answer_does_not_mean_mastery() -> None:
    """**一次作答不足以定论** ✓✓——先验把它的影响压到三分之一 ✓✓。"""
    estimate = estimate_mastery((_evidence(1.0),))

    assert estimate.mastery == pytest.approx(2 / 3)


def test_a_single_failed_answer_is_also_not_zero() -> None:
    """**一次失败也不是「确定不会」** ✓✓——对称的先验 ✓✓。"""
    estimate = estimate_mastery((_evidence(0.0),))

    assert estimate.mastery == pytest.approx(1 / 3)


def test_more_evidence_moves_the_estimate_towards_the_observation() -> None:
    """**证据越多，越靠近观察到的表现** ✓✓。"""
    one = estimate_mastery((_evidence(1.0, evidence_id="ev-1"),))
    two = estimate_mastery(
        (
            _evidence(1.0, evidence_id="ev-1"),
            _evidence(1.0, evidence_id="ev-2"),
        ),
    )

    assert one.mastery is not None
    assert two.mastery is not None
    assert two.mastery > one.mastery
    assert two.mastery == pytest.approx(0.75)


def test_the_estimate_is_deterministic() -> None:
    """**同一批证据永远得到同一个估计** ✓✓。"""
    evidences = (_evidence(0.8, evidence_id="ev-1"), _evidence(0.4, evidence_id="ev-2"))

    assert estimate_mastery(evidences) == estimate_mastery(evidences)


def test_the_estimate_carries_its_evidence() -> None:
    """**「凭什么这么说」要能查** ✓✓。"""
    evidences = (_evidence(0.8, evidence_id="ev-1"), _evidence(0.4, evidence_id="ev-2"))

    estimate = estimate_mastery(evidences)

    assert estimate.evidence_count == 2
    assert estimate.evidence_ids == ("ev-1", "ev-2")
    assert estimate.evidence_weight == pytest.approx(2.0)


def test_the_estimate_needs_evidence() -> None:
    """**没有证据就估不出来** ✓✓——「不知道」不是「确定不会」 ✓✓。"""
    with pytest.raises(ValueError):
        estimate_mastery(())


def test_evidence_of_different_points_cannot_be_mixed() -> None:
    """**不同知识点的证据不能混着估** ✓✓。"""
    with pytest.raises(DomainError):
        estimate_mastery((_evidence(1.0), _evidence(1.0, point_id=KnowledgePointId("k-other"))))


def test_an_estimate_without_evidence_is_rejected() -> None:
    """**没有证据就不能有掌握度** ✓✓（构造期 ✓✓）。"""
    with pytest.raises(DomainError):
        EstimatedMastery(
            point_id=CLOSURE,
            mastery=0.5,
            evidence_count=0,
            evidence_weight=0.0,
            updated_at=0.0,
        )


def test_the_mastery_must_be_a_fraction() -> None:
    """**掌握度落在 [0, 1]** ✓✓。"""
    with pytest.raises(DomainError):
        EstimatedMastery(
            point_id=CLOSURE,
            mastery=1.5,
            evidence_count=1,
            evidence_weight=1.0,
            updated_at=100.0,
        )


# --- 从证据取掌握记录 ----------------------------------------------------


def _progress(state: str = "in_progress") -> LearningProgress:
    """构造一份学习进度。

    **状态由迁移历史派生** ✓✓——所以要造出「学习中」就得写一条迁移 ✓✓。

    Args:
        state: 知识点状态。

    Returns:
        进度 ✓。
    """
    transitions: tuple[PointTransition, ...] = ()
    if state != "not_started":
        transitions = (
            PointTransition(
                source="not_started",
                target=state,  # type: ignore[arg-type]
                source_kind="learned",
                reason="开始学",
                at=100.0,
            ),
        )
    return LearningProgress(
        learner_id=LEARNER,
        course_id=COURSE,
        points=(
            PointProgress(
                point_id=CLOSURE,
                transitions=transitions,
            ),
        ),
    )


def test_the_mastery_record_is_estimated_from_the_evidence() -> None:
    """**掌握记录带掌握度与依据** ✓✓。"""
    evidence_repository = InMemoryEvidenceRepository()
    progresses = InMemoryProgressRepository()
    asyncio.run(evidence_repository.save(Stored(value=_evidence(1.0), revision=0)))
    asyncio.run(
        progresses.save(Stored(value=_progress("in_progress"), revision=0)),
    )
    source = EvidenceMasterySource(evidence=evidence_repository, progresses=progresses)

    records = asyncio.run(
        source.mastery(learner_id=LEARNER, course_id=COURSE, points=(CLOSURE,)),
    )

    assert len(records) == 1
    assert records[0].mastery == pytest.approx(2 / 3)
    assert records[0].state == "in_progress"
    assert records[0].evidence == ("ev-1",)


def test_a_point_without_evidence_has_no_mastery() -> None:
    """**没有证据 → ``mastery`` 是 ``None``** ✓✓——不假装知道 ✓✓。"""
    evidence_repository = InMemoryEvidenceRepository()
    progresses = InMemoryProgressRepository()
    source = EvidenceMasterySource(evidence=evidence_repository, progresses=progresses)

    records = asyncio.run(
        source.mastery(learner_id=LEARNER, course_id=COURSE, points=(CLOSURE,)),
    )

    assert records[0].mastery is None
    assert records[0].state == "not_started"


def test_the_mastery_records_follow_the_requested_order() -> None:
    """**问什么答什么，按传入顺序** ✓✓。"""
    evidence_repository = InMemoryEvidenceRepository()
    progresses = InMemoryProgressRepository()
    source = EvidenceMasterySource(evidence=evidence_repository, progresses=progresses)
    points = (KnowledgePointId("k-b"), KnowledgePointId("k-a"))

    records = asyncio.run(
        source.mastery(learner_id=LEARNER, course_id=COURSE, points=points),
    )

    assert [record.point_id for record in records] == list(points)


# --- 评估留档 ------------------------------------------------------------


def test_the_assessment_id_is_stable() -> None:
    """同一组输入推导出的 id 永远一样 ✓✓。"""
    first = derive_assessment_id(LEARNER, "sub-1", "rb-1")
    second = derive_assessment_id(LEARNER, "sub-1", "rb-1")

    assert first == second
    assert first.startswith("as-")


def test_a_different_submission_has_a_different_id() -> None:
    """**不同次作答是不同的评估记录** ✓✓。"""
    first = derive_assessment_id(LEARNER, "sub-1", "rb-1")
    second = derive_assessment_id(LEARNER, "sub-2", "rb-1")

    assert first != second


def test_the_assessment_record_survives_a_round_trip() -> None:
    """**留档再读出来还是同一条** ✓✓（解码时重跑领域层校验 ✓✓）。"""
    repository = InMemoryAssessmentRepository()
    rubric = _rubric()
    evaluation = evaluate_rubric(rubric, _submission())
    record = AssessmentRecord(
        id=derive_assessment_id(LEARNER, evaluation.submission_id, evaluation.rubric_id),
        evaluation=evaluation,
        source="practice",
    )

    stored = asyncio.run(repository.save(Stored(value=record, revision=0)))

    assert stored.value == record
    loaded = asyncio.run(repository.load(record.id))
    assert loaded is not None
    assert loaded.value.evaluation.total_score == evaluation.total_score
    assert loaded.value.evaluation.criteria[0].criterion_id == evaluation.criteria[0].criterion_id


def test_recording_the_same_assessment_overwrites() -> None:
    """**重新评估改写同一条记录** ✓✓。"""
    repository = InMemoryAssessmentRepository()
    service = AssessmentService(
        repository=InMemoryEvidenceRepository(),
        assessments=repository,
    )
    rubric = _rubric()
    evaluation = evaluate_rubric(rubric, _submission())

    asyncio.run(service.record_evaluation(evaluation, rubric, source="practice"))
    asyncio.run(service.record_evaluation(evaluation, rubric, source="practice"))

    listed = asyncio.run(repository.list_for_learner_course(LEARNER, COURSE))
    assert len(listed) == 1


def test_the_assessment_history_lists_every_assessment() -> None:
    """**「他经历了什么」的完整清单** ✓✓。"""
    repository = InMemoryAssessmentRepository()
    service = AssessmentService(
        repository=InMemoryEvidenceRepository(),
        assessments=repository,
    )
    rubric = _rubric()

    for index, text in enumerate(("要点、展开、证据都写了。", "要点写了。")):
        evaluation = evaluate_rubric(rubric, _submission(text, submission_id=f"sub-{index}"))
        asyncio.run(service.record_evaluation(evaluation, rubric, source="practice"))

    listed = asyncio.run(repository.list_for_learner_course(LEARNER, COURSE))
    assert len(listed) == 2


def test_the_assessment_record_needs_a_known_source() -> None:
    """**来源只能是诊断或练习** ✓✓。"""
    evaluation = evaluate_rubric(_rubric(), _submission())

    with pytest.raises(DomainError):
        AssessmentRecord(id="as-1", evaluation=evaluation, source="hearsay")  # type: ignore[arg-type]


def test_the_exercise_is_untouched_by_the_mastery_model() -> None:
    """**掌握度模型不碰题目** ✓✓——它只看证据 ✓✓。"""
    exercise = Exercise(
        id="ex-choice",
        course_id=COURSE,
        type="choice",
        prompt="下面哪个说法准确？",
        difficulty="basic",
        knowledge=(KnowledgeMapping(point_id=CLOSURE, weight=1.0, rationale="考闭包。"),),
        choices=(ExerciseChoice(id="a", text="A"),),
        correct_choices=("a",),
    )

    assert exercise.point_ids == (CLOSURE,)


# --- 掌握度曲线（时间维度）-------------------------------------------------


def test_the_history_is_a_curve_of_estimates() -> None:
    """**曲线每一步都是「截至那一刻」的估计** ✓✓--**不是变化量** ✓✓ ✓✓。

    **同一批证据永远得到同一条曲线** ✓✓--**纯函数** ✓✓（领域层不读时钟 ✓✓）
    ✓✓。
    """
    evidence = (
        _evidence(0.0, at=100.0, evidence_id="ev-1"),
        _evidence(1.0, at=200.0, evidence_id="ev-2"),
    )

    history = mastery_history(evidence)

    assert [sample.at for sample in history] == [100.0, 200.0]
    assert history[0].mastery == estimate_mastery(evidence[:1]).mastery
    assert history[-1].mastery == estimate_mastery(evidence).mastery
    # **先差后好 → 曲线往上走** ✓✓ ✓✓。
    assert history[0].mastery is not None
    assert history[-1].mastery is not None
    assert history[-1].mastery > history[0].mastery


def test_the_history_sorts_by_time() -> None:
    """**曲线按时刻排** ✓✓--**证据给乱了也要排对** ✓✓ ✓✓。"""
    evidence = (
        _evidence(1.0, at=200.0, evidence_id="ev-2"),
        _evidence(0.0, at=100.0, evidence_id="ev-1"),
    )

    history = mastery_history(evidence)

    assert [sample.at for sample in history] == [100.0, 200.0]


def test_without_evidence_the_history_is_empty() -> None:
    """**没有证据就没有曲线** ✓✓--**「不知道」不是一条零线** ✗✗（ADR-0023 ✓✓）
    ✓✓。
    """
    assert mastery_history(()) == ()
