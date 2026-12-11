"""**端点保护范围的对账** ✓✓（Day 90 · ADR-0094）。

**表是 `docs/architecture/api-protection.md`** ✓✓--**代码是应用里实际注册的路由** ✓✓--
**这两份必须一致** ✓✓：

- 代码里有、表里没有 → **新端点忘了进表** ✗✗；
- 表里有、代码里没有 → **端点删了，表没跟上** ✗✗；
- 策略不一致（表说「要凭证」而代码没有守卫、表说「开放」而代码有守卫）→
  **表或代码有一边是错的** ✗✗。

**「要不要凭证」从代码里读** ✓✓--**不是从表里的字读** ✗✗--**否则表和代码
一起错、测试还绿** ✗✗，**那就不叫对账** ✓✓。
"""

from __future__ import annotations

import inspect
import re
from pathlib import Path
from typing import Any

from fastapi.routing import APIRoute

from agent_learning_coach.api.app import create_app

_TABLE = Path(__file__).resolve().parents[1] / "docs" / "architecture" / "api-protection.md"
_GUARDS = (
    "_principal",
    "_goal_principal",
    "_session_principal",
    "_task_principal",
    "_ticket_principal",
)
_METHODS = ("GET", "POST", "PUT", "DELETE", "PATCH")


def _walk(routes: Any) -> Any:
    """**递归找 `APIRoute`** ✓✓。

    **FastAPI 新版把路由包进 `_IncludedRouter`** ✓✓--**顶层 `app.routes` 看到的是
    包装对象** ✗✗--**要顺着 `original_router.routes` 往下走** ✓✓。

    Args:
        routes: 一层路由 ✓✓。

    Yields:
        `APIRoute` ✓✓。
    """
    for route in routes:
        original = getattr(route, "original_router", None)
        if original is not None:
            yield from _walk(original.routes)
            continue
        if isinstance(route, APIRoute):
            yield route


def _guards_of(endpoint: Any) -> tuple[str, ...]:
    """**端点函数的签名里挂了哪个守卫** ✓✓。

    **`eval_str=True` 不能省** ✓✓--模块有 ``from __future__ import annotations``，
    **注解是字符串** ✗✗，不解析就取不到 `Depends` ✓✓。

    Args:
        endpoint: 端点函数 ✓✓。

    Returns:
        守卫名（按出现顺序）✓✓。
    """
    found: list[str] = []
    for param in inspect.signature(endpoint, eval_str=True).parameters.values():
        candidates: list[Any] = []
        metadata = getattr(param.annotation, "__metadata__", ())
        candidates.extend(metadata)
        if getattr(param.default, "dependency", None) is not None:
            candidates.append(param.default)
        for candidate in candidates:
            name = getattr(getattr(candidate, "dependency", None), "__name__", "")
            if name in _GUARDS and name not in found:
                found.append(name)
    return tuple(found)


def _code_endpoints() -> dict[tuple[str, str], tuple[str, ...]]:
    """**代码里实际注册的端点** ✓✓。

    Returns:
        ``{(方法, 路径): 守卫}`` ✓✓。
    """
    endpoints: dict[tuple[str, str], tuple[str, ...]] = {}
    for route in _walk(create_app().routes):
        guards = _guards_of(route.endpoint)
        for method in sorted(route.methods - {"HEAD", "OPTIONS"}):
            endpoints[(method, route.path)] = guards
    return endpoints


def _table_rows() -> dict[tuple[str, str], dict[str, str]]:
    """**表里的行** ✓✓。

    Returns:
        ``{(方法, 路径): {作用域, 凭证, 为什么, 何时重看}}`` ✓✓。
    """
    rows: dict[tuple[str, str], dict[str, str]] = {}
    for line in _TABLE.read_text(encoding="utf-8").splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) != 6 or cells[0] not in _METHODS:
            continue
        method, path = cells[0], cells[1].strip("`")
        rows[(method, path)] = {
            "scope": cells[2],
            "policy": cells[3],
            "why": cells[4],
            "when": cells[5],
        }
    return rows


