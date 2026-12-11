"""**事件流的无状态签名票** ✓✓（Day 92 · ADR-0096）。

**为什么测它** ✓✓：**无状态的核心承诺是「多 worker 互认」** ✗✗--**那要在两个
进程之间验** ✓✓--**两个签名器用同一把密钥** ✓✓ ✓✓。

**还要钉住代价** ✓✓：**无状态就防不住重放** ✗✗--**同一张票在过期前能再用**
✗✗--**这是用户换来的** ✓✓，**测试要把它写死** ✓✓ ✓✓。
"""

from __future__ import annotations

import time

import pytest
from fastapi.testclient import TestClient

from agent_learning_coach.api.app import API_PREFIX, _memory_repositories, create_app_with
from agent_learning_coach.api.dependencies import Repositories
from agent_learning_coach.api.tickets import TicketSigner
from agent_learning_coach.core.application.authentication import UnauthorizedError
from agent_learning_coach.core.learning.domain import LearnerId
from support import authenticate

_SECRET = b"a-shared-ticket-secret-32-bytes!!"
_LEARNER = LearnerId("learner-1")


def _signer(
    secret: bytes = _SECRET,
    now: list[float] | None = None,
    previous_secret: bytes | None = None,
    previous_expires_at: float | None = None,
) -> TicketSigner:
    """**造一个签名器** ✓✓。

    Args:
        secret: 共享密钥 ✓✓。
        now: 可变的「现在」 ✓✓--**不给就用真时钟** ✓✓。
        previous_secret: **正在退役的旧密钥** ✓✓--**轮换时给** ✓✓ ✓✓。
        previous_expires_at: **旧密钥的死期（绝对时刻）** ✓✓--**不给就没有旧密钥**
            ✓✓ ✓✓。

    Returns:
        签名器 ✓✓。
    """
    clock = (lambda: now[0]) if now is not None else None
    if clock is None:
        return TicketSigner(
            secret=secret,
            previous_secret=previous_secret,
            previous_expires_at=previous_expires_at,
        )
    return TicketSigner(
        secret=secret,
        previous_secret=previous_secret,
        previous_expires_at=previous_expires_at,
        clock=clock,
    )


def test_two_signers_with_the_same_secret_accept_each_other() -> None:
    """**同一把密钥的两个签名器互认** ✓✓--**这就是多 worker** ✓✓ ✓✓。

    **A 签的票，B 要认得出** ✓✓--**无状态的意义就在这一条** ✓✓ ✓✓。
    """
    worker_a = _signer()
    worker_b = _signer()

    grant = worker_a.issue(task_id="task-1", learner_id=_LEARNER)

    assert worker_b.redeem(ticket=grant.ticket, task_id="task-1") == _LEARNER


def test_signers_with_different_secrets_reject_each_other() -> None:
    """**密钥不同就不认** ✓✓--**没有共享密钥就没有多 worker** ✗✗ ✓✓。"""
    worker_a = _signer(secret=b"worker-a-secret-aaaaaaaaaaaaaa")
    worker_b = _signer(secret=b"worker-b-secret-bbbbbbbbbbbbbb")

    grant = worker_a.issue(task_id="task-1", learner_id=_LEARNER)

    with pytest.raises(UnauthorizedError):
        worker_b.redeem(ticket=grant.ticket, task_id="task-1")


def test_a_tampered_payload_is_refused() -> None:
    """**改了载荷就验不过** ✗✗--**签名盖住的是载荷** ✗✗ ✓✓。"""
    signer = _signer()
    grant = signer.issue(task_id="task-1", learner_id=_LEARNER)
    body, _, signature = grant.ticket.partition(".")

    with pytest.raises(UnauthorizedError):
        signer.redeem(ticket=f"{body}x.{signature}", task_id="task-1")


def test_a_tampered_signature_is_refused() -> None:
    """**改了签名就验不过** ✗✗ ✓✓。"""
    signer = _signer()
    grant = signer.issue(task_id="task-1", learner_id=_LEARNER)
    body, _, signature = grant.ticket.partition(".")

    with pytest.raises(UnauthorizedError):
        signer.redeem(ticket=f"{body}.{signature}x", task_id="task-1")


def test_an_expired_ticket_is_refused() -> None:
    """**过期的票换不了** ✓✓--**过期是它自己的时间** ✓✓。"""
    now = [1000.0]
    signer = _signer(now=now)
    grant = signer.issue(task_id="task-1", learner_id=_LEARNER)

    now[0] += 61.0

    with pytest.raises(UnauthorizedError):
        signer.redeem(ticket=grant.ticket, task_id="task-1")


def test_a_ticket_only_opens_its_own_task() -> None:
    """**票是给哪条任务的，就只能开哪条任务** ✓✓ ✓✓。"""
    signer = _signer()
    grant = signer.issue(task_id="task-1", learner_id=_LEARNER)

    with pytest.raises(UnauthorizedError):
        signer.redeem(ticket=grant.ticket, task_id="task-2")


