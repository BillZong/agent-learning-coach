"""索引行数与文件数的对账（Day 101）。

**为什么要有这个文件** ✓✓--**索引会漏行** ✗✗--**而漏了没人知道** ✗✗--**因为索引
通常只加不减** ✗✗（新增文件时忘了加一行，**没人会回头数** ✗✗）✓✓。

**它抓到过什么** ✓✓--**Day 101 一上来就抓到 ADR 索引缺一行** ✗✗--**`0099` 文件在
目录里，索引里没有** ✗✗ ✓✓。

**查什么** ✓✓--**索引的数据行数 == 对应目录里的文件数** ✓✓（两个索引各一条）✓✓。

**怎么数** ✓✓--**按数据行数，不按链接数** ✗✗--**链接数会被同一文件多次引用
带偏** ✗✗ ✓✓。ADR 索引的数据行以 ``| [`` 开头 ✓✓；主题笔记索引的数据行以
``| <数字> |`` 开头 ✓✓。

**完全离线** ✓✓--**它只读文件** ✓✓ ✓✓。
"""

from __future__ import annotations

import re
from pathlib import Path

_ROOT = Path(__file__).parents[1]
"""**仓库根目录** ✓✓。"""

_ADR_INDEX = _ROOT / "docs" / "architecture" / "decisions" / "README.md"
"""**ADR 索引** ✓✓。"""

_TOPICS_INDEX = _ROOT / "docs" / "learning" / "topics" / "README.md"
"""**主题笔记索引** ✓✓。"""

_ADR_ROW = re.compile(r"^\| \[")
"""**ADR 索引的数据行** ✓✓。"""

_TOPICS_ROW = re.compile(r"^\| \d+ \|")
"""**主题笔记索引的数据行** ✓✓。"""


def _data_rows(index: Path, pattern: re.Pattern[str]) -> list[str]:
    """**索引里的数据行** ✓✓。

    Args:
        index: 索引文件 ✓✓。
        pattern: 数据行的形状 ✓✓。

    Returns:
        数据行的内容 ✓✓。
    """
    return [line for line in index.read_text(encoding="utf-8").splitlines() if pattern.match(line)]


def test_the_adr_index_lists_every_adr_file() -> None:
    """**ADR 索引的数据行数 == ADR 文件数** ✓✓。

    Raises:
        AssertionError: 索引少了行或多了一行 ✗✗ ✓✓。
    """
    files = sorted((_ADR_INDEX.parent).glob("0*.md"))
    rows = _data_rows(_ADR_INDEX, _ADR_ROW)

    assert len(rows) == len(files), (
        f"ADR 索引的数据行数 {len(rows)} != ADR 文件数 {len(files)}"
        f"（差 {len(rows) - len(files)} 行）--索引漏列了："
        f"{sorted(p.name for p in files if p.name not in _ADR_INDEX.read_text(encoding='utf-8'))}"
    )


def test_the_topics_index_lists_every_topic_note() -> None:
    """**主题笔记索引的数据行数 == 主题笔记文件数** ✓✓。

    Raises:
        AssertionError: 索引少了行或多了一行 ✗✗ ✓✓。
    """
    topics_dir = _ROOT / "docs" / "learning" / "topics"
    files = sorted(p for p in topics_dir.glob("*.md") if p.name != "README.md")
    rows = _data_rows(_TOPICS_INDEX, _TOPICS_ROW)
    index_text = _TOPICS_INDEX.read_text(encoding="utf-8")

    assert len(rows) == len(files), (
        f"主题笔记索引的数据行数 {len(rows)} != 主题笔记文件数 {len(files)}"
        f"（差 {len(rows) - len(files)} 行）--索引漏列了："
        f"{sorted(p.name for p in files if p.name not in index_text)}"
    )
