"""复习记录：用例编排——**把「复习过」这件事记下来，再算出「该复习了」**。

**它补的是 P4-8** ✓✓（**复习记录没有持久化** ✗✗）✓✓。

**之前的状态** ✓✓--**领域层有 ``ReviewRecord`` ✓✓、有 ``due_reviews`` ✓✓，
但没人写它、也没人读它** ✗✗--**``AdaptationService`` 的「到期的复习」那个参数是
调用方塞进来的** ✗✗--**而生产代码里没有调用方** ✗✗ ✓✓。

**Day 69 把它接上了** ✓✓--**自适应自己去问「哪些点该复习了」** ✓✓--**塞进来的
就是编的** ✗✗ ✓✓。

**这个模块给出那两个缺口** ✓✓：

1. **记** ✓✓--``record`` ✓✓--**把一次复习写进历史** ✓✓；
2. **算** ✓✓--``due`` ✓✓--**从历史与进度算出该复习哪些点** ✓✓。

**为什么在应用层** ✓✓：

- **领域层回答「什么是真的」** ✓✓--**「这次复习算不算通过」是判定** ✓✓，
  **「什么时候复习」是纯函数** ✓✓；
- **应用层回答「现在做什么」** ✓✓--**读进度、读历史、落库** ✓✓--**领域层不碰
  I/O** ✓✓（ADR-0026 ✓✓）✓✓；
- **「现在」由调用方传入** ✓✓--**领域层与应用层都不读时钟** ✓✓（ADR-0053 ✓✓）✓✓。

**三条规则** ✓✓：

1. **只有「已学会」的点才是复习候选** ✓✓--**没学会的复习不了** ✓✓--**复习的是
   已经记住过的东西** ✓✓ ✓✓；
2. **复习记录是事实，间隔是算出来的** ✓✓--**间隔不落库** ✓✓（ADR-0015 ✓✓）✓✓；
3. **重试不造新事实** ✓✓--**同一个点、同一时刻的复习只记一条** ✓✓ ✓✓。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol, runtime_checkable

from agent_learning_coach.core.application.workflow import NotFoundError
from agent_learning_coach.core.learning.domain import CourseId, KnowledgePointId, LearnerId
from agent_learning_coach.core.learning.progress import LearningProgress
from agent_learning_coach.core.learning.review import (
    DEFAULT_REVIEW_INTERVAL_DAYS,
    DEFAULT_REVIEW_MULTIPLIER,
    ReviewHistory,
    ReviewRecord,
    ReviewTask,
    due_reviews,
)
from agent_learning_coach.core.storage import (
    ProgressRepository,
    ReviewRepository,
    Stored,
)


@runtime_checkable
class DueReviewSource(Protocol):
    """**到期复习的来源** ✓✓--**窄端口** ✓✓。

    **为什么是端口而不是直接依赖 ``ReviewService``** ✓✓--**要到期复习的不只自适
    应** ✓✓--**「今天该复习哪些点」是一个问题** ✓✓，**问它的不止一家** ✓✓
    （**自适应是一家** ✓✓，**看板是一家** ✓✓）✓✓--**端口让它们问同一个问题**
    ✓✓ ✓✓。

    **``ReviewService`` 满足这个协议** ✓✓--**它就是按这个形状写的** ✓✓ ✓✓。
    """

    async def due(
        self,
        learner_id: LearnerId,
        course_id: CourseId,
        *,
        now: float,
    ) -> tuple[ReviewTask, ...]:
        """**哪些点该复习了** ✓✓。

        Args:
            learner_id: 学习者标识 ✓✓。
            course_id: 课程标识 ✓✓。
            now: 当前时刻（epoch 秒） ✓✓--**由调用方传入** ✓✓--**领域层与应用层
                都不读时钟** ✓✓（ADR-0053 ✓✓）✓✓。

        Returns:
            到期的复习任务 ✓✓，**按到期时刻排** ✓✓ ✓✓。
        """
        ...


@dataclass(frozen=True)
class ReviewOutcome:
    """一次复习记录的产出——**值对象** ✓✓。"""

    history: ReviewHistory
    """记完之后的复习历史 ✓✓。"""

    recorded: bool
    """**这次是不是真的记了一条** ✓✓--**重试同一时刻的复习是 ``False``** ✓✓
    （**重试不该造出第二条事实** ✓✓）✓✓ ✓✓。"""

    revision: int
    """落库后的版本号 ✓✓。"""


class ReviewService:
    """复习记录的用例服务 ✓✓。"""

    def __init__(
        self,
        *,
        progresses: ProgressRepository,
        reviews: ReviewRepository,
    ) -> None:
        """初始化服务。

        Args:
            progresses: 进度仓储 ✓✓--**「哪些点已学会」从这儿来** ✓✓。
            reviews: 复习历史仓储 ✓✓。
        """
        self._progresses = progresses
        self._reviews = reviews

    async def record(
        self,
        learner_id: LearnerId,
        course_id: CourseId,
        point_id: KnowledgePointId,
        *,
        at: float,
        passed: bool,
    ) -> ReviewOutcome:
        """**记一次复习** ✓✓--**追加到历史里并落库** ✓✓ ✓✓。

        **「这次算不算通过」是调用方的判定** ✓✓--**本服务不判断学习者答对没答对**
        ✗✗--**它只记事实** ✓✓ ✓✓。

        Args:
            learner_id: 学习者标识 ✓✓。
            course_id: 课程标识 ✓✓。
            point_id: 复习的是哪个知识点 ✓✓。
            at: 复习时刻（epoch 秒） ✓✓。
            passed: 这次有没有记住 ✓✓。

        Returns:
            产出 ✓✓。

        Raises:
            NotFoundError: 这个学习者在这门课上还没有进度 ✓✓--**没学过的东西没有
                什么可复习** ✗✗ ✓✓。
        """
        progress = await self._load_progress(learner_id, course_id)
        if progress.point(point_id) is None:
            raise NotFoundError(f"进度里没有知识点 {point_id}，没什么可复习的")

        stored = await self._reviews.load(learner_id, course_id)
        history = (
            stored.value
            if stored is not None
            else ReviewHistory(
                learner_id=learner_id,
                course_id=course_id,
            )
        )
        updated = history.append(
            ReviewRecord(point_id=point_id, at=at, passed=passed),
        )
        revision = stored.revision if stored is not None else 0
        written = await self._reviews.save(
            Stored(value=updated, revision=revision),
        )
        return ReviewOutcome(
            history=written.value,
            recorded=len(written.value.records) > len(history.records),
            revision=written.revision,
        )

    async def due(
        self,
        learner_id: LearnerId,
        course_id: CourseId,
        *,
        now: float,
        initial_days: int = DEFAULT_REVIEW_INTERVAL_DAYS,
        multiplier: float = DEFAULT_REVIEW_MULTIPLIER,
    ) -> tuple[ReviewTask, ...]:
        """**算出该复习哪些点** ✓✓--**从进度与复习历史算出来** ✓✓ ✓✓。

        **候选是「当前已学会」的点** ✓✓--**复习没通过的点退回「学习中」** ✓✓，
        **它不再是候选** ✓✓ ✓✓。

        Args:
            learner_id: 学习者标识 ✓✓。
            course_id: 课程标识 ✓✓。
            now: 当前时刻（epoch 秒） ✓✓--**由调用方传入** ✓✓。
            initial_days: 初始复习间隔（天） ✓✓--**默认是那个没实证的占位值** ✓✓。
            multiplier: 间隔倍数 ✓✓--**默认是那个没实证的占位值** ✓✓。

        Returns:
            到期的复习任务 ✓✓，**按到期时刻排** ✓✓ ✓✓。
        """
        progress = await self._progresses.load(learner_id, course_id)
        if progress is None:
            # **没有进度就是「什么都没学会」** ✓✓--**没学会就没有可复习的** ✓✓--
            # **这是答案，不是错误** ✓✓--**抛错会让「问一句到期没有」变成「炸掉」
            # ** ✗✗ ✓✓。
            return ()
        stored = await self._reviews.load(learner_id, course_id)
        history = (
            stored.value
            if stored is not None
            else ReviewHistory(
                learner_id=learner_id,
                course_id=course_id,
            )
        )
        learned_at = {
            point.point_id: learned
            for point in progress.value.points
            if point.is_learned and (learned := point.learned_at) is not None
        }
        return due_reviews(
            learned_at=learned_at,
            history=history.by_point(),
            now=now,
            initial_days=initial_days,
            multiplier=multiplier,
        )

    async def _load_progress(
        self,
        learner_id: LearnerId,
        course_id: CourseId,
    ) -> LearningProgress:
        """读进度 ✓✓--**没有就是没有** ✗✗ ✓✓。

        Args:
            learner_id: 学习者标识 ✓✓。
            course_id: 课程标识 ✓✓。

        Returns:
            学习进度 ✓✓。

        Raises:
            NotFoundError: 进度不存在 ✓✓。
        """
        stored = await self._progresses.load(learner_id, course_id)
        if stored is None:
            raise NotFoundError(f"学习者 {learner_id} 在课程 {course_id} 上还没有进度")
        return stored.value


__all__ = [
    "DueReviewSource",
    "ReviewOutcome",
    "ReviewService",
]
