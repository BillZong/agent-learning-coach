"""掌握度记录——Tutor 需要「这个学习者对哪些知识点掌握到什么程度」。

**为什么是接口而不是模型**：掌握度的量化（概率、等级、连续掌握）属于 Topic 43
（Mastery Model）与 Topic 44（Confidence）✓。本模块只回答两个问题：

1. **Tutor 需要什么形状**——``MasteryRecord`` 与 ``MasterySource`` ✓；
2. **今天拿什么来填**——``ProgressMasterySource`` 从学习进度推导 ✓。

接口是「以后换实现」的接缝 ✓：Topic 43 落地时换掉实现即可，Tutor 的调用方不用
跟着改 ✓。

**掌握度是进度的那一面**：进度说「这个点学到哪一步了」，掌握度说「这个点掌握到
什么程度、凭什么这么说」✓。今天两者同源（进度推导），但**接口分开**——否则换
模型时上下文的形状会跟着变 ✓。

**记录的是「相关的那几个点」，不是全表**：Tutor 关心的是「当前这个知识点及其
前置掌握到什么程度」✓。查全表再让调用方筛，是把筛选责任推给了每个调用方 ✓。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from agent_learning_coach.core.learning.domain import (
    CourseId,
    DomainError,
    KnowledgePointId,
    LearnerId,
)
from agent_learning_coach.core.learning.evidence import AssessmentEvidence
from agent_learning_coach.core.learning.mastery import (
    EstimatedMastery,
    MasterySample,
    difficulty_reliability,
    estimate_mastery,
    mastery_history,
)
from agent_learning_coach.core.learning.progress import LearningState, state_label
from agent_learning_coach.core.storage.protocols import (
    EvidenceRepository,
    ExerciseRepository,
    ProgressRepository,
)


@dataclass(frozen=True)
class MasteryRecord:
    """一个知识点的掌握记录。

    **三样东西**：状态（学到了哪一步）、确信度（凭什么这么说）、依据（哪些证据
    支撑它）✓。

    ``certainty`` 为 ``None`` 表示**没有量化模型**——不是「确信度为 0」✓。这两者
    的区别很重要：一个是「不知道」，一个是「确定不会」✓。
    """

    point_id: KnowledgePointId
    """知识点标识。"""

    state: LearningState = "not_started"
    """学习状态。与进度同源，但**不依赖**进度对象存在 ✓。"""

    certainty: float | None = None
    """确信度（0 到 1）。为 None 表示没有量化模型 ✓。

    **与 ``mastery`` 是两件事** ✓✓：``mastery`` 是「掌握到什么程度」 ✓✓，
    ``certainty`` 是「这个结论有多可信」 ✓✓（Day 44 ✓✓）。
    """

    mastery: float | None = None
    """掌握度估计（0 到 1） ✓✓——**由证据算出** ✓✓（Topic 43 ✓✓）。

    **没有证据时是 ``None``** ✓✓——「不知道」不是「确定不会」 ✓✓（ADR-0023 ✓✓）：
    给一个先验值等于**假装知道** ✓✗。
    """

    evidence: tuple[str, ...] = ()
    """依据——「凭什么这么说」✓。每条是一句话（如「诊断判定会」）。"""

    updated_at: float = 0.0
    """最近更新时刻（epoch 秒）。"""

    def __post_init__(self) -> None:
        """校验确信度。

        Raises:
            DomainError: 确信度不在 0 到 1 之间，或状态不认识。
        """
        if self.certainty is not None and not 0.0 <= self.certainty <= 1.0:
            raise DomainError(f"知识点 {self.point_id} 的确信度必须在 0 到 1 之间")
        if self.state not in ("not_started", "in_progress", "learned"):
            raise DomainError(f"知识点 {self.point_id} 的学习状态不认识：{self.state}")

    @property
    def is_learned(self) -> bool:
        """是否已学会。"""
        return self.state == "learned"

    def render(self) -> str:
        """渲染成一行文本。

        Returns:
            一行描述。
        """
        parts = [state_label(self.state)]
        if self.mastery is not None:
            parts.append(f"掌握度 {self.mastery:.2f}")
        if self.certainty is not None:
            parts.append(f"确信度 {self.certainty:.2f}")
        if self.evidence:
            parts.append(f"依据：{'；'.join(self.evidence)}")
        return f"- {self.point_id}：{'，'.join(parts)}"


class MasterySource(Protocol):
    """掌握度的来源。

    **一个方法**：给定学习者、课程与关心的知识点，返回这些点的掌握记录 ✓。
    没提到的点不返回——调用方问什么就答什么 ✓。
    """

    async def mastery(
        self,
        *,
        learner_id: LearnerId,
        course_id: CourseId,
        points: tuple[KnowledgePointId, ...],
    ) -> tuple[MasteryRecord, ...]:
        """取掌握记录。

        Args:
            learner_id: 学习者标识。
            course_id: 课程标识。
            points: 关心的知识点。

        Returns:
            掌握记录，按传入顺序。
        """
        ...


class MasteryEstimateSource(Protocol):
    """掌握度**估计**的来源 ✓✓。

    **与 ``MasterySource`` 分开** ✓✓：``MasterySource`` 回答「这个点学到哪一步
    了」 ✓✓，返回的是**应用层的记录** ✓✓；``MasteryEstimateSource`` 回答「掌握到
    什么程度、有多确信」 ✓✓，返回的是**领域层的估计** ✓✓。

    **为什么分开** ✓✓：**领域层不能依赖应用层的类型** ✓✓——薄弱点识别（Day 45 ✓✓）
    是领域规则 ✓✓，它的输入必须是领域类型 ✓✓ ✓✓。

    **没有量化模型的实现返回空** ✓✓（``ProgressMasterySource`` ✓✓）✓✓。
    """

    async def estimates(
        self,
        *,
        learner_id: LearnerId,
        course_id: CourseId,
        points: tuple[KnowledgePointId, ...],
    ) -> tuple[EstimatedMastery, ...]:
        """取掌握度估计。

        Args:
            learner_id: 学习者标识。
            course_id: 课程标识。
            points: 关心的知识点。

        Returns:
            估计元组，按传入顺序 ✓✓；**没有证据的点不返回** ✓✓。
        """
        ...


@dataclass(frozen=True)
class MasteryHistory:
    """**一个知识点的掌握度曲线** ✓✓--**时间维度上的那一串** ✓✓。

    **没有证据时样本是空的** ✓✓--**「不知道」不是一条零线** ✗✗（ADR-0023 ✓✓）
    ✓✓。
    """

    point_id: KnowledgePointId
    """知识点 ✓✓。"""

    samples: tuple[MasterySample, ...] = ()
    """按时刻升序的样本 ✓✓；**没有证据时是空** ✓✓ ✓✓。"""


class MasteryHistorySource(Protocol):
    """**掌握度曲线的来源** ✓✓--**窄端口** ✓✓。

    **不给就没有时间维度** ✓✓--**看板不自己算曲线** ✗✗--**那是掌握度模型的活**
    ✓✓（**领域层是纯函数** ✓✓）✓✓ ✓✓。
    """

    async def history(
        self,
        *,
        learner_id: LearnerId,
        course_id: CourseId,
        points: tuple[KnowledgePointId, ...],
    ) -> tuple[MasteryHistory, ...]:
        """取掌握度曲线 ✓✓。

        Args:
            learner_id: 学习者标识 ✓✓。
            course_id: 课程标识 ✓✓。
            points: 关心的知识点 ✓✓。

        Returns:
            曲线元组，按传入顺序 ✓✓；**没有证据的点不返回** ✓✓。
        """
        ...


@dataclass(frozen=True)
class ProgressMasterySource:
    """从学习进度推导掌握记录——**今天的实现**。

    **它是推导，不是读取**：进度里没有迁移的点就是「未开始」✓。这不是「缺
    记录」，是「事实如此」✓。

    **依据来自迁移历史**：每条迁移的 ``reason`` 就是一条依据 ✓——「为什么变成
    现在这样」本来就在进度里 ✓✓。
    """

    progresses: ProgressRepository
    """进度仓储。"""

    async def mastery(
        self,
        *,
        learner_id: LearnerId,
        course_id: CourseId,
        points: tuple[KnowledgePointId, ...],
    ) -> tuple[MasteryRecord, ...]:
        """从进度推导掌握记录。

        Args:
            learner_id: 学习者标识。
            course_id: 课程标识。
            points: 关心的知识点。

        Returns:
            掌握记录，按传入顺序。没有进度时全部是「未开始」✓。
        """
        if not points:
            return ()

        record = await self.progresses.load(learner_id, course_id)
        progress = record.value if record is not None else None

        records: list[MasteryRecord] = []
        for point_id in points:
            point = progress.point(point_id) if progress is not None else None
            if point is None:
                records.append(MasteryRecord(point_id=point_id))
                continue
            records.append(
                MasteryRecord(
                    point_id=point_id,
                    state=point.state,
                    evidence=tuple(transition.reason for transition in point.transitions),
                    updated_at=point.learned_at or point.started_at or 0.0,
                ),
            )
        return tuple(records)

    async def estimates(
        self,
        *,
        learner_id: LearnerId,
        course_id: CourseId,
        points: tuple[KnowledgePointId, ...],
    ) -> tuple[EstimatedMastery, ...]:
        """**没有量化模型** ✓✓——进度推不出掌握度与置信度 ✓✓。

        Args:
            learner_id: 学习者标识。
            course_id: 课程标识。
            points: 关心的知识点。

        Returns:
            空元组 ✓✓（**不知道就不是不知道** ✓✓，ADR-0023 ✓✓）。
        """
        return ()


@dataclass
class EvidenceMasterySource:
    """从**学习证据**推导掌握记录——**量化实现** ✓✓（Topic 43 ✓✓）。

    **它与 ``ProgressMasterySource`` 是两个实现，不是两套真相** ✓✓：前者回答
    「掌握到什么程度」 ✓✓（**由证据算** ✓✓），后者回答「学到哪一步了」 ✓✓（**由
    进度读** ✓✓）。记录把两者放在一起 ✓✓——**状态来自进度 ✓✓，估计来自证据
    ✓✓** ✓✓。

    **掌握度是现算的** ✓✓——证据是事实 ✓✓，掌握度是解读 ✓✓（ADR-0026 ✓✓）：
    **同一批证据永远得到同一个估计** ✓✓。
    """

    evidence: EvidenceRepository
    """证据仓储 ✓✓。"""

    progresses: ProgressRepository
    """进度仓储 ✓✓——**状态从进度来** ✓✓。"""

    exercises: ExerciseRepository | None = None
    """题目仓储 ✓✓——**难度从题目来** ✓✓（可选 ✓✓）。

    **没有它就当所有题都是普通难度** ✓✓（**不打折** ✓✓）——**别把数据丢了** ✓✓。
    """

    async def mastery(
        self,
        *,
        learner_id: LearnerId,
        course_id: CourseId,
        points: tuple[KnowledgePointId, ...],
    ) -> tuple[MasteryRecord, ...]:
        """从证据推导掌握记录 ✓✓。

        Args:
            learner_id: 学习者标识。
            course_id: 课程标识。
            points: 关心的知识点。

        Returns:
            掌握记录，按传入顺序 ✓✓。**没有证据的点 ``mastery`` 是 ``None``** ✓✓。
        """
        if not points:
            return ()

        record = await self.progresses.load(learner_id, course_id)
        progress = record.value if record is not None else None
        estimates = {
            item.point_id: item
            for item in await self.estimates(
                learner_id=learner_id,
                course_id=course_id,
                points=points,
            )
        }

        records: list[MasteryRecord] = []
        for point_id in points:
            point = progress.point(point_id) if progress is not None else None
            estimate = estimates.get(point_id)
            records.append(
                MasteryRecord(
                    point_id=point_id,
                    state=point.state if point is not None else "not_started",
                    mastery=None if estimate is None else estimate.mastery,
                    certainty=None if estimate is None else estimate.certainty,
                    evidence=() if estimate is None else estimate.evidence_ids,
                    updated_at=0.0 if estimate is None else estimate.updated_at,
                ),
            )
        return tuple(records)

    async def estimates(
        self,
        *,
        learner_id: LearnerId,
        course_id: CourseId,
        points: tuple[KnowledgePointId, ...],
    ) -> tuple[EstimatedMastery, ...]:
        """取掌握度估计 ✓✓——**从证据现算** ✓✓。

        **没有证据的点不返回** ✓✓——**「不知道」不是「弱」** ✓✓（ADR-0023 ✓✓）。

        Args:
            learner_id: 学习者标识。
            course_id: 课程标识。
            points: 关心的知识点。

        Returns:
            估计元组，按传入顺序 ✓✓。
        """
        estimates: list[EstimatedMastery] = []
        for point_id in points:
            stored = await self.evidence.list_for_point(learner_id, course_id, point_id)
            evidences = tuple(item.value for item in stored)
            if not evidences:
                continue
            reliability = await self._reliability(evidences)
            estimates.append(
                estimate_mastery(evidences, reliability_by_exercise=reliability),
            )
        return tuple(estimates)

    async def history(
        self,
        *,
        learner_id: LearnerId,
        course_id: CourseId,
        points: tuple[KnowledgePointId, ...],
    ) -> tuple[MasteryHistory, ...]:
        """取掌握度曲线 ✓✓--**从证据现算** ✓✓。

        **和 ``estimates`` 同一套口径** ✓✓--**曲线的最后一个样本就是当前估计**
        ✓✓--**两处不会打架** ✓✓ ✓✓。

        Args:
            learner_id: 学习者标识 ✓✓。
            course_id: 课程标识 ✓✓。
            points: 关心的知识点 ✓✓。

        Returns:
            曲线元组，按传入顺序 ✓✓；**没有证据的点不返回** ✓✓。
        """
        if not points:
            return ()

        histories: list[MasteryHistory] = []
        for point_id in points:
            stored = await self.evidence.list_for_point(learner_id, course_id, point_id)
            evidences = tuple(item.value for item in stored)
            if not evidences:
                continue
            reliability = await self._reliability(evidences)
            histories.append(
                MasteryHistory(
                    point_id=point_id,
                    samples=mastery_history(evidences, reliability_by_exercise=reliability),
                )
            )
        return tuple(histories)

    async def _reliability(
        self,
        evidences: tuple[AssessmentEvidence, ...],
    ) -> dict[str, float]:
        """每道题的证据可靠度 ✓✓——**难度换算出来的** ✓✓。

        **题目不在了就当普通题** ✓✓——**别把数据丢了** ✓✓（**证据比题目活得久**
        ✓✓，题目被删不该让证据失效 ✓✓）。

        Args:
            evidences: 这个知识点上的证据 ✓✓。

        Returns:
            题目标识 → 可靠度 ✓✓。
        """
        if self.exercises is None:
            return {}

        reliability: dict[str, float] = {}
        for item in evidences:
            if item.exercise_id in reliability:
                continue
            record = await self.exercises.load(item.exercise_id)
            if record is None:
                reliability[item.exercise_id] = 1.0
                continue
            reliability[item.exercise_id] = difficulty_reliability(record.value.difficulty)
        return reliability


@dataclass(frozen=True)
class MasteryView:
    """一次教学用到的掌握情况。

    **只装相关的那几个点** ✓——全表进上下文就是淹没目标的开始 ✓。
    """

    records: tuple[MasteryRecord, ...] = ()
    """掌握记录。"""

    focus_point_id: KnowledgePointId | None = None
    """当前焦点知识点。"""

    def record_of(self, point_id: KnowledgePointId) -> MasteryRecord | None:
        """取某个点的掌握记录。

        Args:
            point_id: 知识点标识。

        Returns:
            记录；没有则返回 ``None``。
        """
        for record in self.records:
            if record.point_id == point_id:
                return record
        return None

    @property
    def learned(self) -> tuple[KnowledgePointId, ...]:
        """已学会的知识点。"""
        return tuple(record.point_id for record in self.records if record.is_learned)

    @property
    def prerequisites_not_learned(self) -> tuple[KnowledgePointId, ...]:
        """还没学会的前置知识点——**教学该从哪儿补起** ✓。"""
        return tuple(
            record.point_id
            for record in self.records
            if not record.is_learned and record.point_id != self.focus_point_id
        )

    def render(self) -> str:
        """渲染成上下文段落。

        Returns:
            多行文本。没有记录时返回空字符串。
        """
        if not self.records:
            return ""
        lines = ["## 知识点掌握情况"]
        lines.extend(record.render() for record in self.records)
        return "\n".join(lines)


__all__ = [
    "EvidenceMasterySource",
    "MasteryRecord",
    "MasterySource",
    "MasteryView",
    "ProgressMasterySource",
]
