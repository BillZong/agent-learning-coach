"""登记与绑定：用例编排——**把学习者、课程、目标、诊断写进存储**。

**它补的是应用层的一块空缺** ✓✓：Phase 1 落的是「诊断 → 进度 → 计划」那条链 ✓✓，
**但「先有学习者与课程、再有目标」这条更前面的路没人管** ✗✗——**没有它，API 层
只能自己写仓储** ✗✗，**而那等于应用层被抄了两遍** ✗✗（ADR-0015 ✓✓）✓✓。

**它做的事很薄** ✓✓——**只是「造对象、查一致性、写进去」** ✓✓：

1. **造对象** ✓✓——**领域对象的构造期校验在这里生效** ✓✓（**聚合自己管自己的
   不变量** ✓✓）；
2. **查一致性** ✓✓——**目标引用的知识点得真的在那门课里** ✓✓（``consistency``
   里的领域服务**只报告、不决定** ✓✓，**「拒绝保存」是应用层的决定** ✓✓）；
3. **写进去** ✓✓——**一次写、带着版本号** ✓✓（**乐观锁的规则在存储层** ✓✓，
   **这里只负责把版本号带上** ✓✓）✓✓。

**目标状态迁移也在这里** ✓✓——**它不是「改字段」，是「走迁移表」** ✓✓
（ADR-0017 ✓✓），**领域层给六个方法，应用层只做「动作名 → 方法」的映射** ✓✓——
**迁移合不合法由领域层判** ✓✓ ✓✓。

**诊断的录入要把「证据」拼起来** ✓✓：**题目从题目仓储取** ✓✓——**题目是生成
一次就固定的东西** ✓✓（ADR-0021 ✓✓），**客户端提交的是「答了什么、判官怎么判」
** ✓✓，**不是题面本身** ✓✓。**映射缺失的作答仍然被保留** ✓✓——**它是事实**
✓✓（ADR-0023 ✓✓），**但它不能支撑任何判定** ✓✓——**领域层会拒绝** ✓✓ ✓✓。

**时间由调用方传入** ✓✓——**领域层不读时钟** ✓✓（ADR-0015 ✓✓），**应用层也
不替调用方决定** ✓✓，**「现在几点」是调用方（API 层）的事** ✓✓ ✓✓。
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Literal

from agent_learning_coach.core.application.workflow import NotFoundError
from agent_learning_coach.core.learning.consistency import check_goal_against_course
from agent_learning_coach.core.learning.diagnosis import (
    Diagnosis,
    DiagnosticEvidence,
    DiagnosticExercise,
    DiagnosticSubmission,
    DiagnosticVerdict,
    Grading,
    Verdict,
    derive_diagnostic_exercise_id,
)
from agent_learning_coach.core.learning.domain import (
    Course,
    CourseId,
    DiagnosisId,
    DomainError,
    GoalId,
    KnowledgePoint,
    KnowledgePointId,
    KnowledgeRelation,
    KnowledgeStructure,
    Learner,
    LearnerId,
)
from agent_learning_coach.core.learning.exercise import Difficulty
from agent_learning_coach.core.learning.goal import (
    CapabilityRequirement,
    DailyEffort,
    LearningGoal,
    TimeWindow,
)
from agent_learning_coach.core.storage import (
    CourseRepository,
    DiagnosisRepository,
    DiagnosticExerciseRepository,
    GoalRepository,
    LearnerRepository,
    Stored,
)

GoalAction = Literal["activate", "suspend", "resume", "achieve", "abandon", "expire"]
"""目标状态迁移的动作名 ✓✓——**与领域层的六个方法一一对应** ✓✓。"""


@dataclass(frozen=True)
class EvidenceInput:
    """一条诊断证据的**输入**——**值对象** ✓✓。

    **它只有「引用哪道题、答了什么、判官怎么判」** ✓✓——**题面不在这里** ✓✓：
    **题目是生成一次就固定的东西** ✓✓（ADR-0021 ✓✓），**客户端提交题面等于允许
    任意题进入系统** ✗✗ ✓✓。**题目由服务从题目仓储取** ✓✓ ✓✓。
    """

    exercise_id: str
    """题目标识 ✓✓。"""

    answer: str
    """学习者的作答 ✓✓——**事实** ✓✓。"""

    grading: Grading
    """判官的结论 ✓✓——**「判不了」是一等状态** ✓✓（ADR-0023 ✓✓）✓✓。"""


@dataclass(frozen=True)
class VerdictInput:
    """一条诊断判定的**输入**——**值对象** ✓✓。"""

    point_id: KnowledgePointId
    """被判定的知识点 ✓✓。"""

    verdict: Verdict
    """判定结果 ✓✓。"""

    reason: str
    """判定理由，必填 ✓✓——**「为什么这么判」要能回答** ✓✓。"""

    evidence: tuple[EvidenceInput, ...] = ()
    """支撑这条判定的依据 ✓✓。"""


class RegistrationService:
    """登记与绑定的用例服务 ✓✓。"""

    def __init__(
        self,
        *,
        learners: LearnerRepository,
        courses: CourseRepository,
        goals: GoalRepository,
        diagnoses: DiagnosisRepository,
        diagnostic_exercises: DiagnosticExerciseRepository,
    ) -> None:
        """初始化服务。

        Args:
            learners: 学习者仓储 ✓✓。
            courses: 课程仓储 ✓✓。
            goals: 目标仓储 ✓✓。
            diagnoses: 诊断仓储 ✓✓。
            diagnostic_exercises: 诊断题仓储 ✓✓——**证据里的题目从这儿取** ✓✓。
        """
        self._learners = learners
        self._courses = courses
        self._goals = goals
        self._diagnoses = diagnoses
        self._exercises = diagnostic_exercises

    async def register_learner(
        self,
        *,
        name: str,
        background: tuple[str, ...] = (),
        preferences: tuple[str, ...] = (),
        learner_id: LearnerId | None = None,
    ) -> Stored[Learner]:
        """登记一个学习者 ✓✓。

        Args:
            name: 显示名称 ✓✓。
            background: 学习背景 ✓✓。
            preferences: 学习偏好 ✓✓。
            learner_id: 学习者标识；不给则生成 ✓✓。

        Returns:
            落库后的学习者 ✓✓。

        Raises:
            DomainError: 名称或描述条目不合法 ✓✓。
        """
        learner = Learner(
            id=learner_id or LearnerId(f"learner-{uuid.uuid4().hex[:12]}"),
            name=name,
            background=background,
            preferences=preferences,
        )
        return await self._learners.save(Stored(value=learner, revision=0))

    async def get_learner(self, learner_id: LearnerId) -> Stored[Learner]:
        """读取一个学习者 ✓✓。

        Args:
            learner_id: 学习者标识 ✓✓。

        Returns:
            记录 ✓✓。

        Raises:
            NotFoundError: 学习者不存在 ✓✓。
        """
        record = await self._learners.load(learner_id)
        if record is None:
            raise NotFoundError(f"学习者 {learner_id} 不存在")
        return record

    async def register_course(
        self,
        *,
        title: str,
        points: tuple[KnowledgePoint, ...] = (),
        relations: tuple[KnowledgeRelation, ...] = (),
        course_id: CourseId | None = None,
    ) -> Stored[Course]:
        """登记一门课（含知识结构）✓✓。

        Args:
            title: 课程名称 ✓✓。
            points: 知识点 ✓✓。
            relations: 知识点之间的关系 ✓✓。
            course_id: 课程标识；不给则生成 ✓✓。

        Returns:
            落库后的课程 ✓✓。

        Raises:
            DomainError: 名称不合法，或知识结构不自洽 ✓✓（**成环、端点缺失**
                **都在这里被拒** ✓✓）✓✓。
        """
        course = Course(
            id=course_id or CourseId(f"course-{uuid.uuid4().hex[:12]}"),
            title=title,
            structure=KnowledgeStructure(points=points, relations=relations),
        )
        return await self._courses.save(Stored(value=course, revision=0))

    async def get_course(self, course_id: CourseId) -> Stored[Course]:
        """读取一门课 ✓✓。

        Args:
            course_id: 课程标识 ✓✓。

        Returns:
            记录 ✓✓。

        Raises:
            NotFoundError: 课程不存在 ✓✓。
        """
        record = await self._courses.load(course_id)
        if record is None:
            raise NotFoundError(f"课程 {course_id} 不存在")
        return record

    async def register_goal(
        self,
        *,
        learner_id: LearnerId,
        course_id: CourseId,
        statement: str,
        outcomes: tuple[str, ...],
        requirements: tuple[CapabilityRequirement, ...] = (),
        time_window: TimeWindow | None = None,
        daily_effort: DailyEffort | None = None,
        prerequisites: tuple[KnowledgePointId, ...] = (),
        goal_id: GoalId | None = None,
    ) -> Stored[LearningGoal]:
        """登记一个学习目标 ✓✓。

        **它会查跨聚合一致性** ✓✓——**目标引用的知识点必须真的在那门课里** ✓✓，
        **否则拒绝保存** ✓✓（**领域服务只报告，决定是应用层做的** ✓✓）✓✓。

        Args:
            learner_id: 学习者 ✓✓。
            course_id: 课程 ✓✓。
            statement: 目标陈述 ✓✓。
            outcomes: 可验证的学习结果 ✓✓。
            requirements: 能力要求 ✓✓。
            time_window: 时间范围 ✓✓。
            daily_effort: 每日投入 ✓✓。
            prerequisites: 前置条件 ✓✓。
            goal_id: 目标标识；不给则生成 ✓✓。

        Returns:
            落库后的目标 ✓✓。

        Raises:
            NotFoundError: 学习者或课程不存在 ✓✓。
            DomainError: 目标内容不合法，或引用的知识点不在课程里 ✓✓。
        """
        if await self._learners.load(learner_id) is None:
            raise NotFoundError(f"学习者 {learner_id} 不存在")
        course_record = await self._courses.load(course_id)
        if course_record is None:
            raise NotFoundError(f"课程 {course_id} 不存在")

        goal = LearningGoal(
            id=goal_id or GoalId(f"goal-{uuid.uuid4().hex[:12]}"),
            learner_id=learner_id,
            course_id=course_id,
            statement=statement,
            outcomes=outcomes,
            requirements=requirements,
            time_window=time_window,
            daily_effort=daily_effort,
            prerequisites=prerequisites,
        )
        issues = check_goal_against_course(goal, course_record.value)
        if issues:
            raise DomainError("目标与课程不一致：" + "；".join(issue.message for issue in issues))
        return await self._goals.save(Stored(value=goal, revision=0))

    async def list_goals(self, learner_id: LearnerId) -> tuple[Stored[LearningGoal], ...]:
        """**列出一个学习者的全部目标** ✓✓。

        **为什么需要它** ✓✓--**界面要列目标** ✓✓，**没有它就只能一个一个猜 id**
        ✗✗ ✓✓。

        Args:
            learner_id: 学习者标识 ✓✓。

        Returns:
            记录元组 ✓✓。
        """
        return await self._goals.list_for_learner(learner_id)

    async def create_exercise(
        self,
        goal_id: GoalId,
        *,
        prompt: str,
        point_id: KnowledgePointId | None = None,
        expected_answer: str = "",
        difficulty: Difficulty = "intermediate",
        rationale: str = "",
    ) -> Stored[DiagnosticExercise]:
        """**给目标加一道诊断题** ✓✓。

        **题目是登记进来的** ✓✓——**不是当场生成的** ✓✓：
        **生成属于「调模型」那一档** ✗✗，**而手写的题同样合法** ✓✓
        （**老师出的题** ✓✓）。**题目生成一次就固定** ✓✓（ADR-0021 ✓✓）✓✓。

        **考哪个知识点要在这门课里** ✓✓——**跨课程一致性当场生效** ✓✓
        （**与登记目标时同一把尺子** ✓✓）✓✓。

        Args:
            goal_id: 目标标识 ✓✓。
            prompt: 题面 ✓✓。
            point_id: 考哪个知识点 ✓✓——**可以不给** ✓✓（**映射缺失必须能被表达**
                ✓✓，ADR-0023 ✓✓）。
            expected_answer: 参考答案 ✓✓。
            difficulty: 难度 ✓✓。
            rationale: 出题理由 ✓✓。

        Returns:
            题目记录 ✓✓。

        Raises:
            NotFoundError: 目标或课程不存在 ✓✓。
            DomainError: 知识点不在这门课里 ✓✓。
        """
        goal = await self.get_goal(goal_id)
        course = await self.get_course(goal.value.course_id)
        known = {point.id for point in course.value.structure.points}
        if point_id is not None and point_id not in known:
            raise DomainError(f"知识点 {point_id} 不在课程 {goal.value.course_id} 里")
        exercise = DiagnosticExercise(
            id=derive_diagnostic_exercise_id(
                goal.value.course_id,
                prompt,
                point_id,
                expected_answer,
            ),
            prompt=prompt,
            point_id=point_id,
            expected_answer=expected_answer,
            difficulty=difficulty,
            rationale=rationale,
        )
        return await self._exercises.save(Stored(value=exercise, revision=0))

    async def list_diagnoses(self, goal_id: GoalId) -> tuple[Stored[Diagnosis], ...]:
        """**列出一个目标的全部诊断** ✓✓。

        **诊断是活动** ✓✓--**同一个目标可以诊断多次** ✓✓（初诊、复诊）✓✓，
        **所以要能列出来，而不是只留最新一份** ✗✗ ✓✓。

        Args:
            goal_id: 目标标识 ✓✓。

        Returns:
            记录元组 ✓✓。

        Raises:
            NotFoundError: 目标不存在 ✓✓——**空列表会让人以为「没诊断过」** ✗✗，
                **而真相是「目标都不存在」** ✗✗ ✓✓。
        """
        await self.get_goal(goal_id)
        return await self._diagnoses.list_for_goal(goal_id)

    async def list_exercises(self, goal_id: GoalId) -> tuple[Stored[DiagnosticExercise], ...]:
        """**列出一个目标的诊断题** ✓✓。

        **题目挂在知识点上** ✓✓--**所以要按目标要求的点去取** ✓✓，
        **再按点的主键升序排** ✓✓（**同一个点有多道题** ✓✓）✓✓。

        **题目是生成一次就固定的东西** ✓✓（ADR-0021 ✓✓）✓✓。

        Args:
            goal_id: 目标标识 ✓✓。

        Returns:
            记录元组 ✓✓。
        """
        goal = await self.get_goal(goal_id)
        exercises: list[Stored[DiagnosticExercise]] = []
        for requirement in goal.value.requirements:
            found = await self._exercises.list_for_point(requirement.point_id)
            exercises.extend(found)
        return tuple(sorted(exercises, key=lambda record: str(record.value.id)))

    async def get_goal(self, goal_id: GoalId) -> Stored[LearningGoal]:
        """读取一个目标 ✓✓。

        Args:
            goal_id: 目标标识 ✓✓。

        Returns:
            记录 ✓✓。

        Raises:
            NotFoundError: 目标不存在 ✓✓。
        """
        record = await self._goals.load(goal_id)
        if record is None:
            raise NotFoundError(f"目标 {goal_id} 不存在")
        return record

    async def bind_requirements(
        self,
        goal_id: GoalId,
        requirements: tuple[CapabilityRequirement, ...],
    ) -> Stored[LearningGoal]:
        """给草稿目标绑定能力要求 ✓✓。

        **只有草稿能绑** ✓✓——**已激活的目标改绑定是一次范围变更** ✓✓，
        **那是计划调整的事** ✓✓（ADR-0024 ✓✓），**不是目标建模** ✓✓ ✓✓。

        Args:
            goal_id: 目标标识 ✓✓。
            requirements: 要绑定的能力要求 ✓✓。

        Returns:
            落库后的目标 ✓✓。

        Raises:
            NotFoundError: 目标不存在 ✓✓。
            DomainError: 目标已不是草稿，或要求不合法 ✓✓。
        """
        record = await self.get_goal(goal_id)
        goal = record.value.bind_requirements(requirements)
        return await self._goals.save(Stored(value=goal, revision=record.revision))

    async def transition_goal(
        self,
        goal_id: GoalId,
        *,
        action: GoalAction,
        at: float,
        reason: str,
    ) -> Stored[LearningGoal]:
        """推进目标状态 ✓✓。

        **动作名只是入口** ✓✓——**合不合法由领域层的迁移表判** ✓✓：
        **动作与当前状态不匹配时，领域层拒绝** ✓✓ ✓✓。

        Args:
            goal_id: 目标标识 ✓✓。
            action: 迁移动作 ✓✓。
            at: 发生时刻（epoch 秒）✓✓——**由调用方传入** ✓✓。
            reason: 迁移理由 ✓✓。

        Returns:
            落库后的目标 ✓✓。

        Raises:
            NotFoundError: 目标不存在 ✓✓。
            DomainError: 迁移不合法 ✓✓。
        """
        record = await self.get_goal(goal_id)
        goal = record.value
        if action == "activate":
            goal = goal.activate(at=at, reason=reason)
        elif action == "suspend":
            goal = goal.suspend(at=at, reason=reason)
        elif action == "resume":
            goal = goal.resume(at=at, reason=reason)
        elif action == "achieve":
            goal = goal.achieve(at=at, reason=reason)
        elif action == "abandon":
            goal = goal.abandon(at=at, reason=reason)
        else:
            goal = goal.expire(at=at, reason=reason)
        return await self._goals.save(Stored(value=goal, revision=record.revision))

    async def record_diagnosis(
        self,
        *,
        goal_id: GoalId,
        at: float,
        verdicts: tuple[VerdictInput, ...],
        unmapped_evidence: tuple[EvidenceInput, ...] = (),
        diagnosis_id: DiagnosisId | None = None,
    ) -> Stored[Diagnosis]:
        """记录一次诊断 ✓✓。

        **题目从题目仓储取** ✓✓——**客户端只提交「答了什么、判官怎么判」** ✓✓，
        **不提交题面** ✓✓（**题面是生成一次就固定的东西** ✓✓，ADR-0021 ✓✓）✓✓。

        Args:
            goal_id: 诊断针对的目标 ✓✓。
            at: 诊断发生的时刻（epoch 秒）✓✓——**由调用方传入** ✓✓。
            verdicts: 判定与依据 ✓✓。
            unmapped_evidence: 不支撑任何判定的作答 ✓✓——**映射缺失的作答仍然是
                事实** ✓✓（ADR-0023 ✓✓），**但它进不了判定** ✓✓ ✓✓。
            diagnosis_id: 诊断标识；不给则生成 ✓✓。

        Returns:
            落库后的诊断 ✓✓。

        Raises:
            NotFoundError: 目标或某道题不存在 ✓✓。
            DomainError: 判定与依据不自洽 ✓✓。
        """
        goal_record = await self.get_goal(goal_id)

        all_evidence: list[DiagnosticEvidence] = []
        built_verdicts: list[DiagnosticVerdict] = []
        for item in verdicts:
            evidence = tuple([await self._build_evidence(entry) for entry in item.evidence])
            all_evidence.extend(evidence)
            built_verdicts.append(
                DiagnosticVerdict(
                    point_id=item.point_id,
                    verdict=item.verdict,
                    reason=item.reason,
                    evidence=evidence,
                ),
            )
        all_evidence.extend(
            [await self._build_evidence(entry) for entry in unmapped_evidence],
        )

        diagnosis = Diagnosis(
            id=diagnosis_id or DiagnosisId(f"diagnosis-{uuid.uuid4().hex[:12]}"),
            learner_id=goal_record.value.learner_id,
            goal_id=goal_id,
            at=at,
            verdicts=tuple(built_verdicts),
            evidence=tuple(all_evidence),
        )
        return await self._diagnoses.save(Stored(value=diagnosis, revision=0))

    async def get_diagnosis(self, diagnosis_id: DiagnosisId) -> Stored[Diagnosis]:
        """读取一次诊断 ✓✓。

        Args:
            diagnosis_id: 诊断标识 ✓✓。

        Returns:
            记录 ✓✓。

        Raises:
            NotFoundError: 诊断不存在 ✓✓。
        """
        record = await self._diagnoses.load(diagnosis_id)
        if record is None:
            raise NotFoundError(f"诊断 {diagnosis_id} 不存在")
        return record

    async def _build_evidence(self, entry: EvidenceInput) -> DiagnosticEvidence:
        """把一条证据输入变成领域证据 ✓✓——**题目从仓储取** ✓✓。

        Args:
            entry: 证据输入 ✓✓。

        Returns:
            领域证据 ✓✓。

        Raises:
            NotFoundError: 题目不存在 ✓✓。
        """
        exercise_record = await self._exercises.load(entry.exercise_id)
        if exercise_record is None:
            raise NotFoundError(f"诊断题 {entry.exercise_id} 不存在")
        exercise: DiagnosticExercise = exercise_record.value
        submission = DiagnosticSubmission(exercise_id=entry.exercise_id, answer=entry.answer)
        return DiagnosticEvidence(
            exercise=exercise,
            submission=submission,
            grading=entry.grading,
            point_id=exercise.point_id,
        )


__all__ = [
    "EvidenceInput",
    "GoalAction",
    "RegistrationService",
    "VerdictInput",
]
