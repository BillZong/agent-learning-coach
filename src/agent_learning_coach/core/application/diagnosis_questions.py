"""诊断题生成——**把「模型能出题」接到「目标要诊断」上** ✓✓。

**为什么它现在才有** ✗✗：**核心层的生成器早就有了** ✓✓（``core.learning.generation``
的 ``ExerciseGenerator`` ✓✓，Topic 21 ✓✓）。**端点在
`POST /goals/{goal_id}/exercises/generate`** ✓✓（ADR-0079 ✓✓，Day 101 更正 ✓✓）。
**这一层补的就是那一块** ✓✓（与 Day 75 补练习生成入口是同一件事 ✓✓）✓✓。

**它做四件事** ✓✓：

1. **决定考哪些点** ✓✓——**目标要求的知识点** ✓✓（诊断是给目标服务的 ✓✓，
   不是给整门课服务的 ✗✗）；
2. **给每个点凑齐出题简述** ✓✓——**标题、摘要来自课程结构** ✓✓，
   **要验证的能力来自目标的能力要求** ✓✓；
3. **调生成器** ✓✓——**结构层与领域层的校验、带反馈重试都在生成器里**
   ✓✓（ADR-0021 ✓✓），**这一层不重复那些规则** ✗✗ ✓✓；
4. **落库** ✓✓——**标识由内容推导** ✓✓，**同内容不重复入库** ✓✓，
   **第二次拿到的是同一条** ✓✓ ✓✓。

**它不发明业务规则** ✓✓：**考哪个点是产品的选择** ✓✓（这里是目标的要求 ✓✓），
**题目合不合格是领域层的判断** ✓✓（生成器管 ✓✓），**判定是学习者的事**
✓✓（判定在诊断那边 ✓✓）✓✓。
"""

from __future__ import annotations

from dataclasses import dataclass, replace

from agent_learning_coach.core.application.registration import RegistrationService
from agent_learning_coach.core.application.workflow import NotFoundError
from agent_learning_coach.core.learning.diagnosis import (
    DiagnosticExercise,
    derive_diagnostic_exercise_id,
)
from agent_learning_coach.core.learning.domain import (
    CourseId,
    GoalId,
    KnowledgePointId,
)
from agent_learning_coach.core.learning.exercise import Difficulty
from agent_learning_coach.core.learning.generation import (
    ExerciseGenerator,
    ExerciseRequest,
)
from agent_learning_coach.core.storage.errors import ConflictError
from agent_learning_coach.core.storage.protocols import (
    DiagnosticExerciseRepository,
    Stored,
)


@dataclass(frozen=True)
class GeneratedDiagnosticQuestion:
    """**一道生成出来的诊断题** ✓✓。

    **「是新建的还是已有的」要说清楚** ✓✓——调用方要知道自己拿到的是哪一条
    ✓✓（与 ``GeneratedPractice`` 同一路子 ✓✓）✓✓。
    """

    exercise: DiagnosticExercise
    """生成的题目 ✓✓。"""

    created: bool
    """True 表示这次新建了记录；False 表示同内容的题此前已经在库里 ✓✓。"""


