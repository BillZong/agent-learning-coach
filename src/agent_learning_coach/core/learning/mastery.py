"""掌握度模型：**从证据估出「这个知识点掌握到什么程度」与「这个估计有多可信」**。

**它是解读，不是事实** ✓✓——事实是证据 ✓✓（Day 42 ✓✓），掌握度与置信度是**对证据
的解读** ✓✓。因此：

- **可以重算** ✓✓——同一批证据永远算出同一个值 ✓✓（规则是纯函数 ✓✓）；
- **会过期** ✓✓——证据永远是同一批 ✓✓，但答案会随新证据变 ✓✓；
- **所以不落库** ✓✓（ADR-0026：「只存事实，不存派生值」 ✓✓）——需要时从证据现算
  ✓✓ ✓✓。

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

**置信度是同一个后验的另一个数** ✓✓——**均值是掌握度 ✓✓，散布是置信度** ✓✓：

```
置信度 = 1 − 后验标准差 / 先验标准差
```

**先验标准差 = 「什么都不知道」时的不确定性** ✓✓——所以**置信度 0 就是「跟没证据一
样不确定」** ✓✓，**1 就是「几乎不可能更确定了」** ✓✓。

**「掌握到什么程度」与「有多可信」是两句话** ✓✓：

| 数字 | 回答什么 | 例子 |
| ---- | -------- | ---- |
| ``mastery`` ✓✓ | 他掌握到什么程度 ✓✓ | 全对一次 → 0.67 ✓✓ |
| ``certainty`` ✓✓ | 我们有多确信这个估计 ✓✓ | 全对一次 → 0.18 ✓✓ |

**同一个 0.67，含义完全不同** ✓✓——**「全对一次」既是「估计是 0.67」，也是「我们
只有 18% 确信」** ✓✓ ✓✓。

**难度只影响「这条证据有多可靠」** ✓✓——**不影响方向** ✓✓：难题的一次结果我们少信
一些 ✓✓（**保守** ✓✓，「宁严勿松」 ✓✓）。**IRT 那种「难题答对是更强的证据」的
方向性今天没做** ✓✓——那需要难度参数 b ✓✓，要校准 ✓✓（Day 46 ✓✓）✓✓。

**证据不足怎么办** ✓✓：**没有证据就没有掌握度，也没有置信度** ✓✓（**「不知道」不
是「确定不会」** ✓✓，ADR-0023 ✓✓）；**有证据但很少** ✓✓ → **置信度自己会小**
✓✓——**不需要另设阈值** ✓✓ ✓✓。

**重复评估怎么办** ✓✓：**同一条证据不会被数两次** ✓✓——证据标识由（学习者 + 提交 +
知识点）推导 ✓✓（Day 42 ✓✓），**重新评估改写同一条** ✓✓；领域层**再挡一道**
✓✓——**重复的标识直接报错** ✓✓ ✓✓。
"""

from __future__ import annotations

from dataclasses import dataclass
from math import sqrt
from typing import Any

from agent_learning_coach.core.learning.domain import DomainError, KnowledgePointId
from agent_learning_coach.core.learning.evidence import AssessmentEvidence

_PRIOR_SUCCESS = 1.0
"""先验的成功数 ✓✓——均匀先验的一半 ✓✓。"""

_PRIOR_FAILURE = 1.0
"""先验的失败数 ✓✓——均匀先验的一半 ✓✓。"""

_PRIOR_SPREAD = sqrt(
    _PRIOR_SUCCESS
    * _PRIOR_FAILURE
    / ((_PRIOR_SUCCESS + _PRIOR_FAILURE) ** 2 * (_PRIOR_SUCCESS + _PRIOR_FAILURE + 1)),
)
"""先验的标准差 ✓✓——**「什么都不知道」时的不确定性** ✓✓。

**置信度以它为基准** ✓✓：没有证据时后验就是先验 ✓✓，**置信度恰好是 0** ✓✓；
证据越多，后验越窄 ✓✓，置信度越接近 1 ✓✓ ✓✓。
"""

_DIFFICULTY_RELIABILITY: dict[str, float] = {
    "basic": 1.0,
    "intermediate": 0.7,
    "advanced": 0.5,
}
"""难度 → 这条证据有多可靠 ✓✓。

**这三个数字没有实证** ✓✓——**形状只是「越难越不信」的排序** ✓✓，具体值等校准 ✓✓
（Day 46 ✓✓）。**方向性没做** ✓✓：IRT 里「难题答对是更强的证据」 ✓✓，那要难度
参数 b ✓✓（Day 46 ✓✓）✓✓。
"""