def test_the_table_lists_every_endpoint_in_the_code() -> None:
    """**代码里的每个端点都在表里** ✓✓--**新端点忘了进表就红** ✗✗。"""
    code = _code_endpoints()
    table = _table_rows()

    missing = sorted(set(code) - set(table))

    assert not missing, f"代码里有、表里没有：{missing}（补进 docs/architecture/api-protection.md）"


def test_the_table_has_no_endpoints_the_code_does_not_serve() -> None:
    """**表里的每一行都真的存在** ✓✓--**端点删了、表没跟上就红** ✗✗。"""
    code = _code_endpoints()
    table = _table_rows()

    extra = sorted(set(table) - set(code))

    assert not extra, f"表里有、代码里没有：{extra}（端点删了就把表里的行删掉）"


def test_the_documented_policy_matches_the_code() -> None:
    """**表写的策略与代码里的守卫一致** ✓✓--**这是对账的核心** ✓✓。

    **表说「要凭证」** ✓✓→ **代码里必须有那个守卫** ✓✓；**表说「开放」** ✓✓→
    **代码里不许有守卫** ✓✓（**开放端点多了就是洞** ✗✗）。
    """
    code = _code_endpoints()
    table = _table_rows()
    mismatches: list[str] = []

    for key in sorted(set(code) & set(table)):
        method, path = key
        guards = code[key]
        policy = table[key]["policy"]
        guarded = re.match(r"要（`(\w+)`）", policy)
        if guarded is None and policy != "**开放**":
            mismatches.append(f"{method} {path}：表里的「凭证」一栏写的是 {policy!r}，格式不对")
            continue
        if guarded is not None:
            expected = guarded.group(1)
            if expected not in guards:
                mismatches.append(
                    f"{method} {path}：表里说要 `{expected}`，代码里的守卫是 {guards or '无'}"
                )
        elif guards:
            mismatches.append(f"{method} {path}：表里说开放，代码里却有守卫 {guards}")

    assert not mismatches, "表与代码不一致：\n" + "\n".join(mismatches)


def test_every_open_endpoint_says_why_and_when_to_revisit() -> None:
    """**每条开放端点都要写理由与「何时重看」** ✓✓。

    **空着的理由就是下一个坑** ✗✗--「忘了保护」与「有意留开」**必须分得开** ✓✓
    （ADR-0094 ✓✓）。
    """
    table = _table_rows()
    incomplete: list[str] = []

    for (method, path), row in sorted(table.items()):
        if row["policy"] != "**开放**":
            continue
        if not row["why"] or row["why"] in {"—", "-"}:
            incomplete.append(f"{method} {path}：没有写为什么开放")
        if not row["when"]:
            incomplete.append(f"{method} {path}：没有写何时重看")

    assert not incomplete, "开放端点缺理由或重看条件：\n" + "\n".join(incomplete)


def test_the_open_endpoints_are_the_ones_we_mean() -> None:
    """**开放端点就是那 9 个** ✓✓--**多一个都要在这里说清** ✗✗ ✓✓。

    **这一条把「有意留开」的清单钉死** ✓✓--**新加开放端点必须同时改这里与表** ✓✓--
    **否则测试会问「你确定？」** ✓✓。
    """
    code = _code_endpoints()
    open_endpoints = sorted(key for key, guards in code.items() if not guards)

    expected = sorted(
        [
            ("GET", "/"),
            ("GET", "/health"),
            ("POST", "/learners"),
            ("POST", "/courses"),
            ("GET", "/courses/{course_id}"),
            ("GET", "/exercises"),
            ("POST", "/exercises"),
            ("POST", "/exercises/generate"),
            ("GET", "/rubrics"),
        ]
    )

    assert open_endpoints == expected, (
        f"开放端点变了：{open_endpoints}\n多出来的每一个都要在表里写理由与重看条件，并更新这条用例"
    )
