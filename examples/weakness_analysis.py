"""弱点分析：**他弱是因为前置没学会——先补哪个**。

四段演示：

1. **前置不足** —— **没学会的前置就是缺口** ✓✓；
2. **关联** —— **它卡住了谁、影响多大** ✓✓；
3. **排序** —— **先补地基** ✓✓；
4. **补习任务** —— **就是学习单元** ✓✓，**理由写清为什么先补它** ✓✓。
"""

from __future__ import annotations

from agent_learning_coach.core.learning import (
    CourseId,
    KnowledgePoint,
    KnowledgePointId,
    KnowledgeRelation,
    KnowledgeStructure,
    LearnerId,
    LearningState,
)
from agent_learning_coach.core.learning.remediation import (
    analyze_prerequisites,
    remedial_tasks,
)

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
        _point("k-this", "this 绑定"),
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
            source=KnowledgePointId("k-closure"),
            target=KnowledgePointId("k-this"),
        ),
        KnowledgeRelation(
            kind="requires",
            source=KnowledgePointId("k-decorator"),
            target=KnowledgePointId("k-closure"),
        ),
        KnowledgeRelation(
            kind="requires",
            source=KnowledgePointId("k-test"),
            target=KnowledgePointId("k-module"),
        ),
    ),
)

STATES: dict[KnowledgePointId, LearningState] = {
    KnowledgePointId("k-scope"): "not_started",
    KnowledgePointId("k-this"): "learned",
    KnowledgePointId("k-closure"): "in_progress",
    KnowledgePointId("k-decorator"): "not_started",
    KnowledgePointId("k-module"): "not_started",
    KnowledgePointId("k-test"): "not_started",
}
"""**学习者当前的状态** ✓✓——**「学会没学会」用它判断** ✓✓。"""


def main() -> None:
    """跑一遍弱点分析的演示。"""
    gaps = analyze_prerequisites(STATES, STRUCTURE)

    print("=== 1. 前置不足 ===\n")
    for gap in gaps:
        print(f"  · {gap.point_id}")
    print()
    print("（**没学会的前置就是不足** ✓✓——**没开始学也算** ✓✓）")
    print("（**判断靠状态，不靠掌握度阈值** ✓✓——**阈值没有实证** ✓✓）\n")

    print("=== 2. 关联 ===\n")
    for gap in gaps:
        print(f"  · {gap.point_id}：{gap.describe()}")
    print()
    print("（**卡住谁** ✓✓ = **直接后继** ✓✓；**影响多大** ✓✓ = **传递影响** ✓✓）")
    print("（**修地基比修末端值** ✓✓——**影响面就是「值多少」的度量** ✓✓）\n")

    print("=== 3. 排序 ===\n")
    print("  顺序：" + " → ".join(str(gap.point_id) for gap in gaps))
    print()
    print("（**影响面大的在前** ✓✓——**先补地基** ✓✓）")
    print("（**「闭包」的前置「作用域」没学会** ✓✓ → **闭包的弱是症状** ✓✓，")
    print("  **先补作用域** ✓✓）\n")

    print("=== 4. 补习任务 ===\n")
    for task in remedial_tasks(gaps[:2], STRUCTURE):
        print(f"  · {task.title}（{task.estimated_minutes} 分钟）")
        print(f"      理由：{task.reason}")
    print()
    print("（**补习任务就是学习单元** ✓✓——**粒度对齐到知识点** ✓✓，**计划那边会排期** ✓✓）")
    print("（**理由写清「为什么先补它」** ✓✓——**补的是地基，不是最急的那个** ✓✓）")


if __name__ == "__main__":
    main()
