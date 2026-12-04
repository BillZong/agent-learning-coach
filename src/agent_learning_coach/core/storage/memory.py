"""内存参考实现——仓储协议的一个可用实现。

**它不是「假的」**：它就是存储的一个合法实现（进程内、不持久）。它的价值有三：

1. **协议可被执行**：协议本身不能证明任何事，一个真实实现能证明「这个协议是可实现
   的」，而且实现里没有一行数据库代码。
2. **写入路径复用领域层不变量**：这里存的是**负载字典**，读回时用
   ``codecs.*_from_dict`` 构造领域对象——构造期的校验全部生效。因此一份被篡改的
   负载在**读回时**就被拒绝，而不是等到展示层。
3. **乐观锁是真的**：两个 ``Stored`` 基于同一个版本读出又先后写入时，第二个会被
   ``ConflictError`` 挡住。冲突不是模拟出来的。

**它不是生产存储**：进程一停就没了。但**测试完全够用**——测试因此不需要数据库，
离线、确定、快。PostgreSQL 适配器是同一套协议的另一个实现（Day 25 只交付 schema，
适配器留给第一个真正需要它的主题）。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from agent_learning_coach.core.learning.assessment_record import AssessmentRecord
from agent_learning_coach.core.learning.diagnosis import Diagnosis, DiagnosticExercise
from agent_learning_coach.core.learning.documents import CourseDocument
from agent_learning_coach.core.learning.domain import (
    Course,
    CourseId,
    DiagnosisId,
    GoalId,
    KnowledgePointId,
    Learner,
    LearnerId,
)
from agent_learning_coach.core.learning.evidence import AssessmentEvidence
from agent_learning_coach.core.learning.exercise import Exercise
from agent_learning_coach.core.learning.goal import LearningGoal
from agent_learning_coach.core.learning.progress import LearningProgress
from agent_learning_coach.core.learning.review import ReviewHistory
from agent_learning_coach.core.learning.rubric import Rubric
from agent_learning_coach.core.learning.session import LearningSession
from agent_learning_coach.core.learning.submission import Submission
from agent_learning_coach.core.learning.versions import PlanVersion
from agent_learning_coach.core.storage import codecs
from agent_learning_coach.core.storage.protocols import Stored, ensure_writable
from agent_learning_coach.core.tasks.types import Task, TaskId


@dataclass
class _Row:
    """存储里的一行：版本号 + 负载。"""

    revision: int
    """当前版本号。"""

    payload: dict[str, Any]
    """负载字典（领域对象编码后的形状）。"""


class _InMemoryRepository[T]:
    """内存仓储的公共骨架。

    六个仓储的差别只有四件事：**主键怎么算**、**负载怎么编码/解码**、**索引按什么
    分组**。其余（乐观锁、版本递增、列表排序）都一样——放在一处，避免六份漂移。
    """

    def __init__(self) -> None:
        """初始化空的存储。"""
        self._rows: dict[str, _Row] = {}
        self._index: dict[str, set[str]] = {}

    # --- 子类要回答的四个问题 -----------------------------------------

    def _key(self, value: T) -> str:
        """主键。

        Args:
            value: 领域对象。

        Returns:
            主键字符串。
        """
        raise NotImplementedError

    def _encode(self, value: T) -> dict[str, Any]:
        """编码成负载。

        Args:
            value: 领域对象。

        Returns:
            负载字典。
        """
        raise NotImplementedError

    def _decode(self, payload: dict[str, Any]) -> T:
        """解码成领域对象（**构造期校验在这里生效**）。

        Args:
            payload: 负载字典。

        Returns:
            领域对象。
        """
        raise NotImplementedError

    def _group_keys(self, value: T) -> tuple[str, ...]:
        """这个对象归属哪些分组（用于列表查询的索引）。

        Args:
            value: 领域对象。

        Returns:
            分组键元组；空表示不参与任何索引。
        """
        return ()

    # --- 公共行为 -------------------------------------------------------

    def _get(self, key: str) -> Stored[T] | None:
        """按主键读取。

        Args:
            key: 主键。

        Returns:
            记录；不存在时为 ``None``。
        """
        row = self._rows.get(key)
        if row is None:
            return None
        return Stored(value=self._decode(row.payload), revision=row.revision)

    def _put(self, key: str, record: Stored[T], groups: tuple[str, ...]) -> Stored[T]:
        """写入（新建或整体替换）。

        Args:
            key: 主键。
            record: 待写入的记录。
            groups: 归属的分组。

        Returns:
            写入后的记录。

        Raises:
            ConflictError: 版本冲突。
        """
        current = self._rows.get(key)
        ensure_writable(record.revision, None if current is None else current.revision)
        revision = 1 if current is None else current.revision + 1
        payload = self._encode(record.value)
        self._rows[key] = _Row(revision=revision, payload=payload)
        for group in groups:
            self._index.setdefault(group, set()).add(key)
        return Stored(value=self._decode(payload), revision=revision)

    def _list_group(self, group: str) -> tuple[Stored[T], ...]:
        """列出某个分组里的记录。

        Args:
            group: 分组键。

        Returns:
            记录元组，按主键升序。
        """
        keys = sorted(self._index.get(group, set()))
        records = [self._get(key) for key in keys]
        return tuple(record for record in records if record is not None)


class InMemoryGoalRepository(_InMemoryRepository[LearningGoal]):
    """学习目标的内存仓储。"""

    def _key(self, value: LearningGoal) -> str:
        """主键是目标 id。"""
        return str(value.id)

    def _encode(self, value: LearningGoal) -> dict[str, Any]:
        """编码成目标负载。"""
        return codecs.goal_to_dict(value)

    def _decode(self, payload: dict[str, Any]) -> LearningGoal:
        """解码成目标。"""
        return codecs.goal_from_dict(payload)

    def _group_keys(self, value: LearningGoal) -> tuple[str, ...]:
        """按学习者分组。"""
        return (str(value.learner_id),)

    async def load(self, goal_id: GoalId) -> Stored[LearningGoal] | None:
        """按 id 读取目标。

        Args:
            goal_id: 目标标识。

        Returns:
            记录；不存在时为 ``None``。
        """
        return self._get(str(goal_id))

    async def save(self, record: Stored[LearningGoal]) -> Stored[LearningGoal]:
        """写入目标。

        Args:
            record: 待写入的记录。

        Returns:
            写入后的记录。

        Raises:
            ConflictError: 版本冲突。
        """
        return self._put(self._key(record.value), record, self._group_keys(record.value))

    async def list_for_learner(self, learner_id: LearnerId) -> tuple[Stored[LearningGoal], ...]:
        """列出某个学习者的全部目标。

        Args:
            learner_id: 学习者标识。

        Returns:
            记录元组，按目标 id 升序。
        """
        return self._list_group(str(learner_id))


class InMemoryProgressRepository(_InMemoryRepository[LearningProgress]):
    """学习进度的内存仓储。"""

    def _key(self, value: LearningProgress) -> str:
        """主键是（学习者, 课程）这一对（ADR-0018）。"""
        return f"{value.learner_id}:{value.course_id}"

    def _encode(self, value: LearningProgress) -> dict[str, Any]:
        """编码成进度负载。"""
        return codecs.progress_to_dict(value)

    def _decode(self, payload: dict[str, Any]) -> LearningProgress:
        """解码成进度。"""
        return codecs.progress_from_dict(payload)

    async def load(
        self,
        learner_id: LearnerId,
        course_id: CourseId,
    ) -> Stored[LearningProgress] | None:
        """读取某学习者在某门课上的进度。

        Args:
            learner_id: 学习者标识。
            course_id: 课程标识。

        Returns:
            记录；不存在时为 ``None``。
        """
        return self._get(f"{learner_id}:{course_id}")

    async def save(self, record: Stored[LearningProgress]) -> Stored[LearningProgress]:
        """写入进度。

        Args:
            record: 待写入的记录。

        Returns:
            写入后的记录。

        Raises:
            ConflictError: 版本冲突。
        """
        return self._put(self._key(record.value), record, ())


class InMemoryReviewRepository(_InMemoryRepository[ReviewHistory]):
    """复习历史的内存仓储。"""

    def _key(self, value: ReviewHistory) -> str:
        """主键是（学习者, 课程）这一对（ADR-0018）。"""
        return f"{value.learner_id}:{value.course_id}"

    def _encode(self, value: ReviewHistory) -> dict[str, Any]:
        """编码成复习历史负载。"""
        return codecs.review_history_to_dict(value)

    def _decode(self, payload: dict[str, Any]) -> ReviewHistory:
        """解码成复习历史。"""
        return codecs.review_history_from_dict(payload)

    async def load(
        self,
        learner_id: LearnerId,
        course_id: CourseId,
    ) -> Stored[ReviewHistory] | None:
        """读取某学习者在某门课上的复习历史。

        Args:
            learner_id: 学习者标识。
            course_id: 课程标识。

        Returns:
            记录；不存在时为 ``None``。
        """
        return self._get(f"{learner_id}:{course_id}")

    async def save(self, record: Stored[ReviewHistory]) -> Stored[ReviewHistory]:
        """写入复习历史。

        Args:
            record: 待写入的记录。

        Returns:
            写入后的记录。

        Raises:
            ConflictError: 版本冲突。
        """
        return self._put(self._key(record.value), record, ())


class InMemoryDiagnosisRepository(_InMemoryRepository[Diagnosis]):
    """诊断的内存仓储。"""

    def _key(self, value: Diagnosis) -> str:
        """主键是诊断 id。"""
        return str(value.id)

    def _encode(self, value: Diagnosis) -> dict[str, Any]:
        """编码成诊断负载。"""
        return codecs.diagnosis_to_dict(value)

    def _decode(self, payload: dict[str, Any]) -> Diagnosis:
        """解码成诊断。"""
        return codecs.diagnosis_from_dict(payload)

    def _group_keys(self, value: Diagnosis) -> tuple[str, ...]:
        """按目标分组。"""
        return (str(value.goal_id),)

    async def load(self, diagnosis_id: DiagnosisId) -> Stored[Diagnosis] | None:
        """按 id 读取诊断。

        Args:
            diagnosis_id: 诊断标识。

        Returns:
            记录；不存在时为 ``None``。
        """
        return self._get(str(diagnosis_id))

    async def save(self, record: Stored[Diagnosis]) -> Stored[Diagnosis]:
        """写入诊断。

        Args:
            record: 待写入的记录。

        Returns:
            写入后的记录。

        Raises:
            ConflictError: 版本冲突。
        """
        return self._put(self._key(record.value), record, self._group_keys(record.value))

    async def list_for_goal(self, goal_id: GoalId) -> tuple[Stored[Diagnosis], ...]:
        """列出某个目标的全部诊断。

        Args:
            goal_id: 目标标识。

        Returns:
            记录元组，按诊断 id 升序。
        """
        return self._list_group(str(goal_id))


class InMemoryPlanVersionRepository(_InMemoryRepository[PlanVersion]):
    """计划版本的内存仓储。"""

    def _key(self, value: PlanVersion) -> str:
        """主键是（计划线, 版本号）。"""
        return f"{value.plan_id}:{value.number}"

    def _encode(self, value: PlanVersion) -> dict[str, Any]:
        """编码成版本负载。"""
        return codecs.plan_version_to_dict(value)

    def _decode(self, payload: dict[str, Any]) -> PlanVersion:
        """解码成版本。"""
        return codecs.plan_version_from_dict(payload)

    def _group_keys(self, value: PlanVersion) -> tuple[str, ...]:
        """按计划线与目标分组。"""
        return (str(value.plan_id), f"goal:{value.plan.goal_id}")

    async def load(self, plan_id: str, number: int) -> Stored[PlanVersion] | None:
        """按计划线与版本号读取。

        Args:
            plan_id: 计划线标识。
            number: 版本号。

        Returns:
            记录；不存在时为 ``None``。
        """
        return self._get(f"{plan_id}:{number}")

    async def save(self, record: Stored[PlanVersion]) -> Stored[PlanVersion]:
        """写入一个新版本。

        Args:
            record: 待写入的记录。

        Returns:
            写入后的记录。

        Raises:
            ConflictError: 同版本号已存在。
        """
        return self._put(self._key(record.value), record, self._group_keys(record.value))

    async def list_for_plan(self, plan_id: str) -> tuple[Stored[PlanVersion], ...]:
        """列出某条计划线的全部版本。

        Args:
            plan_id: 计划线标识。

        Returns:
            记录元组，按版本号升序。
        """
        records = self._list_group(str(plan_id))
        return tuple(sorted(records, key=lambda record: record.value.number))

    async def list_for_goal(self, goal_id: GoalId) -> tuple[Stored[PlanVersion], ...]:
        """列出某个目标的全部计划版本。

        Args:
            goal_id: 目标标识。

        Returns:
            记录元组，按（计划线, 版本号）升序。
        """
        records = self._list_group(f"goal:{goal_id}")
        return tuple(
            sorted(records, key=lambda record: (record.value.plan_id, record.value.number))
        )


class InMemoryLearnerRepository(_InMemoryRepository[Learner]):
    """学习者的内存仓储。

    **它补上的是一条早就该有的路** ✓✓：``learners`` 表与编解码都在 ✓✓，
    **唯独没有端口与实现** ✗✗——学习者因此无处可存 ✗✗ ✓✓。
    """

    def _key(self, value: Learner) -> str:
        """主键是学习者 id。"""
        return str(value.id)

    def _encode(self, value: Learner) -> dict[str, Any]:
        """编码成学习者负载。"""
        return codecs.learner_to_dict(value)

    def _decode(self, payload: dict[str, Any]) -> Learner:
        """解码成学习者。"""
        return codecs.learner_from_dict(payload)

    async def load(self, learner_id: LearnerId) -> Stored[Learner] | None:
        """按 id 读取学习者。

        Args:
            learner_id: 学习者标识。

        Returns:
            记录；不存在时为 ``None``。
        """
        return self._get(str(learner_id))

    async def save(self, record: Stored[Learner]) -> Stored[Learner]:
        """写入学习者。

        Args:
            record: 待写入的记录。

        Returns:
            写入后的记录。

        Raises:
            ConflictError: 版本冲突。
        """
        return self._put(self._key(record.value), record, ())


class InMemoryCourseRepository(_InMemoryRepository[Course]):
    """课程的内存仓储。"""

    def _key(self, value: Course) -> str:
        """主键是课程 id。"""
        return str(value.id)

    def _encode(self, value: Course) -> dict[str, Any]:
        """编码成课程负载。"""
        return codecs.course_to_dict(value)

    def _decode(self, payload: dict[str, Any]) -> Course:
        """解码成课程。"""
        return codecs.course_from_dict(payload)

    async def load(self, course_id: CourseId) -> Stored[Course] | None:
        """按 id 读取课程。

        Args:
            course_id: 课程标识。

        Returns:
            记录；不存在时为 ``None``。
        """
        return self._get(str(course_id))

    async def save(self, record: Stored[Course]) -> Stored[Course]:
        """写入课程。

        Args:
            record: 待写入的记录。

        Returns:
            写入后的记录。

        Raises:
            ConflictError: 版本冲突。
        """
        return self._put(self._key(record.value), record, ())


class InMemoryDiagnosticExerciseRepository(_InMemoryRepository[DiagnosticExercise]):
    """诊断题的内存仓储。"""

    def _key(self, value: DiagnosticExercise) -> str:
        """主键是题目标识。"""
        return value.id

    def _encode(self, value: DiagnosticExercise) -> dict[str, Any]:
        """编码成题目负载。"""
        return codecs.diagnostic_exercise_to_dict(value)

    def _decode(self, payload: dict[str, Any]) -> DiagnosticExercise:
        """解码成题目。"""
        return codecs.diagnostic_exercise_from_dict(payload)

    def _group_keys(self, value: DiagnosticExercise) -> tuple[str, ...]:
        """按知识点分组；映射缺失的题目不参与索引。"""
        if value.point_id is None:
            return ()
        return (str(value.point_id),)

    async def load(self, exercise_id: str) -> Stored[DiagnosticExercise] | None:
        """按 id 读取题目。

        Args:
            exercise_id: 题目标识。

        Returns:
            记录；不存在时为 ``None``。
        """
        return self._get(exercise_id)

    async def save(self, record: Stored[DiagnosticExercise]) -> Stored[DiagnosticExercise]:
        """写入题目。

        Args:
            record: 待写入的记录。

        Returns:
            写入后的记录。

        Raises:
            ConflictError: 同标识的题目已存在。
        """
        return self._put(self._key(record.value), record, self._group_keys(record.value))

    async def list_for_point(
        self,
        point_id: KnowledgePointId,
    ) -> tuple[Stored[DiagnosticExercise], ...]:
        """列出某个知识点的全部题目。

        Args:
            point_id: 知识点标识。

        Returns:
            记录元组，按题目标识升序。
        """
        return self._list_group(str(point_id))


class InMemoryAssessmentRepository(_InMemoryRepository[AssessmentRecord]):
    """评估记录的内存仓储。"""

    def _key(self, value: AssessmentRecord) -> str:
        """主键是评估记录标识。"""
        return value.id

    def _encode(self, value: AssessmentRecord) -> dict[str, Any]:
        """编码成评估记录负载。"""
        return codecs.assessment_to_dict(value)

    def _decode(self, payload: dict[str, Any]) -> AssessmentRecord:
        """解码成评估记录。"""
        return codecs.assessment_from_dict(payload)

    def _group_keys(self, value: AssessmentRecord) -> tuple[str, ...]:
        """按「学习者 + 课程」分组。

        Args:
            value: 评估记录。

        Returns:
            分组键元组。
        """
        return (f"learner_course:{value.evaluation.learner_id}:{value.evaluation.course_id}",)

    async def load(self, assessment_id: str) -> Stored[AssessmentRecord] | None:
        """按 id 读取评估记录。

        Args:
            assessment_id: 评估记录标识。

        Returns:
            记录；不存在时为 ``None``。
        """
        return self._get(assessment_id)

    async def save(self, record: Stored[AssessmentRecord]) -> Stored[AssessmentRecord]:
        """写入评估记录。

        Args:
            record: 待写入的记录。

        Returns:
            写入后的记录。

        Raises:
            ConflictError: 版本冲突。
        """
        return self._put(self._key(record.value), record, self._group_keys(record.value))

    async def list_for_learner_course(
        self,
        learner_id: LearnerId,
        course_id: CourseId,
    ) -> tuple[Stored[AssessmentRecord], ...]:
        """列出某个学习者在某门课上的全部评估记录。

        Args:
            learner_id: 学习者标识。
            course_id: 课程标识。

        Returns:
            记录元组，按评估记录标识升序。
        """
        return self._list_group(f"learner_course:{learner_id}:{course_id}")


class InMemoryEvidenceRepository(_InMemoryRepository[AssessmentEvidence]):
    """学习证据的内存仓储。"""

    def _key(self, value: AssessmentEvidence) -> str:
        """主键是证据标识。"""
        return value.id

    def _encode(self, value: AssessmentEvidence) -> dict[str, Any]:
        """编码成证据负载。"""
        return codecs.evidence_to_dict(value)

    def _decode(self, payload: dict[str, Any]) -> AssessmentEvidence:
        """解码成证据。"""
        return codecs.evidence_from_dict(payload)

    def _group_keys(self, value: AssessmentEvidence) -> tuple[str, ...]:
        """按「学习者 + 课程」与「学习者 + 知识点」分组。

        Args:
            value: 证据。

        Returns:
            分组键元组。
        """
        return (
            f"learner_course:{value.learner_id}:{value.course_id}",
            f"learner_course_point:{value.learner_id}:{value.course_id}:{value.point_id}",
        )

    async def load(self, evidence_id: str) -> Stored[AssessmentEvidence] | None:
        """按 id 读取证据。

        Args:
            evidence_id: 证据标识。

        Returns:
            记录；不存在时为 ``None``。
        """
        return self._get(evidence_id)

    async def save(self, record: Stored[AssessmentEvidence]) -> Stored[AssessmentEvidence]:
        """写入证据。

        Args:
            record: 待写入的记录。

        Returns:
            写入后的记录。

        Raises:
            ConflictError: 版本冲突。
        """
        return self._put(self._key(record.value), record, self._group_keys(record.value))

    async def list_for_learner_course(
        self,
        learner_id: LearnerId,
        course_id: CourseId,
    ) -> tuple[Stored[AssessmentEvidence], ...]:
        """列出某个学习者在某门课上的全部证据。

        Args:
            learner_id: 学习者标识。
            course_id: 课程标识。

        Returns:
            记录元组，按证据标识升序。
        """
        return self._list_group(f"learner_course:{learner_id}:{course_id}")

    async def list_for_point(
        self,
        learner_id: LearnerId,
        course_id: CourseId,
        point_id: KnowledgePointId,
    ) -> tuple[Stored[AssessmentEvidence], ...]:
        """列出某个学习者在某个知识点上的全部证据。

        Args:
            learner_id: 学习者标识。
            course_id: 课程标识。
            point_id: 知识点标识。

        Returns:
            记录元组，按证据标识升序。
        """
        return self._list_group(f"learner_course_point:{learner_id}:{course_id}:{point_id}")


class InMemoryRubricRepository(_InMemoryRepository[Rubric]):
    """评分标准的内存仓储。"""

    def _key(self, value: Rubric) -> str:
        """主键是评分标准标识。"""
        return value.id

    def _encode(self, value: Rubric) -> dict[str, Any]:
        """编码成评分标准负载。"""
        return codecs.rubric_to_dict(value)

    def _decode(self, payload: dict[str, Any]) -> Rubric:
        """解码成评分标准。"""
        return codecs.rubric_from_dict(payload)

    def _group_keys(self, value: Rubric) -> tuple[str, ...]:
        """按题目分组。

        Args:
            value: 评分标准。

        Returns:
            分组键元组。
        """
        return (f"exercise:{value.exercise_id}",)

    async def load(self, rubric_id: str) -> Stored[Rubric] | None:
        """按 id 读取评分标准。

        Args:
            rubric_id: 评分标准标识。

        Returns:
            记录；不存在时为 ``None``。
        """
        return self._get(rubric_id)

    async def save(self, record: Stored[Rubric]) -> Stored[Rubric]:
        """写入评分标准。

        Args:
            record: 待写入的记录。

        Returns:
            写入后的记录。

        Raises:
            ConflictError: 版本冲突。
        """
        return self._put(self._key(record.value), record, self._group_keys(record.value))

    async def list_for_exercise(self, exercise_id: str) -> tuple[Stored[Rubric], ...]:
        """列出某道题的评分标准。

        Args:
            exercise_id: 题目标识。

        Returns:
            记录元组，按评分标准标识升序。
        """
        return self._list_group(f"exercise:{exercise_id}")


class InMemorySubmissionRepository(_InMemoryRepository[Submission]):
    """提交的内存仓储。"""

    def _key(self, value: Submission) -> str:
        """主键是提交标识。"""
        return value.id

    def _encode(self, value: Submission) -> dict[str, Any]:
        """编码成提交负载。"""
        return codecs.submission_to_dict(value)

    def _decode(self, payload: dict[str, Any]) -> Submission:
        """解码成提交。"""
        return codecs.submission_from_dict(payload)

    def _group_keys(self, value: Submission) -> tuple[str, ...]:
        """按学习者与「学习者 + 题目」分组。

        **分组键带前缀** ✓——学习者标识与题目标识可能撞车 ✓✓，不加前缀就会把两类
        记录混进同一个索引 ✓✓。

        Args:
            value: 提交。

        Returns:
            分组键元组。
        """
        return (
            f"learner:{value.learner_id}",
            f"learner_exercise:{value.learner_id}:{value.exercise_id}",
        )

    async def load(self, submission_id: str) -> Stored[Submission] | None:
        """按 id 读取提交。

        Args:
            submission_id: 提交标识。

        Returns:
            记录；不存在时为 ``None``。
        """
        return self._get(submission_id)

    async def save(self, record: Stored[Submission]) -> Stored[Submission]:
        """写入提交。

        Args:
            record: 待写入的记录。

        Returns:
            写入后的记录。

        Raises:
            ConflictError: 版本冲突。
        """
        return self._put(self._key(record.value), record, self._group_keys(record.value))

    async def list_for_learner(
        self,
        learner_id: LearnerId,
    ) -> tuple[Stored[Submission], ...]:
        """列出某个学习者的全部提交。

        Args:
            learner_id: 学习者标识。

        Returns:
            记录元组，按提交标识升序。
        """
        return self._list_group(f"learner:{learner_id}")

    async def list_for_learner_exercise(
        self,
        learner_id: LearnerId,
        exercise_id: str,
    ) -> tuple[Stored[Submission], ...]:
        """列出某个学习者对某道题的全部尝试。

        Args:
            learner_id: 学习者标识。
            exercise_id: 题目标识。

        Returns:
            记录元组，按提交标识升序。
        """
        return self._list_group(f"learner_exercise:{learner_id}:{exercise_id}")


class InMemoryExerciseRepository(_InMemoryRepository[Exercise]):
    """练习的内存仓储。"""

    def _key(self, value: Exercise) -> str:
        """主键是题目标识。"""
        return value.id

    def _encode(self, value: Exercise) -> dict[str, Any]:
        """编码成练习负载。"""
        return codecs.exercise_to_dict(value)

    def _decode(self, payload: dict[str, Any]) -> Exercise:
        """解码成练习。"""
        return codecs.exercise_from_dict(payload)

    def _group_keys(self, value: Exercise) -> tuple[str, ...]:
        """按课程与知识点分组。

        **分组键带前缀** ✓——课程标识与知识点标识可能撞车，不加前缀就会把两类
        记录混进同一个索引 ✓✓。
        """
        return (
            f"course:{value.course_id}",
            *(f"point:{point_id}" for point_id in value.point_ids),
        )

    async def load(self, exercise_id: str) -> Stored[Exercise] | None:
        """按 id 读取练习。

        Args:
            exercise_id: 题目标识。

        Returns:
            记录；不存在时为 ``None``。
        """
        return self._get(exercise_id)

    async def save(self, record: Stored[Exercise]) -> Stored[Exercise]:
        """写入练习。

        Args:
            record: 待写入的记录。

        Returns:
            写入后的记录。

        Raises:
            ConflictError: 同标识的练习已存在。
        """
        return self._put(self._key(record.value), record, self._group_keys(record.value))

    async def list_for_point(
        self,
        point_id: KnowledgePointId,
    ) -> tuple[Stored[Exercise], ...]:
        """列出考某个知识点的全部练习。

        Args:
            point_id: 知识点标识。

        Returns:
            记录元组，按题目标识升序。
        """
        return self._list_group(f"point:{point_id}")

    async def list_for_course(self, course_id: CourseId) -> tuple[Stored[Exercise], ...]:
        """列出某门课的全部练习。

        Args:
            course_id: 课程标识。

        Returns:
            记录元组，按题目标识升序。
        """
        return self._list_group(f"course:{course_id}")


class InMemoryLearningSessionRepository(_InMemoryRepository[LearningSession]):
    """学习会话的内存仓储。"""

    def _key(self, value: LearningSession) -> str:
        """主键是会话标识。"""
        return value.session_id

    def _encode(self, value: LearningSession) -> dict[str, Any]:
        """编码成会话负载。"""
        return codecs.learning_session_to_dict(value)

    def _decode(self, payload: dict[str, Any]) -> LearningSession:
        """解码成会话。"""
        return codecs.learning_session_from_dict(payload)

    def _group_keys(self, value: LearningSession) -> tuple[str, ...]:
        """按学习者分组。"""
        return (str(value.learner_id),)

    async def load(self, session_id: str) -> Stored[LearningSession] | None:
        """按 id 读取会话。

        Args:
            session_id: 会话标识。

        Returns:
            记录；不存在时为 ``None``。
        """
        return self._get(session_id)

    async def save(self, record: Stored[LearningSession]) -> Stored[LearningSession]:
        """写入会话。

        Args:
            record: 待写入的记录。

        Returns:
            写入后的记录。

        Raises:
            ConflictError: 版本冲突。
        """
        return self._put(self._key(record.value), record, self._group_keys(record.value))

    async def list_for_learner(
        self,
        learner_id: LearnerId,
    ) -> tuple[Stored[LearningSession], ...]:
        """列出某个学习者的全部会话，按最近更新排序。

        Args:
            learner_id: 学习者标识。

        Returns:
            记录元组。
        """
        records = self._list_group(str(learner_id))
        return tuple(sorted(records, key=lambda item: item.value.updated_at, reverse=True))


class InMemoryCourseDocumentRepository(_InMemoryRepository[CourseDocument]):
    """课程文档的内存仓储。"""

    def _key(self, value: CourseDocument) -> str:
        """主键是文档标识。"""
        return value.id

    def _encode(self, value: CourseDocument) -> dict[str, Any]:
        """编码成文档负载。"""
        return codecs.course_document_to_dict(value)

    def _decode(self, payload: dict[str, Any]) -> CourseDocument:
        """解码成文档。"""
        return codecs.course_document_from_dict(payload)

    def _group_keys(self, value: CourseDocument) -> tuple[str, ...]:
        """按课程分组。"""
        return (str(value.course_id),)

    async def load(self, document_id: str) -> Stored[CourseDocument] | None:
        """按 id 读取文档。

        Args:
            document_id: 文档标识。

        Returns:
            记录；不存在时为 ``None``。
        """
        return self._get(document_id)

    async def save(self, record: Stored[CourseDocument]) -> Stored[CourseDocument]:
        """写入文档。

        Args:
            record: 待写入的记录。

        Returns:
            写入后的记录。

        Raises:
            ConflictError: 版本冲突。
        """
        return self._put(self._key(record.value), record, self._group_keys(record.value))

    async def list_for_course(self, course_id: CourseId) -> tuple[Stored[CourseDocument], ...]:
        """列出某门课的全部文档。

        Args:
            course_id: 课程标识。

        Returns:
            记录元组，按文档标识升序。
        """
        return self._list_group(str(course_id))


class InMemoryTaskRepository(_InMemoryRepository[Task]):
    """异步任务的内存仓储。

    **任务是一份记录** ✓✓——**事件历史与任务存在一起** ✓✓，
    **状态是折叠出来的** ✓✓（ADR-0026 ✓✓）✓✓。
    """

    def _key(self, value: Task) -> str:
        """主键是任务 id。"""
        return str(value.id)

    def _encode(self, value: Task) -> dict[str, Any]:
        """编码成任务负载。"""
        return codecs.task_to_dict(value)

    def _decode(self, payload: dict[str, Any]) -> Task:
        """解码成任务。"""
        return codecs.task_from_dict(payload)

    async def load(self, task_id: TaskId) -> Stored[Task] | None:
        """按 id 读取任务。

        Args:
            task_id: 任务标识。

        Returns:
            记录；不存在时为 ``None``。
        """
        return self._get(str(task_id))

    async def save(self, record: Stored[Task]) -> Stored[Task]:
        """写入任务（新建或整体替换）。

        Args:
            record: 待写入的记录。

        Returns:
            写入后的记录。

        Raises:
            ConflictError: 版本冲突。
        """
        return self._put(str(record.value.id), record, ())


__all__ = [
    "InMemoryCourseDocumentRepository",
    "InMemoryCourseRepository",
    "InMemoryDiagnosisRepository",
    "InMemoryDiagnosticExerciseRepository",
    "InMemoryExerciseRepository",
    "InMemoryGoalRepository",
    "InMemoryPlanVersionRepository",
    "InMemoryProgressRepository",
    "InMemoryTaskRepository",
]
