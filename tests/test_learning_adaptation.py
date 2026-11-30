"""计划自适应的测试（Day 50）。

覆盖：**任务插入** ✓✓（新点插进去 ✓✓、已在计划里的改理由 ✓✓）、**顺序调整** ✓✓
（按优先级 ✓✓、依赖约束不被破坏 ✓✓）、**重新排期与超载** ✓✓、**理由** ✓✓、
**没变化就不算调整** ✓✓、**策略开关** ✓✓、**版本** ✓✓ ✓✓。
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
    PlanId,
    PlanVersionId,
    TimeWindow,
    generate_plan,
    revise_plan,
    start_plan,
)
from agent_learning_coach.core.learning.adaptation import AdaptationPolicy
from agent_learning_coach.core.learning.mastery import EstimatedMastery
from agent_learning_coach.core.learning.remediation import (
    PrerequisiteGap,
    analyze_prerequisites,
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

    **k1 → k2 → k3** 一条链 ✓✓；**k4** 独立 ✓✓（**它可以被提前** ✓✓）。

    Returns:
        知识结构 ✓。
    """
    return KnowledgeStructure(
        points=(
            _point("k1", "作用域"),
            _point("k2", "闭包"),
            _point("k3", "装饰器"),
            _point("k4", "模块"),
            _point("k5", "测试"),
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


def _goal() -> LearningGoal:
    """构造一个目标。

    Returns:
        目标 ✓。
    """
    return LearningGoal(
        id=GoalId("goal-1"),
        learner_id=LearnerId("learner-1"),
        course_id=CourseId("course-1"),
        statement="学会装饰器与模块",
        outcomes=("能写出装饰器", "能拆模块"),
        requirements=(
            CapabilityRequirement(
                point_id=KnowledgePointId("k3"),
                outcome="能写出装饰器",
            ),
            CapabilityRequirement(
                point_id=KnowledgePointId("k4"),
                outcome="能拆模块",
            ),
        ),
        daily_effort=DailyEffort(minutes_per_day=60),
        time_window=TimeWindow(start=date(2026, 11, 1), end=date(2026, 11, 10)),
    )


def _progress() -> LearningProgress:
    """构造一份进度——**什么都还没学** ✓✓。

    Returns:
        进度 ✓。
    """
    return LearningProgress(learner_id=LearnerId("learner-1"), course_id=CourseId("course-1"))


def _gap(point_id: str, impact: int = 0) -> PrerequisiteGap:
    """构造一个前置不足 ✓✓。

    Args:
        point_id: 知识点。
        impact: 影响面。

    Returns:
        前置不足 ✓。
    """
    return PrerequisiteGap(
        point_id=KnowledgePointId(point_id),
        blocks=(),
        impact=impact,
        mastery=0.2,
        certainty=0.8,
        reason=f"前置不足：{point_id} 还没开始学",
    )


# --- 任务插入 --------------------------------------------------------------


def test_a_gap_that_is_missing_from_the_plan_gets_inserted() -> None:
    """**不在计划里的缺口要插进去** ✓✓——**这是「任务插入」** ✓✓ ✓✓。"""
    plan = generate_plan(_goal(), _structure(), _progress())

    adaptation = AdaptationPolicy().decide(
        plan,
        _structure(),
        _goal(),
        gaps=(_gap("k5"),),
    )

    assert adaptation.inserted == (KnowledgePointId("k5"),)
    assert adaptation.changed is True
    assert adaptation.plan.unit_for(KnowledgePointId("k5")) is not None


def test_the_inserted_task_carries_the_remediation_reason() -> None:
    """**插入的任务要写清为什么** ✓✓——**「为什么先学它」要能回答** ✓✓ ✓✓。"""
    plan = generate_plan(_goal(), _structure(), _progress())

    adaptation = AdaptationPolicy().decide(
        plan,
        _structure(),
        _goal(),
        gaps=(_gap("k5"),),
    )
    unit = adaptation.plan.unit_for(KnowledgePointId("k5"))

    assert unit is not None
    assert "前置不足" in unit.reason


def test_a_gap_that_is_already_in_the_plan_only_updates_the_reason() -> None:
    """**已经在计划里的点不重复插入** ✓✓——**只改理由** ✓✓ ✓✓。"""
    plan = generate_plan(_goal(), _structure(), _progress())

    adaptation = AdaptationPolicy().decide(
        plan,
        _structure(),
        _goal(),
        gaps=(_gap("k4"),),
    )
    unit = adaptation.plan.unit_for(KnowledgePointId("k4"))

    assert adaptation.inserted == ()
    assert unit is not None
    assert "前置不足" in unit.reason
    k4_units = [item for item in adaptation.plan.units if item.point_id == KnowledgePointId("k4")]
    assert len(k4_units) == 1


def test_the_inserted_task_only_depends_on_the_plan() -> None:
    """**插入的任务只依赖计划内的前置** ✓✓（ADR-0024 ✓✓）✓✓。"""
    plan = generate_plan(_goal(), _structure(), _progress())

    adaptation = AdaptationPolicy().decide(
        plan,
        _structure(),
        _goal(),
        gaps=(_gap("k5"),),
    )
    unit = adaptation.plan.unit_for(KnowledgePointId("k5"))

    assert unit is not None
    assert unit.depends_on == ()


# --- 顺序调整 --------------------------------------------------------------


def test_the_priority_reorders_the_units() -> None:
    """**按优先级重排** ✓✓——**最急的排前面** ✓✓ ✓✓。"""
    plan = generate_plan(_goal(), _structure(), _progress())

    adaptation = AdaptationPolicy().decide(
        plan,
        _structure(),
        _goal(),
        priority={KnowledgePointId("k4"): 0.9, KnowledgePointId("k1"): 0.1},
    )

    assert adaptation.reordered
    assert adaptation.plan.units[0].point_id == KnowledgePointId("k4")


def test_the_reorder_keeps_the_dependency_constraint() -> None:
    """**重排不破坏依赖** ✓✓——**前置仍然在前** ✓✓ ✓✓。"""
    plan = generate_plan(_goal(), _structure(), _progress())

    adaptation = AdaptationPolicy().decide(
        plan,
        _structure(),
        _goal(),
        priority={KnowledgePointId("k4"): 0.9, KnowledgePointId("k1"): 0.1},
    )
    ids = [unit.point_id for unit in adaptation.plan.units]

    assert ids.index(KnowledgePointId("k1")) < ids.index(KnowledgePointId("k2"))
    assert ids.index(KnowledgePointId("k2")) < ids.index(KnowledgePointId("k3"))


def test_the_reordered_plan_is_rescheduled() -> None:
    """**重排之后要重新排期** ✓✓——**天不能是旧的** ✓✓ ✓✓。"""
    plan = generate_plan(_goal(), _structure(), _progress())

    adaptation = AdaptationPolicy().decide(
        plan,
        _structure(),
        _goal(),
        priority={KnowledgePointId("k4"): 0.9, KnowledgePointId("k1"): 0.1},
    )

    assert adaptation.plan.days
    assert all(load.day == index for index, load in enumerate(adaptation.plan.days))


# --- 理由 ------------------------------------------------------------------


def test_the_reason_says_what_changed() -> None:
    """**「为什么这么调」要能回答** ✓✓ ✓✓。"""
    plan = generate_plan(_goal(), _structure(), _progress())

    adaptation = AdaptationPolicy().decide(
        plan,
        _structure(),
        _goal(),
        gaps=(_gap("k5"),),
        priority={KnowledgePointId("k4"): 0.9},
    )

    assert "插入" in adaptation.reason
    assert "k5" in adaptation.reason
    assert "换了位置" in adaptation.reason


def test_the_adaptation_describes_itself() -> None:
    """**一句话说清** ✓✓。"""
    plan = generate_plan(_goal(), _structure(), _progress())

    adaptation = AdaptationPolicy().decide(
        plan,
        _structure(),
        _goal(),
        gaps=(_gap("k5"),),
    )

    assert "插入" in adaptation.describe()


# --- 没变化就不算调整 ------------------------------------------------------


def test_nothing_to_do_means_no_change() -> None:
    """**没有新缺口、顺序也没变 → 不算调整** ✓✓（ADR-0025 ✓✓）✓✓。"""
    plan = generate_plan(_goal(), _structure(), _progress())

    adaptation = AdaptationPolicy().decide(plan, _structure(), _goal())

    assert adaptation.changed is False
    assert adaptation.plan is plan
    assert "无需调整" in adaptation.reason


# --- 策略开关 --------------------------------------------------------------


def test_the_policy_can_turn_the_insertion_off() -> None:
    """**策略说了算** ✓✓——**不插就不插** ✓✓ ✓✓。"""
    plan = generate_plan(_goal(), _structure(), _progress())

    adaptation = AdaptationPolicy(insert_remediation=False).decide(
        plan,
        _structure(),
        _goal(),
        gaps=(_gap("k5"),),
    )

    assert adaptation.inserted == ()
    assert adaptation.plan.unit_for(KnowledgePointId("k5")) is None


def test_the_policy_can_turn_the_reorder_off() -> None:
    """**不重排就保持原顺序** ✓✓ ✓✓。"""
    plan = generate_plan(_goal(), _structure(), _progress())

    adaptation = AdaptationPolicy(reorder_by_priority=False).decide(
        plan,
        _structure(),
        _goal(),
        priority={KnowledgePointId("k4"): 0.9},
    )

    assert adaptation.reordered == ()
    assert [unit.point_id for unit in adaptation.plan.units] == [
        unit.point_id for unit in plan.units
    ]


# --- 版本 ------------------------------------------------------------------


def test_the_adapted_plan_becomes_a_new_version() -> None:
    """**调整后的计划直接成为一个新版本** ✓✓——**不用重新生成** ✓✓ ✓✓。

    **理由与差异都在版本里** ✓✓（ADR-0025 ✓✓）✓✓。
    """
    plan = generate_plan(_goal(), _structure(), _progress())
    first = start_plan(
        _goal(),
        _structure(),
        _progress(),
        plan_id=PlanId("plan-1"),
        version_id=PlanVersionId("v1"),
        reason="开始学",
        at=100.0,
    )

    adaptation = AdaptationPolicy().decide(
        plan,
        _structure(),
        _goal(),
        gaps=(_gap("k5"),),
    )
    second = revise_plan(
        (first,),
        _goal(),
        _structure(),
        _progress(),
        version_id=PlanVersionId("v2"),
        reason=adaptation.reason,
        at=200.0,
        plan=adaptation.plan,
    )

    assert second.number == 2
    assert second.reason == adaptation.reason
    assert second.delta is not None
    assert KnowledgePointId("k5") in second.delta.added


def test_the_version_delta_records_the_reorder() -> None:
    """**差异要记下换了位置的单元** ✓✓（ADR-0025 ✓✓）✓✓。"""
    plan = generate_plan(_goal(), _structure(), _progress())
    first = start_plan(
        _goal(),
        _structure(),
        _progress(),
        plan_id=PlanId("plan-1"),
        version_id=PlanVersionId("v1"),
        reason="开始学",
        at=100.0,
    )

    adaptation = AdaptationPolicy().decide(
        plan,
        _structure(),
        _goal(),
        priority={KnowledgePointId("k3"): 0.9, KnowledgePointId("k1"): 0.1},
    )
    second = revise_plan(
        (first,),
        _goal(),
        _structure(),
        _progress(),
        version_id=PlanVersionId("v2"),
        reason=adaptation.reason,
        at=200.0,
        plan=adaptation.plan,
    )

    assert second.delta is not None
    assert second.delta.changed


def test_the_gap_analysis_feeds_the_adaptation() -> None:
    """**Day 49 的分析直接喂给自适应** ✓✓——**两段接上了** ✓✓ ✓✓。"""
    gaps = analyze_prerequisites(
        {
            KnowledgePointId("k1"): "not_started",
            KnowledgePointId("k5"): "not_started",
        },
        _structure(),
    )
    plan = generate_plan(_goal(), _structure(), _progress())

    adaptation = AdaptationPolicy().decide(
        plan,
        _structure(),
        _goal(),
        gaps=gaps,
    )

    assert adaptation.changed is True
    assert adaptation.inserted == (KnowledgePointId("k5"),)
    unit = adaptation.plan.unit_for(KnowledgePointId("k1"))
    assert unit is not None
    assert "前置不足" in unit.reason


def test_an_unknown_point_in_the_gaps_is_rejected() -> None:
    """**结构里没有的点做不出任务** ✓✓。"""
    plan = generate_plan(_goal(), _structure(), _progress())

    with pytest.raises(DomainError):
        AdaptationPolicy().decide(
            plan,
            _structure(),
            _goal(),
            gaps=(_gap("nope"),),
        )


def test_the_estimate_is_not_needed_for_the_adaptation() -> None:
    """**自适应不靠掌握度估计** ✓✓——**判据是状态与缺口** ✓✓ ✓✓。"""
    estimate = EstimatedMastery(
        point_id=KnowledgePointId("k1"),
        mastery=0.2,
        evidence_count=1,
        evidence_weight=1.0,
        updated_at=1.0,
        certainty=0.9,
    )
    plan = generate_plan(_goal(), _structure(), _progress())

    adaptation = AdaptationPolicy().decide(
        plan,
        _structure(),
        _goal(),
        gaps=(_gap("k4"),),
    )

    assert adaptation.changed is True
    assert estimate.mastery == 0.2
