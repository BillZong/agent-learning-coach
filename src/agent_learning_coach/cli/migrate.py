"""迁移命令行--**把没应用的迁移跑掉** ✓✓（Day 102 · ADR-0103）。

**为什么是独立的命令** ✓✓--**应用启动时改 schema 是部署步骤，不是运行时行为**
✗✗--**别的模块也是这么说的** ✓✓（``core/rag/store.py``：**「这句属于
migrations/（部署步骤），不属于应用运行时」** ✓✓）✓✓。

**怎么用** ✓✓：

```bash
# **看看要跑什么** ✓✓--**不碰数据库** ✓✓
uv run python -m agent_learning_coach.cli.migrate --status

# **跑掉** ✓✓--**连接串从环境变量来** ✓✓--**它是秘密，不该在命令行上** ✓✓
AGLC_DATABASE_DSN="host=db port=5432 user=aglc password=aglc dbname=rag" \
  uv run python -m agent_learning_coach.cli.migrate

# **旧部署第一次用** ✓✓--**显式说「这些版本当作已应用」** ✓✓--**执行器不猜** ✓✓
uv run python -m agent_learning_coach.cli.migrate --baseline 12
```
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from agent_learning_coach.core.storage.migrator import (
    MigrationError,
    apply_migrations,
    discover_migrations,
)

DEFAULT_MIGRATIONS_DIR = Path("migrations")
"""**迁移目录的默认位置** ✓✓--**相对当前工作目录** ✓✓ ✓✓。"""

DSN_ENV = "AGLC_DATABASE_DSN"
"""**连接串的环境变量名** ✓✓--**与 API 读的是同一个** ✓✓--**同一个事实不放两处**
✓✓（ADR-0015 ✓✓）✓✓。"""


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    """**读命令行** ✓✓。

    Args:
        argv: 参数列表 ✓✓--**None 就读进程自己的** ✓✓。

    Returns:
        解析结果 ✓✓。
    """
    parser = argparse.ArgumentParser(
        prog="agent_learning_coach.cli.migrate",
        description="把 PostgreSQL 迁移跑到最新版本",
    )
    parser.add_argument(
        "--dsn",
        default=os.environ.get(DSN_ENV, ""),
        help=f"连接串（默认读环境变量 {DSN_ENV}）",
    )
    parser.add_argument(
        "--migrations-dir",
        type=Path,
        default=DEFAULT_MIGRATIONS_DIR,
        help="迁移目录（默认 migrations/）",
    )
    parser.add_argument(
        "--baseline",
        type=int,
        default=None,
        help="基线版本：把不高于它的版本直接记为已应用（旧部署第一次用）",
    )
    parser.add_argument(
        "--status",
        action="store_true",
        help="只看要跑什么，不碰数据库",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """**跑迁移** ✓✓。

    Args:
        argv: 参数列表 ✓✓。

    Returns:
        进程退出码 ✓✓--**0 是成功** ✓✓ ✓✓。
    """
    args = _parse_args(argv)
    migrations = discover_migrations(args.migrations_dir)

    if args.status:
        print(f"发现 {len(migrations)} 个迁移：")
        for migration in migrations:
            print(f"  {migration.version:04d} {migration.name}")
        return 0

    if not args.dsn:
        print(
            f"没有连接串--给 --dsn 或设 {DSN_ENV}",
            file=sys.stderr,
        )
        return 2

    import psycopg

    with psycopg.connect(args.dsn) as conn:
        plan = apply_migrations(conn, migrations, baseline=args.baseline)

    print(f"已应用的版本：{plan.applied or '（无）'}")
    if plan.pending:
        for migration in plan.pending:
            print(f"应用了 {migration.version:04d} {migration.name}")
    else:
        print("没有要应用的迁移--库已经是最新")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except MigrationError as error:
        print(str(error), file=sys.stderr)
        raise SystemExit(1) from error
