"""可解释性：**把决策说清楚，而且说清的话要能被核对**。

四段演示：

1. **统一的解释形状** ✓✓——**结论 / 判断依据 / 证据 / 变更明细** ✓✓；
2. **自适应为什么这么调** ✓✓——**判断依据就是触发** ✓✓（**事实，不是说辞** ✓✓）；
3. **薄弱点凭什么说他弱** ✓✓——**证据要能一路查回去** ✓✓；
4. **漂了的解释要能报出来** ✓✓——**而不是等人发现** ✓✓ ✓✓。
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
    detect_weaknesses,
    generate_plan,
)
from agent_learning_coach.core.learning.adaptation import AdaptationPolicy
from agent_learning_coach.core.learning.explanation import (
    check_adaptation_explanation,
    check_weakness_explanation,
    explain_adaptation,
    explain_weakness,
)
from agent_learning_coach.core.learning.mastery import EstimatedMastery
from agent_learning_coach.core.learning.remediation import PrerequisiteGap


def _structure() -> KnowledgeStructure:
    """构造一个知识结构——**k1 → k2 → k3** 一条链 ✓✓。

    Returns:
        知识结构 ✓。
    """
    return KnowledgeStructure(
        points=(
            KnowledgePoint(id=KnowledgePointId("k1"), title="作用域"),
            KnowledgePoint(id=KnowledgePointId("k2"), title="闭包"),
            KnowledgePoint(id=KnowledgePointId("k3"), title="装饰器"),
            KnowledgePoint(id=KnowledgePointId("k4"), title="模块"),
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
    """构造一个学习目标。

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


def main() -> None:
    """跑一遍可解释性的演示。"""
    structure = _structure()
    goal = _goal()
    previous = generate_plan(goal, structure, _progress())

    print("=== 1. 自适应为什么这么调 ===\n")
    gap = PrerequisiteGap(
        point_id=KnowledgePointId("k1"),
        blocks=(KnowledgePointId("k2"),),
        impact=2,
        mastery=0.2,
        certainty=0.8,
        reason="前置不足：k1 还没开始学；卡住 k2",
    )
    adaptation = AdaptationPolicy().decide(
        previous,
        structure,
        goal,
        gaps=(gap,),
        due_reviews=(KnowledgePointId("k2"),),
    )
    explanation = explain_adaptation(adaptation, previous)
    print(explanation.render())
    print()
    print("（**判断依据就是触发** ✓✓——**事实，不是说辞** ✓✓）")
    print("（**三段结构照搬 ADR-0013 的反思** ✓✓——**结论 / 判断依据 / 证据** ✓✓）\n")

    print("=== 2. 薄弱点凭什么说他弱 ===\n")
    estimates = (
        EstimatedMastery(
            point_id=KnowledgePointId("k2"),
            mastery=0.3,
            certainty=0.9,
            evidence_count=2,
            evidence_weight=2.0,
            updated_at=0.0,
            evidence_ids=("ev-1", "ev-2"),
        ),
    )
    weakness = detect_weaknesses(estimates, structure)[0]
    print(explain_weakness(weakness).render())
    print()
    print("（**证据要能一路查回去** ✓✓——**ev-1、ev-2 能查回原始记录** ✓✓）\n")

    print("=== 3. 漂了的解释要能报出来 ===\n")
    print("  刚生成的解释：")
    issues = check_adaptation_explanation(explanation, adaptation, previous)
    print(f"    核对结果：{issues or '一致'}")
    print()
    stale = explanation.__class__(
        subject=explanation.subject,
        conclusion="因为我们想让他早点搞定",
        basis=explanation.basis,
        evidence=explanation.evidence,
        claims=explanation.claims,
        fingerprint=explanation.fingerprint,
    )
    print("  被改过结论的解释：")
    for issue in check_adaptation_explanation(stale, adaptation, previous):
        print(f"    · {issue}")
    print()
    print("（**解释一旦自己写出来，它就会漂** ✗✗——**计划改了，解释还挂着旧理由** ✗✗）")
    print("（**所以解释只能从决策派生** ✓✓，**而且要能核对** ✓✓ ✓✓）")
    print()
    print("  薄弱点的解释也能核对：")
    weak_explanation = explain_weakness(weakness)
    print(f"    {check_weakness_explanation(weak_explanation, weakness) or '一致'}")


if __name__ == "__main__":
    main()
