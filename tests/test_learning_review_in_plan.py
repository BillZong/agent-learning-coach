"""复习排进计划的测试（Day 79 · P4-2）。

覆盖五组关注点：

**进计划**--到期复习变成计划里的**复习单元**--**排在最前面**--**到期的事先做**。

**种类**--单元分「学」与「复习」两种--**它决定排期与范围规则管不管它**。

**矛盾**--复习任务针对一个还没学会的点--**构造期就拒绝**--**不是矛盾就是错
误**。

**下一个**--复习的点早就学会了--**但它正是「该做的」**。

**不动它**--没给复习任务时--**计划跟以前一模一样**。
"""

from __future__ import annotations

import pytest

from agent_learning_coach.core.learning import (
    CapabilityRequirement,
    CourseId,
    DailyEffort,
    DomainError,
    GoalId,
    KnowledgePoint,
    KnowledgePointId,
    KnowledgeRelation,
    KnowledgeStructure,
    LearnerId,
    LearningGoal,
    LearningProgress,
    LearningUnit,
    ReviewTask,
    generate_plan,
)
from agent_learning_coach.core.learning.planning import next_unit


def _point(point_id: str, title: str) -> KnowledgePoint:
    """构造一个知识点。

    Args:
        point_id: 知识点标识。
        title: 知识点名称。

    Returns:
        知识点 ✓✓。
    """
    return KnowledgePoint(id=KnowledgePointId(point_id), title=title)


def _structure() -> KnowledgeStructure:
    """构造一条链式结构：先学 k1，再学 k2，最后学 k3。

    Args:
        无。

    Returns:
        知识结构 ✓✓。
    """
    return KnowledgeStructure(
        points=(
            _point("k1", "作用域"),
            _point("k2", "闭包"),
            _point("k3", "装饰器"),
        ),
        relations=(
            KnowledgeRelation(
                kind="requires",
                source=KnowledgePointId("k2"),
                target=KnowledgePointId("k1"),
            ),
            KnowledgeRelation(
                kind="requires",
                source=KnowledgePointId("k3"),
                target=KnowledgePointId("k2"),
            ),
        ),
    )


def _goal(
    *,
    point_ids: tuple[str, ...] = ("k3",),
    outcomes: tuple[str, ...] = ("能写出装饰器",),
    daily_effort: DailyEffort | None = None,
) -> LearningGoal:
    """构造一个目标。

    Args:
        point_ids: 目标要求掌握哪些点。
        outcomes: 学习结果。
        daily_effort: 每日投入。

    Returns:
        学习目标 ✓✓。
    """
    return LearningGoal(
        id=GoalId("goal-1"),
        learner_id=LearnerId("learner-1"),
        course_id=CourseId("course-1"),
        statement="学会装饰器",
        outcomes=outcomes,
        requirements=tuple(
            CapabilityRequirement(point_id=KnowledgePointId(point_id), outcome=outcome)
            for point_id, outcome in zip(point_ids, outcomes, strict=False)
        ),
        daily_effort=daily_effort,
    )


def _progress(*learned: str) -> LearningProgress:
    """构造一份进度。

    Args:
        learned: 已经学会哪些点。

    Returns:
        学习进度 ✓✓。
    """
    progress = LearningProgress(
        learner_id=LearnerId("learner-1"),
        course_id=CourseId("course-1"),
    )
    for point_id in learned:
        progress = progress.start(KnowledgePointId(point_id), at=0.0, reason="开始学")
        progress = progress.complete(KnowledgePointId(point_id), at=1.0, reason="学会了")
    return progress


def _review(point_id: str, *, due_at: float = 0.0) -> ReviewTask:
    """构造一个复习任务。

    Args:
        point_id: 复习哪个知识点。
        due_at: 到期时刻。

    Returns:
        复习任务 ✓✓。
    """
    return ReviewTask(
        point_id=KnowledgePointId(point_id),
        due_at=due_at,
        interval_days=2,
        reason="复习：上次记住了 1 次，已过 7 天，按 2 天的间隔该复习了",
    )


