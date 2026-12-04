"""界面的真浏览器测试（Day 71 · ADR-0076 · P5-4）。

**为什么要有这个文件** ✓✓--**Day 67 上了认证，界面没跟着改** ✗✗--**页面发得
出来、接口全 401** ✗✗--**看板一片空白** ✗✗--**而没有任何一条测试发现它**
✗✗ ✓✓。

**为什么之前没发现** ✗✗：

- **测试测的是 API** ✓✓--**界面从来没进过测试** ✗✗--**它是在浏览器里点的**
  ✗✗ ✓✓；
- **「页面能打开」不等于「页面有数据」** ✗✗ ✓✓；
- **401 不是 500** ✗✗--**服务端没坏** ✗✗--**「服务好好的」让人以为「界面好好的」
  ** ✗✗ ✓✓。

**所以这里用真浏览器** ✓✓--**真的 HTTP** ✓✓--**真的点** ✓✓--**真的看渲染
出来的文字** ✓✓ ✓✓。

**测五件事** ✓✓：

1. **登记学习者** ✓✓--**页面认出它** ✓✓--**目标列表真的加载了** ✓✓--**这是
   Day 70 那个洞的回归测试** ✓✓ ✓✓；
2. **看板显示到期复习** ✓✓--**带名字、带到期时刻、带为什么** ✓✓ ✓✓；
3. **没凭证时页面要说人话** ✓✓--**不是只丢一个错误码** ✓✓ ✓✓；
4. **六个页面都没有失败的请求** ✓✓--**401 也算失败** ✗✗ ✓✓；
5. **六个页面都没有 JS 报错** ✓✓--**语法错、事件没绑上都在这里露出来** ✓✓ ✓✓。

**没有浏览器就跳过** ✓✓--**本地没装浏览器的人不该被这个挡住** ✓✓--**但 CI 里
必须真跑** ✗✗--**``AGLC_REQUIRE_BROWSER=1`` 时缺浏览器就红** ✗✗--**跳过去
等于 CI 里又没有界面覆盖** ✗✗--**那正是要补的那个洞** ✗✗ ✓✓。
"""

from __future__ import annotations

import json
import os
import threading
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any

import httpx
import pytest

from agent_learning_coach.api.app import create_app

AT = 1_700_000_000.0
"""固定时刻 ✓✓--**测试不读真实时钟** ✓✓--**但界面用的是浏览器时钟** ✗✗--**所以
造数据要用「现在」** ✓✓ ✓✓。"""

_PAGES = (
    "index.html",
    "diagnosis.html",
    "plan.html",
    "progress.html",
    "session.html",
    "dashboard.html",
)
"""**六个页面** ✓✓--**与 ``tests/test_ui.py`` 的一致** ✓✓ ✓✓。"""

_REQUIRE_BROWSER = os.environ.get("AGLC_REQUIRE_BROWSER") == "1"
"""**CI 里要求真跑** ✓✓--**缺浏览器就红，不能跳** ✗✗ ✓✓。"""


def _playwright() -> Any:
    """**拿到 playwright** ✓✓--**没有就跳过** ✓✓--**CI 里就红** ✗✗ ✓✓。

    Returns:
        playwright 模块 ✓✓。

    Raises:
        pytest.Failed: CI 里缺 playwright ✗✗--**不能跳** ✗✗ ✓✓。
    """
    try:
        from playwright import sync_api  # 可选依赖，按需导入
    except ImportError as exc:  # pragma: no cover -- 只在没装浏览器组时走到
        if _REQUIRE_BROWSER:
            pytest.fail(f"CI 要求界面测试，但 playwright 没装：{exc}")
        pytest.skip("没装 playwright，跳过界面测试")
    return sync_api


@dataclass
class Screen:
    """**一个浏览器页面** ✓✓--**连同它收到的错误** ✓✓。

    **错误有两类** ✓✓--**页面自己抛的** ✓✓（``pageerror`` ✓✓）与**请求失败
    的** ✓✓（``4xx`` / ``5xx`` ✓✓）--**401 也在里面** ✗✗ ✓✓。
    """

    page: Any
    """Playwright 的页面 ✓✓。"""

    failures: list[str] = field(default_factory=list)
    """**这个页面遇到的问题** ✓✓--**空列表才是干净的** ✓✓ ✓✓。"""


