"""评估的用例服务：把评估结果记成证据。

**这个模块是「评估」与「掌握度」之间的接缝** ✓✓：

- **评估侧**（``core.learning.evaluation`` / ``core.learning.judge`` ✓✓）：这次作答
  得了多少分 ✓✓；
- **证据侧**（``core.learning.evidence`` ✓✓）：这些分归哪些知识点 ✓✓；
- **存储侧**（``core.storage`` ✓✓）：证据落在哪里 ✓✓。

**只做编排** ✓✓——怎么分是领域层的纯函数 ✓✓（``evidence_from_evaluation`` ✓✓），
怎么存是仓储的 事 ✓✓（ADR-0027 的同一条 ✓✓）。

**记的是事实，不是解读** ✓✓——**「这份证据该多大影响掌握度」不在这里决定**
✓✓，那是掌握度模型的事 ✓✓（Day 43 ✓✓）：证据只回答「这次得了多少分、占多大分
量、什么时候」 ✓✓✓。

**还负责把评估结果回写进度** ✓✓（Day 46 ✓✓）——**这是闭环的回头路** ✓✓：**没有
它，练习与评估的结果永远停在评估里** ✓✓，**进度与证据各说各的** ✓✗ ✓✓。
**怎么回写是纯函数** ✓✓（``sync_assessment`` ✓✓）✓✓。
"""

from __future__ import annotations

from dataclasses import dataclass

from agent_learning_coach.core.learning.assessment_record import (
    AssessmentRecord,
    derive_assessment_id,
)
from agent_learning_coach.core.learning.domain import KnowledgePointId
from agent_learning_coach.core.learning.evaluation import Judgement, RubricEvaluation
from agent_learning_coach.core.learning.evidence import (
    AssessmentEvidence,
    EvidenceSource,
    evidence_from_evaluation,
    evidence_from_judgement,
)
from agent_learning_coach.core.learning.exercise import Exercise
from agent_learning_coach.core.learning.progress import LearningProgress, LearningState
from agent_learning_coach.core.learning.rubric import Rubric
from agent_learning_coach.core.learning.submission import Submission
from agent_learning_coach.core.storage import (
    AssessmentRepository,
    EvidenceRepository,
    ProgressRepository,
    Stored,
)
from agent_learning_coach.core.storage.errors import ConflictError

_MAX_SAVE_ATTEMPTS = 3
"""落库时的最大重试次数 ✓✓——**只重试冲突** ✓✓（并发 ✓✓，重读就能解决 ✓✓）。"""


@dataclass(frozen=True)
class AssessmentConflict:
    """评估与进度的矛盾——**值对象** ✓✓。

    **它是被报告的事实，不是一个待解决的错误** ✓✓：处置已经做完了（保留进度
    ✓✓），这里记下「矛盾在哪、两边各说了什么」 ✓✓ ✓✓。
    """

    point_id: KnowledgePointId
    """矛盾在哪个知识点上 ✓✓。"""

    verdict: str
    """评估怎么说 ✓✓（``met`` / ``partially_met`` / ``not_met`` ✓✓）。"""

    state: LearningState
    """进度怎么说 ✓✓。"""

    resolution: str
    """怎么处置的，以及为什么 ✓✓。"""


@dataclass(frozen=True)
class AssessmentSyncReport:
    """一次「评估 → 进度」同步的结果——**值对象** ✓✓。"""

    applied: tuple[KnowledgePointId, ...] = ()
    """实际同步进进度的知识点 ✓✓。"""

    conflicts: tuple[AssessmentConflict, ...] = ()
    """评估与进度矛盾、因而**没有**同步的知识点 ✓✓。"""

    @property
    def is_empty(self) -> bool:
        """这次同步什么也没做 ✓✓。"""
        return not self.applied and not self.conflicts


