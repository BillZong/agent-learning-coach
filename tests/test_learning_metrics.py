"""学习效果指标的口径测试（Day 63）。

**这些数是台账欠着的四条的答案** ✓✓：**估时没有实证** ✓✓（P4-4 / P1-F ✓✓）、
**优先级没有验证过** ✓✓（P4-5 ✓✓）、**隐藏前置没人查** ✓✓（P4-7 ✓✓）、
**决策质量没有判据** ✓✓（M-1 ✓✓）。

**口径要先定** ✓✓--**口径不定，收集了数据也没法用** ✗✗ ✓✓。

**测的是「数得对不对」** ✓✓--**不是「学得好不好」** ✗✗--**那个要真实学习者**
✗✗ ✓✓。
"""

from __future__ import annotations

from agent_learning_coach.core.learning.domain import (
    CourseId,
    GoalId,
    KnowledgePointId,
    LearnerId,
)
from agent_learning_coach.core.learning.metrics import (
    estimation_error,
    plan_completion,
    revision_outcome,
)
from agent_learning_coach.core.learning.planning import LearningPlan, LearningUnit
from agent_learning_coach.core.learning.progress import LearningProgress
from agent_learning_coach.core.learning.session import LearningSession
from agent_learning_coach.core.learning.versions import (
    PlanBasis,
    PlanDelta,
    PlanId,
    PlanVersion,
    PlanVersionId,
)

LEARNER = LearnerId("learner-1")
COURSE = CourseId("course-1")
GOAL = GoalId("goal-1")
K1 = KnowledgePointId("k1")
K2 = KnowledgePointId("k2")
K3 = KnowledgePointId("k3")


def _units() -> tuple[LearningUnit, ...]:
    """**一条三点的依赖链** ✓✓--**k3 依赖 k2，k2 依赖 k1** ✓✓ ✓✓。"""
    return (
        LearningUnit(point_id=K1, title="作用域", reason="目标要求掌握它"),
        LearningUnit(
            point_id=K2,
            title="闭包",
            reason="目标是闭包",
            depends_on=(K1,),
            day=1,
        ),
        LearningUnit(
            point_id=K3,
            title="装饰器",
            reason="它是闭包的前置",
            depends_on=(K2,),
            day=2,
        ),
    )


def _plan(units: tuple[LearningUnit, ...] | None = None) -> LearningPlan:
    """**造一份计划** ✓✓。"""
    return LearningPlan(goal_id=GOAL, units=units or _units())


def _progress(learned: tuple[KnowledgePointId, ...] = ()) -> LearningProgress:
    """**造一份进度** ✓✓--**学会了哪些点** ✓✓ ✓✓。"""
    progress = LearningProgress(learner_id=LEARNER, course_id=COURSE)
    for point_id in learned:
        progress = progress.assess(point_id, at=1_000.0, reason="诊断判定已掌握")
    return progress


def _version(
    number: int,
    plan: LearningPlan,
    *,
    delta: PlanDelta | None = None,
    at: float = 1_000.0,
) -> PlanVersion:
    """**造一个计划版本** ✓✓。"""
    return PlanVersion(
        id=PlanVersionId(f"v{number}"),
        plan_id=PlanId("p1"),
        number=number,
        plan=plan,
        basis=PlanBasis(goal_id=GOAL, learner_id=LEARNER, course_id=COURSE),
        reason=f"第 {number} 版",
        at=at,
        delta=delta,
    )


# --- 计划完成率 -----------------------------------------------------------


def test_completion_counts_the_learned_units() -> None:
    """**学会一个算一个** ✓✓--**状态是事实** ✓✓ ✓✓。"""
    completion = plan_completion(_plan(), _progress((K1,)))

    assert completion.total == 3
    assert completion.completed == 1
    assert completion.completion_rate == 1 / 3


def test_a_blocked_unit_is_one_whose_prerequisite_is_not_learned() -> None:
    """**前置没学会就动不了** ✓✓--**这是「阻塞」** ✓✓ ✓✓。"""
    completion = plan_completion(_plan(), _progress())

    # **k1 没有前置** ✓✓，**k2 卡在 k1** ✓✓，**k3 卡在 k2** ✓✓。
    assert completion.blocked == 2
    assert completion.blocked_rate == 2 / 3


def test_learned_prerequisites_unblock() -> None:
    """**前置学会了就不阻塞了** ✓✓ ✓✓。"""
    completion = plan_completion(_plan(), _progress((K1,)))

    # **k2 的前置 k1 学会了** ✓✓ → **不阻塞** ✓✓；**k3 的前置 k2 没学会** ✓✓ → 阻塞 ✓✓。
    assert completion.blocked == 1


