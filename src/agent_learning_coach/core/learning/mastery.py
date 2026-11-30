"""掌握度模型：**从证据估出「这个知识点掌握到什么程度」**。

**它是解读，不是事实** ✓✓——事实是证据 ✓✓（Day 42 ✓✓），掌握度是**对证据的解读**
✓✓。因此：

- **掌握度可以重算** ✓✓——同一批证据永远算出同一个值 ✓✓（规则是纯函数 ✓✓）；
- **掌握度会过期** ✓✓——证据永远是同一批 ✓✓，但「他现在掌握到什么程度」的答案会
  随新证据变 ✓✓；
- **所以掌握度不落库** ✓✓（ADR-0026：「只存事实，不存派生值」 ✓✓）——需要时从证据
  现算 ✓✓ ✓✓。

**更新规则：Beta 后验** ✓✓

掌握度是「这个知识点已被掌握」的概率 ✓✓。每条证据带一个**分数**（表现 ✓✓，0 到
1 ✓✓）与一个**分量**（这次评估里占多少 ✓✓）——把它们当成「分数比例的成功次数」
✓✓：

```
成功 += 分数 × 分量
失败 += (1 − 分数) × 分量
掌握度 = (先验成功 + 成功) / (先验成功 + 先验失败 + 成功 + 失败)
```

**先验取 (1, 1)** ✓✓——均匀先验 ✓✓，含义是**「没有证据时不偏向任何一边」**
✓✓。副作用是**第一条证据的影响被压到三分之一** ✓✓——**这是刻意的** ✓✓：
**一次作答不足以定论** ✓✓（知识追踪的核心直觉 ✓✓）。

**没有做 guess / slip 的不对称** ✓✓——BKT 里「答对是很强的证据、答错是较弱的证据」
✓✓（因为会蒙 ✓✓），但那两个参数**要数据校准** ✓✓（Day 46 ✓✓）。今天用对称的
后验 ✓✓，并在 ADR 里写明这是**未校准的简化** ✓✓ ✓✓。

**没有做难度加权与时间衰减** ✓✓——那是 Day 44 ✓✓（题目难度 ✓✓、证据过期 ✓✓）。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from agent_learning_coach.core.learning.domain import DomainError, KnowledgePointId
from agent_learning_coach.core.learning.evidence import AssessmentEvidence

_PRIOR_SUCCESS = 1.0
"""先验的成功数 ✓✓——均匀先验的一半 ✓✓。"""

_PRIOR_FAILURE = 1.0
"""先验的失败数 ✓✓——均匀先验的一半 ✓✓。"""


@dataclass(frozen=True)
class EstimatedMastery:
    """对某个知识点的掌握度估计 ✓✓。"""

    point_id: KnowledgePointId
    """知识点 ✓✓。"""

    mastery: float | None
    """掌握度（0 到 1） ✓✓——**没有证据时是 ``None``** ✓✓。

    **「不知道」不是「确定不会」** ✓✓（ADR-0023 ✓✓）：没有证据就不给数 ✓✓，给一个
    先验值等于**假装知道** ✓✗。
    """

    evidence_count: int
    """有多少条证据 ✓✓——**证据量本身就是不确定性的度量** ✓✓（Day 44 ✓✓）。"""

    evidence_weight: float
    """证据的总分量 ✓✓——同上 ✓✓。"""

    updated_at: float
    """最近一条证据的时刻 ✓✓。"""

    evidence_ids: tuple[str, ...] = ()
    """依据的标识 ✓✓——**「凭什么这么说」要能查** ✓✓。"""

    def __post_init__(self) -> None:
        """校验估计自洽 ✓✓。

        Raises:
            DomainError: 字段非法 ✓。
        """
        if self.mastery is not None and not 0.0 <= self.mastery <= 1.0:
            raise DomainError(f"掌握度要在 0 到 1 之间：{self.mastery}")
        if self.evidence_count < 0:
            raise DomainError("证据条数不能为负")
        if self.evidence_weight < 0:
            raise DomainError("证据分量之和不能为负")
        if self.evidence_count == 0 and self.mastery is not None:
            raise DomainError("没有证据就不能有掌握度")

    def to_dict(self) -> dict[str, Any]:
        """序列化成字典。

        Returns:
            字典 ✓。
        """
        return {
            "point_id": str(self.point_id),
            "mastery": self.mastery,
            "evidence_count": self.evidence_count,
            "evidence_weight": self.evidence_weight,
            "updated_at": self.updated_at,
            "evidence_ids": list(self.evidence_ids),
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> EstimatedMastery:
        """从字典还原 ✓✓。

        Args:
            payload: 字典。

        Returns:
            估计 ✓。

        Raises:
            DomainError: 负载缺字段或内容非法 ✓。
        """
        try:
            mastery = payload.get("mastery")
            return cls(
                point_id=KnowledgePointId(str(payload["point_id"])),
                mastery=None if mastery is None else float(mastery),
                evidence_count=int(payload["evidence_count"]),
                evidence_weight=float(payload["evidence_weight"]),
                updated_at=float(payload["updated_at"]),
                evidence_ids=tuple(str(item) for item in payload.get("evidence_ids", [])),
            )
        except KeyError as error:
            raise DomainError(f"掌握度负载缺少字段：{error}") from error


def estimate_mastery(
    evidence: tuple[AssessmentEvidence, ...],
) -> EstimatedMastery:
    """从证据估出掌握度 ✓✓——**纯函数** ✓✓。

    **同一批证据永远得到同一个估计** ✓✓（规则是确定的 ✓✓，领域层不读时钟 ✓✓）。

    Args:
        evidence: 这个知识点上的全部证据 ✓✓。

    Returns:
        掌握度估计 ✓✓——**没有证据时 ``mastery`` 是 ``None``** ✓✓。
    """
    if not evidence:
        raise ValueError("没有证据时估不出掌握度")

    point_id = evidence[0].point_id
    success = 0.0
    failure = 0.0
    total_weight = 0.0
    updated_at = 0.0
    for item in evidence:
        if item.point_id != point_id:
            raise ValueError("估掌握度时只能给同一个知识点的证据")
        success += item.score * item.weight
        failure += (1.0 - item.score) * item.weight
        total_weight += item.weight
        updated_at = max(updated_at, item.at)

    mastery = (success + _PRIOR_SUCCESS) / (success + failure + _PRIOR_SUCCESS + _PRIOR_FAILURE)
    return EstimatedMastery(
        point_id=point_id,
        mastery=min(1.0, max(0.0, mastery)),
        evidence_count=len(evidence),
        evidence_weight=total_weight,
        updated_at=updated_at,
        evidence_ids=tuple(item.id for item in evidence),
    )


__all__ = [
    "EstimatedMastery",
    "estimate_mastery",
]
