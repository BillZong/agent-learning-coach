"""薄弱点识别的测试（Day 45）。

覆盖：**谁算薄弱** ✓✓（有证据 ✓✓、掌握度低于先验中点 ✓✓、有置信度 ✓✓）、**排序**
✓✓（紧急度 ✓✓、根因优先 ✓✓、确定性 ✓✓）、**前置检查** ✓✓（阻塞 ✓✓、下游 ✓✓、
不知道的前置不算 ✓✓）、**解释** ✓✓（依据 ✓✓、前置提示 ✓✓）、**应用层** ✓✓（接线
✓✓、标题 ✓✓）。
"""

from __future__ import annotations

import asyncio

import pytest

from agent_learning_coach.core.application.mastery import EvidenceMasterySource
from agent_learning_coach.core.application.weakness import WeaknessService
from agent_learning_coach.core.learning.domain import (
    Course,
    CourseId,
    DomainError,
    KnowledgePoint,
    KnowledgePointId,
    KnowledgeRelation,
    KnowledgeStructure,
    LearnerId,
)
from agent_learning_coach.core.learning.evidence import AssessmentEvidence
from agent_learning_coach.core.learning.mastery import EstimatedMastery
from agent_learning_coach.core.learning.weakness import Weakness, detect_weaknesses
from agent_learning_coach.core.storage import (
    InMemoryCourseRepository,
    InMemoryEvidenceRepository,
    InMemoryProgressRepository,
    Stored,
)

LEARNER = LearnerId("l1")
COURSE = CourseId("course-js-core")
CLOSURE = KnowledgePointId("k-closure")
SCOPE = KnowledgePointId("k-scope")


def _estimate(
    point_id: KnowledgePointId,
    mastery: float,
    certainty: float,
    *,
    evidence: tuple[str, ...] = ("ev-1",),
    count: int = 1,
) -> EstimatedMastery:
    """构造一个掌握度估计。

    Args:
        point_id: 知识点。
        mastery: 掌握度。
        certainty: 置信度。
        evidence: 依据标识。
        count: 证据条数。

    Returns:
        估计 ✓。
    """
    return EstimatedMastery(
        point_id=point_id,
        mastery=mastery,
        evidence_count=count,
        evidence_weight=float(count),
        updated_at=100.0,
        certainty=certainty,
        evidence_ids=evidence,
    )


def _structure() -> KnowledgeStructure:
    """构造一个知识结构——**「作用域」是「闭包」的前置** ✓✓。

    Returns:
        知识结构 ✓。
    """
    return KnowledgeStructure(
        points=(
            KnowledgePoint(id=CLOSURE, title="闭包", summary="函数加作用域。"),
            KnowledgePoint(id=SCOPE, title="作用域", summary="变量可见的范围。"),
        ),
        relations=(KnowledgeRelation(kind="requires", source=CLOSURE, target=SCOPE),),
    )


def _course() -> Course:
    """构造一门课。

    Returns:
        课程 ✓。
    """
    return Course(id=COURSE, title="JS 核心", structure=_structure())