def sync_assessment(
    evaluation: RubricEvaluation,
    rubric: Rubric,
    progress: LearningProgress,
    *,
    at: float,
) -> tuple[LearningProgress, AssessmentSyncReport]:
    """把评估结果同步进进度 ✓✓——**纯函数** ✓✓。

    **判据是 rubric 的结论，不是我们拍的阈值** ✓✓：某个知识点的**所有维度都
    「met」** ✓✓，它才算掌握 ✓✓（**「部分满足」不算掌握** ✓✓）✓✓。

    **处置规则** ✓✓：

    - **met** ✓✓：还没学过 → **判定为已掌握** ✓✓（来源 assessed ✓✓）；正在学
      → **验证通过** ✓✓（来源 assessed ✓✓）；**已经会了就不动** ✓✓；
    - **没 met** ✓✓：**不动** ✓✓——**一次没做好不撤销「已学会」** ✓✓（**保守**
      ✓✓，「宁严勿松」 ✓✓）；**矛盾要报告** ✓✓（**进度说会了，评估说没会**
      ✓✓）✓✓。

    **为什么不用阈值** ✓✓：掌握度是连续估计 ✓✓（Day 43 ✓✓），**把它压成一个
    判定就得有阈值** ✓✓——**而阈值没有实证** ✓✓（Day 43 明确拒绝过 ✓✓）。**用
    rubric 的结论就没有这个问题** ✓✓——**那是评估给出的判断** ✓✓ ✓✓。

    Args:
        evaluation: 评估结果 ✓✓。
        rubric: 评分标准 ✓✓。
        progress: 当前进度 ✓✓。
        at: 同步时刻（epoch 秒），由调用方提供——**领域层与应用层都不读时钟**
            ✓✓。

    Returns:
        同步后的进度与同步报告 ✓✓。
    """
    verdicts: dict[KnowledgePointId, list[str]] = {}
    for criterion in rubric.criteria:
        outcome = next(
            (item for item in evaluation.criteria if item.criterion_id == criterion.id),
            None,
        )
        if outcome is None:
            continue
        for point_id in criterion.point_ids:
            verdicts.setdefault(point_id, []).append(outcome.verdict)

    updated = progress
    applied: list[KnowledgePointId] = []
    conflicts: list[AssessmentConflict] = []

    for point_id, point_verdicts in verdicts.items():
        met = all(verdict == "met" for verdict in point_verdicts)
        point = updated.point(point_id)
        state: LearningState = point.state if point is not None else "not_started"
        verdict_label = "met" if met else "not met"

        if met:
            if state == "not_started":
                updated = updated.assess(
                    point_id,
                    at=at,
                    reason=f"评估判定已掌握：{rubric.id}",
                )
                applied.append(point_id)
            elif state == "in_progress":
                updated = updated.verify(
                    point_id,
                    at=at,
                    reason=f"评估验证通过：{rubric.id}",
                )
                applied.append(point_id)
            continue

        if state == "learned":
            conflicts.append(
                AssessmentConflict(
                    point_id=point_id,
                    verdict=verdict_label,
                    state=state,
                    resolution=(
                        "进度说已学会，评估说没达到——保留进度："
                        "一次评估不撤销已学会的事实（ADR-0018）"
                    ),
                ),
            )

    return updated, AssessmentSyncReport(
        applied=tuple(applied),
        conflicts=tuple(conflicts),
    )


