"""**迁移执行器的测试** ✓✓（Day 102 · ADR-0103）。

**它测四件事** ✓✓：

1. **发现**：文件名不合形状就报错 ✗✗--**版本号重复也报错** ✗✗ ✓✓；
2. **计划**：已应用的版本不再跑 ✗✗--**改过的已应用迁移要被抓住** ✗✗ ✓✓；
3. **真跑一遍**（要 PostgreSQL ✗✗）：**全新 schema 应用全部** ✓✓--**再跑一次什么
   都不做** ✓✓--**加一个新迁移就只跑那个** ✓✓ ✓✓；
4. **旧部署**：**库里已有 schema 但没有版本表** ✗✗--**不给基线就报错** ✗✗--
   **给了基线就把那些版本记为已应用** ✓✓ ✓✓。

**为什么第 3 条要有数据库** ✗✗--**「事务真的回滚了」「版本真的记进去了」只有真
数据库能验** ✗✗--**没有它就只剩「代码看起来对」** ✗✗ ✓✓。

**离线也能跑** ✓✓--**第 1、2、4 条不需要数据库** ✓✓ ✓✓。
"""

from __future__ import annotations

import os
import uuid
from pathlib import Path
from typing import Any

import pytest

from agent_learning_coach.core.storage.migrator import (
    SCHEMA_MIGRATIONS_TABLE,
    Migration,
    MigrationError,
    apply_migrations,
    discover_migrations,
    plan_migrations,
)

DSN = os.environ.get("AGLC_TEST_DSN", "")
"""PostgreSQL 连接串 ✓✓--**没有它就跳过要数据库的那几条** ✓✓ ✓✓。"""

MIGRATIONS = Path(__file__).resolve().parents[1] / "migrations"
"""迁移目录 ✓✓--**仓库里那一份** ✓✓ ✓✓。"""

needs_db = pytest.mark.skipif(not DSN, reason="需要 AGLC_TEST_DSN 指向 PostgreSQL")


def _write(directory: Path, name: str, sql: str) -> Path:
    """**写一个迁移文件** ✓✓。

    Args:
        directory: 目录 ✓✓。
        name: 文件名 ✓✓。
        sql: 内容 ✓✓。

    Returns:
        文件路径 ✓✓。
    """
    path = directory / name
    path.write_text(sql, encoding="utf-8")
    return path


def _migration(version: int, sql: str) -> Migration:
    """**造一个迁移** ✓✓--**不落盘** ✓✓--**计划是纯函数** ✓✓ ✓✓。

    Args:
        version: 版本号 ✓✓。
        sql: 内容 ✓✓。

    Returns:
        迁移 ✓✓。
    """
    return Migration(version=version, name=f"m{version}", path=Path(f"{version}.sql"), sql=sql)


# --- 发现 -----------------------------------------------------------------


def test_it_finds_every_migration_in_version_order(tmp_path: Path) -> None:
    """**迁移按版本升序被找到** ✓✓--**不是按文件修改时间** ✗✗ ✓✓。

    Args:
        tmp_path: 临时目录 ✓✓。
    """
    _write(tmp_path, "0002_second.sql", "SELECT 2;")
    _write(tmp_path, "0001_first.sql", "SELECT 1;")
    _write(tmp_path, "0010_tenth.sql", "SELECT 10;")

    found = discover_migrations(tmp_path)

    assert [item.version for item in found] == [1, 2, 10]
    assert [item.name for item in found] == ["first", "second", "tenth"]


def test_a_migration_with_a_bad_name_is_rejected(tmp_path: Path) -> None:
    """**文件名不合形状就报错** ✗✗--**静默跳过等于漏跑一个版本** ✗✗ ✓✓。

    Args:
        tmp_path: 临时目录 ✓✓。
    """
    _write(tmp_path, "no-version.sql", "SELECT 1;")

    with pytest.raises(MigrationError, match="文件名不合形状"):
        discover_migrations(tmp_path)


def test_two_migrations_with_the_same_version_are_rejected(tmp_path: Path) -> None:
    """**版本号重复就报错** ✗✗--**顺序就说不清了** ✗✗ ✓✓。

    Args:
        tmp_path: 临时目录 ✓✓。
    """
    _write(tmp_path, "0001_a.sql", "SELECT 1;")
    _write(tmp_path, "0001_b.sql", "SELECT 2;")

    with pytest.raises(MigrationError, match="版本号重复"):
        discover_migrations(tmp_path)


# --- 计划 -----------------------------------------------------------------


def test_the_plan_only_covers_what_has_not_run() -> None:
    """**已应用的版本不再出现在计划里** ✓✓ ✓✓。

    Raises:
        AssertionError: 计划不对 ✗✗。
    """
    migrations = (_migration(1, "SELECT 1;"), _migration(2, "SELECT 2;"))
    applied = {1: migrations[0].checksum}

    plan = plan_migrations(migrations, applied)

    assert plan.applied == (1,)
    assert [item.version for item in plan.pending] == [2]


