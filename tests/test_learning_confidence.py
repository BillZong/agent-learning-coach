"""置信度估计的测试（Day 44）。

覆盖：**掌握度与置信度是两回事** ✓✓、**置信度的形状** ✓✓（证据越多越高 ✓✓、一
致比矛盾高 ✓✓）、**证据不足** ✓✓（没有证据就没有置信度 ✓✓）、**不同题目难度**
✓✓（难题的证据少信一些 ✓✓、方向不变 ✓✓）、**重复评估** ✓✓（同一条证据不会被数
两次 ✓✓）、**证据过期是策略** ✓✓（领域层只对给它的证据负责 ✓✓）。
"""

from __future__ import annotations

import asyncio

import pytest

from agent_learning_coach.core.application.mastery import EvidenceMasterySource
from agent_learning_coach.core.learning.domain import (
    CourseId,
    DomainError,
    KnowledgePointId,
    LearnerId,
)
from agent_learning_coach.core.learning.evidence import AssessmentEvidence
from agent_learning_coach.core.learning.exercise import (
    Exercise,
    KnowledgeMapping,
)
from agent_learning_coach.core.learning.mastery import (
    EstimatedMastery,
    difficulty_reliability,
    estimate_mastery,
)
from agent_learning_coach.core.storage import (
    InMemoryEvidenceRepository,
    InMemoryExerciseRepository,
    InMemoryProgressRepository,
    Stored,
)

LEARNER = LearnerId("l1")
COURSE = CourseId("course-js-core")
CLOSURE = KnowledgePointId("k-closure")


def _evidence(
    score: float,
    *,
    weight: float = 1.0,
    evidence_id: str = "ev-1",
    exercise_id: str = "ex-closure",
    at: float = 100.0,
) -> AssessmentEvidence:
    """构造一条证据。

    Args:
        score: 分数。
        weight: 分量。
        evidence_id: 标识。
        exercise_id: 题目标识。
        at: 时刻。

    Returns:
        证据 ✓。
    """
    return AssessmentEvidence(
        id=evidence_id,
        learner_id=LEARNER,
        course_id=COURSE,
        point_id=CLOSURE,
        source="practice",
        score=score,
        weight=weight,
        at=at,
        submission_id=f"sub-{evidence_id}",
        exercise_id=exercise_id,
    )


def _exercise(exercise_id: str, difficulty: str) -> Exercise:
    """构造一道指定难度的题。

    Args:
        exercise_id: 题目标识。
        difficulty: 难度。

    Returns:
        题目 ✓。
    """
    return Exercise(
        id=exercise_id,
        course_id=COURSE,
        type="short_answer",
        prompt="什么是闭包？",
        difficulty=difficulty,  # type: ignore[arg-type]
        knowledge=(KnowledgeMapping(point_id=CLOSURE, weight=1.0, rationale="考定义。"),),
        expected_answer="闭包是函数加上它定义时的环境。",
    )


def _source(
    evidences: tuple[AssessmentEvidence, ...],
    *,
    exercises: tuple[Exercise, ...] = (),
) -> EvidenceMasterySource:
    """构造一个从证据取掌握记录的来源。

    Args:
        evidences: 证据。
        exercises: 题目。

    Returns:
        来源 ✓。
    """
    evidence_repository = InMemoryEvidenceRepository()
    for item in evidences:
        asyncio.run(evidence_repository.save(Stored(value=item, revision=0)))
    exercise_repository = InMemoryExerciseRepository()
    for question in exercises:
        asyncio.run(exercise_repository.save(Stored(value=question, revision=0)))
    return EvidenceMasterySource(
        evidence=evidence_repository,
        progresses=InMemoryProgressRepository(),
        exercises=exercise_repository,
    )


# --- 掌握度与置信度是两回事 ------------------------------------------------


