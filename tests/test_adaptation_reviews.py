"""「该复习了」接进自适应的测试（Day 69 · ADR-0073）。

**它证明四件事** ✓✓：

1. **到期复习从复习来源问出来** ✓✓--**不是调用方塞进来的** ✗✗ ✓✓；
2. **问的是「目标的学习者在目标的那门课」** ✓✓--**问错人就是错的** ✗✗ ✓✓；
3. **有到期复习时，报告说得出来** ✓✓--**「计划没变」不等于「什么事实都没有」**
   ✗✗ ✓✓；
4. **不用人点头的调整也要落成版本** ✓✓--**「不需要确认」不等于「不需要做」** ✗✗
   ✓✓ ✓✓。

**离线跑** ✓✓--**用内存仓储与一个假的复习来源** ✓✓--**SQL 那条路在
``test_storage_contract.py`` 里** ✓✓ ✓✓。
"""

from __future__ import annotations

import asyncio
from collections.abc import Coroutine
from dataclasses import dataclass
from datetime import date
from typing import Any

from agent_learning_coach.core.application.adaptation import AdaptationService
from agent_learning_coach.core.application.adaptation_task import (
    ADAPTATION,
    AdaptationTaskHandler,
)
from agent_learning_coach.core.application.tasks import TaskService
from agent_learning_coach.core.learning import (
    CapabilityRequirement,
    Course,
    CourseId,
    DailyEffort,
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
    InMemoryTaskRepository,
    Stored,
)

AT = 1_700_000_000.0
"""固定时刻 ✓✓——**测试不读真实时钟** ✓✓。"""

POINT = KnowledgePointId("k1")


class _Reviews:
    """**一个假的到期复习来源** ✓✓--**公开注入点** ✓✓ ✓✓。

    **它记下被问了什么** ✓✓--**「问了谁」「什么时候问的」是要验的** ✓✓ ✓✓。
    """

    def __init__(self, points: tuple[KnowledgePointId, ...] = ()) -> None:
        """记下要回答哪些点 ✓✓。

        Args:
            points: 该说哪些点到期了 ✓✓。
        """
        self.points = points
        """该说哪些点到期了 ✓✓。"""

        self.asked: list[tuple[LearnerId, CourseId, float]] = []
        """**被问过的记录** ✓✓--**（学习者, 课程, 时刻）** ✓✓ ✓✓。"""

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
        self.asked.append((learner_id, course_id, now))
        return tuple(
            ReviewTask(
                point_id=point_id,
                due_at=now,
                interval_days=1,
                reason=f"{point_id} 该复习了",
            )
            for point_id in self.points
        )


@dataclass
class _Wiring:
    """**一套接好的装配** ✓✓。"""

    service: AdaptationService
    """自适应服务 ✓✓。"""

    reviews: _Reviews
    """复习来源 ✓✓。"""

    goal_id: GoalId
    """目标标识 ✓✓。"""

    plans: InMemoryPlanVersionRepository
    """计划版本仓储 ✓✓--**看它有没有多出一版** ✓✓ ✓✓。"""