def test_editing_an_applied_migration_is_caught() -> None:
    """**改过已应用的迁移文件要被抓住** ✗✗--**库里是旧形状、文件里是新形状**
    ✗✗--**继续升级两边就对不上** ✗✗ ✓✓。

    Raises:
        AssertionError: 没报错 ✗✗。
        MigrationError: 应当报错 ✗✗。
    """
    migrations = (_migration(1, "SELECT 1;"),)
    applied = {1: "somebody-else-changed-it"}

    with pytest.raises(MigrationError, match="被改过"):
        plan_migrations(migrations, applied)


# --- 真跑一遍 -------------------------------------------------------------


@pytest.fixture
def schema() -> Any:
    """**一个空的 schema** ✓✓--**每个测试一条** ✓✓--**跑完就删** ✓✓ ✓✓。

    Yields:
        连接 ✓✓--**search_path 已经指到那个 schema** ✓✓ ✓✓。
    """
    import psycopg

    name = f"aglc_migrate_{uuid.uuid4().hex[:8]}"
    with psycopg.connect(DSN, autocommit=True) as setup:
        setup.execute(f'CREATE SCHEMA "{name}"')

    conn = psycopg.connect(DSN, autocommit=True)
    conn.execute(f'SET search_path TO "{name}"')
    try:
        yield conn
    finally:
        conn.close()
        with psycopg.connect(DSN, autocommit=True) as cleanup:
            cleanup.execute(f'DROP SCHEMA "{name}" CASCADE')


@needs_db
def test_running_the_migrations_builds_the_schema(schema: Any) -> None:
    """**全新 schema 应用全部迁移** ✓✓--**表真的建出来了** ✓✓ ✓✓。

    Args:
        schema: 连到临时 schema 的连接 ✓✓。
    """
    migrations = discover_migrations(MIGRATIONS)

    plan = apply_migrations(schema, migrations)

    assert len(plan.pending) == len(migrations)
    rows = schema.execute(
        "SELECT tablename FROM pg_tables WHERE schemaname = current_schema()",
    ).fetchall()
    names = {str(row[0]) for row in rows}
    assert "learners" in names
    assert "exercises" in names
    assert SCHEMA_MIGRATIONS_TABLE in names


@needs_db
def test_running_them_again_does_nothing(schema: Any) -> None:
    """**再跑一次什么都不做** ✓✓--**幂等** ✓✓--**否则每次部署都要人操心** ✗✗ ✓✓。

    Args:
        schema: 连到临时 schema 的连接 ✓✓。
    """
    migrations = discover_migrations(MIGRATIONS)
    apply_migrations(schema, migrations)

    second = apply_migrations(schema, migrations)

    assert second.pending == ()
    assert len(second.applied) == len(migrations)


@needs_db
def test_only_the_new_migration_runs(schema: Any, tmp_path: Path) -> None:
    """**加一个新迁移，只跑那一个** ✓✓--**这就是「已有库拿到新迁移」** ✓✓ ✓✓。

    Args:
        schema: 连到临时 schema 的连接 ✓✓。
        tmp_path: 临时目录 ✓✓。
    """
    apply_migrations(schema, discover_migrations(MIGRATIONS))

    _write(tmp_path, "9999_extra.sql", "CREATE TABLE IF NOT EXISTS extra (id TEXT);")
    plan = apply_migrations(schema, discover_migrations(tmp_path))

    assert [item.version for item in plan.pending] == [9999]


@needs_db
def test_an_existing_schema_without_a_version_table_needs_a_baseline(schema: Any) -> None:
    """**旧部署的库没有版本表** ✗✗--**不给基线就报错** ✗✗--**执行器不猜** ✗✗ ✓✓。

    Args:
        schema: 连到临时 schema 的连接 ✓✓。
    """
    migrations = discover_migrations(MIGRATIONS)
    schema.execute("CREATE TABLE learners (id TEXT PRIMARY KEY)")
    schema.execute(
        f"CREATE TABLE {SCHEMA_MIGRATIONS_TABLE} ("
        "version INTEGER PRIMARY KEY, name TEXT NOT NULL, checksum TEXT NOT NULL, "
        "applied_at TIMESTAMPTZ NOT NULL DEFAULT now())",
    )

    with pytest.raises(MigrationError, match="基线"):
        apply_migrations(schema, migrations)


@needs_db
def test_a_baseline_marks_the_old_versions_as_applied(schema: Any) -> None:
    """**给了基线，那些版本就当作已应用** ✓✓--**不执行它们** ✓✓ ✓✓。

    **旧部署的库就是这么来的** ✗✗--**schema 是当初的 initdb 建的** ✗✗--**没有
    版本表** ✗✗--**基线说「这些版本已经在了」** ✓✓ ✓✓。

    Args:
        schema: 连到临时 schema 的连接 ✓✓。
    """
    migrations = discover_migrations(MIGRATIONS)
    # **先按旧部署的样子把 schema 建出来** ✗✗--**只建表，不记版本** ✗✗ ✓✓。
    for migration in migrations:
        schema.execute(migration.sql)

    head = migrations[-1].version
    plan = apply_migrations(schema, migrations, baseline=head)

    rows = schema.execute(
        f"SELECT version FROM {SCHEMA_MIGRATIONS_TABLE} ORDER BY version",
    ).fetchall()
    recorded = {int(row[0]) for row in rows}
    assert recorded == {item.version for item in migrations}
    assert plan.applied == tuple(item.version for item in migrations)
    assert plan.pending == ()