def test_the_mastery_and_the_certainty_answer_different_questions() -> None:
    """**「掌握到什么程度」与「有多可信」是两句话** ✓✓。"""
    estimate = estimate_mastery((_evidence(1.0),))

    assert estimate.mastery == pytest.approx(2 / 3)
    assert estimate.certainty == pytest.approx(0.1835, abs=1e-3)


def test_the_certainty_is_not_a_function_of_the_mastery() -> None:
    """**置信度不能从掌握度推出来** ✓✓——同样的掌握度可以有不同的确信度 ✓✓。

    **同一个 2/3** ✓✓：**一条证据推出来的** ✓✓ 与 **四条推出来的** ✓✓——**估计值
    一样，可信程度差一倍** ✓✓。**这就是两个数字必须分开的原因** ✓✓ ✓✓。
    """
    one = estimate_mastery((_evidence(1.0, evidence_id="ev-1"),))
    many = estimate_mastery(
        (
            _evidence(1.0, evidence_id="ev-1"),
            _evidence(1.0, evidence_id="ev-2"),
            _evidence(1.0, evidence_id="ev-3"),
            _evidence(0.0, evidence_id="ev-4"),
        ),
    )

    assert one.mastery == pytest.approx(many.mastery)
    assert one.certainty is not None
    assert many.certainty is not None
    assert one.certainty < many.certainty


def test_the_certainty_grows_with_the_amount_of_evidence() -> None:
    """**证据越多，置信度越高** ✓✓。"""
    previous = 0.0
    for index in range(1, 9):
        evidence = tuple(_evidence(1.0, evidence_id=f"ev-{step}") for step in range(index))
        estimate = estimate_mastery(evidence)
        assert estimate.certainty is not None
        assert estimate.certainty > previous
        previous = estimate.certainty


def test_the_consistent_evidence_is_more_certain_than_the_contradictory_one() -> None:
    """**同样多条，矛盾的证据更不确定** ✓✓——矛盾被摊平在后验里 ✓✓。"""
    consistent = estimate_mastery(
        (
            _evidence(1.0, evidence_id="ev-1"),
            _evidence(1.0, evidence_id="ev-2"),
            _evidence(1.0, evidence_id="ev-3"),
            _evidence(1.0, evidence_id="ev-4"),
        ),
    )
    contradictory = estimate_mastery(
        (
            _evidence(1.0, evidence_id="ev-1"),
            _evidence(0.0, evidence_id="ev-2"),
            _evidence(1.0, evidence_id="ev-3"),
            _evidence(0.0, evidence_id="ev-4"),
        ),
    )

    assert consistent.mastery == pytest.approx(5 / 6)
    assert contradictory.mastery == pytest.approx(0.5)
    assert consistent.certainty is not None
    assert contradictory.certainty is not None
    assert consistent.certainty > contradictory.certainty


def test_the_certainty_is_never_out_of_range() -> None:
    """**置信度在 0 到 1 之间** ✓✓。"""
    estimate = estimate_mastery((_evidence(1.0),))

    assert estimate.certainty is not None
    assert 0.0 <= estimate.certainty <= 1.0


# --- 证据不足 --------------------------------------------------------------


def test_without_evidence_there_is_neither_mastery_nor_certainty() -> None:
    """**没有证据就没有掌握度，也没有置信度** ✓✓。"""
    source = _source(())

    records = asyncio.run(
        source.mastery(
            learner_id=LEARNER,
            course_id=COURSE,
            points=(CLOSURE,),
        ),
    )

    assert len(records) == 1
    assert records[0].mastery is None
    assert records[0].certainty is None


def test_one_observation_is_not_enough_to_be_sure() -> None:
    """**一次作答不足以定论** ✓✓——知识追踪的核心直觉 ✓✓。

    **这条是 Day 43 那句断言的量化版本** ✓✓：全对一次的**估计**是 0.67 ✓✓，
    **确信度**只有 0.18 ✓✓。
    """
    source = _source((_evidence(1.0),))

    records = asyncio.run(
        source.mastery(
            learner_id=LEARNER,
            course_id=COURSE,
            points=(CLOSURE,),
        ),
    )

    assert records[0].mastery == pytest.approx(2 / 3)
    assert records[0].certainty is not None
    assert records[0].certainty < 0.25


