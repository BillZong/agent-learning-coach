"""计划自适应的测试（Day 50）。

覆盖：**任务插入** ✓✓（新点插进去 ✓✓、已在计划里的改理由 ✓✓）、**顺序调整** ✓✓
（按优先级 ✓✓、依赖约束不被破坏 ✓✓）、**重新排期与超载** ✓✓、**理由** ✓✓、
**没变化就不算调整** ✓✓、**策略开关** ✓✓、**版本** ✓✓ ✓✓。
"""

from __future__ import annotations

from dataclasses import replace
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
    LearningPlan,
    LearningProgress,
    LearningUnit,
    PlanId,
    PlanVersionId,
    TimeWindow,
    generate_plan,
    revise_plan,
    start_plan,
)
from agent_learning_coach.core.learning.adaptation import (
    AdaptationPolicy,
    adaptation_triggers,
    check_constraints,
    needs_confirmation,
)
from agent_learning_coach.core.learning.mastery import EstimatedMastery
from agent_learning_coach.core.learning.remediation import (
    PrerequisiteGap,
    analyze_prerequisites,
)
from agent_learning_coach.core.learning.versions import plan_change_history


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


def _stale_plan() -> LearningPlan:
    """构造一份**比目标旧**的计划 ✓✓——**目标要的点它没有** ✓✓。

    **为什么要有它** ✓✓：**「插入补习单元」只在计划落后时才有意义** ✓✓——**范围
    内的点本来就在计划里** ✓✓（**计划范围含前置闭包** ✓✓，ADR-0024 ✓✓），**真正
    缺的是「计划生成之后目标又要求了新东西」** ✓✓ ✓✓。

    Returns:
        一份只含 k4 的旧计划 ✓✓。
    """
    narrow_goal = LearningGoal(
        id=GoalId("goal-1"),
        learner_id=LearnerId("learner-1"),
        course_id=CourseId("course-1"),
        statement="只会拆模块",
        outcomes=("能拆模块",),
        requirements=(CapabilityRequirement(point_id=KnowledgePointId("k4"), outcome="能拆模块"),),
        daily_effort=DailyEffort(minutes_per_day=60),
        time_window=TimeWindow(start=date(2026, 11, 1), end=date(2026, 11, 10)),
    )
    return generate_plan(narrow_goal, _structure(), _progress())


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
    plan = _stale_plan()

    adaptation = AdaptationPolicy().decide(
        plan,
        _structure(),
        _goal(),
        gaps=(_gap("k1"),),
    )

    assert adaptation.inserted == (KnowledgePointId("k1"),)
    assert adaptation.changed is True
    assert adaptation.plan.unit_for(KnowledgePointId("k1")) is not None


def test_the_inserted_task_carries_the_remediation_reason() -> None:
    """**插入的任务要写清为什么** ✓✓——**「为什么先学它」要能回答** ✓✓ ✓✓。"""
    plan = _stale_plan()

    adaptation = AdaptationPolicy().decide(
        plan,
        _structure(),
        _goal(),
        gaps=(_gap("k1"),),
    )
    unit = adaptation.plan.unit_for(KnowledgePointId("k1"))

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
    plan = _stale_plan()

    adaptation = AdaptationPolicy().decide(
        plan,
        _structure(),
        _goal(),
        gaps=(_gap("k1"),),
    )
    unit = adaptation.plan.unit_for(KnowledgePointId("k1"))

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
    adaptation = AdaptationPolicy().decide(
        _stale_plan(),
        _structure(),
        _goal(),
        gaps=(_gap("k1"),),
        priority={KnowledgePointId("k3"): 0.9, KnowledgePointId("k4"): 0.1},
    )

    assert "插入" in adaptation.reason
    assert "k1" in adaptation.reason
    assert "换了位置" in adaptation.reason


