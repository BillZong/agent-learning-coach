"""复习调度的测试（Day 52）。

覆盖：**间隔规则** ✓✓（连续记住就拉长 ✓✓、忘一次退回起点 ✓✓、没有记录用初始间隔
✓✓）、**到期判断** ✓✓（没到期不排 ✓✓、到期才排 ✓✓）、**复习任务** ✓✓（理由 ✓✓、排序
✓✓）、**复习单元** ✓✓（形状 ✓✓）、**复习没通过回退进度** ✓✓ ✓✓。
"""

from __future__ import annotations

import pytest

from agent_learning_coach.core.learning.domain import (
    DomainError,
    KnowledgePoint,
    KnowledgePointId,
    KnowledgeRelation,
    KnowledgeStructure,
)
from agent_learning_coach.core.learning.planning import review_units
from agent_learning_coach.core.learning.progress import LearningProgress, PointTransition
from agent_learning_coach.core.learning.review import (
    DEFAULT_REVIEW_INTERVAL_DAYS,
    ReviewRecord,
    ReviewTask,
    due_reviews,
    review_interval,
)

LEARNER = "l1"
CLOSURE = KnowledgePointId("k-closure")
SCOPE = KnowledgePointId("k-scope")
DAY = 86400.0


def _record(point_id: KnowledgePointId, at: float, passed: bool) -> ReviewRecord:
    """构造一条复习记录。

    Args:
        point_id: 知识点。
        at: 时刻。
        passed: 有没有记住。

    Returns:
        复习记录 ✓。
    """
    return ReviewRecord(point_id=point_id, at=at, passed=passed)


def _structure() -> KnowledgeStructure:
    """构造一个结构。

    Returns:
        知识结构 ✓。
    """
    return KnowledgeStructure(
        points=(
            KnowledgePoint(id=SCOPE, title="作用域"),
            KnowledgePoint(id=CLOSURE, title="闭包"),
        ),
        relations=(
            KnowledgeRelation(
                kind="requires",
                source=CLOSURE,
                target=SCOPE,
            ),
        ),
    )


# --- 间隔规则 --------------------------------------------------------------


def test_the_first_interval_is_the_initial_one() -> None:
    """**没有复习记录 → 初始间隔** ✓✓。"""
    assert review_interval(()) == DEFAULT_REVIEW_INTERVAL_DAYS


def test_each_consecutive_success_stretches_the_interval() -> None:
    """**连续记住就拉长间隔** ✓✓（SM-2 的形状 ✓✓）。"""
    history = (
        _record(CLOSURE, 100.0, True),
        _record(CLOSURE, 200.0, True),
        _record(CLOSURE, 300.0, True),
    )

    assert review_interval(history) == 8


def test_a_failure_resets_the_interval() -> None:
    """**忘一次就退回起点** ✓✓。"""
    history = (
        _record(CLOSURE, 100.0, True),
        _record(CLOSURE, 200.0, True),
        _record(CLOSURE, 300.0, False),
    )

    assert review_interval(history) == DEFAULT_REVIEW_INTERVAL_DAYS


def test_the_history_order_does_not_matter() -> None:
    """**历史顺序不影响结果** ✓✓——**内部会排** ✓✓。"""
    history = (_record(CLOSURE, 300.0, True), _record(CLOSURE, 100.0, True))

    assert review_interval(history) == 4


def test_the_interval_is_never_below_one_day() -> None:
    """**间隔至少一天** ✓✓。"""
    assert review_interval((), initial_days=1) >= 1
    with pytest.raises(DomainError):
        review_interval((), initial_days=0)


def test_the_multiplier_is_configurable() -> None:
    """**倍数由调用方给** ✓✓。"""
    history = (_record(CLOSURE, 100.0, True), _record(CLOSURE, 200.0, True))

    assert review_interval(history, multiplier=3.0) == 9


# --- 到期判断 --------------------------------------------------------------


def test_a_point_that_is_not_due_is_not_scheduled() -> None:
    """**没到期就不排** ✓✓。"""
    tasks = due_reviews(
        learned_at={CLOSURE: 1000.0},
        now=1000.0 + 0.5 * DAY,
    )

    assert tasks == ()


def test_the_due_moment_itself_counts_as_due() -> None:
    """**到期那一刻就算到期** ✓✓——**「该复习了」不用再等一秒** ✓✓ ✓✓。"""
    tasks = due_reviews(
        learned_at={CLOSURE: 1000.0},
        now=1000.0 + DAY,
    )

    assert len(tasks) == 1


def test_a_point_that_is_due_is_scheduled() -> None:
    """**到期就排** ✓✓。"""
    tasks = due_reviews(
        learned_at={CLOSURE: 1000.0},
        now=1000.0 + 2 * DAY,
    )

    assert len(tasks) == 1
    assert tasks[0].point_id == CLOSURE
    assert tasks[0].interval_days == DEFAULT_REVIEW_INTERVAL_DAYS