def test_the_record_reports_how_much_it_rests_on() -> None:
    """**估计要报出它靠多少证据** ✓✓——「证据不足」由调用方自己判断 ✓✓。"""
    estimate = estimate_mastery((_evidence(1.0, weight=0.5),))

    assert estimate.evidence_count == 1
    assert estimate.evidence_weight == pytest.approx(0.5)


# --- 不同题目难度 ----------------------------------------------------------


def test_the_harder_the_question_the_less_the_evidence_is_trusted() -> None:
    """**难题的证据少信一些** ✓✓——**保守** ✓✓，「宁严勿松」 ✓✓。"""
    assert difficulty_reliability("basic") == 1.0
    assert difficulty_reliability("intermediate") < difficulty_reliability("basic")
    assert difficulty_reliability("advanced") < difficulty_reliability("intermediate")


def test_an_unknown_difficulty_is_rejected() -> None:
    """**不认识的难度要报错** ✓✓——别悄悄当成普通题 ✓✓。"""
    with pytest.raises(DomainError):
        difficulty_reliability("impossible")


def test_the_hard_evidence_makes_the_estimate_less_certain() -> None:
    """**同样的结果，难题那条让我们更不确定** ✓✓。"""
    easy = estimate_mastery((_evidence(1.0, exercise_id="ex-easy"),))
    hard = estimate_mastery(
        (_evidence(1.0, exercise_id="ex-hard"),),
        reliability_by_exercise={"ex-hard": difficulty_reliability("advanced")},
    )

    assert easy.certainty is not None
    assert hard.certainty is not None
    assert hard.certainty < easy.certainty


def test_the_hard_evidence_pulls_the_estimate_closer_to_the_prior() -> None:
    """**难题的证据把估计拉得更靠近先验** ✓✓——**保守** ✓✓，「宁严勿松」 ✓✓。

    **方向不变** ✓✓（答得好还是往上走 ✓✓），**只是走得更近** ✓✓——**证据少信一
    些** ✓✓。

    **IRT 那种「难题答对是更强的证据」的方向性没做** ✓✓——那要难度参数 b ✓✓。
    """
    easy = estimate_mastery((_evidence(1.0, exercise_id="ex-easy"),))
    hard = estimate_mastery(
        (_evidence(1.0, exercise_id="ex-hard"),),
        reliability_by_exercise={"ex-hard": difficulty_reliability("advanced")},
    )
    failed_easy = estimate_mastery((_evidence(0.0, exercise_id="ex-easy"),))
    failed_hard = estimate_mastery(
        (_evidence(0.0, exercise_id="ex-hard"),),
        reliability_by_exercise={"ex-hard": difficulty_reliability("advanced")},
    )

    assert easy.mastery == pytest.approx(2 / 3)
    assert hard.mastery == pytest.approx(0.6)
    assert failed_easy.mastery == pytest.approx(1 / 3)
    assert failed_hard.mastery == pytest.approx(0.4)


def test_the_source_uses_the_difficulty_of_the_question() -> None:
    """**难度从题目来** ✓✓——来源按题目换算可靠度 ✓✓。"""
    source = _source(
        (_evidence(1.0, exercise_id="ex-hard"),),
        exercises=(_exercise("ex-hard", "advanced"),),
    )

    records = asyncio.run(
        source.mastery(
            learner_id=LEARNER,
            course_id=COURSE,
            points=(CLOSURE,),
        ),
    )

    plain = _source((_evidence(1.0, exercise_id="ex-hard"),))
    plain_records = asyncio.run(
        plain.mastery(
            learner_id=LEARNER,
            course_id=COURSE,
            points=(CLOSURE,),
        ),
    )

    assert records[0].certainty is not None
    assert plain_records[0].certainty is not None
    assert records[0].certainty < plain_records[0].certainty


