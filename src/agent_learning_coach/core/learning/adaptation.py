"""计划自适应：**根据新证据调整学习计划，并说清为什么调**。

**它是 Phase 4 闭环的最后一环** ✓✓：**Day 49 算出「哪儿该补」** ✓✓，**今天把它
变成计划** ✓✓。

**三个决定** ✓✓：

1. **只加不减** ✓✓——**「排不下要报告，不能少排」** ✓✓（ADR-0024 ✓✓）：**自适
   应不砍内容** ✓✓，**它只加与重排** ✓✓ ✓✓。
2. **理由写进单元** ✓✓——**每个被调整的单元都要能回答「为什么先学它」** ✓✓
   （**解释与排程分开** ✓✓——**理由是解释** ✓✓，**差异是排程** ✓✓，ADR-0025 ✓✓）
   ✓✓。
3. **没变化就不算调整** ✓✓——**内容没变就不产生新版本** ✓✓（ADR-0025 ✓✓）：**调用
   方拿到的 ``changed`` 是假的，就不用去写版本** ✓✓ ✓✓。

**为什么要有「策略」这个对象** ✓✓：**「什么时候调、调什么、为什么」是三个决定**
✓✓——**把它们写进一个可查的规则** ✓✓，**而不是散在调用方的 if 里** ✓✓ ✓✓。
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace

from agent_learning_coach.core.learning.domain import (
    KnowledgePointId,
    KnowledgeStructure,
)
from agent_learning_coach.core.learning.path import order_by_priority
from agent_learning_coach.core.learning.planning import (
    EffortEstimator,
    LearningGoal,
    LearningPlan,
    LearningUnit,
    overload_report,
    schedule_units,
)
from agent_learning_coach.core.learning.remediation import (
    PrerequisiteGap,
    remedial_tasks,
)


@dataclass(frozen=True)
class Adaptation:
    """一次计划自适应的结果 ✓✓——**值对象**。"""

    plan: LearningPlan
    """调整后的计划 ✓✓。"""

    inserted: tuple[KnowledgePointId, ...] = ()
    """新插入的补习单元 ✓✓。"""

    reordered: tuple[KnowledgePointId, ...] = ()
    """换了位置的单元 ✓✓。"""

    updated: tuple[KnowledgePointId, ...] = ()
    """**改了理由**的单元 ✓✓——**理由变了就是内容变了** ✓✓（ADR-0025 ✓✓）。
    """

    reason: str = ""
    """**为什么这么调** ✓✓——**要能回答** ✓✓ ✓✓。"""

    @property
    def changed(self) -> bool:
        """**这次调整动了什么吗** ✓✓。"""
        return bool(self.inserted or self.reordered or self.updated)

    def describe(self) -> str:
        """一句话说清 ✓✓。

        Returns:
            描述 ✓✓。
        """
        if not self.changed:
            return f"{self.reason}"
        parts = []
        if self.inserted:
            inserted = "、".join(str(item) for item in self.inserted)
            parts.append(f"插入 {len(self.inserted)} 个补习单元（{inserted}）")
        if self.updated:
            parts.append(f"{len(self.updated)} 个单元的理由改了")
        if self.reordered:
            parts.append(f"{len(self.reordered)} 个单元换了位置")
        return "；".join(parts)


@dataclass(frozen=True)
class AdaptationPolicy:
    """计划自适应的策略 ✓✓——**值对象**。

    **两个开关** ✓✓：**要不要插补习任务** ✓✓、**要不要按优先级重排** ✓✓。

    **为什么只有两个开关** ✓✓：**其余的决定都是事实推出来的** ✓✓——**插哪些任务**
    ✓✓（调用方给的缺口 ✓✓）、**插在哪里** ✓✓（依赖约束 ✓✓）、**为什么调** ✓✓
    （差异 ✓✓）✓✓ ✓✓。
    """

    insert_remediation: bool = True
    """**要不要把补习任务插进计划** ✓✓。"""

    reorder_by_priority: bool = True
    """**要不要按优先级重排** ✓✓。"""

    def decide(
        self,
        plan: LearningPlan,
        structure: KnowledgeStructure,
        goal: LearningGoal,
        *,
        gaps: tuple[PrerequisiteGap, ...] = (),
        priority: Mapping[KnowledgePointId, float] | None = None,
        estimator: EffortEstimator | None = None,
    ) -> Adaptation:
        """决定**要不要调、调什么、为什么** ✓✓——**纯函数** ✓✓。

        Args:
            plan: 当前计划 ✓✓。
            structure: 知识结构 ✓✓。
            goal: 学习目标 ✓✓（**排期与超载要靠它** ✓✓）。
            gaps: 前置不足 ✓✓（**调用方给哪些，就考虑哪些** ✓✓）。
            priority: 优先级（**大的先学** ✓✓）。
            estimator: 估时器 ✓✓。

        Returns:
            自适应结果 ✓✓——**没变化时计划原样返回** ✓✓ ✓✓。
        """
        existing = {unit.point_id: unit for unit in plan.units}
        units: list[LearningUnit] = list(plan.units)
        inserted: list[KnowledgePointId] = []
        updated: list[KnowledgePointId] = []

        if self.insert_remediation and gaps:
            for unit in remedial_tasks(gaps, structure, goal=goal, estimator=estimator):
                if unit.point_id in existing:
                    units[units.index(existing[unit.point_id])] = replace(
                        existing[unit.point_id],
                        reason=unit.reason,
                    )
                    updated.append(unit.point_id)
                    continue
                # **只留计划内的前置** ✓✓——**计划里的依赖必须是计划内的点** ✓✓
                # （ADR-0024 ✓✓：**已经学会的前置不构成计划内的依赖** ✓✓）✓✓
                in_plan = {item.point_id for item in units} | {unit.point_id}
                units.append(
                    replace(
                        unit,
                        depends_on=tuple(
                            prerequisite
                            for prerequisite in unit.depends_on
                            if prerequisite in in_plan
                        ),
                    ),
                )
                inserted.append(unit.point_id)
                existing[unit.point_id] = unit

        if self.reorder_by_priority and priority:
            scope = tuple(unit.point_id for unit in units)
            ordered = order_by_priority(structure, scope, priority=priority)
            before = tuple(unit.point_id for unit in units)
            after = tuple(point.id for point in ordered)
            if before != after:
                by_id = {unit.point_id: unit for unit in units}
                units = [by_id[point.id] for point in ordered]
                reordered = tuple(
                    point_id
                    for index, point_id in enumerate(after)
                    if index < len(before) and before[index] != point_id
                )
            else:
                reordered = ()
        else:
            reordered = ()

        if not inserted and not reordered and not updated:
            return Adaptation(plan=plan, reason="无需调整：没有新的前置不足，顺序也没变")

        days, scheduled = schedule_units(units, goal)
        overload = overload_report(
            days,
            goal,
            critical_days=plan.overload.critical_days if plan.overload is not None else 0,
        )
        adapted = LearningPlan(
            goal_id=plan.goal_id,
            units=scheduled,
            days=days,
            overload=overload,
            unmet_prerequisites=plan.unmet_prerequisites,
            diagnosis_id=plan.diagnosis_id,
        )
        reason = _reason(inserted, reordered, updated)
        return Adaptation(
            plan=adapted,
            inserted=tuple(inserted),
            reordered=reordered,
            updated=tuple(updated),
            reason=reason,
        )


def _reason(
    inserted: list[KnowledgePointId],
    reordered: tuple[KnowledgePointId, ...],
    updated: list[KnowledgePointId],
) -> str:
    """写清「为什么这么调」 ✓✓。

    Args:
        inserted: 插入的单元。
        reordered: 换了位置的单元。
        updated: 改了理由的单元。

    Returns:
        理由 ✓✓。
    """
    parts: list[str] = []
    if inserted:
        names = "、".join(str(item) for item in inserted)
        parts.append(f"插入 {len(inserted)} 个前置补习单元（{names}）")
    if updated:
        parts.append(f"{len(updated)} 个单元的理由改为前置不足")
    if reordered:
        parts.append(f"{len(reordered)} 个单元按优先级换了位置")
    return "；".join(parts)


__all__ = [
    "Adaptation",
    "AdaptationPolicy",
]