def difficulty_reliability(difficulty: str) -> float:
    """题目难度 → 证据可靠度 ✓✓。

    **难度只影响「这条证据有多可靠」** ✓✓——**不影响方向** ✓✓。

    Args:
        difficulty: 题目难度 ✓✓（``basic`` / ``intermediate`` / ``advanced`` ✓✓）。

    Returns:
        可靠度（0 到 1） ✓✓——**不认识就当普通题** ✓✓（**别把数据丢了** ✓✓）。

    Raises:
        DomainError: 难度不认识 ✓✓。
    """
    if difficulty not in _DIFFICULTY_RELIABILITY:
        raise DomainError(f"题目难度不认识：{difficulty!r}")
    return _DIFFICULTY_RELIABILITY[difficulty]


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
    """有多少条证据 ✓✓——**证据量本身就是不确定性的度量** ✓✓。"""

    evidence_weight: float
    """证据的总分量 ✓✓——同上 ✓✓。"""

    updated_at: float
    """最近一条证据的时刻 ✓✓。"""

    certainty: float | None = None
    """置信度（0 到 1） ✓✓——**这个估计有多可信** ✓✓。

    **没有证据时是 ``None``** ✓✓——**不是 0** ✓✓：**「不知道」与「很确定地知道不
    知道」是两回事** ✓✓（ADR-0023 ✓✓）。

    **与 ``mastery`` 是两件事** ✓✓：``mastery`` 是「掌握到什么程度」 ✓✓，
    ``certainty`` 是「有多确信」 ✓✓（ADR-0047 ✓✓）。
    """

    evidence_ids: tuple[str, ...] = ()
    """依据的标识 ✓✓——**「凭什么这么说」要能查** ✓✓。"""

    def __post_init__(self) -> None:
        """校验估计自洽 ✓✓。

        Raises:
            DomainError: 字段非法 ✓。
        """
        if self.mastery is not None and not 0.0 <= self.mastery <= 1.0:
            raise DomainError(f"掌握度要在 0 到 1 之间：{self.mastery}")
        if self.certainty is not None and not 0.0 <= self.certainty <= 1.0:
            raise DomainError(f"置信度要在 0 到 1 之间：{self.certainty}")
        if self.evidence_count < 0:
            raise DomainError("证据条数不能为负")
        if self.evidence_weight < 0:
            raise DomainError("证据分量之和不能为负")
        if self.evidence_count == 0 and self.mastery is not None:
            raise DomainError("没有证据就不能有掌握度")
        if self.evidence_count == 0 and self.certainty is not None:
            raise DomainError("没有证据就不能有置信度")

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
            "certainty": self.certainty,
            "evidence_ids": list(self.evidence_ids),
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> EstimatedMastery:
        """从字典还原 ✓✓。

        Args:
            payload: 字典。

        Returns:
            估计 ✓✓。

        Raises:
            DomainError: 负载缺字段或内容非法 ✓。
        """
        try:
            mastery = payload.get("mastery")
            certainty = payload.get("certainty")
            return cls(
                point_id=KnowledgePointId(str(payload["point_id"])),
                mastery=None if mastery is None else float(mastery),
                evidence_count=int(payload["evidence_count"]),
                evidence_weight=float(payload["evidence_weight"]),
                updated_at=float(payload["updated_at"]),
                certainty=None if certainty is None else float(certainty),
                evidence_ids=tuple(str(item) for item in payload.get("evidence_ids", [])),
            )
        except KeyError as error:
            raise DomainError(f"掌握度负载缺少字段：{error}") from error


