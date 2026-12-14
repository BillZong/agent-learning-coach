"""PostgreSQL 后端的 API 测试（Day 68 · ADR-0071）。

**它证明的是「数据活过进程重启」** ✓✓--**不是「接口能通」** ✗✗。

**做法很土** ✓✓--**起一个应用，写点东西，再起一个应用，读回来** ✓✓--**两个应用
之间没有任何共享的内存** ✓✓--**能读回来，就只能是数据库记着的** ✓✓ ✓✓。

**没有 PostgreSQL 时整个文件跳过** ✗✗--**默认的测试套件不依赖数据库** ✓✓ ✓✓。

```bash
export AGLC_TEST_DSN="host=/tmp port=55466 user=aglc dbname=rag"
uv run --frozen --group dev pytest tests/test_api_postgres.py
```
"""

from __future__ import annotations

import os
import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from agent_learning_coach.api.app import API_PREFIX, create_app_with_postgres
from support import authenticate

DSN = os.environ.get("AGLC_TEST_DSN", "")
"""PostgreSQL 连接串 ✓✓--**没有它就跳过** ✓✓ ✓✓。"""

MIGRATIONS = Path(__file__).resolve().parents[1] / "migrations"
"""迁移目录 ✓✓--**测试自己把 schema 建起来** ✓✓ ✓✓。"""

pytestmark = pytest.mark.skipif(not DSN, reason="需要 AGLC_TEST_DSN 指向 PostgreSQL")


@pytest.fixture(scope="module")
def schema() -> Iterator[str]:
    """建一个装了全部迁移的临时 schema ✓✓。

    **每个测试会话一个独立 schema** ✓✓--不碰公共库 ✓✓，跑完就删 ✓✓。

    Yields:
        schema 名 ✓✓。
    """
    import psycopg

    from agent_learning_coach.core.storage.migrator import apply_migrations, discover_migrations

    name = f"aglc_api_{uuid.uuid4().hex[:8]}"
    with psycopg.connect(DSN, autocommit=True) as conn:
        conn.execute(f'CREATE SCHEMA "{name}"')
        conn.execute(f'SET search_path TO "{name}", public')
        # **用迁移执行器建 schema** ✓✓--**不另写一套「按文件名跑一遍」** ✗✗--
        # **两套路径会漂** ✗✗（ADR-0103 ✓✓）✓✓。
        apply_migrations(conn, discover_migrations(MIGRATIONS))
    yield name
    with psycopg.connect(DSN, autocommit=True) as conn:
        conn.execute(f'DROP SCHEMA "{name}" CASCADE')


def _seed(client: TestClient) -> tuple[str, str, str]:
    """登记一个学习者和一门课 ✓✓--**顺便把凭证挂到客户端上** ✓✓ ✓✓。

    Args:
        client: 客户端 ✓✓。

    Returns:
        学习者 id、课程 id 与明文凭证 ✓✓。
    """
    learner = client.post(f"{API_PREFIX}/learners", json={"name": "小林"})
    assert learner.status_code == 201, learner.text
    learner_body = learner.json()
    api_key = str(learner_body["api_key"])
    authenticate(client, api_key)

    course = client.post(
        f"{API_PREFIX}/courses",
        json={
            "title": "Python 基础",
            "points": [{"id": "k1", "title": "作用域", "summary": "变量可见的范围"}],
            "relations": [],
        },
    )
    assert course.status_code == 201, course.text
    return str(learner_body["id"]), str(course.json()["id"]), api_key


def test_data_survives_a_restart(schema: str) -> None:
    """**写进去的东西，换一个应用还能读回来** ✓✓ ✓✓。

    **两个应用之间没有共享内存** ✓✓--**它们各自建了连接池** ✗✗--**唯一的共同点是
    那个数据库** ✓✓ ✓✓。

    **凭证也是数据库里的** ✓✓--**换句话说，「登录状态」也活过了重启** ✓✓ ✓✓。

    Args:
        schema: 临时 schema 名 ✓✓。
    """
    with TestClient(create_app_with_postgres(DSN, schema=schema)) as client:
        learner_id, course_id, api_key = _seed(client)
        goal = client.post(
            f"{API_PREFIX}/goals",
            json={
                "learner_id": learner_id,
                "course_id": course_id,
                "statement": "学会闭包",
                "outcomes": ["能解释闭包"],
            },
        )
        assert goal.status_code == 201, goal.text
        goal_body = goal.json()

    # **换一个应用** ✓✓--**内存里什么都没有了** ✗✗ ✓✓。
    with TestClient(create_app_with_postgres(DSN, schema=schema)) as client:
        authenticate(client, api_key)
        loaded = client.get(f"{API_PREFIX}/goals/{goal_body['id']}")

        assert loaded.status_code == 200, loaded.text
        assert loaded.json()["id"] == goal_body["id"]
        assert loaded.json()["statement"] == "学会闭包"


def test_the_health_probe_works_on_postgres(schema: str) -> None:
    """**健康检查在 PostgreSQL 后端也通** ✓✓--**探针是给部署用的** ✓✓ ✓✓。

    **它还要说得出「数据在 PostgreSQL 里」** ✓✓--**说错了就是在骗运维** ✗╗ ✗╗
    ✗╗ ✗╗ ✓✓（**Day 80** ✓✓）✓✓。

    Args:
        schema: 临时 schema 名 ✓✓。
    """
    with TestClient(create_app_with_postgres(DSN, schema=schema)) as client:
        response = client.get("/health")

        assert response.status_code == 200
        assert response.json() == {
            "status": "ok",
            "storage": "postgres",
            "ticket_secret": "per-process",
            "ticket_rotation": "none",
        }