def _evidence(
    point_id: KnowledgePointId,
    score: float,
    evidence_id: str,
) -> AssessmentEvidence:
    """构造一条证据。

    Args:
        point_id: 知识点。
        score: 分数。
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
        weight=1.0,
        at=100.0,
        submission_id=f"sub-{evidence_id}",
        exercise_id="ex-closure",
    )


# --- 谁算薄弱 --------------------------------------------------------------


def test_a_point_with_low_mastery_and_evidence_is_weak() -> None:
    """**掌握度低且有证据 → 薄弱** ✓✓。"""
    weaknesses = detect_weaknesses((_estimate(CLOSURE, 0.33, 0.6),))

    assert len(weaknesses) == 1
    assert weaknesses[0].point_id == CLOSURE


def test_a_point_with_high_mastery_is_not_weak() -> None:
    """**掌握度高 → 不是薄弱点** ✓✓。"""
    weaknesses = detect_weaknesses((_estimate(CLOSURE, 0.8, 0.9),))

    assert weaknesses == ()


def test_a_point_without_evidence_is_not_weak() -> None:
    """**没有证据 → 不是薄弱点** ✓✓——**「不知道」不是「弱」** ✓✓。

    **没有证据就没有掌握度** ✓✓——**这是类型的硬约束** ✓✓（构造期就拒绝 ✓✓），
    **所以规则里根本不必再查一遍** ✓✓ ✓✓。
    """
    estimate = EstimatedMastery(
        point_id=CLOSURE,
        mastery=None,
        evidence_count=0,
        evidence_weight=0.0,
        updated_at=0.0,
        certainty=None,
        evidence_ids=(),
    )

    weaknesses = detect_weaknesses((estimate,))

    assert weaknesses == ()


def test_a_point_without_certainty_is_not_actionable() -> None:
    """**没有置信度 → 不可行动** ✓✓——**不算薄弱** ✓✓。"""
    estimate = EstimatedMastery(
        point_id=CLOSURE,
        mastery=0.2,
        evidence_count=1,
        evidence_weight=1.0,
        updated_at=100.0,
        certainty=None,
        evidence_ids=("ev-1",),
    )

    weaknesses = detect_weaknesses((estimate,))

    assert weaknesses == ()


def test_the_weak_line_is_the_prior_midpoint() -> None:
    """**「弱」的线是模型自己的中点** ✓✓——**不是产品阈值** ✓✓。"""
    exactly_half = detect_weaknesses((_estimate(CLOSURE, 0.5, 0.9),))

    assert exactly_half == ()


# --- 排序 ------------------------------------------------------------------


def test_the_urgency_is_the_gap_times_the_certainty() -> None:
    """**紧急度 = (1 − 掌握度) × 置信度** ✓✓。"""
    weaknesses = detect_weaknesses((_estimate(CLOSURE, 0.25, 0.8),))

    assert weaknesses[0].urgency == pytest.approx(0.6)


def test_the_weaknesses_are_sorted_by_urgency() -> None:
    """**按紧急度降序** ✓✓。"""
    weaknesses = detect_weaknesses(
        (
            _estimate(CLOSURE, 0.45, 0.9),
            _estimate(SCOPE, 0.1, 0.9),
        ),
    )

    assert [item.point_id for item in weaknesses] == [SCOPE, CLOSURE]


def test_an_unsure_weakness_ranks_below_a_sure_one() -> None:
    """**同样不会，但我们没把握 → 排后面** ✓✓。

    **「又不会」与「我们又确信」要同时成立** ✓✓——**证据不足就先别动** ✓✓。
    """
    weaknesses = detect_weaknesses(
        (
            _estimate(CLOSURE, 0.1, 0.05),
            _estimate(SCOPE, 0.2, 0.9),
        ),
    )

    assert [item.point_id for item in weaknesses] == [SCOPE, CLOSURE]


def test_the_order_is_deterministic() -> None:
    """**同样的输入 → 同样的顺序** ✓✓（并列按标识升序 ✓✓）。"""
    estimates = (
        _estimate(CLOSURE, 0.3, 0.5),
        _estimate(SCOPE, 0.3, 0.5),
    )

    first = detect_weaknesses(estimates)
    second = detect_weaknesses(estimates)

    assert first == second
    assert [item.point_id for item in first] == sorted(
        [item.point_id for item in first],
        key=str,
    )


# --- 前置检查 --------------------------------------------------------------


def test_a_weakness_whose_prerequisite_is_also_weak_is_a_symptom() -> None:
    """**前置也弱 → 它只是症状** ✓✓。"""
    weaknesses = detect_weaknesses(
        (
            _estimate(CLOSURE, 0.3, 0.8),
            _estimate(SCOPE, 0.2, 0.8),
        ),
        _structure(),
    )

    by_point = {item.point_id: item for item in weaknesses}
    assert by_point[CLOSURE].blocked_by == (SCOPE,)
    assert by_point[CLOSURE].is_root_cause is False
    assert by_point[SCOPE].is_root_cause is True


def test_the_root_cause_comes_first() -> None:
    """**根因优先** ✓✓——**先补前置，否则补了也不稳** ✓✓。"""
    weaknesses = detect_weaknesses(
        (
            _estimate(CLOSURE, 0.05, 0.9),
            _estimate(SCOPE, 0.45, 0.9),
        ),
        _structure(),
    )

    assert [item.point_id for item in weaknesses] == [SCOPE, CLOSURE]


def test_an_unknown_prerequisite_does_not_block() -> None:
    """**不知道的前置不算阻塞** ✓✓——**我们不知道，不等于它有问题** ✓✓。"""
    weaknesses = detect_weaknesses(
        (_estimate(CLOSURE, 0.3, 0.8),),
        _structure(),
    )

    assert weaknesses[0].blocked_by == ()
    assert weaknesses[0].is_root_cause is True


def test_a_weakness_says_what_it_blocks() -> None:
    """**它卡住了哪些点** ✓✓——**补好它能解锁什么** ✓✓。"""
    weaknesses = detect_weaknesses(
        (_estimate(SCOPE, 0.2, 0.8),),
        _structure(),
    )

    assert weaknesses[0].blocking == (CLOSURE,)


def test_without_a_structure_there_is_no_root_cause_order() -> None:
    """**没有知识结构就只按紧急度排** ✓✓——**不知道谁是谁的前置** ✓✓。"""
    weaknesses = detect_weaknesses(
        (
            _estimate(CLOSURE, 0.05, 0.9),
            _estimate(SCOPE, 0.45, 0.9),
        ),
    )

    assert [item.point_id for item in weaknesses] == [CLOSURE, SCOPE]
    assert all(item.is_root_cause for item in weaknesses)


# --- 解释 ------------------------------------------------------------------


def test_the_explanation_says_why() -> None:
    """**「为什么说他弱」要能回答** ✓✓。"""
    weaknesses = detect_weaknesses(
        (
            _estimate(CLOSURE, 0.3, 0.8, evidence=("ev-1", "ev-2")),
            _estimate(SCOPE, 0.2, 0.8, evidence=("ev-3",)),
        ),
        _structure(),
    )
    by_point = {item.point_id: item for item in weaknesses}

    scope = by_point[SCOPE].explain()
    assert "掌握度 0.20" in scope
    assert "置信度 0.80" in scope
    assert "ev-3" in scope
    assert "它自己是缺口" in scope

    closure = by_point[CLOSURE].explain()
    assert "前置也弱" in closure
    assert "先补前置" in closure


def test_the_explanation_uses_titles_when_it_has_them() -> None:
    """**有名字就用名字** ✓✓--**「k-closure」没人看得懂** ✓✓。

    **没有名字就说标识** ✗✗--**别编一个** ✗✗ ✓✓。
    """
    weakness = Weakness(
        point_id=KnowledgePointId("k-closure"),
        mastery=0.2,
        certainty=0.8,
        urgency=0.64,
        blocked_by=(KnowledgePointId("k-scope"),),
        blocking=(KnowledgePointId("k-decorator"),),
    )

    named = weakness.explain({KnowledgePointId("k-scope"): "作用域"})
    unnamed = weakness.explain()

    assert "作用域" in named
    assert "k-scope" not in named
    assert "k-scope" in unnamed


def test_the_weakness_validates_its_numbers() -> None:
    """**数值越界要报错** ✓✓。"""
    with pytest.raises(DomainError):
        Weakness(point_id=CLOSURE, mastery=1.5, certainty=0.5, urgency=0.5)


# --- 应用层 ----------------------------------------------------------------


def _service(*evidences: AssessmentEvidence) -> WeaknessService:
    """构造一个薄弱点服务。

    Args:
        evidences: 证据。

    Returns:
        服务 ✓。
    """
    evidence_repository = InMemoryEvidenceRepository()
    for item in evidences:
        asyncio.run(evidence_repository.save(Stored(value=item, revision=0)))
    course_repository = InMemoryCourseRepository()
    asyncio.run(course_repository.save(Stored(value=_course(), revision=0)))
    return WeaknessService(
        estimates=EvidenceMasterySource(
            evidence=evidence_repository,
            progresses=InMemoryProgressRepository(),
        ),
        courses=course_repository,
    )


def test_the_service_finds_the_weaknesses_from_the_evidence() -> None:
    """**服务从证据一路走到薄弱点** ✓✓。"""
    service = _service(
        _evidence(CLOSURE, 0.0, "ev-1"),
        _evidence(SCOPE, 1.0, "ev-2"),
    )

    weaknesses = asyncio.run(
        service.detect(learner_id=LEARNER, course_id=COURSE),
    )

    assert [item.point_id for item in weaknesses] == [CLOSURE]


def test_the_service_explains_with_the_point_titles() -> None:
    """**解释带标题** ✓✓——「k-closure」没人看得懂 ✓✓。"""
    service = _service(_evidence(CLOSURE, 0.0, "ev-1"))

    text = asyncio.run(service.explain(learner_id=LEARNER, course_id=COURSE))

    assert "闭包" in text
    assert "k-closure" not in text


def test_the_service_reports_nothing_when_there_is_no_weakness() -> None:
    """**没有薄弱点就说没有** ✓✓。"""
    service = _service(_evidence(CLOSURE, 1.0, "ev-1"))

    text = asyncio.run(service.explain(learner_id=LEARNER, course_id=COURSE))

    assert text == ""