# --- 进计划 ---------------------------------------------------------------


def test_a_due_review_becomes_a_unit_in_the_plan() -> None:
    """**到期的复习要变成计划里的单元** ✓✓--**不进计划，学习者就只能在看板的
    角落里看到它** ✗✗ ✓✓。"""
    plan = generate_plan(
        _goal(),
        _structure(),
        _progress("k1"),
        review_tasks=(_review("k1"),),
    )

    units = {unit.point_id: unit for unit in plan.units}
    assert KnowledgePointId("k1") in units
    assert units[KnowledgePointId("k1")].kind == "review"
    assert "复习" in units[KnowledgePointId("k1")].reason


def test_the_review_unit_comes_first() -> None:
    """**到期的事先做** ✓✓--**复习单元排在最前面** ✓✓ ✓✓。"""
    plan = generate_plan(
        _goal(),
        _structure(),
        _progress("k1"),
        review_tasks=(_review("k1"),),
    )

    assert plan.units[0].point_id == KnowledgePointId("k1")
    assert plan.units[0].kind == "review"


def test_the_review_unit_takes_the_first_days_time() -> None:
    """**复习也要时间** ✓✓--**它占第一天的位置** ✓✓ ✓✓。"""
    plan = generate_plan(
        _goal(
            point_ids=("k2",),
            outcomes=("会闭包",),
            daily_effort=DailyEffort(minutes_per_day=30),
        ),
        _structure(),
        _progress("k1"),
        review_tasks=(_review("k1"),),
    )

    review = plan.units[0]
    assert review.day == 0
    assert plan.days[0].minutes >= review.estimated_minutes


def test_without_review_tasks_the_plan_is_unchanged() -> None:
    """**没给复习任务，计划跟以前一模一样** ✓✓ ✓✓。"""
    plan = generate_plan(_goal(), _structure(), _progress("k1"))

    assert all(unit.kind == "learn" for unit in plan.units)
    assert [unit.point_id for unit in plan.units] == [
        KnowledgePointId("k2"),
        KnowledgePointId("k3"),
    ]


# --- 矛盾 -----------------------------------------------------------------


def test_a_review_of_an_unlearned_point_is_rejected() -> None:
    """**没学会的东西复习不了** ✓✓--**那是矛盾，不是错误** ✗✗ ✗✗--**构造期就
    拒绝** ✓✓--**不静默丢掉** ✗✗ ✓✓。"""
    with pytest.raises(DomainError, match="还没学会"):
        generate_plan(
            _goal(),
            _structure(),
            _progress("k1"),
            review_tasks=(_review("k2"),),
        )


def test_an_unknown_unit_kind_is_rejected() -> None:
    """**单元的种类只有两种** ✗✗ ✗✗--**别的一种就说清不了它是什么** ✗✗ ✓✓。"""
    with pytest.raises(DomainError, match="种类"):
        LearningUnit(
            point_id=KnowledgePointId("k1"),
            title="作用域",
            reason="目标要求掌握它",
            kind="whatever",
        )


# --- 下一个 ----------------------------------------------------------------


def test_the_next_unit_is_the_review_even_though_the_point_is_learned() -> None:
    """**复习的点早就学会了** ✗✗ ✗✗--**但它正是「该做的」** ✓✓ ✓✓。"""
    plan = generate_plan(
        _goal(),
        _structure(),
        _progress("k1"),
        review_tasks=(_review("k1"),),
    )

    unit = next_unit(plan, learned={KnowledgePointId("k1")})

    assert unit is not None
    assert unit.kind == "review"
    assert unit.point_id == KnowledgePointId("k1")


def test_the_next_unit_is_the_review_before_the_new_ones() -> None:
    """**复习排在要学的前面** ✓✓--**到期的事先做** ✓✓ ✓✓。"""
    plan = generate_plan(
        _goal(),
        _structure(),
        _progress("k1"),
        review_tasks=(_review("k1"),),
    )

    unit = next_unit(plan, learned=set())

    assert unit is not None
    assert unit.point_id == KnowledgePointId("k1")
    assert unit.kind == "review"
