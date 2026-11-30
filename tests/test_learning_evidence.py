"""学习证据的测试（Day 42）。

覆盖：**证据的字段自洽** ✓✓、**标识推导** ✓✓、**按 rubric 的评估怎么拆成证据**
✓✓（分摊 ✓✓、均分 ✓✓、合并 ✓✓）、**二元判定怎么拆成证据** ✓✓（**判不了就没有
证据** ✓✓），以及**持久化与覆盖** ✓✓。
"""

from __future__ import annotations

import asyncio

import pytest

from agent_learning_coach.core.application.assessment import AssessmentService
from agent_learning_coach.core.learning.domain import (
    CourseId,
    DomainError,
    KnowledgePointId,
    LearnerId,
)
from agent_learning_coach.core.learning.evaluation import evaluate_rubric, judge_answer
from agent_learning_coach.core.learning.evidence import (
    AssessmentEvidence,
    derive_evidence_id,
    evidence_from_evaluation,
    evidence_from_judgement,
)
from agent_learning_coach.core.learning.exercise import (
    Exercise,
    ExerciseChoice,
    KnowledgeMapping,
)
from agent_learning_coach.core.learning.rubric import (
    PerformanceLevel,
    Rubric,
    RubricCriterion,
    derive_rubric_id,
)
from agent_learning_coach.core.learning.submission import Submission, SubmittedAnswer
from agent_learning_coach.core.storage import InMemoryEvidenceRepository, Stored

LEARNER = LearnerId("l1")
COURSE = CourseId("course-js-core")
CLOSURE = KnowledgePointId("k-closure")
SCOPE = KnowledgePointId("k-scope")


def _criterion(
    criterion_id: str,
    name: str,
    weight: float,
    point_ids: tuple[KnowledgePointId, ...],
    markers: tuple[str, str, str],
) -> RubricCriterion:
    """构造一个评分维度。

    Args:
        criterion_id: 维度标识。
        name: 维度名。
        weight: 权重。
        point_ids: 指向的知识点。
        markers: 三级标记。

    Returns:
        维度 ✓。
    """
    return RubricCriterion(
        id=criterion_id,
        name=name,
        description=f"{name}：看作答。",
        weight=weight,
        levels=(
            PerformanceLevel(id="none", score=0.0, descriptor="只提到", required=(markers[0],)),
            PerformanceLevel(
                id="basic",
                score=0.5,
                descriptor="说了一半",
                required=(markers[0], markers[1]),
            ),
            PerformanceLevel(
                id="full",
                score=1.0,
                descriptor="说清了",
                required=(markers[0], markers[1], markers[2]),
            ),
        ),
        point_ids=point_ids,
    )


def _rubric(*criteria: RubricCriterion, exercise_id: str = "ex-closure") -> Rubric:
    """构造一份评分标准。

    Args:
        criteria: 维度。
        exercise_id: 题目标识。

    Returns:
        评分标准 ✓。
    """
    return Rubric(
        id=derive_rubric_id(COURSE, exercise_id),
        course_id=COURSE,
        exercise_id=exercise_id,
        structure="analytic",
        level="output",
        criteria=criteria,
    )


def _default_rubric() -> Rubric:
    """构造一份两维度、权重和为 1 的评分标准。

    Returns:
        评分标准 ✓。
    """
    return _rubric(
        _criterion("c1", "定义说清", 0.5, (CLOSURE,), ("闭包", "定义", "作用域")),
        _criterion("c2", "给了例子", 0.3, (CLOSURE, SCOPE), ("例子", "计数器", "作用域")),
        _criterion("c3", "表述准确", 0.2, (SCOPE,), ("解释", "准确", "清晰")),
    )


def _submission(text: str = "闭包是函数加上定义时的作用域，举个计数器的例子。") -> Submission:
    """构造一条文本提交。

    Args:
        text: 文本答案。

    Returns:
        提交 ✓。
    """
    return Submission(
        id="sub-1",
        learner_id=LEARNER,
        exercise_id="ex-closure",
        attempt=1,
        answer=SubmittedAnswer(kind="text", text=text),
        status="submitted",
        submitted_at=100.0,
    )


