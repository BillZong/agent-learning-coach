"""把「计划自适应」跑成异步任务的测试（Day 58）。

覆盖 ✓✓：**要人确认时停下来** ✓✓、**不用确认时直接完成** ✓✓、
**点头之后落成版本** ✓✓、**提案变了要重新问** ✓✓、**没给理由就拒绝** ✓✓ ✓✓。

**为什么这些要单独测** ✓✓：**HTTP 契约测不到「提案漂移」** ✗✗——
**漂移要拿两个版本的提案比指纹** ✓✓，**那是处理器内部的事** ✓✓ ✓✓。
"""

from __future__ import annotations

import asyncio
from datetime import date

import pytest

from agent_learning_coach.core.application.adaptation import AdaptationService
from agent_learning_coach.core.application.adaptation_task import (
    ADAPTATION,
    AdaptationTaskHandler,
    proposal_fingerprint,
)
from agent_learning_coach.core.application.tasks import ConfirmationDrifted, TaskWaiting
from agent_learning_coach.core.learning import (
    CapabilityRequirement,
    Course,
    CourseId,
    DailyEffort,
    DomainError,
    GoalId,
    KnowledgePoint,
    KnowledgePointId,
    KnowledgeRelation,
    KnowledgeStructure,
    LearnerId,
    LearningGoal,
    LearningProgress,
    PlanId,
    PlanVersionId,
    ReviewTask,
    TimeWindow,
    start_plan,
)
from agent_learning_coach.core.storage import (
    InMemoryCourseRepository,
    InMemoryGoalRepository,
    InMemoryPlanVersionRepository,
    InMemoryProgressRepository,
    Stored,
)
from agent_learning_coach.core.tasks import Task, submit_task

AT = 1_700_000_000.0
"""固定时刻 ✓✓——**测试不读真实时钟** ✓✓。"""


def _structure() -> KnowledgeStructure:
    """构造一个结构 ✓✓。

    Returns:
        知识结构 ✓✓。
    """
    return KnowledgeStructure(
        points=(
            KnowledgePoint(id=KnowledgePointId("k1"), title="作用域"),
            KnowledgePoint(id=KnowledgePointId("k2"), title="闭包"),
        ),
        relations=(
            KnowledgeRelation(
                kind="requires",
                source=KnowledgePointId("k2"),
                target=KnowledgePointId("k1"),
            ),
        ),
    )


def _goal() -> LearningGoal:
    """构造一个目标 ✓✓。

    Returns:
        目标 ✓✓。
    """
    return LearningGoal(
        id=GoalId("g1"),
        learner_id=LearnerId("l1"),
        course_id=CourseId("c1"),
        statement="掌握作用域",
        outcomes=("能解释作用域",),
        requirements=(
            CapabilityRequirement(
                point_id=KnowledgePointId("k1"),
                outcome="能解释作用域",
            ),
        ),
        time_window=TimeWindow(
            start=date(2026, 1, 1),
            end=date(2026, 3, 31),
        ),
        daily_effort=DailyEffort(minutes_per_day=30),
    )


class _Reviews:
    """**一个假的到期复习来源** ✓✓--**公开注入点** ✓✓ ✓✓。

    **它按给定的点回答** ✓✓--**「哪些点该复习了」是测试要控制的输入** ✓✓
    ✓✓。
    """

    def __init__(self, points: tuple[KnowledgePointId, ...] = ()) -> None:
        """记下要回答哪些点 ✓✓。

        Args:
            points: 该说哪些点到期了 ✓✓。
        """
        self.points = points
        """该说哪些点到期了 ✓✓。"""

    async def due(
        self,
        learner_id: LearnerId,
        course_id: CourseId,
        *,
        now: float,
    ) -> tuple[ReviewTask, ...]:
        """**按给定的点回答** ✓✓。

        Args:
            learner_id: 学习者标识 ✓✓。
            course_id: 课程标识 ✓✓。
            now: 当前时刻 ✓✓。

        Returns:
            到期的复习任务 ✓✓。
        """
        return tuple(
            ReviewTask(
                point_id=point_id,
                due_at=now,
                interval_days=1,
                reason=f"{point_id} 该复习了",
            )
            for point_id in self.points
        )


