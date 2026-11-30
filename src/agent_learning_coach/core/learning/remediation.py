"""弱点分析：**找出「他弱是因为前置没学会」的地方，并给出要补什么**。

**它是 Day 45 的下一层** ✓✓：Day 45 回答**「哪儿弱」** ✓✓；**今天回答「为什么弱、
先补哪个」** ✓✓ ✓✓。

**为什么这件事值得单做** ✓✓：**前置知识不足会拖垮后继的学习** ✓✓——这是元分析
的结论 ✓✓（Srinivasan & Adesope 2022 ✓✓：**先验知识强预测学习表现** ✓✓），**也
是自适应教学系统的常规做法** ✓✓（PLACEments ✓✓：**学生后继表现差，就先给前置技
能的补习** ✓✓；**前置的补习先发，后继的补习要等前置补完** ✓✓）✓✓ ✓✓。

**三个决定** ✓✓：

1. **「没学会」用学习状态判断，不用掌握度阈值** ✓✓——**状态是记录下来的判断**
   ✓✓（ADR-0018 ✓✓），**掌握度是连续估计** ✓✓（Day 43 ✓✓），**把它压成「学会 /
   没学会」要发明阈值** ✓✓——**阈值没有实证** ✓✓（P1-F ✓✓）✓✓。**掌握度与置信
   度只作为依据写进理由** ✓✓ ✓✓。
2. **影响面 = 传递影响多少个点** ✓✓——**修一个地基比修一个末端值** ✓✓（Day 47 的
   出度 ✓✓、Day 45 的根因优先 ✓✓）✓✓ ✓✓。
3. **补习任务就是学习单元** ✓✓——**复用计划的那一套形状** ✓✓（**粒度对齐到知识点**
   ✓✓，ADR-0024 ✓✓）✓✓，**理由写清「为什么先补它」** ✓✓ ✓✓。
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from agent_learning_coach.core.learning.domain import (
    KnowledgePointId,
    KnowledgeStructure,
)
from agent_learning_coach.core.learning.mastery import EstimatedMastery
from agent_learning_coach.core.learning.planning import (
    EffortEstimator,
    LearningUnit,
    UniformEffort,
)
from agent_learning_coach.core.learning.progress import LearningState


@dataclass(frozen=True)
class PrerequisiteGap:
    """一个**前置不足** ✓✓——**它卡住了后面的学习** ✓✓。

    **「没学会」用的是学习状态** ✓✓——**状态是记录下来的判断** ✓✓（ADR-0018 ✓✓），
    **不是我们拍的掌握度阈值** ✓✓（**阈值没有实证** ✓✓，P1-F ✓✓）✓✓。
    """

    point_id: KnowledgePointId
    """还没学会的前置知识点 ✓✓。"""

    blocks: tuple[KnowledgePointId, ...] = ()
    """**它直接卡住**的知识点 ✓✓（按声明顺序 ✓✓）。"""

    impact: int = 0
    """**传递影响**多少个知识点 ✓✓——**修地基比修末端值** ✓✓ ✓✓。"""

    mastery: float | None = None
    """这个点的掌握度估计 ✓✓——**依据的一部分** ✓✓（不是判断依据 ✓✓）。"""

    certainty: float | None = None
    """这个点的置信度 ✓✓——**「我们有多确信他没学会」** ✓✓ ✓✓。"""

    reason: str = ""
    """**为什么说它不足** ✓✓——**要能回答** ✓✓ ✓✓。"""

    def describe(self) -> str:
        """一句话说清 ✓✓。

        Returns:
            描述 ✓✓。
        """
        parts = [f"{self.point_id}"]
        if self.mastery is not None:
            parts.append(f"掌握度 {self.mastery:.2f}")
        if self.certainty is not None:
            parts.append(f"置信度 {self.certainty:.2f}")
        parts.append(f"卡住 {len(self.blocks)} 个点")
        parts.append(f"传递影响 {self.impact} 个点")
        return "｜".join(parts)


def analyze_prerequisites(
    states: Mapping[KnowledgePointId, LearningState],
    structure: KnowledgeStructure,
    *,
    estimates: Mapping[KnowledgePointId, EstimatedMastery] | None = None,
) -> tuple[PrerequisiteGap, ...]:
    """找出**前置不足**的点 ✓✓——**纯函数** ✓✓。

    **判据** ✓✓：**学习状态不是「已学会」** ✓✓（**没开始学也算不足** ✓✓——**前置没
    掌握，后继就学不好** ✓✓）✓✓。

    **顺序** ✓✓：**传递影响多的在前** ✓✓（**先补地基** ✓✓），并列按声明顺序 ✓✓
    ✓✓。

    **掌握度与置信度只作为依据** ✓✓——**判断靠状态** ✓✓（**不发明阈值** ✓✓）✓✓。

    Args:
        states: 每个知识点的学习状态 ✓✓（**没记录的点当「未开始」** ✓✓）。
        structure: 知识结构 ✓✓。
        estimates: 掌握度估计 ✓✓（可选 ✓✓）——**只用来写依据** ✓✓。

    Returns:
        前置不足，按影响面降序 ✓✓；**没有不足时是空元组** ✓✓。
    """
    scores = estimates or {}
    position = {point.id: index for index, point in enumerate(structure.points)}

    gaps: list[PrerequisiteGap] = []
    for point in structure.points:
        state = states.get(point.id, "not_started")
        if state == "learned":
            continue
        blocks = tuple(dependent.id for dependent in structure.direct_dependents(point.id))
        impact = len(structure.dependent_closure(point.id))
        estimate = scores.get(point.id)
        mastery = estimate.mastery if estimate is not None else None
        certainty = estimate.certainty if estimate is not None else None
        gaps.append(
            PrerequisiteGap(
                point_id=point.id,
                blocks=blocks,
                impact=impact,
                mastery=mastery,
                certainty=certainty,
                reason=_reason(
                    point.id,
                    state,
                    blocks,
                    impact,
                    mastery=mastery,
                    certainty=certainty,
                ),
            ),
        )

    gaps.sort(key=lambda gap: (-gap.impact, position[gap.point_id]))
    return tuple(gaps)


def _reason(
    point_id: KnowledgePointId,
    state: LearningState,
    blocks: tuple[KnowledgePointId, ...],
    impact: int,
    *,
    mastery: float | None,
    certainty: float | None,
) -> str:
    """写清「为什么说它不足」 ✓✓。

    Args:
        point_id: 知识点标识。
        state: 学习状态。
        blocks: 直接卡住的知识点。
        impact: 传递影响面。
        mastery: 掌握度估计。
        certainty: 置信度。

    Returns:
        理由 ✓✓。
    """
    state_label = {
        "not_started": "还没开始学",
        "in_progress": "学过但没通过验证",
        "learned": "已学会",
    }[state]
    parts = [f"前置不足：{point_id} {state_label}"]
    if mastery is not None:
        parts.append(f"掌握度 {mastery:.2f}")
    if certainty is not None:
        parts.append(f"置信度 {certainty:.2f}")
    if blocks:
        blocked = "、".join(str(item) for item in blocks)
        parts.append(f"卡住 {blocked}")
    if impact:
        parts.append(f"传递影响 {impact} 个知识点")
    return "；".join(parts)


def remedial_tasks(
    gaps: tuple[PrerequisiteGap, ...],
    structure: KnowledgeStructure,
    *,
    goal: object | None = None,
    estimator: EffortEstimator | None = None,
) -> tuple[LearningUnit, ...]:
    """把**前置不足**变成**补习任务** ✓✓——**就是学习单元** ✓✓。

    **为什么复用学习单元** ✓✓：**粒度对齐到知识点** ✓✓（ADR-0024 ✓✓），**而且
    计划那边已经会排期** ✓✓——**补习任务排进去就是计划** ✓✓ ✓✓。

    **理由写清「为什么先补它」** ✓✓——**补的是地基，不是最急的那个** ✓✓ ✓✓。

    Args:
        gaps: 前置不足（**按影响面降序** ✓✓）。
        structure: 知识结构 ✓✓。
        goal: 学习目标 ✓✓（可选 ✓✓）——**用来取这个点支撑的学习结果** ✓✓。
        estimator: 估时器 ✓✓；不给则用统一时长 ✓✓。

    Returns:
        补习任务，按传入的顺序 ✓✓。
    """
    effort = estimator if estimator is not None else UniformEffort()
    units: list[LearningUnit] = []
    for gap in gaps:
        point = structure.point(gap.point_id)
        outcomes = ()
        if goal is not None:
            outcomes = goal.outcomes_for(gap.point_id)  # type: ignore[attr-defined]
        units.append(
            LearningUnit(
                point_id=gap.point_id,
                title=point.title,
                reason=gap.reason,
                outcomes=outcomes,
                estimated_minutes=effort.estimate(point),
                depends_on=tuple(
                    prerequisite.id for prerequisite in structure.prerequisites_of(gap.point_id)
                ),
            ),
        )
    return tuple(units)


__all__ = [
    "PrerequisiteGap",
    "analyze_prerequisites",
    "remedial_tasks",
]
