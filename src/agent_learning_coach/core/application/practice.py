"""练习的用例服务——生成、落库、按知识点取。

**应用层只做编排** ✓✓：生成怎么生成由 ``PracticeExerciseGenerator`` 管 ✓，
落库由仓储管 ✓，判定与评估不在这儿 ✓✓（那是 Day 39–43 ✓）。

**重复生成是覆盖，不是追加** ✓✓：题目标识由内容推导 ✓✓，因此同样的内容永远是
同一道题 ✓——生成一次之后重跑，得到的是同一条记录 ✓✓（Day 37 的 id 规则在这里
兑现 ✓✓）。
"""

from __future__ import annotations

from dataclasses import dataclass

from agent_learning_coach.core.learning.domain import KnowledgePointId, KnowledgeStructure
from agent_learning_coach.core.learning.exercise import Exercise
from agent_learning_coach.core.learning.exercise_generation import (
    ExercisePointBrief,
    PracticeExerciseGenerator,
    PracticeExerciseRequest,
)
from agent_learning_coach.core.storage.errors import ConflictError
from agent_learning_coach.core.storage.protocols import ExerciseRepository, Stored


@dataclass(frozen=True)
class GeneratedPractice:
    """一次生成的结果 ✓。

    **「是新建的还是已有的」要说清楚** ✓✓——调用方要知道自己拿到的是哪一条
    ✓✓。
    """

    exercise: Exercise
    """生成的练习 ✓。"""

    created: bool
    """True 表示这次新建了记录；False 表示同内容的练习此前已经在库里 ✓✓。"""


@dataclass
class PracticeService:
    """练习的用例服务 ✓。"""

    generator: PracticeExerciseGenerator
    """生成器 ✓。"""

    repository: ExerciseRepository
    """练习仓储 ✓。"""

    async def generate(self, request: PracticeExerciseRequest) -> GeneratedPractice:
        """生成一道练习并落库 ✓。

        **同内容不重复入库** ✓✓：标识由内容推导 ✓✓，重复生成命中已有记录就
        直接返回 ✓✓（重复生成是覆盖，不是追加 ✓✓）。

        Args:
            request: 出题请求。

        Returns:
            生成结果 ✓。
        """
        exercise = await self.generator.generate(request)
        try:
            await self.repository.save(Stored(value=exercise, revision=0))
        except ConflictError:
            existing = await self.repository.load(exercise.id)
            if existing is None:
                raise
            return GeneratedPractice(exercise=existing.value, created=False)
        return GeneratedPractice(exercise=exercise, created=True)

    async def list_for_point(
        self,
        point_id: KnowledgePointId,
    ) -> tuple[Stored[Exercise], ...]:
        """列出考某个知识点的练习 ✓。

        Args:
            point_id: 知识点标识。

        Returns:
            记录元组 ✓。
        """
        return await self.repository.list_for_point(point_id)


def briefs_for(
    structure: KnowledgeStructure,
    point_ids: tuple[KnowledgePointId, ...],
) -> tuple[ExercisePointBrief, ...]:
    """从知识结构取出出题简述 ✓。

    **权重默认均分** ✓✓——题目同等程度地考这几个点 ✓✓；调用方要别的分法可以
    自己构造简述 ✓✓。

    Args:
        structure: 知识结构。
        point_ids: 要考的知识点。

    Returns:
        出题简述 ✓。

    Raises:
        KeyError: 知识点不在课程里 ✓。
    """
    if not point_ids:
        return ()
    weight = 1.0 / len(point_ids)
    briefs: list[ExercisePointBrief] = []
    for point_id in point_ids:
        point = structure.point(point_id)
        briefs.append(
            ExercisePointBrief(
                point_id=point_id,
                title=point.title,
                summary=point.summary,
                weight=weight,
            ),
        )
    return tuple(briefs)


__all__ = [
    "GeneratedPractice",
    "PracticeService",
    "briefs_for",
]
