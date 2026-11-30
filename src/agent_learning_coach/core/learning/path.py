"""学习路径：**按需要排序，按依赖与时间约束排期**。

**它回答两个问题** ✓✓：

1. **先学哪个** ✓✓——**依赖是硬约束** ✓✓，**需要程度是软目标** ✓✓；
2. **至少要几天** ✓✓——**时间约束的答案** ✓✓。

**为什么要有它** ✓✓：Day 22（ADR-0024 ✓✓）的顺序是**拓扑序** ✓✓——**并列按声明
顺序** ✓✓，**那是「能学」** ✓✓，**不是「该先学」** ✓✓。**Phase 4 要的是后者**
✓✓：**同样的范围，按需要排** ✓✓（KR2.7「实现 Learning Path Adaptation」 ✓✓）✓✓。

**三个决定** ✓✓：

1. **依赖是硬约束** ✓✓——**前置没学就不能学后面的** ✓✓（文献里的可行性条件 ✓✓）✓✓；
2. **需要程度是软目标** ✓✓——**在「能学的」里面挑最该学的** ✓✓，**不为了需要
   破坏依赖** ✓✓ ✓✓；
3. **不做全局最优搜索** ✓✓——**带前置约束的最优选择是 NP-hard 的** ✓✓（文献
   明说 ✓✓），**所以用贪心的优先级拓扑序** ✓✓：**它是确定性的、可解释的** ✓✓，
   **而且不会假装自己是全局最优** ✓✓ ✓✓。

**关键路径** ✓✓——**范围内最长依赖链的长度** ✓✓——**是时间约束的下界** ✓✓：**并行
也得这么多天** ✓✓（一条链上的点必须逐个学 ✓✓）✓✓。**它跟实际排出来的天数一比，
就知道差在「容量不够」还是「依赖太深」** ✓✓ ✓✓。
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from agent_learning_coach.core.learning.domain import (
    DomainError,
    KnowledgePoint,
    KnowledgePointId,
    KnowledgeStructure,
)


def order_by_priority(
    structure: KnowledgeStructure,
    points: Sequence[KnowledgePointId],
    *,
    priority: Mapping[KnowledgePointId, float] | None = None,
) -> tuple[KnowledgePoint, ...]:
    """按**需要程度**给知识点排序 ✓✓——**依赖是硬约束** ✓✓。

    **规则** ✓✓：**在「前置都已排好」的候选里，挑优先级最高的** ✓✓（**高的先学**
    ✓✓）；**并列按声明顺序** ✓✓，**结果确定** ✓✓。

    **为什么不是纯拓扑序** ✓✓：拓扑序只保证「能学」 ✓✓——**并列时谁先谁后是声明
    顺序** ✓✓，**跟这个学习者急不急没关系** ✓✓ ✓✓。

    **为什么不做最优搜索** ✓✓：**带前置约束的最优集合选择是 NP-hard 的** ✓✓
    （文献明说 ✓✓），**贪心是可解释的确定性答案** ✓✓ ✓✓。

    Args:
        structure: 知识结构 ✓✓。
        points: 要排的知识点 ✓✓。
        priority: 优先级（**大的先学** ✓✓）✓✓；**没给的按 0 算** ✓✓。

    Returns:
        排好序的知识点 ✓✓。

    Raises:
        DomainError: 有知识点不在结构里 ✓✓。
    """
    scores = priority or {}
    scope = list(dict.fromkeys(points))
    for point_id in scope:
        structure.point(point_id)

    position = {point.id: index for index, point in enumerate(structure.points)}
    scope_set = set(scope)
    prerequisites: dict[KnowledgePointId, tuple[KnowledgePointId, ...]] = {}
    for point_id in scope:
        prerequisites[point_id] = tuple(
            prerequisite.id
            for prerequisite in structure.prerequisites_of(point_id)
            if prerequisite.id in scope_set
        )

    ordered: list[KnowledgePoint] = []
    ordered_ids: set[KnowledgePointId] = set()
    remaining = set(scope)
    while remaining:
        ready = [
            point_id
            for point_id in remaining
            if all(item in ordered_ids for item in prerequisites[point_id])
        ]
        if not ready:
            # **依赖成环** ✓✓——**结构构造期就拒绝** ✓✓，**这里只是兜底** ✓✓
            stuck = "、".join(str(item) for item in sorted(remaining, key=str))
            raise DomainError(f"学习路径无法排序：依赖成环（{stuck}）")
        chosen = min(
            ready,
            key=lambda point_id: (-scores.get(point_id, 0.0), position[point_id]),
        )
        ordered.append(structure.point(chosen))
        ordered_ids.add(chosen)
        remaining.discard(chosen)
    return tuple(ordered)


def critical_path_days(
    structure: KnowledgeStructure,
    points: Sequence[KnowledgePointId],
) -> int:
    """范围内**最长依赖链**的长度 ✓✓——**时间约束的下界** ✓✓。

    **一条链上的点必须逐个学** ✓✓（**前置没学就不能学后面的** ✓✓），所以**并行也得
    这么多天** ✓✓。

    **它跟实际排出来的天数的差** ✓✓——**就是「容量不够」的那部分** ✓✓ ✓✓。

    Args:
        structure: 知识结构 ✓✓。
        points: 范围内的知识点 ✓✓。

    Returns:
        最少天数 ✓✓（范围为空时是 0 ✓✓）。

    Raises:
        DomainError: 有知识点不在结构里 ✓✓。
    """
    scope = list(dict.fromkeys(points))
    for point_id in scope:
        structure.point(point_id)

    scope_set = set(scope)
    depth: dict[KnowledgePointId, int] = {}
    for point in structure.order():
        if point.id not in scope_set:
            continue
        required = [
            prerequisite.id
            for prerequisite in structure.prerequisites_of(point.id)
            if prerequisite.id in scope_set
        ]
        depth[point.id] = 0 if not required else 1 + max(depth[item] for item in required)
    return max(depth.values(), default=0)


__all__ = [
    "critical_path_days",
    "order_by_priority",
]