def _choice_exercise() -> Exercise:
    """构造一道有两个考点的选择题。

    Returns:
        题目 ✓。
    """
    return Exercise(
        id="ex-choice",
        course_id=COURSE,
        type="choice",
        prompt="下面哪些说法描述了闭包？",
        difficulty="basic",
        knowledge=(
            KnowledgeMapping(point_id=CLOSURE, weight=0.7, rationale="考闭包的定义。"),
            KnowledgeMapping(point_id=SCOPE, weight=0.3, rationale="考作用域。"),
        ),
        choices=(
            ExerciseChoice(id="a", text="函数加上它定义时所处的环境"),
            ExerciseChoice(id="b", text="只能访问全局变量的函数"),
        ),
        correct_choices=("a",),
    )


def _evidence(**kwargs: object) -> AssessmentEvidence:
    """构造一条证据。

    Args:
        kwargs: 覆盖字段。

    Returns:
        证据 ✓。
    """
    defaults: dict[str, object] = {
        "id": "ev-1",
        "learner_id": LEARNER,
        "course_id": COURSE,
        "point_id": CLOSURE,
        "source": "practice",
        "score": 0.5,
        "weight": 1.0,
        "at": 100.0,
        "submission_id": "sub-1",
        "exercise_id": "ex-closure",
    }
    defaults.update(kwargs)
    return AssessmentEvidence(**defaults)  # type: ignore[arg-type]


# --- 字段自洽 ------------------------------------------------------------


def test_the_score_must_be_a_fraction() -> None:
    """**分数落在 [0, 1]** ✓✓。"""
    with pytest.raises(DomainError):
        _evidence(score=1.5)


def test_the_weight_must_be_a_fraction() -> None:
    """**分量落在 [0, 1]** ✓✓。"""
    with pytest.raises(DomainError):
        _evidence(weight=2.0)


def test_the_source_must_be_known() -> None:
    """**来源只能是诊断或练习** ✓✓。"""
    with pytest.raises(DomainError):
        _evidence(source="hearsay")


def test_the_time_cannot_be_negative() -> None:
    """时刻不能为负 ✓✓。"""
    with pytest.raises(DomainError):
        _evidence(at=-1.0)


# --- 标识推导 ------------------------------------------------------------


def test_the_derived_id_is_stable() -> None:
    """同一组输入推导出的 id 永远一样 ✓✓。"""
    first = derive_evidence_id(LEARNER, "sub-1", CLOSURE)
    second = derive_evidence_id(LEARNER, "sub-1", CLOSURE)

    assert first == second
    assert first.startswith("ev-")


def test_different_submissions_have_different_ids() -> None:
    """**不同次作答是不同的证据** ✓✓。"""
    first = derive_evidence_id(LEARNER, "sub-1", CLOSURE)
    second = derive_evidence_id(LEARNER, "sub-2", CLOSURE)

    assert first != second


def test_different_points_have_different_ids() -> None:
    """**不同知识点是不同的证据** ✓✓。"""
    first = derive_evidence_id(LEARNER, "sub-1", CLOSURE)
    second = derive_evidence_id(LEARNER, "sub-1", SCOPE)

    assert first != second


# --- 按 rubric 的评估拆成证据 --------------------------------------------


def test_the_criterion_score_is_shared_to_its_points() -> None:
    """**一个维度指向多个知识点时均分** ✓✓——标准没说各占多少 ✓✓，均分最中性 ✓✓。"""
    rubric = _default_rubric()
    evaluation = evaluate_rubric(rubric, _submission())

    evidences = evidence_from_evaluation(
        evaluation,
        rubric,
        learner_id=LEARNER,
        course_id=COURSE,
        source="practice",
    )

    by_point = {str(item.point_id): item for item in evidences}
    assert set(by_point) == {str(CLOSURE), str(SCOPE)}
    # c2 权重 0.3，指向两个知识点 → 每个拿 0.15；c3 权重 0.2，只指向作用域。
    assert by_point[str(SCOPE)].weight == pytest.approx(0.15 + 0.2)
    assert by_point[str(CLOSURE)].weight == pytest.approx(0.5 + 0.15)


