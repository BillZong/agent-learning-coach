"""学习复盘的测试（Day 53）。

覆盖：**三段结构** ✓✓（结论 / 判断依据 / 证据 ✓✓）、**事实陈述** ✓✓、**失败原因分析**
✓✓、**下一步建议** ✓✓、**派生视图** ✓✓、**诚实边界** ✓✓（**不宣称效果** ✓✓）✓✓。
"""

from __future__ import annotations

import pytest

from agent_learning_coach.core.learning.domain import (
    CourseId,
    GoalId,
    KnowledgePointId,
    LearnerId,
)
from agent_learning_coach.core.learning.evaluation import evaluate_rubric
from agent_learning_coach.core.learning.mastery import EstimatedMastery
from agent_learning_coach.core.learning.progress import LearningProgress
from agent_learning_coach.core.learning.reflection import (
    FailureReason,
    failures_from_evaluation,
    reflect,
    summarize_failures,
)
from agent_learning_coach.core.learning.remediation import PrerequisiteGap
from agent_learning_coach.core.learning.rubric import (
    PerformanceLevel,
    Rubric,
    RubricCriterion,
    derive_rubric_id,
)
from agent_learning_coach.core.learning.submission import Submission, SubmittedAnswer

LEARNER = LearnerId("l1")
COURSE = CourseId("course-1")
GOAL = GoalId("goal-1")
CLOSURE = KnowledgePointId("k-closure")
SCOPE = KnowledgePointId("k-scope")


def _estimate(point_id: KnowledgePointId, mastery: float, certainty: float) -> EstimatedMastery:
    """构造一个掌握度估计。

    Args:
        point_id: 知识点。
        mastery: 掌握度。
        certainty: 置信度。

    Returns:
        估计 ✓。
    """
    return EstimatedMastery(
        point_id=point_id,
        mastery=mastery,
        evidence_count=1,
        evidence_weight=1.0,
        updated_at=100.0,
        certainty=certainty,
        evidence_ids=(f"ev-{point_id}",),
    )


def _progress(*learned: KnowledgePointId | str) -> LearningProgress:
    """构造一份进度。

    Args:
        learned: 已学会的知识点。

    Returns:
        进度 ✓。
    """
    progress = LearningProgress(learner_id=LEARNER, course_id=COURSE)
    for point_id in learned:
        identifier = (
            point_id if isinstance(point_id, KnowledgePointId) else KnowledgePointId(point_id)
        )
        progress = progress.start(identifier, at=0.0, reason="开始学")
        progress = progress.complete(identifier, at=1.0, reason="学会了")
    return progress