def _watch(screen: Screen) -> None:
    """**盯着这个页面** ✓✓--**把两类问题都记下来** ✓✓ ✓✓。

    **请求失败算问题** ✗✗--**401 也是** ✗✗--**那正是 Day 70 那个洞的样子**
    ✗✗ ✓✓。

    **图标那条不算** ✗✗--**浏览器会自己去要 ``/favicon.ico``** ✗✗--**它跟界面
    没关系** ✗✗ ✓✓。

    Args:
        screen: 页面与它的错误清单 ✓✓。
    """

    def on_response(response: Any) -> None:
        """**一个请求回来了** ✓✓。

        Args:
            response: 响应 ✓✓。
        """
        if response.status >= 400 and not response.url.endswith("/favicon.ico"):
            screen.failures.append(f"{response.status} {response.url}")

    def on_page_error(error: Any) -> None:
        """**页面自己抛了** ✓✓。

        Args:
            error: 异常 ✓✓。
        """
        screen.failures.append(f"JS 报错：{error}")

    screen.page.on("response", on_response)
    screen.page.on("pageerror", on_page_error)


@pytest.fixture(scope="module")
def base_url() -> Iterator[str]:
    """**起一个真的 HTTP 服务** ✓✓--**浏览器要真的 HTTP** ✗✗--**TestClient
    不是浏览器** ✗✗ ✓✓。

    **端口用 0** ✓✓--**让操作系统给一个空着的端口** ✓✓--**并行跑的时候不会
    撞车** ✓✓ ✓✓。

    Yields:
        服务根地址 ✓✓。
    """
    import uvicorn  # 只在真跑界面测试时需要

    server = uvicorn.Server(
        uvicorn.Config(
            create_app(),
            host="127.0.0.1",
            port=0,
            log_level="warning",
        ),
    )
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 30
    while not server.started and time.monotonic() < deadline:
        time.sleep(0.05)
    assert server.started, "服务没起来"
    port = server.servers[0].sockets[0].getsockname()[1]
    try:
        yield f"http://127.0.0.1:{port}"
    finally:
        server.should_exit = True
        thread.join(timeout=30)


@pytest.fixture(scope="module")
def browser() -> Iterator[Any]:
    """**起一个真浏览器** ✓✓--**无头 Chromium** ✓✓ ✓✓。

    **装了 playwright 不等于装了浏览器** ✗✗--**浏览器本体要单独下** ✗✗--
    **没下就跳过** ✓✓--**CI 里要红** ✗✗ ✓✓。

    Yields:
        浏览器 ✓✓。
    """
    module = _playwright()
    with module.sync_playwright() as instance:
        try:
            instance_browser = instance.chromium.launch()
        except Exception as exc:  # pragma: no cover -- 只在没下浏览器时走到
            if _REQUIRE_BROWSER:
                pytest.fail(f"CI 要求浏览器，但 Chromium 起不来：{exc}")
            pytest.skip(f"没下浏览器本体，跳过界面测试：{exc}")
        try:
            yield instance_browser
        finally:
            instance_browser.close()


@pytest.fixture
def screen(browser: Any) -> Iterator[Screen]:
    """**开一个页面** ✓✓--**每个用例一个干净的页面** ✓✓ ✓✓。

    Yields:
        页面与它的错误清单 ✓✓。
    """
    context = browser.new_context()
    page = context.new_page()
    result = Screen(page=page)
    _watch(result)
    try:
        yield result
    finally:
        context.close()


