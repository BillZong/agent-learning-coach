"""计划版本化：**这一版基于什么、和上一版差在哪、为什么这么改**。

四段演示：

1. **一条计划线** —— 版本号是领域分配的序号 ✓✓；
2. **版本对比** —— **任意两版都能比** ✓✓（不只相邻两版 ✓✓）；
3. **变更历史** —— **跨计划线的统一视图** ✓✓，**每一行一句话说清** ✓✓；
4. **序号连续** —— **跳号要报错** ✓✓（**领域层自己拦** ✓✓）。
"""

from __future__ import annotations

from datetime import date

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
    PlanVersion,
    PlanVersionId,
    TimeWindow,
    compare_versions,
    current_plan_version,
    plan_change_history,
    revise_plan,
    start_plan,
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


STRUCTURE = KnowledgeStructure(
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


def _goal() -> LearningGoal:
    """构造一个目标。

    Returns:
        目标 ✓。
    """
    return LearningGoal(
        id=GoalId("goal-1"),
        learner_id=LearnerId("learner-1"),
        course_id=CourseId("course-1"),
        statement="学会装饰器",
        outcomes=("能写出装饰器",),
        requirements=tuple(
            CapabilityRequirement(point_id=KnowledgePointId(point_id), outcome="能写出装饰器")
            for point_id in ("k1", "k2", "k3")
        ),
        daily_effort=DailyEffort(minutes_per_day=45),
        time_window=TimeWindow(start=date(2026, 12, 1), end=date(2026, 12, 31)),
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


def main() -> None:
    """跑一遍计划版本化的演示。"""
    first = start_plan(
        _goal(),
        STRUCTURE,
        _progress(),
        plan_id=PlanId("plan-1"),
        version_id=PlanVersionId("v1"),
        reason="初次规划",
        at=1000.0,
    )
    second = revise_plan(
        (first,),
        _goal(),
        STRUCTURE,
        _progress("k1"),
        version_id=PlanVersionId("v2"),
        reason="k1 学会了，计划少一个点",
        at=2000.0,
    )

    print("=== 1. 一条计划线 ===\n")
    for version in (first, second):
        print(f"  第 {version.number} 版｜{version.reason}")
        learned = "、".join(str(item) for item in version.basis.learned_points)
        print(f"    依据：已学会 {learned or '（还没学）'}")
    print()
    current = current_plan_version((first, second))
    print(f"  当前版本：第 {current.number if current is not None else 0} 版")
    print()
    print("（**版本号是领域分配的序号** ✓✓——**时间由调用方传，可能乱序** ✓✓）")
    print("（**理由必填** ✓✓——**没有理由的版本变化无法解释** ✓✓）\n")

    print("=== 2. 版本对比 ===\n")
    delta = compare_versions(first, second)
    print(f"  新增：{'、'.join(str(item) for item in delta.added) or '无'}")
    print(f"  移除：{'、'.join(str(item) for item in delta.removed) or '无'}")
    print(f"  变更：{'、'.join(str(item) for item in delta.changed) or '无'}")
    print()
    print("（**任意两版都能比** ✓✓——**「从第 1 版到现在改了什么」** ✓✓）")
    print("（**差异只比排程** ✓✓——**标题与理由是解释，不是排程** ✓✓）\n")

    print("=== 3. 变更历史 ===\n")
    for change in plan_change_history((first, second)):
        print(f"  · {change.summary()}")
    print()
    print("（**跨计划线的统一视图** ✓✓——**版本在数据里是散的** ✓✓）")
    print("（**每一行一句话说清** ✓✓——**决策可解释性** ✓✓）\n")

    print("=== 4. 序号连续 ===\n")
    jumped = PlanVersion(
        id=PlanVersionId("v-jump"),
        plan_id=PlanId("plan-1"),
        number=5,
        plan=second.plan,
        basis=second.basis,
        reason="版本号跳了",
        at=2500.0,
        delta=None,
    )
    try:
        revise_plan(
            (first, second, jumped),
            _goal(),
            STRUCTURE,
            _progress(),
            version_id=PlanVersionId("v3"),
            reason="再来一次",
            at=3000.0,
        )
    except DomainError as error:
        print(f"  {error}")
    print()
    print("（**跳号要报错** ✓✓——**Day 25 把它记成了欠账** ✓✓，**今天由领域层自己拦**")
    print("  ✓✓）")


if __name__ == "__main__":
    main()