def test_a_missing_question_does_not_invalidate_the_evidence() -> None:
    """**题目不在了就当普通题** ✓✓——**别把数据丢了** ✓✓。"""
    source = _source((_evidence(1.0, exercise_id="ex-gone"),))

    records = asyncio.run(
        source.mastery(
            learner_id=LEARNER,
            course_id=COURSE,
            points=(CLOSURE,),
        ),
    )

    assert records[0].mastery == pytest.approx(2 / 3)
    assert records[0].certainty is not None
    assert records[0].certainty == pytest.approx(0.1835, abs=1e-3)


# --- 重复评估 --------------------------------------------------------------


def test_the_same_evidence_cannot_be_counted_twice() -> None:
    """**同一条证据不会被数两次** ✓✓——领域层再挡一道 ✓✓。"""
    with pytest.raises(DomainError):
        estimate_mastery((_evidence(1.0, evidence_id="ev-1"), _evidence(1.0, evidence_id="ev-1")))


def test_re_assessing_overwrites_the_evidence_instead_of_adding_it() -> None:
    """**重新评估改写同一条证据** ✓✓——**不重复计权** ✓✓。"""
    source = _source((_evidence(1.0, evidence_id="ev-1"),))
    repository = source.evidence
    assert isinstance(repository, InMemoryEvidenceRepository)

    asyncio.run(repository.save(Stored(value=_evidence(0.0, evidence_id="ev-1"), revision=1)))

    records = asyncio.run(
        source.mastery(
            learner_id=LEARNER,
            course_id=COURSE,
            points=(CLOSURE,),
        ),
    )

    assert records[0].mastery == pytest.approx(1 / 3)
    assert len(records[0].evidence) == 1


# --- 证据过期是策略 --------------------------------------------------------


def test_the_estimate_only_answers_for_the_evidence_it_is_given() -> None:
    """**领域层只对给它的证据负责** ✓✓——**证据过期是策略** ✓✓。

    **调用方决定给哪一段时间的证据** ✓✓，领域层不做衰减 ✓✓——**那需要一个半衰期
    参数** ✓✓，**没有实证** ✓✓。
    """
    old = estimate_mastery((_evidence(1.0, evidence_id="ev-1", at=1.0),))
    recent = estimate_mastery((_evidence(1.0, evidence_id="ev-2", at=999.0),))

    assert old.mastery == pytest.approx(recent.mastery)
    assert old.updated_at == 1.0
    assert recent.updated_at == 999.0


# --- 序列化 ----------------------------------------------------------------


def test_the_estimate_survives_a_round_trip() -> None:
    """**估计能序列化** ✓✓——置信度也在里面 ✓✓。"""
    estimate = estimate_mastery((_evidence(1.0),))

    restored = EstimatedMastery.from_dict(estimate.to_dict())

    assert restored.certainty == estimate.certainty
    assert restored.mastery == estimate.mastery
    assert restored.evidence_ids == estimate.evidence_ids


def test_a_certainty_out_of_range_is_rejected() -> None:
    """**置信度越界要报错** ✓✓。"""
    with pytest.raises(DomainError):
        EstimatedMastery(
            point_id=CLOSURE,
            mastery=0.5,
            evidence_count=1,
            evidence_weight=1.0,
            updated_at=1.0,
            certainty=1.5,
        )


def test_a_certainty_without_evidence_is_rejected() -> None:
    """**没有证据就不能有置信度** ✓✓。"""
    with pytest.raises(DomainError):
        EstimatedMastery(
            point_id=CLOSURE,
            mastery=None,
            evidence_count=0,
            evidence_weight=0.0,
            updated_at=0.0,
            certainty=0.5,
        )
