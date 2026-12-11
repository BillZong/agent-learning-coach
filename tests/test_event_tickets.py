"""**事件流票据的单元测试** ✓✓（Day 91 · ADR-0095）。

**为什么单独测这个** ✓✓：**票据的三条性质在 HTTP 层很难测全** ✗✗——
**过期要等 60 秒** ✗✗、**清理要等到下次签发** ✗✗——**给票据夹一个假时钟就能
把它们钉住** ✓✓ ✓✓。
"""

from __future__ import annotations

import pytest

from agent_learning_coach.api.tickets import TicketStore
from agent_learning_coach.core.application.authentication import UnauthorizedError
from agent_learning_coach.core.learning.domain import LearnerId

_LEARNER = LearnerId("learner-1")


def _store(now: list[float], *, ttl_seconds: float = 60.0) -> TicketStore:
    """**用假时钟造一个票据夹** ✓✓——**不读真实时间** ✓✓。

    Args:
        now: 一个可变的「现在」✓✓——**测试自己推它** ✓✓。
        ttl_seconds: 票据活多久 ✓✓。

    Returns:
        票据夹 ✓✓。
    """
    return TicketStore(ttl_seconds=ttl_seconds, clock=lambda: now[0])


def test_a_ticket_can_be_redeemed_once() -> None:
    """**票只能用一次** ✓✓--**第二次是 401** ✓✓（ADR-0095 ✓✓）。"""
    now = [1000.0]
    store = _store(now)
    grant = store.issue(task_id="task-1", learner_id=_LEARNER)

    assert store.redeem(ticket=grant.ticket, task_id="task-1") == _LEARNER
    with pytest.raises(UnauthorizedError):
        store.redeem(ticket=grant.ticket, task_id="task-1")


def test_a_ticket_expires() -> None:
    """**过期的票换不了** ✓✓--**过期是它自己的时间，不是别的东西** ✓✓。"""
    now = [1000.0]
    store = _store(now, ttl_seconds=10.0)
    grant = store.issue(task_id="task-1", learner_id=_LEARNER)

    now[0] += 11.0

    with pytest.raises(UnauthorizedError):
        store.redeem(ticket=grant.ticket, task_id="task-1")


def test_a_ticket_only_opens_its_own_task() -> None:
    """**票是给哪条任务的，就只能开哪条任务** ✓✓ ✓✓。"""
    now = [1000.0]
    store = _store(now)
    grant = store.issue(task_id="task-1", learner_id=_LEARNER)

    with pytest.raises(UnauthorizedError):
        store.redeem(ticket=grant.ticket, task_id="task-2")
    # **换错任务也算用过了** ✓✓--**一张票只有一次机会** ✓✓。
    with pytest.raises(UnauthorizedError):
        store.redeem(ticket=grant.ticket, task_id="task-1")


def test_an_unknown_ticket_is_refused() -> None:
    """**编一张票换不了流** ✓✓--**三种错同一个答案** ✓✓（不建枚举口 ✓✓）。"""
    store = _store([1000.0])

    with pytest.raises(UnauthorizedError):
        store.redeem(ticket="not-a-ticket", task_id="task-1")


def test_a_ticket_carries_no_identity() -> None:
    """**票面不带任何信息** ✓✓——**它就是一张随机串** ✓✓ ✓✓。"""
    store = _store([1000.0])
    grant = store.issue(task_id="task-1", learner_id=_LEARNER)

    assert "learner-1" not in grant.ticket
    assert "task-1" not in grant.ticket
    assert len(grant.ticket) >= 32
