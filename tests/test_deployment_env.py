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

import pytest
from fastapi.testclient import TestClient

from agent_learning_coach.api.app import (
    DATABASE_DSN_ENV,
    STORAGE_MEMORY,
    STORAGE_POSTGRES,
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