def estimate_mastery(
    evidence: tuple[AssessmentEvidence, ...],
    *,
    reliability_by_exercise: dict[str, float] | None = None,
) -> EstimatedMastery:
    """从证据估出掌握度与置信度 ✓✓——**纯函数** ✓✓。

    **同一批证据永远得到同一个估计** ✓✓（规则是确定的 ✓✓，领域层不读时钟 ✓✓）。

    **证据过期不在这里处理** ✓✓——**那是策略** ✓✓（用哪一段时间的证据由调用方决
    定 ✓✓），领域层只对**给它的证据**负责 ✓✓ ✓✓。

    Args:
        evidence: 这个知识点上的全部证据 ✓✓。
        reliability_by_exercise: 每道题的证据可靠度 ✓✓（按题目标识 ✓✓）——**难度
            换算出来的** ✓✓；**没给就是 1.0** ✓✓（**不打折** ✓✓）。

    Returns:
        掌握度估计 ✓✓——**没有证据时 ``mastery`` 与 ``certainty`` 都是 ``None``**
        ✓✓。

    Raises:
        DomainError: 证据里有重复标识 ✓✓，或不是同一个知识点 ✓✓。
    """
    if not evidence:
        raise ValueError("没有证据时估不出掌握度")

    point_id = evidence[0].point_id
    success = 0.0
    failure = 0.0
    total_weight = 0.0
    updated_at = 0.0
    seen: set[str] = set()
    for item in evidence:
        if item.point_id != point_id:
            raise DomainError("估掌握度时只能给同一个知识点的证据")
        if item.id in seen:
            raise DomainError(f"同一条证据不能数两次：{item.id}")
        seen.add(item.id)
        reliability = (
            1.0
            if reliability_by_exercise is None
            else reliability_by_exercise.get(item.exercise_id, 1.0)
        )
        weight = item.weight * reliability
        success += item.score * weight
        failure += (1.0 - item.score) * weight
        total_weight += weight
        updated_at = max(updated_at, item.at)

    alpha = success + _PRIOR_SUCCESS
    beta = failure + _PRIOR_FAILURE
    mastery = alpha / (alpha + beta)
    spread = sqrt(alpha * beta / ((alpha + beta) ** 2 * (alpha + beta + 1)))
    certainty = max(0.0, min(1.0, 1.0 - spread / _PRIOR_SPREAD))
    return EstimatedMastery(
        point_id=point_id,
        mastery=min(1.0, max(0.0, mastery)),
        evidence_count=len(evidence),
        evidence_weight=total_weight,
        updated_at=updated_at,
        certainty=certainty,
        evidence_ids=tuple(item.id for item in evidence),
    )


@dataclass(frozen=True)
class MasterySample:
    """**截至某一刻的掌握度** ✓✓--**时间维度上的一个点** ✓✓。

    **它不是一个变化量** ✓✓--**是「那一刻我掌握到多少」** ✓✓--**所以两个样本
    可以直接比** ✓✓ ✓✓。
    """

    at: float
    """那一刻 ✓✓--**纳入这条估计的最后一条证据的时刻** ✓✓。"""

    mastery: float | None
    """那一刻的掌握度估计 ✓✓；**「不知道」是空，不是 0** ✓✓（ADR-0023 ✓✓）✓✓。"""

    certainty: float | None = None
    """那一刻的确信度 ✓✓；**没有估计时是空** ✓✓ ✓✓。"""


def mastery_history(
    evidence: tuple[AssessmentEvidence, ...],
    *,
    reliability_by_exercise: dict[str, float] | None = None,
) -> tuple[MasterySample, ...]:
    """**把证据排成一条掌握度曲线** ✓✓。

    **每一步都是「截至那一刻」的估计** ✓✓--**前缀估计** ✓✓--**不是「那一刻变了
    多少」** ✗✗--**两个样本能直接比** ✓✓ ✓✓。

    **纯函数** ✓✓--**同一批证据永远得到同一条曲线** ✓✓（领域层不读时钟 ✓✓，
    ADR-0053 ✓✓）✓✓。

    **没有证据就是空** ✓✓--**「不知道」不是一条零线** ✗✗（ADR-0023 ✓✓）✓✓。

    Args:
        evidence: **同一个知识点**上的全部证据 ✓✓。
        reliability_by_exercise: 每道题的证据可靠度 ✓✓（与
            ``estimate_mastery`` 同一个口径 ✓✓）✓✓。

    Returns:
        按时刻升序的样本 ✓✓--**一条证据一个样本** ✓✓ ✓✓。

    Raises:
        DomainError: 证据里有重复标识，或不是同一个知识点 ✓✓。
    """
    if not evidence:
        return ()
    ordered = sorted(evidence, key=lambda item: (item.at, item.id))
    samples: list[MasterySample] = []
    for index in range(1, len(ordered) + 1):
        estimate = estimate_mastery(
            tuple(ordered[:index]),
            reliability_by_exercise=reliability_by_exercise,
        )
        samples.append(
            MasterySample(
                at=estimate.updated_at,
                mastery=estimate.mastery,
                certainty=estimate.certainty,
            )
        )
    return tuple(samples)


__all__ = [
    "EstimatedMastery",
    "MasterySample",
    "difficulty_reliability",
    "estimate_mastery",
    "mastery_history",
]
