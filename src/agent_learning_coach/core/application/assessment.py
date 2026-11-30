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
"""

from __future__ import annotations

from dataclasses import dataclass

from agent_learning_coach.core.learning.assessment_record import (
    AssessmentRecord,
    derive_assessment_id,
)
from agent_learning_coach.core.learning.evaluation import Judgement, RubricEvaluation
from agent_learning_coach.core.learning.evidence import (
    AssessmentEvidence,
    EvidenceSource,
    evidence_from_evaluation,
    evidence_from_judgement,
)
from agent_learning_coach.core.learning.exercise import Exercise
from agent_learning_coach.core.learning.rubric import Rubric
from agent_learning_coach.core.learning.submission import Submission
from agent_learning_coach.core.storage import (
    AssessmentRepository,
    EvidenceRepository,
    Stored,
)
from agent_learning_coach.core.storage.errors import ConflictError

_MAX_SAVE_ATTEMPTS = 3
"""落库时的最大重试次数 ✓✓——**只重试冲突** ✓✓（并发 ✓✓，重读就能解决 ✓✓）。"""


@dataclass
class AssessmentService:
    """评估的用例服务 ✓✓。"""

    repository: EvidenceRepository
    """证据仓储 ✓✓。"""

    assessments: AssessmentRepository | None = None
    """评估记录仓储 ✓✓——**可空** ✓✓：不留档也能记证据 ✓✓（证据才是掌握度的输入
    ✓✓；留档是为了**能解释** ✓✓）。"""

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
        return evidences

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
    "AssessmentService",
]
