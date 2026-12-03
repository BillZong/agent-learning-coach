"""薄弱点识别——**应用层**：把估计与知识结构凑齐，交给领域规则 ✓✓。

**这一层只做三件事** ✓✓：

1. **取估计** ✓✓——从 ``MasteryEstimateSource`` ✓✓（**接口是接缝** ✓✓，ADR-0038
   ✓✓）；
2. **取知识结构** ✓✓——前置关系从课程来 ✓✓（ADR-0016 ✓✓）；
3. **把结果讲清楚** ✓✓——**「为什么说他弱」要能回答** ✓✓ ✓✓。

**规则在领域层** ✓✓（``core.learning.weakness`` ✓✓）——**这一层没有判断** ✓✓。
"""

from __future__ import annotations

from dataclasses import dataclass

from agent_learning_coach.core.application.mastery import MasteryEstimateSource
from agent_learning_coach.core.learning.domain import (
    CourseId,
    KnowledgePointId,
    KnowledgeStructure,
    LearnerId,
)
from agent_learning_coach.core.learning.weakness import Weakness, detect_weaknesses
from agent_learning_coach.core.storage.protocols import CourseRepository


@dataclass
class WeaknessService:
    """薄弱点识别的用例服务 ✓✓。"""

    estimates: MasteryEstimateSource
    """掌握度估计的来源 ✓✓。"""

    courses: CourseRepository | None = None
    """课程仓储 ✓✓（可选 ✓✓）——**前置关系从知识结构来** ✓✓。

    **没有它就不知道谁是谁的前置** ✓✓——**那就没有根因之分** ✓✓，**只按紧急度排**
    ✓✓ ✓✓。
    """

    async def detect(
        self,
        *,
        learner_id: LearnerId,
        course_id: CourseId,
        points: tuple[KnowledgePointId, ...] | None = None,
    ) -> tuple[Weakness, ...]:
        """找出这个学习者的薄弱知识点 ✓✓。

        Args:
            learner_id: 学习者标识。
            course_id: 课程标识。
            points: 关心的知识点 ✓✓——**不给就是课程里的全部** ✓✓。

        Returns:
            薄弱点，按**根因优先 → 紧急度降序** ✓✓ 排好 ✓✓。
        """
        structure = await self._structure(course_id)
        target = points
        if target is None:
            target = () if structure is None else tuple(point.id for point in structure.points)
        if not target:
            return ()

        estimates = await self.estimates.estimates(
            learner_id=learner_id,
            course_id=course_id,
            points=target,
        )
        return detect_weaknesses(estimates, structure)

    async def explain(
        self,
        *,
        learner_id: LearnerId,
        course_id: CourseId,
        points: tuple[KnowledgePointId, ...] | None = None,
    ) -> str:
        """把薄弱点讲清楚 ✓✓。

        **带知识点标题** ✓✓——「k-closure」没人看得懂 ✓✓，「闭包」才行 ✓✓ ✓✓。

        Args:
            learner_id: 学习者标识。
            course_id: 课程标识。
            points: 关心的知识点 ✓✓。

        Returns:
            多行文本 ✓✓；没有薄弱点时返回空字符串 ✓✓。
        """
        weaknesses = await self.detect(
            learner_id=learner_id,
            course_id=course_id,
            points=points,
        )
        if not weaknesses:
            return ""

        structure = await self._structure(course_id)
        titles = {} if structure is None else {point.id: point.title for point in structure.points}
        lines = ["薄弱知识点："]
        for weakness in weaknesses:
            title = titles.get(weakness.point_id, str(weakness.point_id))
            lines.append(f"- {title}：{weakness.explain(titles)}")
        return "\n".join(lines)

    async def _structure(self, course_id: CourseId) -> KnowledgeStructure | None:
        """取课程的知识结构 ✓✓。

        Args:
            course_id: 课程标识。

        Returns:
            知识结构 ✓✓；没有课程时返回 ``None`` ✓✓。
        """
        if self.courses is None:
            return None
        record = await self.courses.load(course_id)
        if record is None:
            return None
        return record.value.structure


__all__ = [
    "WeaknessService",
]
