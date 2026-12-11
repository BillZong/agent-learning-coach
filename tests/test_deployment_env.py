"""部署的测试（Day 80）。

**它测什么** ✓✓--**不是「Docker 能不能跑」** ✓✓（**那是环境的事** ✗✗），
**而是「部署按环境走」** ✓✓：

| 测什么 | 为什么 |
| ------ | ------ |
| **没有连接串就用内存仓储** ✓✓ | **演示不该先装数据库** ✓✓ |
| **给了连接串就用 PostgreSQL** ✓✓ | **部署的数据要活过重启** ✗✗ ✗✗ |
| **健康检查说得出数据在哪** ✓✓ | **「在内存里」与「在数据库里」不是同一个承诺** ✗✗ ✗✗ |

**完全离线** ✓✓--**连接池是懒开的** ✓✓--**造应用与探活都不碰数据库** ✓✓ ✓✓。
"""

from __future__ import annotations

import time

import pytest
from fastapi.testclient import TestClient

from agent_learning_coach.api.app import (
    DATABASE_DSN_ENV,
    STORAGE_MEMORY,
    STORAGE_POSTGRES,
    TICKET_SECRET_ENV,
    TICKET_SECRET_PREVIOUS_ENV,
    TICKET_SECRET_PREVIOUS_EXPIRES_AT_ENV,
    create_app_from_env,
)


def test_without_a_dsn_the_data_stays_in_memory(monkeypatch: pytest.MonkeyPatch) -> None:
    """**没给连接串就用内存仓储** ✓✓--**演示与测试不必装数据库** ✓✓ ✓✓。"""
    monkeypatch.delenv(DATABASE_DSN_ENV, raising=False)

    with TestClient(create_app_from_env()) as client:
        body = client.get("/health").json()

    assert body["status"] == "ok"
    assert body["storage"] == STORAGE_MEMORY


def test_with_a_dsn_the_data_stays_in_postgres(monkeypatch: pytest.MonkeyPatch) -> None:
    """**给了连接串就用 PostgreSQL** ✓✓--**数据活过进程重启** ✓✓ ✓✓。

    **不进 lifespan** ✗✗ ✗✗--**连接池在 lifespan 里才开** ✗✗ ✗✗--**这条不需要
    真的数据库** ✗✗ ✗✗ ✓✓--**真的连得上由 CI 的 Docker 作业验** ✓✓ ✓✓。
    """
    monkeypatch.setenv(DATABASE_DSN_ENV, "host=db port=5432 user=aglc dbname=rag")

    client = TestClient(create_app_from_env())
    body = client.get("/health").json()

    assert body["status"] == "ok"
    assert body["storage"] == STORAGE_POSTGRES


def test_the_connection_string_is_the_only_switch(monkeypatch: pytest.MonkeyPatch) -> None:
    """**空字符串等于没给** ✓✓--**别把空当成「连到空地址」** ✗✗ ✗✗ ✓✓。"""
    monkeypatch.setenv(DATABASE_DSN_ENV, "   ")

    with TestClient(create_app_from_env()) as client:
        body = client.get("/health").json()

    assert body["storage"] == STORAGE_MEMORY


# --- 票据密钥（Day 92 · ADR-0096）--------------------------------------------


def test_without_a_ticket_secret_each_process_signs_its_own(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """**没给密钥就是每个进程自己一把** ✓✓——**多 worker 不行** ✗✗ ✓✓。

    **「在内存里」与「在数据库里」不是同一个承诺** ✗✗——**「共享密钥」与「进程内
    密钥」也不是** ✗✗--**运维该一眼看出来** ✓✓ ✓✓。
    """
    monkeypatch.delenv(TICKET_SECRET_ENV, raising=False)

    with TestClient(create_app_from_env()) as client:
        body = client.get("/health").json()

    assert body["ticket_secret"] == "per-process"  # noqa: S105 -- 这是模式名，不是密钥


def test_a_ticket_secret_in_the_environment_is_shared(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """**给了密钥就是共享的** ✓✓--**多 worker 用同一把** ✓✓ ✓✓。"""
    monkeypatch.setenv(TICKET_SECRET_ENV, "a-shared-ticket-secret-32-bytes!!")

    with TestClient(create_app_from_env()) as client:
        body = client.get("/health").json()

    assert body["ticket_secret"] == "shared"  # noqa: S105 -- 这是模式名，不是密钥


def test_a_short_ticket_secret_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    """**太短的密钥等于没有密钥** ✗✗--**开工就报错，别等到线上** ✗✗ ✓✓。"""
    monkeypatch.setenv(TICKET_SECRET_ENV, "short")

    with pytest.raises(ValueError):
        create_app_from_env()


def test_a_previous_secret_means_a_rotation_is_going_on(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """**给了旧密钥就是在轮换** ✓✓--**`/health` 要说得出** ✓✓ ✓✓。

    **旧密钥还没到死期** ✓✓--**在途的票不会因为换密钥而作废** ✓✓ ✓✓。
    """
    monkeypatch.setenv(TICKET_SECRET_ENV, "the-new-ticket-secret-32-bytes!!")
    monkeypatch.setenv(TICKET_SECRET_PREVIOUS_ENV, "the-old-ticket-secret-32-bytes!!")
    monkeypatch.setenv(TICKET_SECRET_PREVIOUS_EXPIRES_AT_ENV, str(time.time() + 300))

    with TestClient(create_app_from_env()) as client:
        body = client.get("/health").json()

    assert body["ticket_rotation"] == "previous-active"


def test_a_previous_secret_past_its_deadline_is_expired(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """**死期过了就说「过期」** ✓✓--**它不会再被认，重启也不行** ✓✓ ✓✓。

    **死期是配置里的一个绝对时刻** ✓✓--**测试不用等** ✓✓--**给一个过去的时刻**
    ✓✓ ✓✓。
    """
    monkeypatch.setenv(TICKET_SECRET_ENV, "the-new-ticket-secret-32-bytes!!")
    monkeypatch.setenv(TICKET_SECRET_PREVIOUS_ENV, "the-old-ticket-secret-32-bytes!!")
    monkeypatch.setenv(TICKET_SECRET_PREVIOUS_EXPIRES_AT_ENV, str(time.time() - 1))

    with TestClient(create_app_from_env()) as client:
        body = client.get("/health").json()

    assert body["ticket_rotation"] == "previous-expired"


def test_a_previous_secret_without_a_deadline_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """**给了旧密钥却不说它什么时候死** ✗✗--**开工就报错** ✗✗ ✓✓。

    **否则它就一直有效** ✗✗--**那不叫轮换，叫留后门** ✗✗ ✓✓。
    """
    monkeypatch.setenv(TICKET_SECRET_ENV, "the-new-ticket-secret-32-bytes!!")
    monkeypatch.setenv(TICKET_SECRET_PREVIOUS_ENV, "the-old-ticket-secret-32-bytes!!")
    monkeypatch.delenv(TICKET_SECRET_PREVIOUS_EXPIRES_AT_ENV, raising=False)

    with pytest.raises(ValueError):
        create_app_from_env()


def test_a_previous_secret_without_a_current_one_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """**给了旧密钥却没给当前密钥** ✗✗--**那不是轮换，是没配** ✗✗--**开工就报错**
    ✗✗ ✓✓。
    """
    monkeypatch.delenv(TICKET_SECRET_ENV, raising=False)
    monkeypatch.setenv(TICKET_SECRET_PREVIOUS_ENV, "the-old-ticket-secret-32-bytes!!")

    with pytest.raises(ValueError):
        create_app_from_env()