@dataclass
class AssessmentService:
    """评估的用例服务 ✓✓。"""

    repository: EvidenceRepository
    """证据仓储 ✓✓。"""

    assessments: AssessmentRepository | None = None
    """评估记录仓储 ✓✓——**可空** ✓✓：不留档也能记证据 ✓✓（证据才是掌握度的输入
    ✓✓；留档是为了**能解释** ✓✓）。"""

    progresses: ProgressRepository | None = None
    """进度仓储 ✓✓——**可空** ✓✓：**给了就把评估结果回写进度** ✓✓（**闭环的回头
    路** ✓✓，Day 46 ✓✓）；**不给就只记证据** ✓✓ ✓✓。
    """

    async def record_evaluation(
        self,
        evaluation: RubricEvaluation,
        rubric: Rubric,
        *,
        source: EvidenceSource,
    ) -> tuple[AssessmentEvidence, ...]:
        """把一次**按 rubric 的评估**记成证据 ✓✓。

        **重复记录是覆盖** ✓✓——标识由（学习者 + 提交 + 知识点）推导 ✓✓，因此重新
        评估同一次作答会**改写那条证据** ✓✓（新分数取代旧分数 ✓✓，不是多一条
        ✓✓）。

        Args:
            evaluation: 评估结果 ✓✓。
            rubric: 评分标准 ✓✓。
            source: 证据来源（诊断 / 练习） ✓✓。

        Returns:
            证据元组 ✓✓。

        Raises:
            DomainError: 评估与标准对不上 ✓。
        """
        if self.assessments is not None:
            await self._save_assessment(
                AssessmentRecord(
                    id=derive_assessment_id(
                        evaluation.learner_id,
                        evaluation.submission_id,
                        evaluation.rubric_id,
                    ),
                    evaluation=evaluation,
                    source=source,
                ),
            )
        evidences = evidence_from_evaluation(
            evaluation,
            rubric,
            learner_id=evaluation.learner_id,
            course_id=evaluation.course_id,
            source=source,
        )
        for evidence in evidences:
            await self._save(evidence)
        if self.progresses is not None:
            await self._sync_progress(evaluation, rubric, at=evaluation.at)
        return evidences

    async def record_judgement(
        self,
        judgement: Judgement,
        exercise: Exercise,
        submission: Submission,
        *,
        source: EvidenceSource,
    ) -> tuple[AssessmentEvidence, ...]:
        """把一次**二元判定**记成证据 ✓✓。

        **判不了就不产生证据** ✓✓——没有事实就没有证据 ✓✓。

        **答对了要回写进度** ✓✓——**与 rubric 路径同一套迁移** ✓✓
        （``assess`` / ``verify`` ✓✓）：**「没有它，练习与评估的结果就永远停在评估
        里」** ✓✓，**进度与证据各说各的** ✗✗ ✓✓。

        Args:
            judgement: 二元判定 ✓✓。
            exercise: 题目 ✓✓。
            submission: 提交 ✓✓。
            source: 证据来源（诊断 / 练习） ✓✓。

        Returns:
            证据元组 ✓✓。
        """
        evidences = evidence_from_judgement(
            judgement,
            exercise,
            learner_id=submission.learner_id,
            course_id=exercise.course_id,
            submission_id=submission.id,
            source=source,
            at=submission.submitted_at,
        )
        for evidence in evidences:
            await self._save(evidence)
        if self.progresses is not None:
            await self._sync_judgement_progress(
                judgement,
                exercise,
                submission,
                at=submission.submitted_at,
            )
        return evidences

    async def _sync_judgement_progress(
        self,
        judgement: Judgement,
        exercise: Exercise,
        submission: Submission,
        *,
        at: float,
    ) -> None:
        """把二元判定回写进度 ✓✓。

        **只有「答对了」才回写** ✓✓——**答错了不动进度** ✗✗（**也不撤销已学会的
        事实** ✓✓，ADR-0018 ✓✓）✓✓。

        **迁移与 rubric 路径完全一样** ✓✓（``assess`` / ``verify`` ✓✓）——
        **同一条规则不能有两个实现** ✗✗ ✓✓。

        Args:
            judgement: 二元判定 ✓✓。
            exercise: 题目 ✓✓。
            submission: 提交 ✓✓。
            at: 同步时刻 ✓✓。
        """
        if judgement.verdict != "correct":
            return
        if self.progresses is None:
            return
        record = await self.progresses.load(submission.learner_id, exercise.course_id)
        progress = (
            record.value
            if record is not None
            else LearningProgress(
                learner_id=submission.learner_id,
                course_id=exercise.course_id,
            )
        )
        updated = progress
        for point_id in exercise.point_ids:
            point = updated.point(point_id)
            state: LearningState = point.state if point is not None else "not_started"
            if state == "not_started":
                updated = updated.assess(
                    point_id,
                    at=at,
                    reason=f"评估判定已掌握：{exercise.id}",
                )
            elif state == "in_progress":
                updated = updated.verify(
                    point_id,
                    at=at,
                    reason=f"评估验证已掌握：{exercise.id}",
                )
        if updated == progress:
            return
        revision = 0 if record is None else record.revision
        await self.progresses.save(Stored(value=updated, revision=revision))

    async def _sync_progress(
        self,
        evaluation: RubricEvaluation,
        rubric: Rubric,
        *,
        at: float,
    ) -> None:
        """把评估结果回写进度 ✓✓。

        **写进度是第二次独立聚合写** ✓✓——**证据与进度是两个聚合** ✓✓，**不是跨聚
        合事务** ✓✓（ADR-0027 ✓✓）：**一次写失败也不回滚已经写下的证据** ✓✓，
        **半更新状态显式承认** ✓✓ ✓✓。

        Args:
            evaluation: 评估结果 ✓✓。
            rubric: 评分标准 ✓✓。
            at: 同步时刻 ✓✓。
        """
        if self.progresses is None:
            return
        record = await self.progresses.load(evaluation.learner_id, evaluation.course_id)
        progress = (
            record.value
            if record is not None
            else LearningProgress(
                learner_id=evaluation.learner_id,
                course_id=evaluation.course_id,
            )
        )
        updated, _report = sync_assessment(evaluation, rubric, progress, at=at)
        if updated == progress:
            return
        revision = 0 if record is None else record.revision
        await self.progresses.save(Stored(value=updated, revision=revision))

    async def _save_assessment(self, record: AssessmentRecord) -> AssessmentRecord:
        """留档一次评估 ✓✓——**读-改-写** ✓✓（重新评估改写同一条 ✓✓）。

        Args:
            record: 待写入的记录。

        Returns:
            写入后的记录 ✓✓。

        Raises:
            ConflictError: 连续撞版本仍写不进去 ✓✓。
        """
        if self.assessments is None:
            raise ValueError("没有配置评估记录仓储")
        for _ in range(_MAX_SAVE_ATTEMPTS):
            existing = await self.assessments.load(record.id)
            revision = 0 if existing is None else existing.revision
            try:
                stored = await self.assessments.save(Stored(value=record, revision=revision))
            except ConflictError:
                continue
            return stored.value
        raise ConflictError(f"评估记录连续 {_MAX_SAVE_ATTEMPTS} 次撞版本：{record.id}")

    async def _save(self, evidence: AssessmentEvidence) -> AssessmentEvidence:
        """落库 ✓✓——**读-改-写** ✓✓（更新是整体替换，ADR-0025 ✓✓）。

        **重复记录是覆盖** ✓✓——标识由内容推导 ✓✓，因此重新评估同一次作答会**改写
        那条证据** ✓✓（新分数取代旧分数 ✓✓，不是多一条 ✓✓）。

        Args:
            evidence: 待写入的证据。

        Returns:
            写入后的证据 ✓✓。

        Raises:
            ConflictError: 连续撞版本仍写不进去 ✓✓。
        """
        for _ in range(_MAX_SAVE_ATTEMPTS):
            existing = await self.repository.load(evidence.id)
            revision = 0 if existing is None else existing.revision
            try:
                stored = await self.repository.save(Stored(value=evidence, revision=revision))
            except ConflictError:
                continue
            return stored.value
        raise ConflictError(f"证据连续 {_MAX_SAVE_ATTEMPTS} 次撞版本：{evidence.id}")


__all__ = [
    "AssessmentConflict",
    "AssessmentService",
    "AssessmentSyncReport",
    "sync_assessment",
]
