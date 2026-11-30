"""评估记录：**一次评估留档**。

**它是什么** ✓✓：一次评估的**结论** ✓✓（总分 ✓✓、逐维度的档位与依据 ✓✓）、**来源**
✓✓（诊断还是练习 ✓✓）、**谁评的** ✓✓（规则还是判官 ✓✓）。

**为什么要有它** ✓✓：**证据是它的派生视图** ✓✓——Day 42 的证据是「这次评估在某个
知识点上留下多少分」 ✓✓，可以随时从评估重算 ✓✓。留着评估本身，是为了**能回答
「他这次到底得了什么」** ✓✓——只有证据是不够的 ✓✓：

- **总分与逐维度结果**只在评估里 ✓✓（证据只到知识点 ✓✓）；
- **评估器是谁** ✓✓（规则可复现 ✓✓、判官不确定 ✓✓）；
- **来源**（诊断 / 练习 ✓✓）——**区分度不同** ✓✓。

**它与证据的关系** ✓✓：评估是**事实** ✓✓，证据是**派生视图** ✓✓。**两者都存**是
刻意的**物化** ✓✓——派生视图可以随时从事实重算 ✓✓，因此**不构成第二个事实源**
✓✓ ✓✓。
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Any

from agent_learning_coach.core.learning.domain import DomainError, LearnerId, require_text
from agent_learning_coach.core.learning.evaluation import RubricEvaluation
from agent_learning_coach.core.learning.evidence import EvidenceSource


@dataclass(frozen=True)
class AssessmentRecord:
    """一次评估的留档 ✓✓。"""

    id: str
    """标识 ✓✓——由（学习者 + 提交 + 标准）推导 ✓✓。"""

    evaluation: RubricEvaluation
    """评估结果 ✓✓——**总分与逐维度的结论** ✓✓。"""

    source: EvidenceSource
    """来源 ✓✓——**诊断还是练习** ✓✓（区分度不同 ✓✓）。"""

    def __post_init__(self) -> None:
        """校验记录自洽 ✓✓。

        Raises:
            DomainError: 字段非法 ✓。
        """
        require_text("评估记录标识", self.id)
        if self.source not in ("diagnosis", "practice"):
            raise DomainError(f"未知的评估来源：{self.source}")

    def to_dict(self) -> dict[str, Any]:
        """序列化成字典。

        Returns:
            字典 ✓。
        """
        return {
            "id": self.id,
            "source": self.source,
            "evaluation": self.evaluation.to_dict(),
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> AssessmentRecord:
        """从字典还原 ✓✓。

        **还原时重跑领域层不变量** ✓✓（ADR-0026 的硬要求 ✓✓）。

        Args:
            payload: 字典。

        Returns:
            评估记录 ✓。

        Raises:
            DomainError: 负载缺字段或内容非法 ✓。
        """
        try:
            raw_evaluation = payload["evaluation"]
            if not isinstance(raw_evaluation, dict):
                raise DomainError("评估负载必须是对象")
            return cls(
                id=str(payload["id"]),
                evaluation=RubricEvaluation.from_dict(raw_evaluation),
                source=str(payload["source"]),  # type: ignore[arg-type]
            )
        except KeyError as error:
            raise DomainError(f"评估记录负载缺少字段：{error}") from error


def derive_assessment_id(
    learner_id: LearnerId,
    submission_id: str,
    rubric_id: str,
) -> str:
    """由（学习者 + 提交 + 标准）推导评估记录标识 ✓✓。

    **重新评估会改写同一条记录** ✓✓——那是**同一次作答的那次评估** ✓✓（新结论取代
    旧结论 ✓✓，不是多一条 ✓✓）。

    Args:
        learner_id: 学习者标识。
        submission_id: 提交标识。
        rubric_id: 评分标准标识。

    Returns:
        评估记录标识 ✓。
    """
    parts = [str(learner_id), submission_id, rubric_id]
    digest = hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()
    return f"as-{digest[:12]}"


__all__ = [
    "AssessmentRecord",
    "derive_assessment_id",
]