def test_an_unknown_ticket_is_refused() -> None:
    """**编一张票换不了流** ✓✓--**错的样子都同一个答案** ✓✓ ✓✓。"""
    signer = _signer()

    with pytest.raises(UnauthorizedError):
        signer.redeem(ticket="not-a-ticket", task_id="task-1")


def test_a_short_secret_is_refused() -> None:
    """**太短的密钥等于没有密钥** ✗✗--**开工就报错** ✗✗ ✓✓。"""
    with pytest.raises(ValueError):
        TicketSigner(secret=b"short")


def test_a_ticket_can_be_used_more_than_once() -> None:
    """**无状态的代价：同一张票在过期前能再用** ✗✗--**这是明说的取舍** ✓✓。

    **防重放要有共享状态** ✗✗--**那就回到了 ADR-0095 的单进程假设** ✗✗；
    **换来的多 worker** ✓✓--**窗口 60 秒、权限一条任务的事件流** ✓✓ ✓✓。
    """
    signer = _signer()
    grant = signer.issue(task_id="task-1", learner_id=_LEARNER)

    assert signer.redeem(ticket=grant.ticket, task_id="task-1") == _LEARNER
    assert signer.redeem(ticket=grant.ticket, task_id="task-1") == _LEARNER


# --- 轮换（Day 93 · ADR-0097）-----------------------------------------------

_OLD_SECRET = b"the-old-ticket-secret-32-bytes!!"
_NEW_SECRET = b"the-new-ticket-secret-32-bytes!!"


def test_a_ticket_signed_with_the_old_secret_still_works_during_the_grace() -> None:
    """**换密钥不废掉在途的票** ✓✓--**旧密钥签的票在宽限期内照样认** ✓✓ ✓✓。

    **这正是轮换要买的东西** ✓✓--**滚动重启时，先重启的 worker 签的票，后重启的
    worker 也要认** ✓✓ ✓✓。
    """
    old = _signer(secret=_OLD_SECRET)
    new = _signer(
        secret=_NEW_SECRET,
        previous_secret=_OLD_SECRET,
        previous_expires_at=time.time() + 300,
    )

    grant = old.issue(task_id="task-1", learner_id=_LEARNER)

    assert new.redeem(ticket=grant.ticket, task_id="task-1") == _LEARNER


def test_new_tickets_are_signed_with_the_current_secret() -> None:
    """**新票永远用当前密钥签** ✓✓--**旧密钥不认新票** ✓✓ ✓✓。

    **不然轮换就白做了** ✗✗--**旧密钥会一直有签发权** ✗✗ ✓✓。
    """
    old = _signer(secret=_OLD_SECRET)
    new = _signer(
        secret=_NEW_SECRET,
        previous_secret=_OLD_SECRET,
        previous_expires_at=time.time() + 300,
    )

    grant = new.issue(task_id="task-1", learner_id=_LEARNER)

    with pytest.raises(UnauthorizedError):
        old.redeem(ticket=grant.ticket, task_id="task-1")


def test_the_old_secret_stops_working_after_the_grace() -> None:
    """**宽限期过了就不再认旧密钥** ✓✓--**旧密钥有保质期** ✓✓ ✓✓。

    **默认宽限期就是票据的寿命** ✓✓（60 秒）——**够在途的票用完** ✓✓。
    """
    now = [1000.0]
    old = _signer(secret=_OLD_SECRET, now=now)
    new = _signer(
        secret=_NEW_SECRET,
        previous_secret=_OLD_SECRET,
        previous_expires_at=1060.0,
        now=now,
    )
    grant = old.issue(task_id="task-1", learner_id=_LEARNER)

    now[0] += 61.0

    with pytest.raises(UnauthorizedError):
        new.redeem(ticket=grant.ticket, task_id="task-1")


def test_the_rotation_state_is_visible() -> None:
    """**轮换状态看得见** ✓✓--**给 `/health` 用的** ✓✓ ✓✓。"""
    now = [1000.0]
    plain = _signer(now=now)
    rotating = _signer(
        secret=_NEW_SECRET,
        previous_secret=_OLD_SECRET,
        previous_expires_at=1060.0,
        now=now,
    )

    assert plain.rotation_state() == "none"
    assert rotating.rotation_state() == "previous-active"

    now[0] += 61.0
    assert rotating.rotation_state() == "previous-expired"


def test_a_restart_cannot_revive_the_old_secret() -> None:
    """**重启也不会让旧密钥复活** ✓✓--**死期写在配置里** ✓✓ ✓✓。

    **这正是「自动删掉」的那一步** ✓✓--**以前要靠人删环境变量再重启** ✗✗，
    **忘了就等于永久后门** ✗✗；**现在死期是配置里的一个时刻** ✓✓--**到了就死**
    ✓✓--**重启读到的还是同一个死期** ✓✓ ✓✓。
    """
    old = _signer(secret=_OLD_SECRET)
    grant = old.issue(task_id="task-1", learner_id=_LEARNER)

    # **新进程：配置里旧密钥还在，但死期已经过了** ✓✓。
    restarted = _signer(
        secret=_NEW_SECRET,
        previous_secret=_OLD_SECRET,
        previous_expires_at=1000.0,
        now=[1000.0],
    )

    with pytest.raises(UnauthorizedError):
        restarted.redeem(ticket=grant.ticket, task_id="task-1")