def test_the_scores_and_the_weights_rebuild_the_total() -> None:
    """**Σ（分数 × 分量）= 总分** ✓✓——分数是表现，分量是占比 ✓✓。"""
    rubric = _default_rubric()
    evaluation = evaluate_rubric(rubric, _submission())

    evidences = evidence_from_evaluation(
        evaluation,
        rubric,
        learner_id=LEARNER,
        course_id=COURSE,
        source="practice",
    )

    total = sum(item.score * item.weight for item in evidences)
    assert total == pytest.approx(evaluation.total_score)


def test_two_criteria_on_one_point_are_merged() -> None:
    """**多个维度指向同一个知识点 → 分数相加** ✓✓。"""
    rubric = _rubric(
        _criterion("c1", "定义说清", 0.4, (CLOSURE,), ("闭包", "定义", "作用域")),
        _criterion("c2", "给了例子", 0.4, (CLOSURE,), ("例子", "计数器", "作用域")),
        _criterion("c3", "表述准确", 0.2, (SCOPE,), ("解释", "准确", "清晰")),
    )
    evaluation = evaluate_rubric(rubric, _submission())

    evidences = evidence_from_evaluation(
        evaluation,
        rubric,
        learner_id=LEARNER,
        course_id=COURSE,
        source="practice",
    )

    by_point = {str(item.point_id): item for item in evidences}
    assert len(by_point) == 2
    # 两个维度都指向闭包 → 它的分量是两者之和。
    assert by_point[str(CLOSURE)].weight == pytest.approx(0.8)
    # 两个维度都满分 → 闭包的表现是满分。
    assert by_point[str(CLOSURE)].score == pytest.approx(1.0)


def test_the_evidence_carries_the_context() -> None:
    """**证据要能说清「谁、什么时候、对哪道题」** ✓✓。"""
    rubric = _default_rubric()
    evaluation = evaluate_rubric(rubric, _submission())

    evidences = evidence_from_evaluation(
        evaluation,
        rubric,
        learner_id=LEARNER,
        course_id=COURSE,
        source="practice",
    )

    first = evidences[0]
    assert first.learner_id == LEARNER
    assert first.course_id == COURSE
    assert first.submission_id == "sub-1"
    assert first.exercise_id == "ex-closure"
    assert first.rubric_id == rubric.id
    assert first.evaluator == "rule"
    assert first.at == 100.0


def test_an_evaluation_of_another_rubric_is_rejected() -> None:
    """**评估与标准对不上 → 被拒** ✓✓。"""
    rubric = _default_rubric()
    other = _rubric(
        _criterion("c1", "定义说清", 0.4, (CLOSURE,), ("闭包", "定义", "作用域")),
        _criterion("c2", "给了例子", 0.4, (CLOSURE,), ("例子", "计数器", "作用域")),
        _criterion("c3", "表述准确", 0.2, (SCOPE,), ("解释", "准确", "清晰")),
        exercise_id="ex-other",
    )
    evaluation = evaluate_rubric(rubric, _submission())

    with pytest.raises(DomainError):
        evidence_from_evaluation(
            evaluation,
            other,
            learner_id=LEARNER,
            course_id=COURSE,
            source="practice",
        )


# --- 二元判定拆成证据 ----------------------------------------------------


def test_a_correct_answer_gives_full_score() -> None:
    """**选对 → 该知识点拿满它的分量** ✓✓。"""
    exercise = _choice_exercise()
    submission = Submission(
        id="sub-2",
        learner_id=LEARNER,
        exercise_id="ex-choice",
        attempt=1,
        answer=SubmittedAnswer(kind="choices", choices=("a",)),
        status="submitted",
        submitted_at=100.0,
    )
    judgement = judge_answer(exercise, submission)

    evidences = evidence_from_judgement(
        judgement,
        exercise,
        learner_id=LEARNER,
        course_id=COURSE,
        submission_id=submission.id,
        source="practice",
        at=100.0,
    )

    assert len(evidences) == 2
    assert all(item.score == 1.0 for item in evidences)
    by_point = {str(item.point_id): item for item in evidences}
    assert by_point[str(CLOSURE)].weight == pytest.approx(0.7)
    assert by_point[str(SCOPE)].weight == pytest.approx(0.3)


