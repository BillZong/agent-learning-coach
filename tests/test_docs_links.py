"""文档链接的检查（Day 76 · ADR-0080）。

**为什么要有这个文件** ✓✓--**文档里的链接会断** ✗✗--**而且断了没人知道**
✗✗--**因为没有测试会看它** ✗✗ ✓✓。

**它抓到过什么** ✓✓--**Day 76 一上来就抓到 16 条断链** ✗✗--**全是同一类**：
**ADR 里的相对路径少了一层 ``../``** ✗✗--**它们写的时候都在 `docs/architecture/
decisions/` 底下** ✗✗--**却按 `docs/` 底下算** ✗✗ ✓✓。

**查什么** ✓✓--**相对链接指向的文件要存在** ✓✓。

**不查什么** ✓✓--**锚点** ✗✗--**GitHub 的锚点规则太琐碎** ✗✗（**中文、重复标题、
标点** ✗✗）--**查了会天天误报** ✗✗ ✓✓。**外链也不查** ✗✗--**那要联网** ✗✗
✓✓。

**完全离线** ✓✓--**它只读文件** ✓✓ ✓✓。
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

_ROOT = Path(__file__).parents[1]
"""**仓库根目录** ✓✓。"""

_LINK = re.compile(r"\]\(([^)\s]+)")
"""**Markdown 链接的正则** ✓✓--**只取第一个括号里的目标** ✓✓ ✓✓。"""

_SKIP_DIRS = {".venv", "node_modules", ".git", "dist", "build", "__pycache__"}
"""**不扫的目录** ✓✓--**依赖与构建产物里没有文档** ✗✗ ✓✓。"""


def _markdown_files() -> list[Path]:
    """**仓库里所有的 Markdown** ✓✓--**除了依赖与构建产物** ✓✓ ✓✓。

    Returns:
        文件路径列表 ✓✓。
    """
    return [
        path
        for path in sorted(_ROOT.rglob("*.md"))
        if not any(part in _SKIP_DIRS for part in path.parts)
    ]


def _broken(markdown: Path) -> list[str]:
    """**这个文件里断了的相对链接** ✓✓。

    Args:
        markdown: Markdown 文件 ✓✓。

    Returns:
        断链的目标 ✓✓--**空列表表示都通** ✓✓ ✓✓。
    """
    text = markdown.read_text(encoding="utf-8", errors="ignore")
    broken: list[str] = []
    for match in _LINK.finditer(text):
        target = match.group(1).strip("<>")
        if target.startswith(("http://", "https://", "mailto:", "#")):
            continue
        path_part = target.split("#", 1)[0]
        if not path_part:
            continue
        if not (markdown.parent / path_part).exists():
            broken.append(target)
    return broken


def test_the_repository_has_markdown_to_check() -> None:
    """**仓库里确实有文档** ✓✓--**否则这个测试就是空的** ✗✗ ✓✓。

    Raises:
        AssertionError: 一份 Markdown 都没有 ✗✗ ✓✓。
    """
    files = _markdown_files()

    assert len(files) > 50, f"只找到 {len(files)} 份文档——扫描规则不对"


@pytest.mark.parametrize("markdown", _markdown_files(), ids=lambda path: str(path.name))
def test_every_relative_link_resolves(markdown: Path) -> None:
    """**相对链接指向的文件要存在** ✓✓--**断了就是断了** ✗✗ ✓✓。

    **锚点不查** ✗✗--**GitHub 的锚点规则太琐碎** ✗✗--**查了会天天误报** ✗✗ ✓✓。

    Args:
        markdown: Markdown 文件 ✓✓。

    Raises:
        AssertionError: 有断链 ✗✗ ✓✓。
    """
    broken = _broken(markdown)

    assert broken == [], f"{markdown.relative_to(_ROOT)} 里的断链：{broken}"
