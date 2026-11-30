"""计划自适应：**根据新证据调整计划，并说清为什么调**。

四段演示：

1. **当前计划** —— 顺序、理由、排期 ✓✓；
2. **缺口分析** —— **哪儿该补** ✓✓（Day 49 ✓✓）；
3. **自适应** —— **插入、改理由、重排** ✓✓；
4. **成为一个新版本** —— **理由与差异都在版本里** ✓✓ ✓✓。
"""

from __future__ import annotations

from datetime import date

from agent_learning_coach.core.learning import (
    CapabilityRequirement,
    CourseId,
    DailyEffort,
    GoalId,
    KnowledgePoint,
    KnowledgePointId,
    KnowledgeRelation,
    KnowledgeStructure,
    LearnerId,
    LearningGoal,
    LearningProgress,
    LearningState,
    PlanId,
    PlanVersionId,
    TimeWindow,
    generate_plan,
    revise_plan,
    start_plan,
)
from agent_learning_coach.core.learning.adaptation import AdaptationPolicy
from agent_learning_coach.core.learning.remediation import analyze_prerequisites

LEARNER = LearnerId("learner-1")
COURSE = CourseId("course-1")


def _point(point_id: str, title: str) -> KnowledgePoint:
    """构造一个知识点。

    Args:
        point_id: 标识。
        title: 标题。

    Returns:
        知识点 ✓。
    """
    return KnowledgePoint(id=KnowledgePointId(point_id), title=title)


STRUCTURE = KnowledgeStructure(
    points=(
        _point("k-scope", "作用域"),
        _point("k-closure", "闭包"),
        _point("k-decorator", "装饰器"),
        _point("k-module", "模块化"),
        _point("k-test", "单元测试"),
    ),
    relations=(
        KnowledgeRelation(
            kind="requires",
            source=KnowledgePointId("k-closure"),
            target=KnowledgePointId("k-scope"),
        ),
        KnowledgeRelation(
            kind="requires",
            source=KnowledgePointId("k-decorator"),
            target=KnowledgePointId("k-closure"),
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
        learner_id=LEARNER,
        course_id=COURSE,
        statement="学会装饰器与模块化",
        outcomes=("能写出装饰器", "能拆模块"),
        requirements=(
            CapabilityRequirement(
                point_id=KnowledgePointId("k-decorator"),
                outcome="能写出装饰器",
            ),
            CapabilityRequirement(
                point_id=KnowledgePointId("k-module"),
                outcome="能拆模块",
            ),
        ),
        daily_effort=DailyEffort(minutes_per_day=60),
        time_window=TimeWindow(start=date(2026, 11, 1), end=date(2026, 11, 10)),
    )


def _progress() -> LearningProgress:
    """构造一份进度。

    Returns:
        进度 ✓。
    """
    return LearningProgress(learner_id=LEARNER, course_id=COURSE)


def main() -> None:
    """跑一遍计划自适应的演示。"""
    goal = _goal()
    progress = _progress()
    plan = generate_plan(goal, STRUCTURE, progress)

    print("=== 1. 当前计划 ===\n")
    for unit in plan.units:
        print(f"  · 第 {unit.day} 天：{unit.title}——{unit.reason}")
    print()
    print("（**计划范围 = 目标要求的点 ∪ 前置闭包 − 已学会** ✓✓）")
    print("（**理由写清「为什么学它」** ✓✓）\n")

    print("=== 2. 缺口分析 ===\n")
    states: dict[KnowledgePointId, LearningState] = {
        KnowledgePointId("k-scope"): "not_started",
        KnowledgePointId("k-closure"): "in_progress",
        KnowledgePointId("k-decorator"): "not_started",
        KnowledgePointId("k-module"): "learned",
        KnowledgePointId("k-test"): "not_started",
    }
    gaps = analyze_prerequisites(states, STRUCTURE)
    for gap in gaps:
        print(f"  · {gap.point_id}：{gap.reason}")
    print()
    print("（**「作用域」没学会** ✓✓——**「闭包」的弱是它的症状** ✓✓）\n")

    print("=== 3. 自适应 ===\n")
    adaptation = AdaptationPolicy().decide(
        plan,
        STRUCTURE,
        goal,
        gaps=gaps,
        priority={KnowledgePointId("k-test"): 0.9},
    )
    print(f"  {adaptation.describe()}")
    print()
    for unit in adaptation.plan.units:
        print(f"  · 第 {unit.day} 天：{unit.title}——{unit.reason}")
    print()
    print("（**只加不减** ✓✓——**「排不下要报告，不能少排」** ✓✓）")
    print("（**理由变了就是内容变了** ✓✓——**所以要出一个新版本** ✓✓）\n")

    print("=== 4. 成为一个新版本 ===\n")
    first = start_plan(
        goal,
        STRUCTURE,
        progress,
        plan_id=PlanId("plan-1"),
        version_id=PlanVersionId("v1"),
        reason="开始学",
        at=100.0,
    )
    second = revise_plan(
        (first,),
        goal,
        STRUCTURE,
        progress,
        version_id=PlanVersionId("v2"),
        reason=adaptation.reason,
        at=200.0,
        plan=adaptation.plan,
    )
    print(f"  版本 {second.number}：{second.reason}")
    assert second.delta is not None
    print(f"  新增：{'、'.join(str(item) for item in second.delta.added) or '无'}")
    print(f"  变更：{'、'.join(str(item) for item in second.delta.changed) or '无'}")
    print()
    print("（**调整历史与理由都在版本里** ✓✓——**「为什么这么调」要能回答** ✓✓）")


if __name__ == "__main__":
    main()
