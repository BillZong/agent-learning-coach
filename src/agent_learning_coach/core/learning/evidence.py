"""学习证据：**一次评估在某个知识点上留下的事实**。

**它是什么** ✓✓：学习者在某个时刻完成了一次评估 ✓✓，这次评估在**某个知识点**上
留下了**多少分** ✓✓、**占多大分量** ✓✓。

**它不是什么** ✓✓：

- **不是掌握度** ✓✓——掌握度是**对证据的解读** ✓✓（Day 43 ✓✓）。证据是**事实** ✓✓
  ：「他在 11 月 30 日答对了闭包这题，闭包这一项拿了 1.0 分」 ✓✓；掌握度是
  「他现在闭包掌握到什么程度」 ✓✓——**那是解读** ✓✓✓；
- **不是评估结果** ✓✓——评估结果是一次评估的**整体** ✓✓（`RubricEvaluation` ✓✓）；
  证据是它**拆到知识点上**的结果 ✓✓；
- **不是诊断证据** ✓✓——`DiagnosticEvidence`（ADR-0023 ✓✓）是**判定「会不会」的
  依据** ✓✓；这里的证据是**练习与评估留下的事实** ✓✓（与练习/诊断题分开的同一
  套理由 ✓✓，与 ADR-0039 ✓✓）。

**两类来源，可靠性不同** ✓✓：

| 来源 | 是什么 | 为什么不一样 |
| ---- | ------ | ------------ |
| ``diagnosis`` ✓✓ | 诊断题的评估 ✓✓ | 题目**为区分「会 / 不会」设计** ✓✓，区分度高 ✓✓ |
| ``practice`` ✓✓ | 练习的评估 ✓✓ | 题目**为练习设计** ✓✓，可能太简单、可能太难 ✓✓ |

**来源必须记下来** ✓✓——解读时才能区别对待 ✓✓（Day 43 ✓✓）；**不记来源，就只能
把两者一视同仁** ✗✗（那等于假设练习题也有诊断题的区分度 ✗✗）。

**证据只存事实，不存「这份证据该有多大分量」** ✓✓——那是**解读规则** ✓✓（Day 43
✓✓）；证据只记「这次得了多少分、占多大分量」 ✓✓ ✓✓。
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Any, Literal

from agent_learning_coach.core.learning.domain import (
    CourseId,
    DomainError,
    KnowledgePointId,
    LearnerId,
    require_text,
)
from agent_learning_coach.core.learning.evaluation import Judgement, RubricEvaluation
from agent_learning_coach.core.learning.exercise import Exercise
from agent_learning_coach.core.learning.rubric import Rubric

EvidenceSource = Literal["diagnosis", "practice"]
"""证据的来源 ✓✓。

