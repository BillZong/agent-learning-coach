"""复习调度：**记住的东西会忘，所以要安排复习**。

五段演示：

1. **哪些点该复习** ✓✓——**候选只有「已学会」的** ✓✓；
2. **间隔从历史里长出来** ✓✓——**连续记住就拉长，忘一次退回起点** ✓✓；
3. **复习任务说清为什么** ✓✓；
4. **复习单元能排进计划** ✓✓；
5. **复习没通过 → 回到「学习中」** ✓✓ ✓✓。
"""

from __future__ import annotations

from agent_learning_coach.core.learning.domain import (
    CourseId,
    KnowledgePoint,
    KnowledgePointId,
    KnowledgeRelation,
    KnowledgeStructure,
    LearnerId,
)
from agent_learning_coach.core.learning.planning import review_units
from agent_learning_coach.core.learning.progress import LearningProgress
from agent_learning_coach.core.learning.review import (
    ReviewRecord,
    due_reviews,
    review_interval,
)

LEARNER = LearnerId("l1")
COURSE = CourseId("course-1")
CLOSURE = KnowledgePointId("k-closure")
SCOPE = KnowledgePointId("k-scope")
DAY = 86400.0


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
    ),
    relations=(
        KnowledgeRelation(
            kind="requires",
            source=CLOSURE,
            target=SCOPE,
        ),
    ),
)


def _progress() -> LearningProgress:
    """构造一份进度——**两个点都学会了** ✓✓。

    Returns:
        进度 ✓。
    """
    progress = LearningProgress(learner_id=LEARNER, course_id=COURSE)
    for point_id in (SCOPE, CLOSURE):
        progress = progress.start(point_id, at=0.0, reason="开始学")
        progress = progress.complete(point_id, at=DAY, reason="学会了")
    return progress


def main() -> None:
    """跑一遍复习调度的演示。"""
    progress = _progress()
    learned_at: dict[KnowledgePointId, float] = {}
    for point_id in (SCOPE, CLOSURE):
        point = progress.point(point_id)
        assert point is not None
        learned_at[point_id] = point.learned_at or 0.0
    history = {
        CLOSURE: (
            ReviewRecord(point_id=CLOSURE, at=DAY, passed=True),
            ReviewRecord(point_id=CLOSURE, at=3 * DAY, passed=True),
        ),
    }
    now = 8 * DAY

    print("=== 1. 哪些点该复习 ===\n")
    tasks = due_reviews(
        learned_at=learned_at,
        history=history,
        now=now,
    )
    for task in tasks:
        print(f"  · {task.point_id}：{task.reason}")
    print()
    print("（**候选只有「已学会」的点** ✓✓——**没学会的复习不了** ✓✓）")
    print("（**到期那一刻就算到期** ✓✓）\n")

    print("=== 2. 间隔从历史里长出来 ===\n")
    print(f"  闭包：连续两次记住 → 间隔 {review_interval(history[CLOSURE])} 天")
    failed = history[CLOSURE] + (ReviewRecord(point_id=CLOSURE, at=5 * DAY, passed=False),)
    print(f"  闭包：中间忘了一次 → 间隔 {review_interval(failed)} 天")
    print(f"  作用域：还没复习过 → 间隔 {review_interval(())} 天")
    print()
    print("（**连续记住就拉长，忘一次退回起点** ✓✓——SM-2 的形状 ✓✓）")
    print("（**间隔的两个参数没有实证** ✓✓——**真正的做法是拟合半衰期** ✓✓，")
    print("  **那要学习数据** ✓✓）\n")

    print("=== 3. 复习任务说清为什么 ===\n")
    for task in tasks:
        print(f"  · {task.point_id}：{task.reason}")
        print(f"      到期时刻 {task.due_at:.0f}｜间隔 {task.interval_days} 天")
    print()
    print("（**「为什么现在该复习它」要能回答** ✓✓）\n")

    print("=== 4. 复习单元能排进计划 ===\n")
    for unit in review_units(tasks, STRUCTURE):
        print(f"  · {unit.title}（{unit.estimated_minutes} 分钟）")
        print(f"      理由：{unit.reason}")
        print(f"      依赖：{'、'.join(str(item) for item in unit.depends_on) or '无'}")
    print()
    print("（**复习任务就是学习单元** ✓✓——**计划那边已经会排期** ✓✓）\n")

    print("=== 5. 复习没通过 → 回到「学习中」 ===\n")
    updated = progress.review(CLOSURE, at=now, reason="复习没记住")
    point = updated.point(CLOSURE)
    assert point is not None
    print(f"  闭包的状态：{point.state}")
    print(f"  迁移来源：{point.transitions[-1].source_kind}")
    print()
    print("（**提取练习比重读有效** ✓✓——**复习是「说出它」** ✓✓，**记不住就退回学习中**")
    print("  ✓✓）")
    print("（**来源单独记「reviewed」** ✓✓——**迁移历史要读得出发生了什么** ✓✓）")


if __name__ == "__main__":
    main()