def test_an_incorrect_answer_gives_zero() -> None:
    """**选错 → 该知识点拿 0 分** ✓✓。"""
    exercise = _choice_exercise()
    submission = Submission(
        id="sub-3",
        learner_id=LEARNER,
        exercise_id="ex-choice",
        attempt=1,
        answer=SubmittedAnswer(kind="choices", choices=("b",)),
        status="submitted",
        submitted_at=100.0,
    )
    judgement = judge_answer(exercise, submission)

    evidences = evidence_from_judgement(
        judgement,
        exercise,
        learner_id=LEARNER,
        course_id=COURSE,
        submission_id=submission.id,
        source="practice",
        at=100.0,
    )

    assert all(item.score == 0.0 for item in evidences)


def test_an_undecided_answer_produces_no_evidence() -> None:
    """**判不了就不产生证据** ✓✓——没有事实就没有证据 ✓✓。"""
    exercise = Exercise(
        id="ex-open",
        course_id=COURSE,
        type="open",
        prompt="用自己的话说说什么是闭包？",
        difficulty="basic",
        knowledge=(KnowledgeMapping(point_id=CLOSURE, weight=1.0, rationale="考闭包的定义。"),),
    )
    submission = Submission(
        id="sub-4",
        learner_id=LEARNER,
        exercise_id="ex-open",
        attempt=1,
        answer=SubmittedAnswer(kind="text", text="闭包就是闭包。"),
        status="submitted",
        submitted_at=100.0,
    )
    judgement = judge_answer(exercise, submission)

    evidences = evidence_from_judgement(
        judgement,
        exercise,
        learner_id=LEARNER,
        course_id=COURSE,
        submission_id=submission.id,
        source="practice",
        at=100.0,
    )

    assert judgement.verdict == "undecided"
    assert evidences == ()


# --- 持久化 --------------------------------------------------------------


def test_the_evidence_is_persisted() -> None:
    """**评估 → 证据 → 落库** ✓✓。"""
    repository = InMemoryEvidenceRepository()
    service = AssessmentService(repository=repository)
    rubric = _default_rubric()
    evaluation = evaluate_rubric(rubric, _submission())

    evidences = asyncio.run(service.record_evaluation(evaluation, rubric, source="practice"))

    assert evidences
    for evidence in evidences:
        stored = asyncio.run(repository.load(evidence.id))
        assert stored is not None
        assert stored.value == evidence


def test_recording_the_same_assessment_overwrites() -> None:
    """**重复记录是覆盖** ✓✓——重新评估同一次作答改写那条证据 ✓✓。"""
    repository = InMemoryEvidenceRepository()
    service = AssessmentService(repository=repository)
    rubric = _default_rubric()
    evaluation = evaluate_rubric(rubric, _submission())

    asyncio.run(service.record_evaluation(evaluation, rubric, source="practice"))
    asyncio.run(service.record_evaluation(evaluation, rubric, source="practice"))

    assert len(asyncio.run(repository.list_for_learner_course(LEARNER, COURSE))) == len(
        evidence_from_evaluation(
            evaluation,
            rubric,
            learner_id=LEARNER,
            course_id=COURSE,
            source="practice",
        ),
    )


def test_the_evidence_is_listed_by_point() -> None:
    """**按知识点查证据** ✓✓——掌握度模型最常用的查询 ✓✓。"""
    repository = InMemoryEvidenceRepository()
    service = AssessmentService(repository=repository)
    rubric = _default_rubric()
    evaluation = evaluate_rubric(rubric, _submission())

    asyncio.run(service.record_evaluation(evaluation, rubric, source="practice"))

    listed = asyncio.run(repository.list_for_point(LEARNER, COURSE, CLOSURE))

    assert len(listed) == 1
    assert listed[0].value.point_id == CLOSURE


def test_the_evidence_survives_a_round_trip() -> None:
    """**落库再读出来还是同一条** ✓✓（解码时重跑领域层校验 ✓✓）。"""
    repository = InMemoryEvidenceRepository()
    evidence = _evidence()

    stored = asyncio.run(repository.save(Stored(value=evidence, revision=0)))

    assert stored.value == evidence
    loaded = asyncio.run(repository.load(evidence.id))
    assert loaded is not None
    assert loaded.value == evidence