**与 ``diagnosis.EvidenceKind`` 是两条不同的轴** ✓✓：那一条问的是「依据从哪个**渠道**
来」（做题 / 自述 / 外部 ✓✓）；这一条问的是「这次评估是**为了什么**做的」（诊断 /
练习 ✓✓）。**可靠性取决于后者** ✓✓——诊断题的区分度与练习题不同 ✓✓✓。
"""

_SOURCES: tuple[EvidenceSource, ...] = ("diagnosis", "practice")
"""合法的来源 ✓✓。"""


@dataclass(frozen=True)
class AssessmentEvidence:
    """一条评估证据 ✓✓——**事实** ✓✓。"""

    id: str
    """标识 ✓✓——由（学习者 + 提交 + 知识点）推导 ✓✓。"""

    learner_id: LearnerId
    """学习者 ✓✓。"""

    course_id: CourseId
    """课程 ✓✓。"""

    point_id: KnowledgePointId
    """这条证据归属的知识点 ✓✓——**必填** ✓✓。

    **为什么必填** ✓✓：**没有知识点的证据对掌握度没有贡献** ✓✓（ADR-0039 的同
    一条理由 ✓✓）。诊断题允许映射缺失（那是诊断的降级 ✓✓），但**练习与评估的证据
    一律有归属** ✓✓——**映射缺失在出题时就被挡住了** ✓✓（ADR-0040 ✓✓）。
    """

    source: EvidenceSource
    """来源 ✓✓——**诊断还是练习** ✓✓。"""

    score: float
    """这个知识点这次的表现 ✓✓（[0, 1] ✓✓）。

    **是「相对它自己满分的表现」** ✓✓：满分时是 1.0 ✓✓，完全没做到时是 0.0 ✓✓；
    **不是「占总分多少」** ✓✓（那是分量 ✓✓）。

    **为什么这样定** ✓✓：**分数与分量必须是两件事** ✓✓——「这个点考得好不好」与
    「这个点在这道题里占多大分量」 ✓✓；合成总分的规则因此是
    ``Σ（分数 × 分量）= 总分`` ✓✓✓。
    """

    weight: float
    """这个知识点在这次评估里占的分量 ✓✓（[0, 1] ✓✓）。

    **它是事实** ✓✓——这次评估的总分里有多少归这个点 ✓✓；**它不是「这份证据该
    多大影响掌握度」** ✓✓——那是解读规则 ✓✓（Day 43 ✓✓）。
    """

    at: float
    """时刻（epoch 秒） ✓✓——**证据会过期，事实不会** ✓✓（解读要管过期 ✓✓，
    Day 44 ✓✓）。
    """

    submission_id: str = ""
    """提交标识 ✓✓——**可追溯到具体哪一次作答** ✓✓。"""

    exercise_id: str = ""
    """题目标识 ✓✓——可追溯 ✓✓。"""

    rubric_id: str = ""
    """评分标准标识 ✓✓——**为空表示没有 rubric** ✓✓（选择题那种二元判定 ✓✓）。"""

    evaluator: str = ""
    """谁评的 ✓✓——``rule``（规则评分 ✓✓）或 ``llm``（判官 ✓✓）。

    **判官不是完全确定的** ✓✓（Day 41 ✓✓），**规则评分是** ✓✓（Day 40 ✓✓）——
    **这条事实必须跟着证据走** ✓✓，解读时才能区别对待 ✓✓。
    """

    def __post_init__(self) -> None:
        """校验证据自洽 ✓✓。

        Raises:
            DomainError: 字段非法 ✓。
        """
        require_text("证据标识", self.id)
        require_text("提交标识", self.submission_id)
        require_text("题目标识", self.exercise_id)
        if self.source not in _SOURCES:
            raise DomainError(f"未知的证据来源：{self.source}")
        if not 0.0 <= self.score <= 1.0:
            raise DomainError(f"证据分数要落在 [0, 1]：{self.score}")
        if not 0.0 <= self.weight <= 1.0:
            raise DomainError(f"证据分量要落在 [0, 1]：{self.weight}")
        if self.at < 0:
            raise DomainError("证据时刻不能为负")

    def to_dict(self) -> dict[str, Any]:
        """序列化成字典。

        Returns:
            字典 ✓。
        """
        return {
            "id": self.id,
            "learner_id": str(self.learner_id),
            "course_id": str(self.course_id),
            "point_id": str(self.point_id),
            "source": self.source,
            "score": self.score,
            "weight": self.weight,
            "at": self.at,
            "submission_id": self.submission_id,
            "exercise_id": self.exercise_id,
            "rubric_id": self.rubric_id,
            "evaluator": self.evaluator,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> AssessmentEvidence:
        """从字典还原 ✓✓。

        **还原时重跑领域层不变量** ✓✓（ADR-0026 的硬要求 ✓✓）。

        Args:
            payload: 字典。

        Returns:
            证据 ✓。

        Raises:
            DomainError: 负载缺字段或内容非法 ✓。
        """
        try:
            return cls(
                id=str(payload["id"]),
                learner_id=LearnerId(str(payload["learner_id"])),
                course_id=CourseId(str(payload["course_id"])),
                point_id=KnowledgePointId(str(payload["point_id"])),
                source=str(payload["source"]),  # type: ignore[arg-type]
                score=float(payload["score"]),
                weight=float(payload["weight"]),
                at=float(payload["at"]),
                submission_id=str(payload.get("submission_id", "")),
                exercise_id=str(payload.get("exercise_id", "")),
                rubric_id=str(payload.get("rubric_id", "")),
                evaluator=str(payload.get("evaluator", "")),
            )
        except KeyError as error:
            raise DomainError(f"证据负载缺少字段：{error}") from error


def derive_evidence_id(
    learner_id: LearnerId,
    submission_id: str,
    point_id: KnowledgePointId,
) -> str:
    """由（学习者 + 提交 + 知识点）推导证据标识 ✓✓。

    **同样的评估得到同样的证据** ✓✓——重复记录是**覆盖**不是追加 ✓✓（与练习、提
    交同一套理由 ✓✓，ADR-0028 ✓✓）。

    **不带分数** ✓✓——**重新评估会改分数** ✓✓（ADR-0042 §5 ✓✓），但那还是**同一
    次作答的那条证据** ✓✓（覆盖它 ✓✓），不是新证据 ✓✓。

    Args:
        learner_id: 学习者标识。
        submission_id: 提交标识。
        point_id: 知识点标识。

    Returns:
        证据标识 ✓。
    """
    parts = [str(learner_id), submission_id, str(point_id)]
    digest = hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()
    return f"ev-{digest[:12]}"


def _performance(earned: float, weight: float) -> float:
    """把「拿到的分量」换成「表现」 ✓✓。

    **分量是 0 的知识点没有表现可言** ✓✓——它这次**根本没被考到** ✓✓，拿 0 分会
    把它误判成「不会」 ✓✗（这是 ADR-0023 的降级问题 ✓✓，在练习侧由「映射缺失」
    挡住 ✓✓；这里的情形是「映射存在但权重为 0」 ✓✓，**取 0 并保留分量 0** ✓✓，
    解读时看到分量 0 就知道它没有信息 ✓✓✓）。

    Args:
        earned: 拿到的分量 ✓✓。
        weight: 应得的分量 ✓✓。

    Returns:
        表现 ✓✓（[0, 1] ✓✓）。
    """
    if weight <= 0.0:
        return 0.0
    return min(1.0, earned / weight)


def evidence_from_evaluation(
    evaluation: RubricEvaluation,
    rubric: Rubric,
    *,
    learner_id: LearnerId,
    course_id: CourseId,
    source: EvidenceSource,
) -> tuple[AssessmentEvidence, ...]:
    """把一次**按 rubric 的评估**拆成逐知识点的证据 ✓✓。

    **怎么分** ✓✓：

    - **维度分数按维度权重分给该维度指向的知识点** ✓✓——**一个维度指向多个知识点
      时均分** ✓✓（标准没说各占多少 ✓✓，均分是最中性的选择 ✓✓）；
    - **知识点的分数 = 它分到的总分** ✓✓（各知识点的分数之和就是这次评估的总分
      ✓✓）；
    - **知识点的分量 = 分到它的维度权重之和** ✓✓（再除以它指向的知识点数 ✓✓）。

    Args:
        evaluation: 评估结果 ✓✓。
        rubric: 评分标准 ✓✓。
        learner_id: 学习者标识 ✓✓。
        course_id: 课程标识 ✓✓。
        source: 证据来源 ✓✓。

    Returns:
        证据元组 ✓✓。

    Raises:
        DomainError: 评估与标准对不上 ✓。
    """
    if evaluation.rubric_id != rubric.id:
        raise DomainError("评估结果与评分标准对不上")

    earned: dict[str, float] = {}
    weights: dict[str, float] = {}
    for item in evaluation.criteria:
        criterion = rubric.criterion(item.criterion_id)
        if criterion is None:
            raise DomainError(f"评估结果里有标准之外的维度：{item.criterion_id}")
        contribution = criterion.weight * item.score
        share = contribution / len(criterion.point_ids)
        point_weight = criterion.weight / len(criterion.point_ids)
        for point_id in criterion.point_ids:
            key = str(point_id)
            earned[key] = earned.get(key, 0.0) + share
            weights[key] = weights.get(key, 0.0) + point_weight

    return tuple(
        AssessmentEvidence(
            id=derive_evidence_id(learner_id, evaluation.submission_id, point_id),
            learner_id=learner_id,
            course_id=course_id,
            point_id=point_id,
            source=source,
            score=_performance(earned[str(point_id)], weights[str(point_id)]),
            weight=weights[str(point_id)],
            at=evaluation.at,
            submission_id=evaluation.submission_id,
            exercise_id=evaluation.exercise_id,
            rubric_id=rubric.id,
            evaluator=evaluation.evaluator,
        )
        for point_id in rubric.point_ids()
        if str(point_id) in earned
    )


def evidence_from_judgement(
    judgement: Judgement,
    exercise: Exercise,
    *,
    learner_id: LearnerId,
    course_id: CourseId,
    submission_id: str,
    source: EvidenceSource,
    at: float,
) -> tuple[AssessmentEvidence, ...]:
    """把一次**二元判定**拆成逐知识点的证据 ✓✓。

    **按题目的考点权重分** ✓✓（ADR-0039 ✓✓）——「这道题的分有多少归这个点」 ✓✓✓。

    **判不了就不产生证据** ✓✓——**没有事实就没有证据** ✓✓（ADR-0023 的同一条
    道理 ✓✓）：判不了的作答既不支持也不反对任何知识点 ✓✓✓。

    Args:
        judgement: 二元判定 ✓✓。
        exercise: 题目 ✓✓。
        learner_id: 学习者标识 ✓✓。
        course_id: 课程标识 ✓✓。
        submission_id: 提交标识 ✓✓。
        source: 证据来源 ✓✓。
        at: 时刻 ✓✓。

    Returns:
        证据元组 ✓✓。
    """
    if judgement.verdict == "undecided":
        return ()
    score = 1.0 if judgement.verdict == "correct" else 0.0
    return tuple(
        AssessmentEvidence(
            id=derive_evidence_id(learner_id, submission_id, point_id),
            learner_id=learner_id,
            course_id=course_id,
            point_id=point_id,
            source=source,
            score=score,
            weight=exercise.weight_of(point_id),
            at=at,
            submission_id=submission_id,
            exercise_id=exercise.id,
        )
        for point_id in exercise.point_ids
    )


__all__ = [
    "AssessmentEvidence",
    "EvidenceSource",
    "derive_evidence_id",
    "evidence_from_evaluation",
    "evidence_from_judgement",
]
