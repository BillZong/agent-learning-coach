"""复习记录的用例测试（Day 68 · ADR-0072 · P4-8）。

**它证明三件事** ✓✓：

1. **复习记录能存下来** ✓✓--**历史没了，间隔就没了依据** ✓✓；
2. **「该复习哪些点」是从历史与进度算出来的** ✓✓--**不是拍脑袋的表** ✓✓；
3. **重试不造新事实** ✓✓--**同一个点、同一时刻的复习只记一条** ✓✓ ✓✓。

**离线跑** ✓✓--**用内存仓储** ✓✓--**SQL 那条路在 ``test_storage_contract.py`` 里**
✓✓ ✓✓。
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

import pytest

from agent_learning_coach.core.application.review import ReviewService
from agent_learning_coach.core.application.workflow import NotFoundError
from agent_learning_coach.core.learning.domain import CourseId, KnowledgePointId, LearnerId
from agent_learning_coach.core.learning.progress import LearningProgress
from agent_learning_coach.core.storage import (
    InMemoryProgressRepository,
    InMemoryReviewRepository,
    Stored,
)

LEARNER = LearnerId("learner-1")
COURSE = CourseId("course-1")
POINT = KnowledgePointId("k1")
SECONDS_PER_DAY = 86400


@dataclass
class _Harness:
    """一套复习服务与它的仓储 ✓✓--**仓储是公开的注入点** ✓✓ ✓✓。"""

    service: ReviewService
    """复习服务 ✓✓。"""

    progresses: InMemoryProgressRepository
    """进度仓储 ✓✓--**测试要自己往里写** ✓✓ ✓✓。"""


def _harness() -> _Harness:
    """造一套复习服务 ✓✓--**内存仓储** ✓✓ ✓✓。

    Returns:
        夹具 ✓✓。
    """
    progresses = InMemoryProgressRepository()
    reviews = InMemoryReviewRepository()
    return _Harness(
        service=ReviewService(progresses=progresses, reviews=reviews),
        progresses=progresses,
    )


def _learned_progress(at: float = 1000.0) -> LearningProgress:
    """造一份「已学会」的进度 ✓✓。

    Args:
        at: 学会的时刻 ✓✓。

    Returns:
        学习进度 ✓✓。
    """
    return (
        LearningProgress(learner_id=LEARNER, course_id=COURSE)
        .start(POINT, at=at, reason="开始学")
        .complete(POINT, at=at, reason="学会了")
    )


def _seed(harness: _Harness, progress: LearningProgress) -> None:
    """把进度写进去 ✓✓。

    Args:
        harness: 夹具 ✓✓。
        progress: 学习进度 ✓✓。
    """
    asyncio.run(harness.progresses.save(Stored(value=progress, revision=0)))


def test_recording_a_review_puts_it_in_the_history() -> None:
    """**记一次复习，历史里就有一条** ✓✓ ✓✓。"""
    harness = _harness()
    _seed(harness, _learned_progress())

    outcome = asyncio.run(
        harness.service.record(LEARNER, COURSE, POINT, at=2000.0, passed=True),
    )

    assert outcome.recorded is True
    assert len(outcome.history.records) == 1
    assert outcome.history.records[0].point_id == POINT
    assert outcome.history.records[0].passed is True


def test_recording_the_same_review_twice_makes_one_record() -> None:
    """**重试同一时刻的复习不会多出一条** ✓✓--**重试不该造出两条事实** ✓✓ ✓✓。"""
    harness = _harness()
    _seed(harness, _learned_progress())

    asyncio.run(harness.service.record(LEARNER, COURSE, POINT, at=2000.0, passed=True))
    second = asyncio.run(
        harness.service.record(LEARNER, COURSE, POINT, at=2000.0, passed=True),
    )

    assert second.recorded is False
    assert len(second.history.records) == 1


def test_a_review_of_an_unknown_point_is_refused() -> None:
    """**进度里没有的知识点没什么可复习** ✗✗--**拒绝** ✓✓ ✓✓。"""
    harness = _harness()
    _seed(harness, _learned_progress())

    with pytest.raises(NotFoundError):
        asyncio.run(
            harness.service.record(
                LEARNER,
                COURSE,
                KnowledgePointId("nope"),
                at=2000.0,
                passed=True,
            ),
        )


def test_a_learner_without_progress_has_nothing_due() -> None:
    """**没有进度就是「什么都没学会」** ✓✓--**没学会就没有可复习的** ✓✓--**这是答案，
    不是错误** ✓✓ ✓✓。

    **「问一句到期没有」不该变成「炸掉」** ✗✗--**自适应会问这个问题** ✓✓--**它问的
    时候学习者可能还没开始学** ✓✓ ✓✓。
    """
    harness = _harness()

    due = asyncio.run(harness.service.due(LEARNER, COURSE, now=1000.0))

    assert due == ()


def test_a_learned_point_becomes_due_after_the_interval() -> None:
    """**学会之后过了间隔就该复习** ✓✓--**间隔是算出来的** ✓✓ ✓✓。"""
    harness = _harness()
    learned_at = 1000.0
    _seed(harness, _learned_progress(at=learned_at))

    due = asyncio.run(
        harness.service.due(LEARNER, COURSE, now=learned_at + 2 * SECONDS_PER_DAY),
    )

    assert len(due) == 1
    assert due[0].point_id == POINT
    assert due[0].interval_days == 1
    assert "还没复习过" in due[0].reason


def test_a_point_that_is_not_due_yet_is_not_listed() -> None:
    """**还没到期就不该出现** ✓✓--**到期才算数** ✓✓ ✓✓。"""
    harness = _harness()
    learned_at = 1000.0
    _seed(harness, _learned_progress(at=learned_at))

    due = asyncio.run(harness.service.due(LEARNER, COURSE, now=learned_at))

    assert due == ()


def test_a_passed_review_pushes_the_next_review_further_out() -> None:
    """**连续记住了就拉长间隔** ✓✓--**历史决定间隔** ✓✓ ✓✓。

    **这是「历史必须存下来」的真正理由** ✓✓--**没有历史，间隔永远是那个占位值**
    ✗✗ ✓✓。
    """
    harness = _harness()
    learned_at = 1000.0
    _seed(harness, _learned_progress(at=learned_at))

    asyncio.run(harness.service.record(LEARNER, COURSE, POINT, at=2000.0, passed=True))

    # 第一次复习过了 --> 间隔变成 2 天 --> 到期时刻是 2000 + 2 天
    due = asyncio.run(
        harness.service.due(LEARNER, COURSE, now=2000.0 + 2 * SECONDS_PER_DAY),
    )

    assert len(due) == 1
    assert due[0].interval_days == 2


def test_a_failed_review_keeps_the_short_interval() -> None:
    """**忘了一次就退回起点** ✓✓--**间隔回到 1 天** ✓✓ ✓✓。"""
    harness = _harness()
    learned_at = 1000.0
    _seed(harness, _learned_progress(at=learned_at))

    asyncio.run(harness.service.record(LEARNER, COURSE, POINT, at=2000.0, passed=False))

    due = asyncio.run(
        harness.service.due(LEARNER, COURSE, now=2000.0 + SECONDS_PER_DAY),
    )

    assert len(due) == 1
    assert due[0].interval_days == 1


def test_a_point_that_went_back_to_learning_is_not_a_candidate() -> None:
    """**复习没通过就退回「学习中」** ✓✓--**它不再是复习候选** ✓✓ ✓✓。

    **候选是「当前已学会」的点** ✓✓--**没学会的复习不了** ✓✓ ✓✓。
    """
    harness = _harness()
    learned_at = 1000.0
    progress = _learned_progress(at=learned_at).review(
        POINT,
        at=2000.0,
        reason="复习没通过",
    )
    _seed(harness, progress)

    due = asyncio.run(
        harness.service.due(LEARNER, COURSE, now=2000.0 + 10 * SECONDS_PER_DAY),
    )

    assert due == ()
