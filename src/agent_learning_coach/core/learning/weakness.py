"""薄弱点识别——**从掌握度估计里找出「该补哪儿」**。

**它是解读的解读** ✓✓：证据是事实 ✓✓（Day 42 ✓✓），掌握度与置信度是对证据的解
读 ✓✓（Day 43 ✓✓、Day 44 ✓✓），**薄弱点是第三层** ✓✓——**「哪儿最该补」是判断，
不是事实** ✓✓。因此：

- **规则是纯函数** ✓✓——同一批估计永远给出同一个顺序 ✓✓；
- **它不落库** ✓✓（ADR-0026 ✓✓）——**判断会随新证据变** ✓✓；
- **每条判断都要能解释** ✓✓（PRD：「重要的学习诊断、知识掌握判断和计划调整，应当
  有可追溯的证据支持」 ✓✓）✓✓。

**谁算薄弱** ✓✓：

1. **有证据** ✓✓——**没有证据就不算** ✓✓（**「不知道」不是「弱」** ✓✓，ADR-0023
   ✓✓）；
2. **掌握度低于先验中点 0.5** ✓✓——**这条线不是产品阈值** ✓✓，**是模型自己的中
   点** ✓✓：掌握度低于 0.5 的意思是**「证据倾向于说他还没掌握」** ✓✓；
3. **有置信度** ✓✓——**没有置信度就不可行动** ✓✓，不算 ✓✓。

**怎么排** ✓✓：**紧急度 = (1 − 掌握度) × 置信度** ✓✓。

**为什么是乘积** ✓✓：**「又不会」和「我们又确信」要同时成立** ✓✓——

- **掌握度低但我们没把握** ✓✓ → 紧急度低 ✓✓（**证据不足就先别动** ✓✓，Baker 等
  2008 讲的 slip 与 misconception 之别 ✓✓）；
- **掌握度不低但我们很确信** ✓✓ → 紧急度也低 ✓✓（**他已经会了** ✓✓）。

**这个式子没有阈值** ✓✓——**不需要另设「多弱才算弱」** ✓✓ ✓✓。

**根因优先** ✓✓：**前置也弱的点，它的弱是症状** ✓✓——**先补前置** ✓✓，否则补了也
不稳 ✓✓。所以排序分两级 ✓✓：**根因在前** ✓✓，同级按紧急度降序 ✓✓，再按标识升序
✓✓（**确定性** ✓✓）✓✓。

**只把「明确弱」的前置算成阻塞** ✓✓——**不知道的前置不算** ✓✓（**我们不知道，不
等于它有问题** ✓✓）✓✓。
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from agent_learning_coach.core.learning.domain import (
    DomainError,
    KnowledgePointId,
    KnowledgeStructure,
)
from agent_learning_coach.core.learning.mastery import EstimatedMastery

_WEAK_BELOW = 0.5
"""掌握度低于这条线才算薄弱 ✓✓。

**这条线不是产品阈值** ✓✓——**它是模型自己的中点** ✓✓：Beta(1, 1) 的均值就是
0.5 ✓✓，**掌握度低于它，意思是「证据倾向于说他还没掌握」** ✓✓。