def test_an_empty_plan_is_not_a_hundred_percent() -> None:
    """**没有计划不是「100% 完成」** ✗✗--**那是撒谎** ✗✗ ✓✓。"""
    completion = plan_completion(LearningPlan(goal_id=GOAL), _progress())

    assert completion.total == 0
    assert completion.completion_rate == 0.0
    assert completion.blocked_rate == 0.0


# --- 重规划回退 -----------------------------------------------------------


def test_removing_a_learned_point_is_not_a_regression() -> None:
    """**学会一个点，范围就缩小** ✓✓--**那是正常收缩，不是回退** ✓✓ ✓✓。

    **移的是末尾那个** ✓✓--**移掉中间的点会留下悬空的依赖** ✗✗（**领域层直接拒绝**
    ✗✗）✓✓ ✓✓。
    """
    plan = _plan()
    narrow = _plan(tuple(unit for unit in _units() if unit.point_id != K3))
    versions = (_version(1, plan), _version(2, narrow, delta=PlanDelta(removed=(K3,))))

    outcome = revision_outcome(versions, _progress((K3,)))

    assert outcome.removed == 1
    assert outcome.regressions == 0
    assert outcome.dropped_unlearned == 0


def test_removing_an_unlearned_point_is_content_loss() -> None:
    """**移除了还没学会的点就是丢了内容** ✗✗--**那才是回退** ✓✓ ✓✓。"""
    plan = _plan()
    narrow = _plan(tuple(unit for unit in _units() if unit.point_id != K3))
    versions = (_version(1, plan), _version(2, narrow, delta=PlanDelta(removed=(K3,))))

    outcome = revision_outcome(versions, _progress((K1,)))

    assert outcome.dropped_unlearned == 1


def test_a_broken_dependency_is_a_regression() -> None:
    """**某个点排到了它的前置前面就是排期坏了** ✗✗--**这是 Day 56 修掉的那个问题**
    ✓✓ ✓✓。"""
    broken = _plan(
        (
            LearningUnit(
                point_id=K2,
                title="闭包",
                reason="目标是闭包",
                depends_on=(K1,),
            ),
            LearningUnit(point_id=K1, title="作用域", reason="目标要求掌握它"),
        ),
    )

    outcome = revision_outcome((_version(1, broken),))

    assert outcome.regressions == 1


def test_without_progress_the_content_loss_is_unknown() -> None:
    """**没有进度就算不出「丢了没学会的内容」** ✗✗--**别猜** ✗✗ ✓✓。"""
    plan = _plan()
    narrow = _plan(tuple(unit for unit in _units() if unit.point_id != K3))
    versions = (_version(1, plan), _version(2, narrow, delta=PlanDelta(removed=(K3,))))

    outcome = revision_outcome(versions)

    assert outcome.removed == 1
    assert outcome.dropped_unlearned == 0


# --- 估时误差 -------------------------------------------------------------


def _session(minutes: float, at: float = 1_000.0) -> LearningSession:
    """**造一场会话** ✓✓--**时长就是「实际花了多久」** ✓✓ ✓✓。"""
    return LearningSession(
        session_id=f"s{at}",
        learner_id=LEARNER,
        course_id=COURSE,
        focus_point_id=str(K1),
        created_at=at,
        updated_at=at + minutes * 60,
    )


def test_the_estimation_error_compares_estimate_with_actual() -> None:
    """**估的与实际的差多少** ✓✓ ✓✓。"""
    error = estimation_error(_plan(), (_session(25),))

    # **三个单元各估 30 分钟** ✓✓--**默认 30** ✓✓（**未校准的约定** ✗✗）✓✓。
    assert error.estimated_minutes == 90
    assert error.actual_minutes == 25
    assert error.error_ratio == (25 - 90) / 90


def test_a_zero_estimate_has_no_ratio() -> None:
    """**估 0 分钟算不出误差** ✗✗--**别编一个** ✗✗ ✓✓。"""
    empty = LearningPlan(goal_id=GOAL)

    error = estimation_error(empty, (_session(10),))

    assert error.estimated_minutes == 0
    assert error.error_ratio == 0.0


def test_sessions_without_duration_count_as_nothing() -> None:
    """**没花时间的会话不算时间** ✓✓--**别把 0 当成负数** ✗✗ ✓✓。"""
    error = estimation_error(_plan(), (_session(0),))

    assert error.actual_minutes == 0.0