def _register(page: Any, base: str) -> tuple[str, str]:
    """**在浏览器里登记一个学习者** ✓✓--**就像一个人那样做** ✓✓ ✓✓。

    **凭证是登记那一刻给的** ✓✓--**界面把它存下来了** ✓✓--**所以这里能拿到**
    ✓✓ ✓✓。

    Args:
        page: 浏览器页面 ✓✓。
        base: 服务根地址 ✓✓。

    Returns:
        学习者标识与明文凭证 ✓✓。
    """
    page.goto(f"{base}/ui/index.html")
    page.fill("#learner-name", "小林")
    page.click("#register-learner")
    # **等登记真的做完** ✓✓--**「#current-learner」一开始就在** ✗✗--**不等那句
    # 提示就会读到登记之前的样子** ✗✗ ✓✓。
    page.wait_for_selector("#message .notice:has-text('登记好了')")
    learner_id = page.evaluate("() => localStorage.getItem('aglc.learner')")
    api_key = page.evaluate("() => localStorage.getItem('aglc.apikey')")
    assert learner_id, "界面没记住学习者"
    assert api_key, "界面没记住凭证"
    return str(learner_id), str(api_key)


def _seed_review(base: str, learner_id: str, api_key: str, *, at: float) -> str:
    """**造一份「两周前学会」的进度** ✓✓--**这样复习才到期** ✓✓ ✓✓。

    **走的是诊断 → 进度 → 计划那一步** ✓✓（ADR-0027 ✓✓）--**诊断把点判成
    「会」，计划那一步同步进度** ✓✓--**学会的时刻就是诊断的时刻** ✓✓ ✓✓。

    Args:
        base: 服务根地址 ✓✓。
        learner_id: 学习者标识 ✓✓。
        api_key: 明文凭证 ✓✓。
        at: 诊断的时刻（epoch 秒） ✓✓。

    Returns:
        课程标识 ✓✓。
    """
    headers = {"Authorization": f"Bearer {api_key}"}
    with httpx.Client(base_url=f"{base}/api/v1", timeout=30) as client:
        course = client.post(
            "/courses",
            json={
                "title": "Python 基础",
                "points": [
                    {"id": "k1", "title": "作用域", "summary": "会解释作用域"},
                    {"id": "k2", "title": "闭包", "summary": "会解释闭包"},
                ],
            },
        )
        course.raise_for_status()
        course_id = str(course.json()["id"])

        goal = client.post(
            "/goals",
            headers=headers,
            json={
                "learner_id": learner_id,
                "course_id": course_id,
                "statement": "掌握作用域",
                "outcomes": ["能解释作用域"],
                "requirements": [{"point_id": "k1", "outcome": "能解释作用域"}],
                "daily_effort": {"minutes_per_day": 30},
            },
        )
        goal.raise_for_status()
        goal_id = str(goal.json()["id"])

        client.post(
            f"/goals/{goal_id}/transitions",
            headers=headers,
            json={"action": "activate", "reason": "诊断已完成", "at": at},
        ).raise_for_status()

        exercise = client.post(
            f"/goals/{goal_id}/exercises",
            headers=headers,
            json={
                "prompt": "x = 1 在函数外能访问到吗？",
                "point_id": "k1",
                "expected_answer": "不能",
            },
        )
        exercise.raise_for_status()

        client.post(
            f"/goals/{goal_id}/diagnoses",
            headers=headers,
            json={
                "at": at,
                "verdicts": [
                    {
                        "point_id": "k1",
                        "verdict": "known",
                        "reason": "自评：对",
                        "evidence": [
                            {
                                "exercise_id": str(exercise.json()["id"]),
                                "answer": "不能",
                                "grading": "correct",
                            },
                        ],
                    },
                ],
                "unmapped_evidence": [],
            },
        ).raise_for_status()

        client.post(
            f"/goals/{goal_id}/plan",
            headers=headers,
            params={"reason": "首次规划", "at": str(at)},
        ).raise_for_status()
    return course_id


# --- 凭证链路 -------------------------------------------------------------


def test_registering_a_learner_makes_the_page_work(screen: Screen, base_url: str) -> None:
    """**登记学习者之后页面就能用了** ✓✓--**这是 Day 70 那个洞的回归测试** ✓✓。

    **凭证存下来了** ✓✓--**之后的请求才带得上** ✓✓--**带不上就全是 401**
    ✗✗--**而 401 在页面上只是一条不起眼的错误** ✗✗ ✓✓。

    Args:
        screen: 浏览器页面 ✓✓。
        base_url: 服务根地址 ✓✓。
    """
    screen.page.goto(f"{base_url}/ui/index.html")
    screen.page.fill("#learner-name", "小林")
    screen.page.click("#register-learner")
    screen.page.wait_for_selector("#message .notice:has-text('登记好了')")

    assert screen.page.locator("#message .error").count() == 0, (
        "登记之后还有报错：" + screen.page.locator("#message").inner_text()
    )
    assert screen.failures == []
    assert "当前学习者" in screen.page.locator("#current-learner").inner_text()