def test_the_adaptation_describes_itself() -> None:
    """**一句话说清** ✓✓。"""
    adaptation = AdaptationPolicy().decide(
        _stale_plan(),
        _structure(),
        _goal(),
        gaps=(_gap("k1"),),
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
    first = start_plan(
        _goal(),
        _structure(),
        _progress(),
        plan_id=PlanId("plan-1"),
        version_id=PlanVersionId("v1"),
        reason="开始学",
        at=100.0,
    )
    plan = generate_plan(_goal(), _structure(), _progress())

    adaptation = AdaptationPolicy().decide(
        plan,
        _structure(),
        _goal(),
        gaps=(_gap("k1"),),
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
    # **差异只比排程** ✓✓（ADR-0025 §5 ✓✓）——**只改了理由，差异就是空的** ✓✓
    assert second.delta.is_empty is True
    # **但摘说要照实说「改了理由」** ✓✓——**说「内容没变」是假话** ✗✗ ✓✓
    history = plan_change_history((first, second))
    assert "理由" in history[-1].summary()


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
    unit = adaptation.plan.unit_for(KnowledgePointId("k1"))
    assert unit is not None
    assert "前置不足" in unit.reason
    # **范围外的缺口不采纳，但要说出来** ✓✓——**静默丢掉就是「假装没问题」** ✗✗ ✓✓
    assert adaptation.out_of_scope_gaps == (KnowledgePointId("k5"),)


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


# --- Day 54：触发条件、调整约束、人工确认边界 -------------------------------


def test_a_new_gap_triggers_the_adaptation() -> None:
    """**出现了新的前置不足 → 该调** ✓✓。"""
    triggers = adaptation_triggers(gaps=(_gap("k1"),))

    assert len(triggers) == 1
    assert triggers[0].kind == "evidence"
    assert triggers[0].point_id == KnowledgePointId("k1")


def test_a_newly_learned_point_triggers_the_scope_change() -> None:
    """**学会了某个点 → 计划范围要缩小** ✓✓。"""
    triggers = adaptation_triggers(
        learned_now=(KnowledgePointId("k1"),),
        learned_before=(),
    )

    assert len(triggers) == 1
    assert triggers[0].kind == "scope"
    assert triggers[0].point_id == KnowledgePointId("k1")


def test_a_point_that_was_already_learned_is_not_a_trigger() -> None:
    """**早就学会的点不是新触发** ✓✓。"""
    triggers = adaptation_triggers(
        learned_now=(KnowledgePointId("k1"),),
        learned_before=(KnowledgePointId("k1"),),
    )

    assert triggers == ()


def test_a_due_review_triggers_the_adaptation() -> None:
    """**有到期的复习 → 该调** ✓✓（Day 52 ✓✓）。"""
    triggers = adaptation_triggers(due_reviews=(KnowledgePointId("k1"),))

    assert len(triggers) == 1
    assert triggers[0].kind == "review"


def test_a_changed_order_triggers_the_adaptation() -> None:
    """**优先级变了 → 该调** ✓✓。"""
    triggers = adaptation_triggers(order_changed=True)

    assert len(triggers) == 1
    assert triggers[0].kind == "order"


def test_nothing_to_do_means_no_trigger() -> None:
    """**没有触发就是没有触发** ✓✓。"""
    assert adaptation_triggers() == ()


def test_the_adaptation_does_not_remove_anything() -> None:
    """**只加不减** ✓✓——**不砍计划里的内容** ✓✓（ADR-0024 ✓✓）✓✓。"""
    plan = generate_plan(_goal(), _structure(), _progress())
    adaptation = AdaptationPolicy().decide(
        plan,
        _structure(),
        _goal(),
        gaps=(_gap("k5"),),
    )

    violations = check_constraints(plan, adaptation.plan)

    assert violations == ()


def test_a_removal_is_a_violation() -> None:
    """**移除了已承诺的知识点 → 违反约束** ✓✓。"""
    plan = generate_plan(_goal(), _structure(), _progress())
    # **去掉那个没有后继的点** ✓✓——**去掉有后继的会破坏依赖** ✓✓（**计划构造期就
    # 拒绝** ✓✓，**那条约束是被强制的** ✓✓）
    smaller = LearningPlan(
        goal_id=plan.goal_id,
        units=tuple(unit for unit in plan.units if unit.point_id != KnowledgePointId("k4")),
        days=(),
        overload=plan.overload,
        unmet_prerequisites=plan.unmet_prerequisites,
        diagnosis_id=plan.diagnosis_id,
    )

    violations = check_constraints(plan, smaller)

    assert len(violations) == 1
    assert "移除" in violations[0]


def test_only_inserting_and_reordering_needs_no_confirmation() -> None:
    """**只插入与重排不用人点头** ✓✓——**承诺没变** ✓✓ ✓✓。"""
    plan = generate_plan(_goal(), _structure(), _progress())
    adaptation = AdaptationPolicy().decide(
        plan,
        _structure(),
        _goal(),
        gaps=(_gap("k5"),),
        priority={KnowledgePointId("k4"): 0.9},
    )

    assert adaptation.needs_confirmation is False
    assert adaptation.confirmation_reason == ""


def test_a_violation_needs_confirmation() -> None:
    """**违反约束 → 要人点头** ✓✓。"""
    confirm, reason = needs_confirmation(violations=("移除了 1 个已承诺的知识点",))

    assert confirm is True
    assert "移除" in reason


def test_a_changed_goal_needs_confirmation() -> None:
    """**目标要求的知识点变了 → 要人点头** ✓✓——**承诺变了** ✓✓。"""
    confirm, reason = needs_confirmation(goal_points_changed=True)

    assert confirm is True
    assert "目标" in reason


def test_a_changed_time_commitment_needs_confirmation() -> None:
    """**时间窗口或每日投入变了 → 要人点头** ✓✓。"""
    confirm, reason = needs_confirmation(time_commitments_changed=True)

    assert confirm is True
    assert "时间" in reason


def test_the_decision_carries_the_triggers_and_the_confirmation() -> None:
    """**一次决定要带上触发与确认** ✓✓——**「为什么调」与「要不要问人」都在** ✓✓ ✓✓。"""
    plan = generate_plan(_goal(), _structure(), _progress())
    adaptation = AdaptationPolicy().decide(
        plan,
        _structure(),
        _goal(),
        gaps=(_gap("k1"),),
        due_reviews=(KnowledgePointId("k1"),),
        goal_points_changed=True,
    )

    kinds = {trigger.kind for trigger in adaptation.triggers}
    assert "evidence" in kinds
    assert "review" in kinds
    assert adaptation.needs_confirmation is True
    assert adaptation.confirmation_reason


# --- 复习单元（Day 79 · P4-2）---------------------------------------------


def _plan_with_review() -> LearningPlan:
    """构造一份**带复习单元**的计划 ✓✓--**复习排在最前面** ✓✓ ✓✓。

    Returns:
        学习计划 ✓✓。
    """
    progress = LearningProgress(learner_id=LearnerId("learner-1"), course_id=CourseId("course-1"))
    progress = progress.start(KnowledgePointId("k1"), at=0.0, reason="开始学")
    progress = progress.complete(KnowledgePointId("k1"), at=1.0, reason="学会了")
    plan = generate_plan(_goal(), _structure(), progress)
    review = LearningUnit(
        point_id=KnowledgePointId("k1"),
        title="作用域",
        reason="复习：上次记住了 1 次，该复习了",
        kind="review",
        estimated_minutes=30,
        day=0,
    )
    learn = [replace(unit, day=index + 1) for index, unit in enumerate(plan.units)]
    return LearningPlan(goal_id=plan.goal_id, units=(review, *learn), days=plan.days)


def test_the_review_unit_is_not_reordered_by_priority() -> None:
    """**优先级说的是「先学哪个」** ✓✓--**复习到期就该做，不排队** ✓✓ ✓✓。

    **复习单元留在最前面** ✓✓--**到期的事先做** ✓✓（**P4-2** ✓✓）✓✓。
    """
    plan = _plan_with_review()

    adapted = AdaptationPolicy().decide(
        plan,
        _structure(),
        _goal(),
        priority={KnowledgePointId("k4"): 0.9, KnowledgePointId("k3"): 0.1},
    )

    assert adapted.plan.units[0].kind == "review"
    assert adapted.plan.units[0].point_id == KnowledgePointId("k1")


def test_the_review_unit_keeps_no_dependencies() -> None:
    """**复习单元不等任何东西** ✓✓--**它的前置早就学会了** ✓✓ ✓✓。

    **依赖重算不能给它加上前置** ✗✗ ✗✗--**前置不在计划里，加了就说不通** ✗✗
    ✗✗ ✓✓。
    """
    plan = _plan_with_review()

    adapted = AdaptationPolicy().decide(
        plan,
        _structure(),
        _goal(),
        gaps=(_gap("k3"),),
    )

    review = adapted.plan.units[0]
    assert review.kind == "review"
    assert review.depends_on == ()