def _rubric() -> Rubric:
    """构造一份评分标准。

    Returns:
        评分标准 ✓。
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


def _evaluation(text: str) -> object:
    """构造一次评估。

    Args:
        text: 作答文本。

    Returns:
        评估结果 ✓。
    """
    submission = Submission(
        id="sub-1",
        learner_id=LEARNER,
        exercise_id="ex-closure",
        attempt=1,
        answer=SubmittedAnswer(kind="text", text=text),
        status="submitted",
        submitted_at=100.0,
    )
    return evaluate_rubric(_rubric(), submission)


# --- 三段结构 --------------------------------------------------------------


def test_the_reflection_has_a_verdict_a_basis_and_evidence() -> None:
    """**三段结构照搬 Agent 的反思** ✓✓（ADR-0013 ✓✓）。"""
    reflection = reflect(
        goal_id=GOAL,
        learner_id=LEARNER,
        course_id=COURSE,
        progress=_progress(CLOSURE),
        estimates=(_estimate(SCOPE, 0.3, 0.7),),
        at=1000.0,
    )

    assert reflection.verdict
    assert reflection.assessment
    assert reflection.evidence == ("ev-k-scope",)


def test_the_reflection_id_is_derived_from_the_content() -> None:
    """**标识由内容推导** ✓✓——**同样的输入得到同样的标识** ✓✓。"""
    first = reflect(
        goal_id=GOAL,
        learner_id=LEARNER,
        course_id=COURSE,
        progress=_progress(),
        at=1000.0,
    )
    second = reflect(
        goal_id=GOAL,
        learner_id=LEARNER,
        course_id=COURSE,
        progress=_progress(),
        at=1000.0,
    )
    other = reflect(
        goal_id=GOAL,
        learner_id=LEARNER,
        course_id=COURSE,
        progress=_progress(),
        at=2000.0,
    )

    assert first.reflection_id == second.reflection_id
    assert first.reflection_id != other.reflection_id


# --- 事实陈述 --------------------------------------------------------------


def test_the_verdict_states_facts_not_judgements() -> None:
    """**结论是事实陈述** ✓✓——**不是对效果的评价** ✗✗ ✓✓。"""
    reflection = reflect(
        goal_id=GOAL,
        learner_id=LEARNER,
        course_id=COURSE,
        progress=_progress(CLOSURE),
        estimates=(_estimate(SCOPE, 0.3, 0.7),),
        at=1000.0,
    )

    assert "已学会 1 个知识点" in reflection.verdict
    assert "仍偏弱" in reflection.verdict


def test_the_reflection_does_not_claim_an_effect() -> None:
    """**没有对照就没有效果结论** ✓✓——**复盘不宣称「因为计划所以学会」** ✓✓ ✓✓。"""
    reflection = reflect(
        goal_id=GOAL,
        learner_id=LEARNER,
        course_id=COURSE,
        progress=_progress(CLOSURE),
        at=1000.0,
    )

    assert "没有对照数据" in reflection.assessment
    assert "不能说" in reflection.assessment


def test_the_reflection_lists_what_was_learned() -> None:
    """**学会了哪些是事实** ✓✓。"""
    reflection = reflect(
        goal_id=GOAL,
        learner_id=LEARNER,
        course_id=COURSE,
        progress=_progress(CLOSURE, SCOPE),
        at=1000.0,
    )

    assert set(reflection.learned) == {CLOSURE, SCOPE}


def test_the_reflection_lists_the_weak_points() -> None:
    """**还弱在哪** ✓✓——**低于模型中点的才算** ✓✓。"""
    reflection = reflect(
        goal_id=GOAL,
        learner_id=LEARNER,
        course_id=COURSE,
        progress=_progress(),
        estimates=(
            _estimate(SCOPE, 0.3, 0.7),
            _estimate(CLOSURE, 0.9, 0.8),
        ),
        at=1000.0,
    )

    assert [item.point_id for item in reflection.weak] == [SCOPE]
    assert reflection.weak[0].mastery == pytest.approx(0.3)
    assert reflection.weak[0].certainty == pytest.approx(0.7)


# --- 失败原因 --------------------------------------------------------------


def test_the_failure_reasons_come_from_the_evaluation() -> None:
    """**失败原因来自评估记录** ✓✓——**不是猜的** ✓✓。"""
    evaluation = _evaluation("闭包？")
    failures = failures_from_evaluation(evaluation, _rubric())  # type: ignore[arg-type]

    assert len(failures) == 1
    assert failures[0].kind == "incomplete"
    assert failures[0].point_id == CLOSURE
    assert failures[0].detail


def test_a_point_that_was_not_mentioned_at_all_is_missing() -> None:
    """**完全没提到是「没提到」** ✓✓——**与「说了一半」分开** ✓✓。"""
    evaluation = _evaluation("不会")
    failures = failures_from_evaluation(evaluation, _rubric())  # type: ignore[arg-type]

    assert len(failures) == 1
    assert failures[0].kind == "missing"


def test_a_perfect_answer_has_no_failure() -> None:
    """**答对了就没有失败原因** ✓✓。"""
    evaluation = _evaluation("闭包的定义是函数加上作用域。")
    failures = failures_from_evaluation(evaluation, _rubric())  # type: ignore[arg-type]

    assert failures == ()


def test_the_failures_are_counted_by_kind() -> None:
    """**按错误种类汇总** ✓✓。"""
    counts = summarize_failures(
        [
            FailureReason(kind="missing", point_id=CLOSURE),
            FailureReason(kind="missing", point_id=SCOPE),
            FailureReason(kind="incorrect", point_id=CLOSURE),
        ],
    )

    assert counts["missing"] == 2
    assert counts["incorrect"] == 1


def test_the_failure_kinds_have_readable_labels() -> None:
    """**错误分类要能给人看** ✓✓。"""
    failure = FailureReason(kind="incorrect", point_id=CLOSURE)

    assert failure.label() == "说错了"


# --- 下一步建议 ------------------------------------------------------------


def test_the_next_steps_come_from_the_gaps() -> None:
    """**下一步来自前置不足** ✓✓——**建议必须带理由** ✓✓。"""
    gaps = (
        PrerequisiteGap(
            point_id=SCOPE,
            impact=2,
            mastery=0.3,
            certainty=0.7,
            reason="前置不足：k-scope 还没开始学；卡住 k-closure",
        ),
    )
    reflection = reflect(
        goal_id=GOAL,
        learner_id=LEARNER,
        course_id=COURSE,
        progress=_progress(),
        gaps=gaps,
        at=1000.0,
    )

    assert len(reflection.next_steps) == 1
    assert reflection.next_steps[0].point_id == SCOPE
    assert "前置不足" in reflection.next_steps[0].reason


def test_the_reflection_renders_readable_text() -> None:
    """**复盘要能读** ✓✓。"""
    reflection = reflect(
        goal_id=GOAL,
        learner_id=LEARNER,
        course_id=COURSE,
        progress=_progress(CLOSURE),
        estimates=(_estimate(SCOPE, 0.3, 0.7),),
        failures=(FailureReason(kind="missing", point_id=CLOSURE),),
        gaps=(
            PrerequisiteGap(
                point_id=SCOPE,
                impact=2,
                reason="前置不足：k-scope 还没开始学",
            ),
        ),
        at=1000.0,
    )
    text = reflection.render()

    assert "学习复盘" in text
    assert "判断依据" in text
    assert "还弱" in text
    assert "没提到×1" in text
    assert "下一步" in text


def test_the_reflection_is_derived_not_stored() -> None:
    """**复盘是派生视图** ✓✓——**同样的事实算出同样的复盘** ✓✓ ✓✓。"""
    facts = {
        "goal_id": GOAL,
        "learner_id": LEARNER,
        "course_id": COURSE,
        "progress": _progress(CLOSURE),
        "estimates": (_estimate(SCOPE, 0.3, 0.7),),
        "at": 1000.0,
    }

    first = reflect(**facts)  # type: ignore[arg-type]
    second = reflect(**facts)  # type: ignore[arg-type]

    assert first == second


def test_an_empty_progress_gives_an_empty_reflection() -> None:
    """**什么都没有也能复盘** ✓✓——**不要报错** ✓✓。"""
    reflection = reflect(
        goal_id=GOAL,
        learner_id=LEARNER,
        course_id=COURSE,
        progress=_progress(),
        at=1000.0,
    )

    assert reflection.learned == ()
    assert reflection.weak == ()
    assert reflection.next_steps == ()
    assert reflection.verdict