def test_a_previous_secret_without_a_deadline_is_refused() -> None:
    """**给了旧密钥却不说它什么时候死** ✗✗--**开工就报错** ✗✗ ✓✓。

    **否则它就一直有效** ✗✗--**那不叫轮换，叫留后门** ✗✗ ✓✓。
    """
    with pytest.raises(ValueError):
        TicketSigner(secret=_NEW_SECRET, previous_secret=_OLD_SECRET)


def test_a_ticket_from_before_the_rotation_opens_on_the_rotated_worker() -> None:
    """**旧 worker 签的票，新 worker 认** ✓✓--**轮换的端到端证据** ✓✓ ✓✓。

    **两个应用共用一套仓储** ✓✓--**数据是共享的** ✓✓；**新应用拿着当前密钥与正在
    退役的旧密钥** ✓✓ ✓✓。
    """
    repositories = _repositories()
    old_worker = TestClient(create_app_with(repositories, ticket_secret=_OLD_SECRET))
    new_worker = TestClient(
        create_app_with(
            repositories,
            ticket_secret=_NEW_SECRET,
            previous_secret=_OLD_SECRET,
            previous_expires_at=time.time() + 300,
        )
    )
    _task_id, task_id = _task_for(old_worker)

    ticket = old_worker.post(f"{API_PREFIX}/tasks/{task_id}/events/ticket").json()["ticket"]
    response = new_worker.get(
        f"{API_PREFIX}/tasks/{task_id}/events",
        params={"ticket": ticket},
    )

    assert response.status_code == 200, response.text
    assert "event: queued" in response.text


# --- HTTP 层：两个 worker 互认 -------------------------------------------------


def _repositories() -> Repositories:
    """**造一套内存仓储** ✓✓--**两个 worker 共用它** ✓✓（**共享数据** ✓✓）。

    Returns:
        仓储盒子 ✓✓。
    """
    return _memory_repositories()


def _task_for(client: TestClient) -> tuple[str, str]:
    """**造一个学习者、课程、目标与任务** ✓✓。

    Args:
        client: 客户端 ✓✓。

    Returns:
        学习者标识与任务标识 ✓✓。
    """
    learner = client.post(f"{API_PREFIX}/learners", json={"name": "小林"}).json()
    authenticate(client, str(learner["api_key"]))
    course = client.post(
        f"{API_PREFIX}/courses",
        json={
            "title": "Python 基础",
            "points": [{"id": "k1", "title": "变量", "summary": "会写变量"}],
        },
    ).json()
    goal = client.post(
        f"{API_PREFIX}/goals",
        json={
            "learner_id": learner["id"],
            "course_id": course["id"],
            "statement": "掌握变量",
            "outcomes": ["能解释变量"],
        },
    ).json()
    task = client.post(
        f"{API_PREFIX}/tasks",
        json={
            "kind": "adaptation",
            "subject": goal["id"],
            "payload": {"reason": "补薄弱点", "time_commitments_changed": True},
        },
    ).json()
    return str(learner["id"]), str(task["id"])


def test_a_ticket_minted_by_one_worker_opens_the_stream_on_another() -> None:
    """**A 换的票，B 能开流** ✓✓--**多 worker 的端到端证据** ✓✓ ✓✓。

    **两个应用共用一套仓储** ✓✓--**数据是共享的** ✓✓，**只有票据签名器各有一份**
    ✓✓--**密钥一样** ✓✓ ✓✓。
    """
    repositories = _repositories()
    worker_a = TestClient(create_app_with(repositories, ticket_secret=_SECRET))
    worker_b = TestClient(create_app_with(repositories, ticket_secret=_SECRET))
    _task_id, task_id = _task_for(worker_a)

    ticket = worker_a.post(f"{API_PREFIX}/tasks/{task_id}/events/ticket").json()["ticket"]
    response = worker_b.get(
        f"{API_PREFIX}/tasks/{task_id}/events",
        params={"ticket": ticket},
    )

    assert response.status_code == 200, response.text
    assert "event: queued" in response.text


def test_a_worker_with_another_secret_refuses_the_ticket() -> None:
    """**密钥不同就不认** ✗✗--**没有共享密钥就没有多 worker** ✗✗ ✓✓。"""
    repositories = _repositories()
    worker_a = TestClient(
        create_app_with(repositories, ticket_secret=b"worker-a-secret-aaaaaaaaaaaaaa")
    )
    worker_b = TestClient(
        create_app_with(repositories, ticket_secret=b"worker-b-secret-bbbbbbbbbbbbbb")
    )
    _task_id, task_id = _task_for(worker_a)

    ticket = worker_a.post(f"{API_PREFIX}/tasks/{task_id}/events/ticket").json()["ticket"]
    response = worker_b.get(
        f"{API_PREFIX}/tasks/{task_id}/events",
        params={"ticket": ticket},
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"
