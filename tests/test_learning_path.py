"""学习路径的测试（Day 48）。

覆盖：**按需要排序** ✓✓（需要高的先学 ✓✓、**依赖是硬约束** ✓✓、并列按声明顺序
✓✓）、**时间约束** ✓✓（关键路径 ✓✓、超载报告说清差在哪 ✓✓）、**计划集成** ✓✓
（给了优先级就按需要排 ✓✓、不给就退回声明顺序 ✓✓）✓✓。
"""

from __future__ import annotations

from datetime import date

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
    TimeWindow,
    generate_plan,
)
from agent_learning_coach.core.learning.path import (
    critical_path_days,
    order_by_priority,
)


def _point(point_id: str, title: str) -> KnowledgePoint:
    """构造一个知识点。

    Args:
        point_id: 标识。
        title: 标题。

    Returns:
        知识点 ✓。
    """
    return KnowledgePoint(id=KnowledgePointId(point_id), title=title)


def _structure() -> KnowledgeStructure:
    """构造一个结构。

    **k1 → k2 → k3** 是一条链 ✓✓（k2 依赖 k1 ✓✓，k3 依赖 k2 ✓✓）；**k4 独立**
    ✓✓（**可以先学** ✓✓）。

    Returns:
        知识结构 ✓。
    """
    return KnowledgeStructure(
        points=(
            _point("k1", "作用域"),
            _point("k2", "闭包"),
            _point("k3", "装饰器"),
            _point("k4", "模块"),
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
    point_ids: tuple[str, ...] = ("k3", "k4"),
    daily_effort: DailyEffort | None = None,
    time_window: TimeWindow | None = None,
) -> LearningGoal:
    """构造一个目标。

    Args:
        point_ids: 目标要求的知识点。
        daily_effort: 每日投入。
        time_window: 时间范围。

    Returns:
        目标 ✓。
    """
    return LearningGoal(
        id=GoalId("goal-1"),
        learner_id=LearnerId("learner-1"),
        course_id=CourseId("course-1"),
        statement="学会装饰器与模块",
        outcomes=("能写出装饰器", "能拆模块"),
        requirements=tuple(
            CapabilityRequirement(
                point_id=KnowledgePointId(point_id),
                outcome=outcome,
            )
            for point_id, outcome in zip(point_ids, ("能写出装饰器", "能拆模块"), strict=False)
        ),
        daily_effort=daily_effort,
        time_window=time_window,
    )


def _progress(*learned: str) -> LearningProgress:
    """构造一份进度。

    Args:
        learned: 已学会的知识点。

    Returns:
        进度 ✓。
    """
    progress = LearningProgress(
        learner_id=LearnerId("learner-1"),
        course_id=CourseId("course-1"),
    )
    for point_id in learned:
        progress = progress.start(KnowledgePointId(point_id), at=0.0, reason="开始学")
        progress = progress.complete(KnowledgePointId(point_id), at=1.0, reason="学会了")
    return progress


ALL = (KnowledgePointId("k1"), KnowledgePointId("k2"), KnowledgePointId("k3"))


# --- 按需要排序 ------------------------------------------------------------


def test_the_most_needed_point_comes_first() -> None:
    """**最该学的先学** ✓✓。"""
    ordered = order_by_priority(
        _structure(),
        ALL,
        priority={KnowledgePointId("k3"): 0.9, KnowledgePointId("k1"): 0.1},
    )

    assert [point.id for point in ordered] == [
        KnowledgePointId("k1"),
        KnowledgePointId("k2"),
        KnowledgePointId("k3"),
    ]


def test_an_independent_point_jumps_ahead() -> None:
    """**没有前置的点可以先学** ✓✓——**需要高的先来** ✓✓。"""
    ordered = order_by_priority(
        _structure(),
        (KnowledgePointId("k4"), KnowledgePointId("k1"), KnowledgePointId("k2")),
        priority={KnowledgePointId("k4"): 0.9, KnowledgePointId("k1"): 0.1},
    )

    assert [point.id for point in ordered] == [
        KnowledgePointId("k4"),
        KnowledgePointId("k1"),
        KnowledgePointId("k2"),
    ]


def test_the_dependency_is_a_hard_constraint() -> None:
    """**依赖压过需要** ✓✓——**前置没学就不能学后面的** ✓✓ ✓✓。

    **k3 最需要** ✓✓，**但它的前置 k2 还没排** ✓✓ → **k2 一定在前** ✓✓ ✓✓。
    """
    ordered = order_by_priority(
        _structure(),
        ALL,
        priority={
            KnowledgePointId("k3"): 0.9,
            KnowledgePointId("k2"): 0.5,
            KnowledgePointId("k1"): 0.1,
        },
    )

    ids = [point.id for point in ordered]
    assert ids.index(KnowledgePointId("k2")) < ids.index(KnowledgePointId("k3"))
    assert ids.index(KnowledgePointId("k1")) < ids.index(KnowledgePointId("k2"))


def test_the_ties_keep_the_declaration_order() -> None:
    """**并列按声明顺序** ✓✓——**结果确定** ✓✓。"""
    ordered = order_by_priority(
        _structure(),
        (KnowledgePointId("k1"), KnowledgePointId("k4")),
    )

    assert [point.id for point in ordered] == [
        KnowledgePointId("k1"),
        KnowledgePointId("k4"),
    ]


def test_without_a_priority_the_order_is_the_topological_one() -> None:
    """**不给优先级就退回拓扑序** ✓✓——**跟 Day 22 的行为一致** ✓✓ ✓✓。"""
    ordered = order_by_priority(_structure(), ALL)

    assert [point.id for point in ordered] == [
        KnowledgePointId("k1"),
        KnowledgePointId("k2"),
        KnowledgePointId("k3"),
    ]


def test_an_unknown_point_is_rejected() -> None:
    """**结构里没有的点要报错** ✓✓。"""
    with pytest.raises(DomainError):
        order_by_priority(_structure(), (KnowledgePointId("nope"),))


# --- 时间约束 --------------------------------------------------------------


def test_the_critical_path_is_the_longest_chain() -> None:
    """**关键路径 = 最长依赖链** ✓✓——**并行也得这么多天** ✓✓。"""
    assert critical_path_days(_structure(), ALL) == 2


def test_the_critical_path_of_an_empty_scope_is_zero() -> None:
    """**空范围是 0 天** ✓✓。"""
    assert critical_path_days(_structure(), ()) == 0


def test_a_point_outside_the_scope_does_not_extend_the_chain() -> None:
    """**范围外的点不算** ✓✓——**它本来就不在这次要学的东西里** ✓✓ ✓✓。"""
    assert critical_path_days(_structure(), (KnowledgePointId("k2"),)) == 0


def test_the_critical_path_covers_the_independent_points_too() -> None:
    """**独立的点不拉长链** ✓✓——**它们可以并行** ✓✓。"""
    assert (
        critical_path_days(
            _structure(),
            (KnowledgePointId("k1"), KnowledgePointId("k2"), KnowledgePointId("k4")),
        )
        == 1
    )


# --- 计划集成 --------------------------------------------------------------


def test_the_plan_follows_the_priority_when_one_is_given() -> None:
    """**给了优先级，计划就按需要排** ✓✓。"""
    plan = generate_plan(
        _goal(),
        _structure(),
        _progress(),
        priority={KnowledgePointId("k4"): 0.9, KnowledgePointId("k1"): 0.1},
    )

    assert [unit.point_id for unit in plan.units] == [
        KnowledgePointId("k4"),
        KnowledgePointId("k1"),
        KnowledgePointId("k2"),
        KnowledgePointId("k3"),
    ]


def test_the_plan_without_a_priority_is_unchanged() -> None:
    """**不给优先级就还是老样子** ✓✓——**默认行为不变** ✓✓ ✓✓。"""
    plan = generate_plan(_goal(), _structure(), _progress())

    assert [unit.point_id for unit in plan.units] == [
        KnowledgePointId("k1"),
        KnowledgePointId("k4"),
        KnowledgePointId("k2"),
        KnowledgePointId("k3"),
    ]


def test_the_priority_does_not_break_the_dependency_constraint() -> None:
    """**优先级不破坏依赖** ✓✓——**计划校验会挡住** ✓✓ ✓✓。"""
    plan = generate_plan(
        _goal(),
        _structure(),
        _progress(),
        priority={KnowledgePointId("k3"): 0.9, KnowledgePointId("k2"): 0.1},
    )

    ids = [unit.point_id for unit in plan.units]
    assert ids.index(KnowledgePointId("k2")) < ids.index(KnowledgePointId("k3"))


def test_the_overload_report_says_how_many_days_the_chain_needs() -> None:
    """**超载报告说清「依赖要几天」** ✓✓——**差在容量还是依赖** ✓✓ ✓✓。"""
    plan = generate_plan(
        _goal(
            daily_effort=DailyEffort(minutes_per_day=30),
            time_window=TimeWindow(start=date(2026, 11, 1), end=date(2026, 11, 2)),
        ),
        _structure(),
        _progress(),
    )

    assert plan.overload is not None
    assert plan.overload.critical_days == 2
    assert plan.overload.capacity_days == plan.overload.required_days - 2
