"""学习复盘：**这一阶段发生了什么、还差什么、下一步做什么**。

**它是 Agent 反思在学习域的对应物** ✓✓——**同样的三段结构** ✓✓（ADR-0013 ✓✓）：
**结论** ✓✓、**判断依据** ✓✓、**证据** ✓✓。**形状一样，领域不同** ✓✓ ✓✓。

**最重要的诚实点** ✓✓：**复盘能说「学会了哪些点」** ✓✓（**那是事实** ✓✓），
**但不能说「因为这个计划所以学会了」** ✓✓——**那要对照** ✗✗，**我们没有** ✗✗ ✓✓。

**所以这份复盘不宣称「效果」** ✓✓——**它宣称「事实」** ✓✓：**学会了什么** ✓✓、
**还弱在哪** ✓✓、**练习为什么失败** ✓✓、**下一步做什么** ✓✓ ✓✓。

**它是派生视图** ✓✓——**每次现算** ✓✓（ADR-0026 ✓✓：**只存事实，不存派生值**
✓✓）✓✓ ✓✓。
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from agent_learning_coach.core.learning.domain import (
    CourseId,
    GoalId,
    KnowledgePointId,
    LearnerId,
)
from agent_learning_coach.core.learning.evaluation import ErrorFinding, RubricEvaluation
from agent_learning_coach.core.learning.mastery import EstimatedMastery
from agent_learning_coach.core.learning.progress import LearningProgress
from agent_learning_coach.core.learning.remediation import PrerequisiteGap
from agent_learning_coach.core.learning.rubric import Rubric

_ERROR_KIND_LABELS: dict[str, str] = {
    "missing": "没提到",
    "incorrect": "说错了",
    "incomplete": "说了一半",
}
"""错误种类 → 人读的说法 ✓✓——**报告要给学习者看** ✓✓ ✓✓。"""


@dataclass(frozen=True)
class WeakPoint:
    """复盘里的一个薄弱点 ✓✓。"""

    point_id: KnowledgePointId
    """知识点 ✓✓。"""

    mastery: float | None
    """掌握度估计 ✓✓。"""

    certainty: float | None
    """置信度 ✓✓。"""

    detail: str = ""
    """一句话说清它为什么算薄弱 ✓✓。"""


@dataclass(frozen=True)
class FailureReason:
    """练习失败的原因 ✓✓。"""

    kind: str
    """错误种类（``missing`` / ``incorrect`` / ``incomplete`` ✓✓）。"""

    point_id: KnowledgePointId | None
    """落在哪个知识点上 ✓✓；**落不上就是空** ✓✓（**映射不上就说映射不上** ✓✓）。"""

    detail: str = ""
    """原文 ✓✓。"""

    def label(self) -> str:
        """人读的说法 ✓✓。

        Returns:
            标签 ✓✓。
        """
        return _ERROR_KIND_LABELS.get(self.kind, self.kind)


@dataclass(frozen=True)
class NextStep:
    """下一步的建议 ✓✓。"""

    point_id: KnowledgePointId
    """先做哪个 ✓✓。"""

    reason: str = ""
    """**为什么先做它** ✓✓——**建议必须带理由** ✓✓ ✓✓。"""


@dataclass(frozen=True)
class LearningReflection:
    """一次学习复盘 ✓✓——**派生视图** ✓✓。

    **三段结构照搬 Agent 的反思** ✓✓（ADR-0013 ✓✓）：**结论** ✓✓、**判断依据**
    ✓✓、**证据** ✓✓ ✓✓。
    """

    reflection_id: str
    """复盘标识 ✓✓——**由内容推导** ✓✓（**同样的输入得到同样的标识** ✓✓）✓✓。"""

    verdict: str
    """**结论** ✓✓——**一句话的事实陈述** ✓✓（**不是对效果的评价** ✗✗）✓✓。"""

    assessment: str
    """**判断依据** ✓✓——**这段话是从哪些事实推出来的** ✓✓ ✓✓。"""

    evidence: tuple[str, ...] = ()
    """**证据标识** ✓✓——**能一路查回去** ✓✓ ✓✓。"""

    learned: tuple[KnowledgePointId, ...] = ()
    """这一阶段学会了哪些 ✓✓——**事实** ✓✓。"""

    weak: tuple[WeakPoint, ...] = ()
    """还弱在哪 ✓✓。"""

    failures: tuple[FailureReason, ...] = ()
    """练习为什么失败 ✓✓。"""

    next_steps: tuple[NextStep, ...] = ()
    """下一步做什么 ✓✓。"""

    created_at: float = 0.0
    """复盘时刻（epoch 秒） ✓✓。"""

    def render(self) -> str:
        """渲染成一段可读的文字 ✓✓。

        Returns:
            多行文本 ✓✓。
        """
        lines = [f"学习复盘：{self.verdict}", "", f"判断依据：{self.assessment}"]
        if self.learned:
            learned = "、".join(str(item) for item in self.learned)
            lines.append(f"这一阶段学会：{learned}")
        if self.weak:
            weak = "；".join(
                f"{item.point_id}（掌握度 {item.mastery:.2f}／置信度 {item.certainty:.2f}）"
                if item.mastery is not None and item.certainty is not None
                else str(item.point_id)
                for item in self.weak
            )
            lines.append(f"还弱：{weak}")
        if self.failures:
            counts = _count_failures(self.failures)
            failures = "、".join(
                f"{_ERROR_KIND_LABELS.get(kind, kind)}×{count}"
                for kind, count in sorted(counts.items(), key=_by_count)
            )
            lines.append(f"练习失败原因：{failures}")
        if self.next_steps:
            steps = "；".join(f"{item.point_id}——{item.reason}" for item in self.next_steps)
            lines.append(f"下一步：{steps}")
        if self.evidence:
            lines.append(f"证据：{'、'.join(self.evidence)}")
        return "\n".join(lines)


def _count_failures(failures: Sequence[FailureReason]) -> dict[str, int]:
    """按错误种类计数 ✓✓。

    Args:
        failures: 失败原因。

    Returns:
        种类 → 次数 ✓✓。
    """
    counts: dict[str, int] = {}
    for failure in failures:
        counts[failure.kind] = counts.get(failure.kind, 0) + 1
    return counts


def _by_count(item: tuple[str, int]) -> tuple[int, str]:
    """按次数降序、种类升序排 ✓✓。

    Args:
        item: 种类与次数。

    Returns:
        排序键 ✓✓。
    """
    return (-item[1], item[0])


def reflect(
    *,
    goal_id: GoalId,
    learner_id: LearnerId,
    course_id: CourseId,
    progress: LearningProgress,
    estimates: Sequence[EstimatedMastery] = (),
    failures: Sequence[FailureReason] = (),
    gaps: Sequence[PrerequisiteGap] = (),
    at: float = 0.0,
) -> LearningReflection:
    """做一次学习复盘 ✓✓——**纯函数** ✓✓。

    **它只做三件事** ✓✓：**摆事实** ✓✓、**说清依据** ✓✓、**给下一步** ✓✓。

    **它不宣称「效果」** ✓✓——**没有对照就没有效果结论** ✗✗ ✓✓。

    Args:
        goal_id: 学习目标 ✓✓。
        learner_id: 学习者 ✓✓。
        course_id: 课程 ✓✓。
        progress: 学习进度 ✓✓（**学会了哪些** ✓✓）。
        estimates: 掌握度估计 ✓✓（**还弱在哪** ✓✓）。
        failures: 练习失败原因 ✓✓。
        gaps: 前置不足 ✓✓（**下一步做什么** ✓✓）。
        at: 复盘时刻（epoch 秒） ✓✓。

    Returns:
        复盘 ✓✓。
    """
    learned = tuple(progress.learned_points())
    weak = tuple(
        WeakPoint(
            point_id=estimate.point_id,
            mastery=estimate.mastery,
            certainty=estimate.certainty,
            detail=(
                f"掌握度 {estimate.mastery:.2f}／置信度 {estimate.certainty:.2f}"
                if estimate.mastery is not None and estimate.certainty is not None
                else ""
            ),
        )
        for estimate in estimates
        if estimate.mastery is not None and estimate.mastery < 0.5
    )
    next_steps = tuple(NextStep(point_id=gap.point_id, reason=gap.reason) for gap in gaps)
    evidence = tuple(item_id for estimate in estimates for item_id in estimate.evidence_ids)

    verdict = _verdict(learned, weak, next_steps)
    assessment = _assessment(learned, weak, failures, next_steps)
    return LearningReflection(
        reflection_id=_reflection_id(goal_id, learner_id, at),
        verdict=verdict,
        assessment=assessment,
        evidence=evidence,
        learned=learned,
        weak=weak,
        failures=tuple(failures),
        next_steps=next_steps,
        created_at=at,
    )


def _verdict(
    learned: tuple[KnowledgePointId, ...],
    weak: tuple[WeakPoint, ...],
    next_steps: tuple[NextStep, ...],
) -> str:
    """**一句话的事实陈述** ✓✓——**不是对效果的评价** ✗✗ ✓✓。

    Args:
        learned: 学会的点。
        weak: 薄弱的点。
        next_steps: 下一步。

    Returns:
        结论 ✓✓。
    """
    parts = [f"已学会 {len(learned)} 个知识点"]
    if weak:
        parts.append(f"{len(weak)} 个知识点仍偏弱")
    if next_steps:
        parts.append(f"下一步先补 {len(next_steps)} 个")
    return "；".join(parts)


def _assessment(
    learned: tuple[KnowledgePointId, ...],
    weak: tuple[WeakPoint, ...],
    failures: Sequence[FailureReason],
    next_steps: tuple[NextStep, ...],
) -> str:
    """**这段话是从哪些事实推出来的** ✓✓。

    Args:
        learned: 学会的点。
        weak: 薄弱的点。
        failures: 失败原因。
        next_steps: 下一步。

    Returns:
        判断依据 ✓✓。
    """
    parts = [f"进度记录显示已学会 {len(learned)} 个知识点"]
    if weak:
        parts.append(f"掌握度估计里有 {len(weak)} 个低于模型中点")
    if failures:
        counts = _count_failures(failures)
        detail = "、".join(
            f"{_ERROR_KIND_LABELS.get(kind, kind)} {count} 次"
            for kind, count in sorted(counts.items())
        )
        parts.append(f"评估记录里的错误分类是 {detail}")
    if next_steps:
        parts.append(f"依赖分析指出 {len(next_steps)} 个前置不足")
    parts.append("以上都是记录里的事实；没有对照数据，不能说「因为这个计划所以学会」")
    return "；".join(parts)


def _reflection_id(goal_id: GoalId, learner_id: LearnerId, at: float) -> str:
    """复盘标识 ✓✓——**由内容推导** ✓✓。

    Args:
        goal_id: 学习目标。
        learner_id: 学习者。
        at: 复盘时刻。

    Returns:
        标识 ✓✓。
    """
    parts = [str(goal_id), str(learner_id), str(at)]
    digest = hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()
    return f"rf-{digest[:12]}"


def failures_from_evaluation(
    evaluation: RubricEvaluation,
    rubric: Rubric,
) -> tuple[FailureReason, ...]:
    """从一次评估里抽出**失败原因** ✓✓。

    **映射不上就说映射不上** ✓✓——**猜一个知识点比空着更糟** ✓✓（**猜错了会把责任
    记到错的点上** ✓✗）✓✓ ✓✓。

    Args:
        evaluation: 评估结果 ✓✓。
        rubric: 评分标准 ✓✓。

    Returns:
        失败原因 ✓✓。
    """
    levels = {criterion.id: criterion.point_ids for criterion in rubric.criteria}
    failures: list[FailureReason] = []
    for item in evaluation.criteria:
        error: ErrorFinding | None = item.error
        if error is None:
            continue
        point_ids = levels.get(item.criterion_id, ())
        failures.append(
            FailureReason(
                kind=error.kind,
                point_id=point_ids[0] if point_ids else None,
                detail=error.detail,
            ),
        )
    return tuple(failures)


def summarize_failures(
    failures: Sequence[FailureReason],
) -> Mapping[str, int]:
    """按错误种类汇总 ✓✓。

    Args:
        failures: 失败原因 ✓✓。

    Returns:
        种类 → 次数 ✓✓。
    """
    return _count_failures(failures)


__all__ = [
    "FailureReason",
    "LearningReflection",
    "NextStep",
    "WeakPoint",
    "failures_from_evaluation",
    "reflect",
    "summarize_failures",
]
