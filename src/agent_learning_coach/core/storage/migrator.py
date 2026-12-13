"""迁移执行器--**已有数据库怎么拿到新迁移** ✓✓（Day 102 · ADR-0103）。

**它补的是什么缺口** ✓✓--**P0-D** ✓✓：**``migrations/`` 只在「空数据目录首次
初始化」时被执行** ✗✗--**已经建好的库拿不到新迁移** ✗✗--**而生产库恰恰是已经
建好的那个** ✗✗ ✗✗。

**三条规矩** ✓✓：

1. **版本表是唯一的「跑到哪儿了」的权威** ✓✓--**它记的是「哪个版本已应用」**
   ✓✓--**不是「哪个表存在」** ✗✗--**表存在不能证明迁移跑过** ✗✗ ✓✓。
2. **迁移文件不带自己的事务** ✗✗--**事务由执行器管** ✓✓--**一个版本一个事务**
   ✓✓--**失败就停在那里，不留半截** ✓✓ ✓✓。
3. **改过已应用的迁移文件要被抓住** ✗✗--**校验和不对就报错** ✗✗--**不静默继续**
   ✗✗--**否则库里是旧形状、文件里是新形状，往后谁都说不清** ✗✗ ✓✓。

**为什么要有「基线」这一条** ✓✓--**旧部署的库里已经有 schema，但没有版本表**
✗✗--**那些表是当初的 ``docker-entrypoint-initdb.d`` 建的** ✗✗--**执行器不知道
它们对应哪些版本** ✗✗--**瞎猜就是往已有表上再 CREATE 一次** ✗✗ ✓✓。**基线
是让操作者显式说「这些版本当作已应用」** ✓✓--**它不执行那些文件** ✓✓ ✓✓。

**离线可测** ✓✓--**发现、计划与校验和都是纯函数** ✓✓--**只有「真跑一遍」需要
数据库** ✓✓ ✓✓。
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

__all__ = [
    "SCHEMA_MIGRATIONS_TABLE",
    "Migration",
    "MigrationError",
    "MigrationPlan",
    "apply_migrations",
    "discover_migrations",
    "plan_migrations",
]

SCHEMA_MIGRATIONS_TABLE = "schema_migrations"
"""**版本表的名字** ✓✓--**它自己不在迁移序列里** ✓✓--**由执行器建** ✓✓ ✓✓。"""

_FILENAME = re.compile(r"^(?P<version>\d{4})_(?P<name>.+)\.sql$")
"""**迁移文件名的形状** ✓✓--``NNNN_名字.sql`` ✓✓ ✓✓。"""

_ADVISORY_LOCK_KEY = "aglc_schema_migrations"
"""**并发执行的锁名** ✓✓--**两个进程同时升级会打架** ✗✗--**锁让第二个等** ✓✓ ✓✓。"""


class MigrationError(RuntimeError):
    """**迁移不能安全地继续** ✗✗--**继续下去会毁数据** ✗✗ ✓✓。"""


@dataclass(frozen=True)
class Migration:
    """**一个迁移** ✓✓。

    **版本号是文件名里的数字前缀** ✓✓--**它决定顺序** ✓✓--**不是文件修改时间**
    ✗✗--**改文件时间会重排** ✗✗ ✓✓。
    """

    version: int
    """**版本号** ✓✓--**整数，便于比较** ✓✓ ✓✓。"""

    name: str
    """**名字** ✓✓--**文件名里前缀之后的那一段** ✓✓ ✓✓。"""

    path: Path
    """**文件路径** ✓✓ ✓✓。"""

    sql: str
    """**文件内容** ✓✓ ✓✓。"""

    @property
    def checksum(self) -> str:
        """**内容的校验和** ✓✓--**改了内容就变了** ✓✓ ✓✓。

        Returns:
            sha256 十六进制串 ✓✓。
        """
        return hashlib.sha256(self.sql.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class MigrationPlan:
    """**一次升级要做什么** ✓✓--**先看计划再动手** ✓✓ ✓✓。"""

    pending: tuple[Migration, ...]
    """**要应用的迁移** ✓✓--**按版本升序** ✓✓ ✓✓。"""

    applied: tuple[int, ...]
    """**已经应用过的版本** ✓✓--**按版本升序** ✓✓ ✓✓。"""

    drifted: tuple[int, ...]
    """**已应用但文件被改过的版本** ✗✗--**有它就别动手** ✗✗ ✓✓。"""


def discover_migrations(directory: Path) -> tuple[Migration, ...]:
    """**找出目录里的全部迁移** ✓✓--**按版本升序** ✓✓ ✓✓。

    **文件名不合形状就报错** ✗✗--**静默跳过等于漏跑一个版本** ✗✗--**而漏跑的
    版本会在以后某次升级里炸** ✗✗ ✓✓。

    Args:
        directory: 迁移目录 ✓✓。

    Returns:
        迁移序列 ✓✓。

    Raises:
        MigrationError: 文件名不合形状，或版本号重复 ✗✗ ✓✓。
    """
    migrations: list[Migration] = []
    seen: dict[int, Path] = {}
    for path in sorted(directory.glob("*.sql")):
        match = _FILENAME.match(path.name)
        if match is None:
            raise MigrationError(
                f"迁移文件名不合形状（要 NNNN_名字.sql）：{path.name}",
            )
        version = int(match.group("version"))
        if version in seen:
            raise MigrationError(
                f"迁移版本号重复：{version}（{seen[version].name} 与 {path.name}）",
            )
        seen[version] = path
        migrations.append(
            Migration(
                version=version,
                name=match.group("name"),
                path=path,
                sql=path.read_text(encoding="utf-8"),
            ),
        )
    migrations.sort(key=lambda item: item.version)
    return tuple(migrations)


def plan_migrations(
    migrations: tuple[Migration, ...],
    applied: dict[int, str],
) -> MigrationPlan:
    """**算一次升级要做什么** ✓✓--**纯函数，不碰数据库** ✓✓ ✓✓。

    Args:
        migrations: 全部迁移 ✓✓。
        applied: 已应用的版本 → 它当时的校验和 ✓✓。

    Returns:
        升级计划 ✓✓。

    Raises:
        MigrationError: **已应用的迁移文件被改过** ✗✗--**继续下去库里与文件会
            对不上** ✗✗ ✓✓。
    """
    drifted = tuple(
        migration.version
        for migration in migrations
        if migration.version in applied and applied[migration.version] != migration.checksum
    )
    if drifted:
        names = ", ".join(str(version) for version in drifted)
        raise MigrationError(
            f"已应用的迁移文件被改过了（版本 {names}）--"
            "库里是旧形状、文件里是新形状，继续升级会让两边对不上",
        )
    pending = tuple(migration for migration in migrations if migration.version not in applied)
    return MigrationPlan(
        pending=pending,
        applied=tuple(sorted(applied)),
        drifted=drifted,
    )


def _ensure_version_table(conn: Any) -> None:
    """**建版本表** ✓✓--**它自己不在迁移序列里** ✓✓ ✓✓。

    Args:
        conn: 数据库连接 ✓✓。
    """
    conn.execute(
        f"""
        CREATE TABLE IF NOT EXISTS {SCHEMA_MIGRATIONS_TABLE} (
            version    INTEGER PRIMARY KEY,
            name       TEXT NOT NULL,
            checksum   TEXT NOT NULL,
            applied_at TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """,
    )


def _read_applied(conn: Any) -> dict[int, str]:
    """**读已应用的版本** ✓✓--**版本 → 当时的校验和** ✓✓ ✓✓。

    Args:
        conn: 数据库连接 ✓✓。

    Returns:
        已应用的版本与校验和 ✓✓。
    """
    rows = conn.execute(
        f"SELECT version, checksum FROM {SCHEMA_MIGRATIONS_TABLE} ORDER BY version",
    ).fetchall()
    return {int(row[0]): str(row[1]) for row in rows}


def _schema_has_our_tables(conn: Any) -> bool:
    """**库里有没有我们建的表** ✓✓--**用来判「这是旧部署」** ✓✓ ✓✓。

    **看的是「学习者表在不在」** ✓✓--**它是最早那张表** ✓✓--**它在就说明这个库
    不是空的** ✗✗ ✓✓。

    Args:
        conn: 数据库连接 ✓✓。

    Returns:
        有我们的表就返回 True ✓✓。
    """
    row = conn.execute(
        "SELECT to_regclass('learners') IS NOT NULL",
    ).fetchone()
    return bool(row and row[0])


def _record(conn: Any, migration: Migration) -> None:
    """**记下一个已应用的版本** ✓✓ ✓✓。

    Args:
        conn: 数据库连接 ✓✓。
        migration: 刚应用的迁移 ✓✓。
    """
    conn.execute(
        f"INSERT INTO {SCHEMA_MIGRATIONS_TABLE} (version, name, checksum) VALUES (%s, %s, %s)",
        (migration.version, migration.name, migration.checksum),
    )


def apply_migrations(
    conn: Any,
    migrations: tuple[Migration, ...],
    *,
    baseline: int | None = None,
) -> MigrationPlan:
    """**把没应用的迁移跑掉** ✓✓--**一个版本一个事务** ✓✓ ✓✓。

    **「基线」是给旧部署用的** ✓✓--**旧库已经有 schema，但没有版本表** ✗✗--
    **执行器不知道那些表对应哪些版本** ✗✗--**基线说「这些版本当作已应用」**
    ✓✓--**它不执行那些文件** ✓✓--**免得往已有表上再 CREATE 一次** ✗✗ ✓✓。

    Args:
        conn: 数据库连接 ✓✓--**不在事务里** ✗✗--**事务由这里开** ✓✓。
        migrations: 全部迁移 ✓✓。
        baseline: **基线版本** ✗✗--**给了就把「不高于它」的版本直接记为已应用**
            ✗✗--**不执行它们** ✗✗ ✓✓。

    Returns:
        升级计划 ✓✓--**做完了也返回它** ✓✓--**让调用方能说出「做了什么」** ✓✓ ✓✓。

    Raises:
        MigrationError: **库里已有 schema 却没有版本表，且没给基线** ✗✗--**瞎猜会
            毁数据** ✗✗；或**已应用的迁移文件被改过** ✗✗ ✓✓。
    """
    _ensure_version_table(conn)
    conn.commit()
    applied = _read_applied(conn)

    if not applied and baseline is None and _schema_has_our_tables(conn):
        raise MigrationError(
            "这个库里已经有 schema（学习者表在），但没有版本表--"
            "它多半是旧部署建的。请显式给基线版本（--baseline），"
            "把那些版本当作已应用；执行器不会去猜",
        )

    if baseline is not None:
        for migration in migrations:
            if migration.version > baseline or migration.version in applied:
                continue
            _record(conn, migration)
            applied[migration.version] = migration.checksum
        conn.commit()

    plan = plan_migrations(migrations, applied)

    # **并发升级会打架** ✗✗--**锁让第二个进程等** ✗✗--**不锁就会出现「两个进程
    # 都在建同一张表」** ✗✗ ✓✓。
    conn.execute("SELECT pg_advisory_lock(hashtext(%s))", (_ADVISORY_LOCK_KEY,))
    try:
        for migration in plan.pending:
            with conn.transaction():
                conn.execute(migration.sql)
                _record(conn, migration)
        conn.commit()
    finally:
        conn.execute("SELECT pg_advisory_unlock(hashtext(%s))", (_ADVISORY_LOCK_KEY,))
        conn.commit()

    return plan