def _service(
    reviews: _Reviews | None = None,
) -> tuple[AdaptationService, GoalId]:
    """**造一套带计划的自适应服务** ✓✓。

    Args:
        reviews: 到期复习的来源 ✓✓--**不给就是「没有复习到期」** ✓✓ ✓✓。

    Returns:
        服务与目标 id ✓✓。
    """
    goals = InMemoryGoalRepository()
    courses = InMemoryCourseRepository()
    progresses = InMemoryProgressRepository()
    plans = InMemoryPlanVersionRepository()
    goal = _goal()
    course = Course(id=CourseId("c1"), title="Python 基础", structure=_structure())

    progress = LearningProgress(learner_id=goal.learner_id, course_id=goal.course_id)

    async def seed() -> None:
        await goals.save(Stored(goal))
        await courses.save(Stored(course))
        await progresses.save(Stored(progress))
        await plans.save(
            Stored(
                start_plan(
                    goal,
                    _structure(),
                    progress,
                    plan_id=PlanId("plan-1"),
                    version_id=PlanVersionId("plan-1-v1"),
                    reason="首次规划",
                    at=AT,
                ),
            ),
        )

    asyncio.run(seed())
    service = AdaptationService(
        goals=goals,
        courses=courses,
        progresses=progresses,
        plans=plans,
        reviews=reviews if reviews is not None else _Reviews(),
    )
    return service, goal.id


def _task(goal_id: GoalId, **payload: object) -> Task:
    """**造一个自适应任务** ✓✓。

    Args:
        goal_id: 目标 id ✓✓。
        **payload: 处理器数据 ✓✓。

    Returns:
        任务 ✓✓。
    """
    return submit_task(
        ADAPTATION,
        str(goal_id),
        at=AT,
        nonce="n",
        payload={"reason": "补薄弱点", **payload},
    )


def test_a_change_needing_confirmation_makes_the_task_wait() -> None:
    """**动了承诺就要人点头** ✓✓——**任务停在「等人确认」** ✓✓ ✓✓。"""
    service, goal_id = _service()
    handler = AdaptationTaskHandler(adaptation=service)
    task = _task(goal_id, time_commitments_changed=True)

    preparation = asyncio.run(handler.prepare(task))

    assert isinstance(preparation, TaskWaiting)
    assert preparation.confirmation.kind == ADAPTATION
    assert preparation.confirmation.fingerprint
    assert preparation.confirmation.reason


def test_a_change_not_needing_confirmation_finishes_right_away() -> None:
    """**不用确认就直接完成** ✓✓——**不是所有调整都要人点头** ✓✓ ✓✓。"""
    service, goal_id = _service()
    handler = AdaptationTaskHandler(adaptation=service)
    task = _task(goal_id)

    preparation = asyncio.run(handler.prepare(task))

    assert not isinstance(preparation, TaskWaiting)


def test_approving_writes_the_new_plan_version() -> None:
    """**点头之后落成新版本** ✓✓——**产出物是计划版本** ✓✓ ✓✓。"""
    service, goal_id = _service()
    handler = AdaptationTaskHandler(adaptation=service)
    task = _task(goal_id, time_commitments_changed=True)
    preparation = asyncio.run(handler.prepare(task))
    assert isinstance(preparation, TaskWaiting)

    outcome = asyncio.run(handler.complete(task, preparation.confirmation))

    assert outcome.result is not None
    assert outcome.result.kind == "plan_version"


def test_a_changed_proposal_asks_again() -> None:
    """**提案变了要重新问** ✓✓——**不能拿旧的确认去批准新的提案** ✗✗ ✓✓。"""
    service, goal_id = _service()
    handler = AdaptationTaskHandler(adaptation=service)
    task = _task(goal_id, time_commitments_changed=True)
    preparation = asyncio.run(handler.prepare(task))
    assert isinstance(preparation, TaskWaiting)

    stale = preparation.confirmation
    drifted = type(stale)(
        id=stale.id,
        kind=stale.kind,
        summary=stale.summary,
        changes=stale.changes,
        reason=stale.reason,
        fingerprint="0000000000000000",
    )

    with pytest.raises(ConfirmationDrifted):
        asyncio.run(handler.complete(task, drifted))


def test_a_task_without_a_reason_is_rejected() -> None:
    """**调整计划要说理由** ✓✓——**没有理由就说不清为什么** ✗✗ ✓✓。"""
    service, goal_id = _service()
    handler = AdaptationTaskHandler(adaptation=service)
    task = submit_task(ADAPTATION, str(goal_id), at=AT, nonce="n")

    with pytest.raises(DomainError):
        asyncio.run(handler.prepare(task))


def test_the_fingerprint_changes_with_the_proposal() -> None:
    """**提案变了指纹就变** ✓✓——**确认的是具体的一版** ✓✓ ✓✓。"""
    service, goal_id = _service()
    handler = AdaptationTaskHandler(adaptation=service)
    task = _task(goal_id, time_commitments_changed=True)
    preparation = asyncio.run(handler.prepare(task))
    assert isinstance(preparation, TaskWaiting)

    from agent_learning_coach.core.learning.adaptation import Adaptation
    from agent_learning_coach.core.learning.planning import LearningPlan

    empty = Adaptation(plan=LearningPlan(goal_id=goal_id))
    other = Adaptation(plan=LearningPlan(goal_id=goal_id), reason="换个理由")

    assert proposal_fingerprint(empty) != proposal_fingerprint(other)
