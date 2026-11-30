"""学习路径：**按需要排序，按依赖与时间约束排期**。

四段演示：

1. **拓扑序** —— 「能学」的顺序 ✓✓（**依赖是硬约束** ✓✓）；
2. **按需要排** —— 在「能学的」里挑最该学的 ✓✓（**Phase 4 的自适应路径** ✓✓）；
3. **关键路径** —— **并行也得这么多天** ✓✓；
4. **超载报告** —— **差在容量还是差在依赖** ✓✓，**两者的处置完全不同** ✓✓。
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
    TimeWindow,
    generate_plan,
)
from agent_learning_coach.core.learning.path import critical_path_days, order_by_priority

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
        _point("k-arrow", "箭头函数"),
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
            source=KnowledgePointId("k-arrow"),
            target=KnowledgePointId("k-closure"),
        ),
        KnowledgeRelation(
            kind="requires",
            source=KnowledgePointId("k-test"),
            target=KnowledgePointId("k-module"),
        ),
    ),
)

SCOPE = (
    KnowledgePointId("k-scope"),
    KnowledgePointId("k-closure"),
    KnowledgePointId("k-arrow"),
    KnowledgePointId("k-module"),
    KnowledgePointId("k-test"),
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
        statement="把函数式与模块化都吃透",
        outcomes=("能用闭包写代码", "能拆模块并写测试"),
        requirements=(
            CapabilityRequirement(
                point_id=KnowledgePointId("k-arrow"),
                outcome="能用闭包写代码",
            ),
            CapabilityRequirement(
                point_id=KnowledgePointId("k-test"),
                outcome="能拆模块并写测试",
            ),
        ),
        daily_effort=DailyEffort(minutes_per_day=45),
        time_window=TimeWindow(start=date(2026, 11, 1), end=date(2026, 11, 3)),
    )


def _progress() -> LearningProgress:
    """构造一份进度——**什么都还没学** ✓✓。

    Returns:
        进度 ✓。
    """
    return LearningProgress(learner_id=LEARNER, course_id=COURSE)


def main() -> None:
    """跑一遍学习路径的演示。"""
    print("=== 1. 拓扑序 ===\n")
    for index, point in enumerate(STRUCTURE.order(), start=1):
        print(f"  {index}. {point.title}")
    print()
    print("（**这是「能学」的顺序** ✓✓——**依赖是硬约束** ✓✓）")
    print("（**并列按声明顺序** ✓✓——**跟这个学习者急不急没关系** ✓✓）\n")

    print("=== 2. 按需要排 ===\n")
    priority = {
        KnowledgePointId("k-module"): 0.9,
        KnowledgePointId("k-scope"): 0.2,
        KnowledgePointId("k-arrow"): 0.1,
    }
    for index, point in enumerate(order_by_priority(STRUCTURE, SCOPE, priority=priority), start=1):
        print(f"  {index}. {point.title}")
    print()
    print("（**「模块化」最急** ✓✓——**它没有前置** ✓✓，**所以能排第一** ✓✓）")
    print("（**「闭包」很急** ✓✓，**但它的前置「作用域」还没排** ✓✓ → **前置在前** ✓✓）")
    print("（**依赖是硬约束，需要程度是软目标** ✓✓——**不为了需要破坏依赖** ✓✓）\n")

    print("=== 3. 关键路径 ===\n")
    print(f"  这个范围至少要 {critical_path_days(STRUCTURE, SCOPE)} 天")
    print()
    print("（**一条链上的点必须逐个学** ✓✓——**并行也得这么多天** ✓✓）")
    print("（**这是时间约束的下界** ✓✓——**再快也不能更快** ✓✓）\n")

    print("=== 4. 超载报告 ===\n")
    plan = generate_plan(_goal(), STRUCTURE, _progress())
    if plan.overload is not None:
        required = plan.overload.required_days
        available = plan.overload.available_days
        print(f"  排下来要 {required} 天｜窗口只有 {available} 天")
        print(f"  其中依赖链要 {plan.overload.critical_days} 天")
        capacity_days = plan.overload.capacity_days
        print(f"  纯粹因为**容量不够**多出来的：{capacity_days} 天")
        print()
        print("（**加时间能解决容量那部分** ✓✓，**依赖深只能改路线** ✓✓）")
        print("（**两者的处置完全不同** ✓✓——**所以要分开报** ✓✓）")
    else:
        print("  装得下，没有超载。")


if __name__ == "__main__":
    main()