def test_the_due_date_counts_from_the_last_review() -> None:
    """**到期时刻从上次复习算起** ✓✓——**不是从学会算起** ✓✓。"""
    tasks = due_reviews(
        learned_at={CLOSURE: 0.0},
        history={CLOSURE: (_record(CLOSURE, 1000.0, True),)},
        now=1000.0 + 4 * DAY,
    )

    assert len(tasks) == 1
    assert tasks[0].due_at == pytest.approx(1000.0 + 2 * DAY)


def test_the_tasks_are_sorted_by_the_due_date() -> None:
    """**先到期���排前面** ✓✓。"""
    tasks = due_reviews(
        learned_at={CLOSURE: 0.0, SCOPE: 500.0},
        now=10 * DAY,
    )

    # **闭包先到期** ✓✓（学会得早 ✓✓，到期时刻也早 ✓✓）
    assert [task.point_id for task in tasks] == [CLOSURE, SCOPE]
    assert tasks[0].due_at < tasks[1].due_at


def test_only_learned_points_are_candidates() -> None:
    """**候选只有「已学会」的点** ✓✓——**没学会的复习不了** ✓✓。"""
    tasks = due_reviews(
        learned_at={},
        now=10 * DAY,
    )

    assert tasks == ()


# --- 复习任务 --------------------------------------------------------------


def test_the_task_says_why_it_is_due() -> None:
    """**「为什么现在该复习它」要能回答** ✓✓。"""
    tasks = due_reviews(
        learned_at={CLOSURE: 0.0},
        history={CLOSURE: (_record(CLOSURE, 2 * DAY, True),)},
        now=5 * DAY,
    )

    assert len(tasks) == 1
    assert "复习" in tasks[0].reason
    assert "记住了" in tasks[0].reason


def test_the_first_review_says_it_was_never_reviewed() -> None:
    """**第一次复习要说清「还没复习过」** ✓✓。"""
    tasks = due_reviews(
        learned_at={CLOSURE: 0.0},
        now=2 * DAY,
    )

    assert len(tasks) == 1
    assert "还没复习过" in tasks[0].reason


def test_a_task_rejects_a_non_positive_interval() -> None:
    """**间隔不是正整数要报错** ✓✓。"""
    with pytest.raises(DomainError):
        ReviewTask(point_id=CLOSURE, due_at=0.0, interval_days=0)


# --- 复习单元 --------------------------------------------------------------


def test_the_review_units_are_learning_units() -> None:
    """**复习任务变成学习单元** ✓✓——**计划那边排期就靠它** ✓✓。"""
    tasks = due_reviews(
        learned_at={CLOSURE: 0.0},
        now=2 * DAY,
    )

    units = review_units(tasks, _structure())

    assert len(units) == 1
    unit = units[0]
    assert unit.point_id == CLOSURE
    assert unit.title == "闭包"
    assert "复习" in unit.reason
    assert unit.estimated_minutes == 30
    assert unit.kind == "review"


def test_the_review_unit_waits_for_nothing() -> None:
    """**复习单元没有依赖** ✓✓--**它的前置早就学会了** ✓✓。

    **为什么** ✓✓：**复习的是已经记住过的东西** ✓✓--**前置已经在脑子里了** ✓✓--
    **等一个「复习 k1 之后才能复习 k2」是说不通的** ✗✗ ✗✗（Day 79 ✓✓）✓✓。
    """
    tasks = due_reviews(
        learned_at={CLOSURE: 0.0},
        now=2 * DAY,
    )

    units = review_units(tasks, _structure())

    assert units[0].depends_on == ()


def test_the_estimator_is_used() -> None:
    """**估时器由调用方给** ✓✓。"""
    from agent_learning_coach.core.learning import UniformEffort

    tasks = due_reviews(
        learned_at={CLOSURE: 0.0},
        now=2 * DAY,
    )

    units = review_units(tasks, _structure(), estimator=UniformEffort(minutes=10))

    assert units[0].estimated_minutes == 10


# --- 复习没通过回退进度 ----------------------------------------------------


def test_a_failed_review_sends_the_point_back_to_learning() -> None:
    """**复习没通过 → 回到「学习中」** ✓✓——**状态机里那条边** ✓✓ ✓✓。"""
    from agent_learning_coach.core.learning.domain import CourseId, LearnerId

    progress = LearningProgress(learner_id=LearnerId("l1"), course_id=CourseId("c1"))
    progress = progress.start(CLOSURE, at=0.0, reason="开始学")
    progress = progress.complete(CLOSURE, at=1.0, reason="学会了")

    updated = progress.review(CLOSURE, at=2.0, reason="复习没记住")

    point = updated.point(CLOSURE)
    assert point is not None
    assert point.state == "in_progress"
    assert point.transitions[-1].source_kind == "reviewed"


def test_the_review_source_is_readable_in_the_history() -> None:
    """**迁移历史要读得出「这是复习没通过」** ✓✓。"""
    transition = PointTransition(
        source="learned",
        target="in_progress",
        source_kind="reviewed",
        reason="复习没记住",
        at=2.0,
    )

    assert transition.source_kind == "reviewed"