@dataclass
class DiagnosticQuestionService:
    """**诊断题的生成与落库** ✓✓。"""

    generator: ExerciseGenerator
    """生成器 ✓✓——**结构层与领域层的校验在它里面** ✓✓。"""

    registration: RegistrationService
    """登记服务 ✓✓——**目标与课程的事实从这儿取** ✓✓。"""

    exercises: DiagnosticExerciseRepository
    """诊断题仓储 ✓✓——**落库与去重靠它** ✓✓。"""

    async def generate_for_goal(
        self,
        goal_id: GoalId,
        *,
        point_ids: tuple[KnowledgePointId, ...] | None = None,
        difficulty: Difficulty = "intermediate",
    ) -> tuple[GeneratedDiagnosticQuestion, ...]:
        """**为这个目标生成诊断题** ✓✓。

        **考哪些点** ✓✓--**给了就按给的** ✓✓，**不给就按目标要求的全部**
        ✓✓--**诊断是给目标服务的** ✓✓ ✓✓。

        **同内容不重复入库** ✓✓--**标识由内容推导** ✓✓--**第二次拿到的是同
        一条** ✓✓--**重复生成是覆盖，不是追加** ✓✓ ✓✓。

        Args:
            goal_id: 目标标识 ✓✓。
            point_ids: 要考哪些点；不给则取目标要求的全部点 ✓✓。
            difficulty: 要求的难度 ✓✓。

        Returns:
            生成结果 ✓✓--**按点的顺序** ✓✓ ✓✓。

        Raises:
            NotFoundError: 目标不存在 ✓✓；**要的点不在目标要求里** ✗✗--**那不是
                这个目标要诊断的东西** ✗✗ ✓✓。
            ExerciseGenerationError: 模型没能产出合格的题目 ✓✓。
        """
        goal = await self.registration.get_goal(goal_id)
        course = await self.registration.get_course(goal.value.course_id)
        outcomes = {
            requirement.point_id: requirement.outcome for requirement in goal.value.requirements
        }
        targets = self._targets(goal_id, point_ids, outcomes)
        results: list[GeneratedDiagnosticQuestion] = []
        for point_id in targets:
            point = course.value.structure.point(point_id)
            generated = await self.generator.generate(
                ExerciseRequest(
                    point_id=point_id,
                    point_title=point.title,
                    point_summary=point.summary,
                    difficulty=difficulty,
                    target_outcome=outcomes[point_id],
                ),
            )
            results.append(await self._save(goal.value.course_id, generated))
        return tuple(results)

    def _targets(
        self,
        goal_id: GoalId,
        point_ids: tuple[KnowledgePointId, ...] | None,
        outcomes: dict[KnowledgePointId, str],
    ) -> tuple[KnowledgePointId, ...]:
        """**要考哪些点** ✓✓。

        Args:
            goal_id: 目标标识 ✓✓。
            point_ids: 调用方指定的点；不给则取目标要求的全部 ✓✓。
            outcomes: 目标的能力要求（点 → 支撑哪条结果） ✓✓。

        Returns:
            要考的点 ✓✓--**按声明顺序** ✓✓ ✓✓。

        Raises:
            NotFoundError: 指定的点不在目标要求里 ✓✓。
        """
        if point_ids is None:
            return tuple(outcomes)
        for point_id in point_ids:
            if point_id not in outcomes:
                raise NotFoundError(
                    f"知识点 {point_id} 不在目标 {goal_id} 的能力要求里，不是它要诊断的东西",
                )
        return tuple(point_ids)

    async def _save(
        self,
        course_id: CourseId,
        generated: DiagnosticExercise,
    ) -> GeneratedDiagnosticQuestion:
        """**落库** ✓✓--**标识由内容推导** ✓✓。

        **生成器给的标识是「一个点一道题」的旧形状** ✗✗--**存储按内容推导**
        ✓✓--**同一门课里同一道题就是同一道题** ✓✓（ADR-0021 ✓✓）✓✓。

        Args:
            course_id: 课程标识 ✓✓。
            generated: 生成出来的题目 ✓✓。

        Returns:
            落库结果 ✓✓--**是新建的还是已有的** ✓✓ ✓✓。
        """
        exercise = replace(
            generated,
            id=derive_diagnostic_exercise_id(
                course_id,
                generated.prompt,
                generated.point_id,
                generated.expected_answer,
            ),
        )
        try:
            record = await self.exercises.save(Stored(value=exercise, revision=0))
        except ConflictError:
            existing = await self.exercises.load(exercise.id)
            if existing is None:
                raise
            return GeneratedDiagnosticQuestion(exercise=existing.value, created=False)
        return GeneratedDiagnosticQuestion(exercise=record.value, created=True)


__all__ = [
    "DiagnosticQuestionService",
    "GeneratedDiagnosticQuestion",
]