def test_the_page_says_what_to_do_without_a_key(screen: Screen, base_url: str) -> None:
    """**没凭证的时候要说人话** ✓✓--**不是只丢一个错误码** ✓✓ ✓✓。

    **这个浏览器没有那个学习者的密钥** ✗✗--**学习者该知道下一步做什么** ✗✗
    ✓✓。

    Args:
        screen: 浏览器页面 ✓✓。
        base_url: 服务根地址 ✓✓。
    """
    screen.page.goto(f"{base_url}/ui/dashboard.html")
    screen.page.fill("#learner-id", "learner-someone")
    screen.page.fill("#course-id", "course-someone")
    screen.page.click("#load")
    screen.page.wait_for_selector("#message .error")

    message = screen.page.locator("#message").inner_text()
    assert "凭证" in message
    assert "登记" in message


# --- 看板 -----------------------------------------------------------------


def test_the_board_shows_the_reviews_that_are_due(screen: Screen, base_url: str) -> None:
    """**看板把到期复习显示出来** ✓✓--**带名字、带时刻、带为什么** ✓✓ ✓✓。

    **数据是造出来的** ✓✓--**界面只看它渲染出什么** ✓✓--**渲染对了，界面就是
    对的** ✓✓ ✓✓。

    Args:
        screen: 浏览器页面 ✓✓。
        base_url: 服务根地址 ✓✓。
    """
    learner_id, api_key = _register(screen.page, base_url)
    course_id = _seed_review(
        base_url,
        learner_id,
        api_key,
        at=time.time() - 14 * 86400,
    )

    screen.page.goto(f"{base_url}/ui/dashboard.html")
    screen.page.fill("#learner-id", learner_id)
    screen.page.fill("#course-id", course_id)
    screen.page.click("#load")
    screen.page.wait_for_selector("#reviews .item-title")

    reviews = screen.page.locator("#reviews").inner_text()
    assert "作用域" in reviews
    assert "复习" in reviews
    assert screen.page.locator("#message .error").count() == 0
    assert screen.failures == []


# --- 六个页面 -------------------------------------------------------------


def test_every_page_loads_without_a_failed_request(
    screen: Screen,
    base_url: str,
) -> None:
    """**六个页面都没有失败的请求** ✓✓--**401 也不行** ✗✗ ✓✓。

    **这个浏览器带着那个学习者的凭证** ✓✓--**所以不该有 401** ✗✗ ✓✓。

    Args:
        screen: 浏览器页面 ✓✓。
        base_url: 服务根地址 ✓✓。
    """
    learner_id, api_key = _register(screen.page, base_url)
    screen.page.add_init_script(
        f"localStorage.setItem('aglc.learner', {json.dumps(learner_id)});"
        f"localStorage.setItem('aglc.apikey', {json.dumps(api_key)});",
    )

    for page in _PAGES:
        screen.page.goto(f"{base_url}/ui/{page}")
        screen.page.wait_for_load_state("networkidle")

    assert screen.failures == []


def test_every_page_loads_without_a_script_error(screen: Screen, base_url: str) -> None:
    """**六个页面都没有 JS 报错** ✓✓--**语法错、事件没绑上都在这里露出来** ✓✓。

    **Day 61 踩过这个坑** ✓✓--**看板页的脚本少了一个括号** ✗✗--**页面发得
    出来、测试也全绿** ✓✓--**但按钮点不动** ✗✗ ✓✓。

    Args:
        screen: 浏览器页面 ✓✓。
        base_url: 服务根地址 ✓✓。
    """
    for page in _PAGES:
        screen.page.goto(f"{base_url}/ui/{page}")
        screen.page.wait_for_load_state("networkidle")

    script_errors = [item for item in screen.failures if item.startswith("JS 报错")]
    assert script_errors == []