**「及格线」是另一回事** ✓✓——**那要判一道题过不过** ✓✓，**还没做** ✓✓（P3-4
✓✓）✓✓。
"""


@dataclass(frozen=True)
class Weakness:
    """一个薄弱知识点 ✓✓。"""

    point_id: KnowledgePointId
    """知识点 ✓✓。"""

    mastery: float
    """掌握度 ✓✓——**他掌握到什么程度** ✓✓。"""

    certainty: float
    """置信度 ✓✓——**我们有多确信** ✓✓。"""

    urgency: float
    """紧急度 ✓✓——**(1 − 掌握度) × 置信度** ✓✓。

    **「又不会」与「我们又确信」要同时成立** ✓✓——**证据不足就先别动** ✓✓。
    """

    evidence: tuple[str, ...] = ()
    """依据——**凭什么说他弱** ✓✓（证据标识 ✓✓）。"""

    blocked_by: tuple[KnowledgePointId, ...] = ()
    """**也弱的前置** ✓✓——**它的弱是症状** ✓✓，**先补这些** ✓✓。"""

    blocking: tuple[KnowledgePointId, ...] = ()
    """**它卡住了哪些点** ✓✓——**补好它能解锁什么** ✓✓。"""

    def __post_init__(self) -> None:
        """校验自洽 ✓✓。

        Raises:
            DomainError: 数值越界 ✓✓。
        """
        if not 0.0 <= self.mastery <= 1.0:
            raise DomainError(f"掌握度要在 0 到 1 之间：{self.mastery}")
        if not 0.0 <= self.certainty <= 1.0:
            raise DomainError(f"置信度要在 0 到 1 之间：{self.certainty}")
        if not 0.0 <= self.urgency <= 1.0:
            raise DomainError(f"紧急度要在 0 到 1 之间：{self.urgency}")

    @property
    def is_root_cause(self) -> bool:
        """**它自己是缺口，还是只是症状** ✓✓。

        **没有「明确弱」的前置 → 它自己是缺口** ✓✓（**不知道的前置不算** ✓✓）✓✓。
        """
        return not self.blocked_by

    def explain(
        self,
        titles: Mapping[KnowledgePointId, str] | None = None,
    ) -> str:
        """解释这个薄弱点 ✓✓。

        **不带上知识点标识** ✓✓——**谁在解释谁加标识** ✓✓（**带标题的解释在应用
        层** ✓✓，「k-closure」没人看得懂 ✓✓）✓✓。

        **它不带 Markdown 强调标记** ✓✓——**它是给学习者看的句子** ✓✓，
        **不是文档** ✓✓（**强调标记是文档的写法** ✓✓）✓✓。

        **``titles`` 给的是「相关知识点的名字」** ✓✓——**给了就用名字** ✓✓，
        **不给就用标识** ✓✓（**没有名字就说标识** ✗✗，**别编一个** ✗✗）✓✓。

        Args:
            titles: 知识点 → 名字的映射 ✓✓；不给时为空 ✓✓。

        Returns:
            一段说明 ✓✓——**「为什么说他弱」要能回答** ✓✓。
        """
        parts = [
            f"掌握度 {self.mastery:.2f}",
            f"置信度 {self.certainty:.2f}",
            f"紧急度 {self.urgency:.2f}",
        ]
        if self.evidence:
            parts.append(f"依据 {'、'.join(self.evidence)}")
        if self.blocked_by:
            blocked = "、".join(_name(item, titles) for item in self.blocked_by)
            parts.append(f"前置也弱：{blocked}——先补前置")
        else:
            parts.append("它自己是缺口")
        if self.blocking:
            unlocking = "、".join(_name(item, titles) for item in self.blocking)
            parts.append(f"补好能解锁：{unlocking}")
        return "；".join(parts)


def _name(
    point_id: KnowledgePointId,
    titles: Mapping[KnowledgePointId, str] | None,
) -> str:
    """知识点该显示成什么 ✓✓。

    **有名字用名字** ✓✓--**「k-closure」没人看得懂** ✓✓；
    **没有名字就用标识** ✗✗--**别编一个** ✗✗ ✓✓。

    Args:
        point_id: 知识点标识 ✓✓。
        titles: 知识点 → 名字的映射 ✓✓；不给时为空 ✓✓。

    Returns:
        显示用的名字 ✓✓。
    """
    if titles is None:
        return str(point_id)
    return titles.get(point_id, str(point_id))


def detect_weaknesses(
    estimates: tuple[EstimatedMastery, ...],
    structure: KnowledgeStructure | None = None,
) -> tuple[Weakness, ...]:
    """从掌握度估计里找出薄弱知识点 ✓✓——**纯函数** ✓✓。

    **同一批估计永远给出同一个顺序** ✓✓（规则是确定的 ✓✓，领域层不读时钟 ✓✓）。

    Args:
        estimates: 各知识点的掌握度估计 ✓✓。
        structure: 知识结构 ✓✓（可选 ✓✓）——**用来查前置与下游** ✓✓；**没有它就只
            看掌握度** ✓✓。

    Returns:
        薄弱点，按**根因优先 → 紧急度降序 → 标识升序** ✓✓ 排好 ✓✓。
    """
    weak = {
        item.point_id: item
        for item in estimates
        if item.mastery is not None and item.certainty is not None and item.mastery < _WEAK_BELOW
    }
    if not weak:
        return ()

    prerequisites: dict[KnowledgePointId, tuple[KnowledgePointId, ...]] = {}
    downstream: dict[KnowledgePointId, list[KnowledgePointId]] = {}
    if structure is not None:
        for point_id in weak:
            try:
                prerequisites[point_id] = tuple(
                    item.id for item in structure.prerequisites_of(point_id)
                )
            except DomainError:
                # **结构里没有这个点** ✓✓——**不知道前置就不当阻塞** ✓✓
                prerequisites[point_id] = ()
        for relation in structure.relations:
            if relation.kind != "requires":
                continue
            downstream.setdefault(relation.target, []).append(relation.source)

    results: list[Weakness] = []
    for point_id, item in weak.items():
        mastery = item.mastery if item.mastery is not None else 0.0
        certainty = item.certainty if item.certainty is not None else 0.0
        blocked_by = tuple(
            prerequisite for prerequisite in prerequisites.get(point_id, ()) if prerequisite in weak
        )
        results.append(
            Weakness(
                point_id=point_id,
                mastery=mastery,
                certainty=certainty,
                urgency=(1.0 - mastery) * certainty,
                evidence=item.evidence_ids,
                blocked_by=blocked_by,
                blocking=tuple(downstream.get(point_id, ())),
            ),
        )

    results.sort(key=lambda item: (not item.is_root_cause, -item.urgency, str(item.point_id)))
    return tuple(results)


__all__ = [
    "Weakness",
    "detect_weaknesses",
]