def _structure() -> KnowledgeStructure:
    """**造一个知识结构** ✓✓。

    Returns:
        知识结构 ✓✓。
    """
    return KnowledgeStructure(
        points=(
            KnowledgePoint(id=KnowledgePointId("k1"), title="作用域", summary="变量可见的范围"),
            KnowledgePoint(id=KnowledgePointId("k2"), title="闭包", summary="记住定义时的作用域"),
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
    """**造一个学习目标** ✓✓。

    Returns:
        学习目标 ✓✓。
    """
    return LearningGoal(
        id=GoalId("goal-1"),
        learner_id=LearnerId("learner-1"),
        course_id=CourseId("course-1"),
        statement="掌握闭包",
        outcomes=("能解释闭包的作用域链",),
        requirements=(
            CapabilityRequirement(
                point_id=KnowledgePointId("k2"),
                outcome="能解释闭包的作用域链",
            ),
        ),
        time_window=TimeWindow(start=date(2026, 1, 1), end=date(2026, 3, 31)),
        daily_effort=DailyEffort(minutes_per_day=30),
    )


def _wiring(reviews: _Reviews, *, learned: bool = True) -> _Wiring:
    """**把一套东西接好** ✓✓--**目标、课程、进度与第一版计划** ✓✓ ✓✓。

    Args:
        reviews: 到期复习的来源 ✓✓。
        learned: **进度是不是「都学会了」** ✓✓--**都学会了就没有前置不足** ✓✓
            --**那才看得出「只有复习到期」时会发生什么** ✓✓ ✓✓。

    Returns:
        装配 ✓✓。
    """
    goals = InMemoryGoalRepository()
    courses = InMemoryCourseRepository()
    progresses = InMemoryProgressRepository()
    plans = InMemoryPlanVersionRepository()
    goal = _goal()
    course = Course(id=CourseId("course-1"), title="Python 基础", structure=_structure())
    progress = LearningProgress(learner_id=goal.learner_id, course_id=goal.course_id)
    if learned:
        progress = (
            progress.start(POINT, at=1000.0, reason="开始学")
            .complete(POINT, at=1000.0, reason="学会了")
            .start(KnowledgePointId("k2"), at=1000.0, reason="开始学")
            .complete(KnowledgePointId("k2"), at=1000.0, reason="学会了")
        )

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
        reviews=reviews,
    )
    return _Wiring(service=service, reviews=reviews, goal_id=goal.id, plans=plans)


# --- 到期复习从哪儿来 ---------------------------------------------------


def test_the_due_reviews_come_from_the_review_source() -> None:
    """**到期复习从复习来源问出来** ✓✓--**不是调用方塞进来的** ✗✗ ✓✓。

    **自适应服务不再接受「到期的复习」这个参数** ✓✓--**塞进来的就是编的** ✗✗
    ✓✓。
    """
    reviews = _Reviews(points=(POINT,))
    wiring = _wiring(reviews)

    outcome = asyncio.run(
        wiring.service.preview(wiring.goal_id, at=AT, reason="例行检查"),
    )

    review_triggers = [
        trigger for trigger in outcome.adaptation.triggers if trigger.kind == "review"
    ]
    assert len(reviews.asked) == 1
    assert len(review_triggers) == 1
    assert review_triggers[0].point_id == POINT


def test_the_review_source_is_asked_about_the_goal_learner_and_course() -> None:
    """**问的是「目标的学习者在目标的那门课」** ✓✓--**问错人就是错的** ✗✗ ✓✓。"""
    reviews = _Reviews()
    wiring = _wiring(reviews)

    asyncio.run(wiring.service.preview(wiring.goal_id, at=AT, reason="例行检查"))

    assert reviews.asked == [(LearnerId("learner-1"), CourseId("course-1"), AT)]


def test_the_review_source_is_asked_with_the_moment_given() -> None:
    """**「现在」由调用方给** ✓✓--**领域层与应用层都不读时钟** ✓✓（ADR-0053 ✓✓）
    ✓✓。
    """
    reviews = _Reviews()
    wiring = _wiring(reviews)

    asyncio.run(wiring.service.preview(wiring.goal_id, at=AT + 999, reason="例行检查"))

    assert reviews.asked[0][2] == AT + 999


# --- 报告 ---------------------------------------------------------------


def test_a_due_review_is_reported_even_when_the_plan_does_not_change() -> None:
    """**有到期复习时，报告说得出来** ✓✓。

    **「计划内容没变」不等于「什么事实都没有」** ✗✗--**有到期的复习就是一个事实**
    ✓✓--**它要报出来** ✓✓ ✓✓。

    **复习任务还没进计划** ✗✗--**那是 P4-2（结构性调整）** ✗✗--**今天只报，不排**
    ✓✓ ✓✓。
    """
    reviews = _Reviews(points=(POINT,))
    wiring = _wiring(reviews)

    outcome = asyncio.run(
        wiring.service.preview(wiring.goal_id, at=AT, reason="例行检查"),
    )

    assert outcome.adaptation.changed is False
    assert outcome.adaptation.triggers[0].kind == "review"
    assert "该复习了" in outcome.adaptation.reason
    assert outcome.written is False


def test_nothing_due_means_nothing_to_report() -> None:
    """**没有到期复习时，别编一个出来** ✗✗--**触发必须有事实** ✓✓ ✓✓。"""
    reviews = _Reviews()
    wiring = _wiring(reviews)

    outcome = asyncio.run(
        wiring.service.preview(wiring.goal_id, at=AT, reason="例行检查"),
    )

    assert outcome.adaptation.triggers == ()
    assert "无需调整" in outcome.adaptation.reason


# --- 任务流 -------------------------------------------------------------


class _InlineRunner:
    """**当场把排队的活跑完** ✓✓--**测试要确定性** ✓✓。

    **它走的是公开注入点** ✓✓（``TaskService.runner`` ✓✓），
    **不是 monkeypatch** ✓✓ ✓✓。
    """

    def __init__(self) -> None:
        """准备一个空队列 ✓✓。"""
        self.pending: list[Coroutine[Any, Any, None]] = []
        """排队中的活 ✓✓。"""

    def spawn(self, work: Coroutine[Any, Any, None]) -> None:
        """**把活排进队列** ✓✓--**不立刻跑** ✓✓。

        Args:
            work: 要跑的协程 ✓✓。
        """
        self.pending.append(work)

    async def drain(self) -> None:
        """**把排队的活都跑一遍** ✓✓--**包括跑的过程中新排的** ✓✓。

        Returns:
            无 ✓✓。
        """
        while self.pending:
            work = self.pending.pop(0)
            await work


def test_a_change_without_confirmation_still_writes_the_version() -> None:
    """**不用人点头的调整也要落成版本** ✓✓。

    **这是今天发现的洞** ✓✓--**原来的任务流在「不用确认」时直接说完成** ✗✗--
    **调整被悄悄丢掉了** ✗✗--**「不需要确认」不等于「不需要做」** ✗✗ ✓✓ ✓✓。
    """
    reviews = _Reviews()
    wiring = _wiring(reviews, learned=False)
    tasks = InMemoryTaskRepository()
    runner = _InlineRunner()
    service = TaskService(
        tasks=tasks,
        handlers={
            ADAPTATION: AdaptationTaskHandler(adaptation=wiring.service),
        },
        runner=runner,
        clock=lambda: AT,
    )

    async def run() -> Any:
        submitted = await service.submit(
            kind=ADAPTATION,
            subject=str(wiring.goal_id),
            payload={"reason": "例行检查", "at": AT},
        )
        await runner.drain()
        return submitted

    asyncio.run(run())

    versions = asyncio.run(wiring.plans.list_for_goal(wiring.goal_id))
    # **两版** ✓✓--**第一版是播下去的** ✓✓，**第二版是任务写出来的** ✓✓--
    # **原来的任务流只有第一版** ✗✗--**调整被悄悄丢掉了** ✗✗ ✓✓。
    assert len(versions) == 2
