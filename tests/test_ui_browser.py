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
import re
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


@pytest.fixture
def base_url() -> Iterator[str]:
    """**起一个真的 HTTP 服务** ✓✓--**浏览器要真的 HTTP** ✗✗--**TestClient
    不是浏览器** ✗✗ ✓✓。

    **端口用 0** ✓✓--**让操作系统给一个空着的端口** ✓✓--**并行跑的时候不会
    撞车** ✓✓ ✓✓。

    **每个用例一套干净的仓储** ✓✓--**共享会串味** ✗✗--**诊断题是挂在知识点上
    的** ✗✗--**上一个用例建的题，下一个用例也会看见** ✗✗--**那不是「多了一行」
    就能解释的** ✗✗ ✓✓。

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


def _open(page: Any, url: str) -> None:
    """**打开一个页面** ✓✓--**等它的模块脚本加载完** ✓✓。

    **为什么必须等** ✗✗--**页面的脚本是 ES 模块** ✗✗--**它加载完之前按钮上还没有
    事件** ✗✗--**点下去什么也不会发生** ✗✗--**而且不会报错** ✗✗--**测试就卡在
    等提示上** ✗✗ ✓✓。

    Args:
        page: 浏览器页面 ✓✓。
        url: 要打开的地址 ✓✓。
    """
    page.goto(url)
    page.wait_for_load_state("load")


def _open_with_context(page: Any, base: str, name: str) -> None:
    """**先回学习台（它会选中目标并记住），再打开那一页** ✓✓。

    **五页的身份不再问第二遍** ✓✓--**上下文从学习台来** ✓✓--**所以进页之前
    先让学习台把目标记住** ✓✓ ✓✓。

    Args:
        page: 浏览器页面 ✓✓。
        base: 服务根地址 ✓✓。
        name: 页面文件名 ✓✓。
    """
    _open(page, f"{base}/ui/index.html")
    page.wait_for_selector("#rail li")
    _open(page, f"{base}/ui/{name}")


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
    _open(page, f"{base}/ui/index.html")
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


def _seed_attempts(
    base: str,
    learner_id: str,
    api_key: str,
    course_id: str,
    *,
    at: float,
) -> None:
    """**造两次作答** ✓✓--**先错后对** ✓✓--**两次之间有先后** ✓✓。

    **两次作答就是两份证据** ✓✓--**看板的时间维度从它们来** ✓✓ ✓✓。

    Args:
        base: 服务根地址 ✓✓。
        learner_id: 学习者标识 ✓✓。
        api_key: 明文凭证 ✓✓。
        course_id: 课程标识 ✓✓。
        at: 第一次作答的时刻 ✓✓。
    """
    headers = {"Authorization": f"Bearer {api_key}"}
    with httpx.Client(base_url=f"{base}/api/v1", timeout=30) as client:
        exercise = client.post(
            "/exercises",
            json={
                "course_id": course_id,
                "type": "choice",
                "prompt": "函数内的变量在函数外能访问到吗？",
                "difficulty": "basic",
                "point_ids": ["k1"],
                "choices": [{"id": "a", "text": "能"}, {"id": "b", "text": "不能"}],
                "correct_choices": ["b"],
            },
        )
        exercise.raise_for_status()
        exercise_id = str(exercise.json()["id"])
        for choice, moment in (("a", at), ("b", at + 60)):
            response = client.post(
                "/submissions",
                headers=headers,
                json={
                    "learner_id": learner_id,
                    "exercise_id": exercise_id,
                    "kind": "choices",
                    "choices": [choice],
                    "at": moment,
                },
            )
            response.raise_for_status()


def _seed_station(base: str, learner_id: str, api_key: str, *, at: float) -> tuple[str, str]:
    """**造一个「学了一半」的学习台** ✓✓--**k1 已学会且复习到期，k2 还没学** ✓✓。

    **跟 ``_seed_review`` 的区别** ✗✗--**那一份的目标只要求 k1** ✗✗--**这一份
    要求 k1 **和** k2** ✓✓--**所以计划里还剩 k2** ✓✓--**「下一步」是「要学的新
    单元」** ✓✓--**学习那一段才是当前段** ✓✓ ✓✓。

    Args:
        base: 服务根地址 ✓✓。
        learner_id: 学习者标识 ✓✓。
        api_key: 明文凭证 ✓✓。
        at: 诊断的时刻（epoch 秒） ✓✓。

    Returns:
        课程标识与目标标识 ✓✓。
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
                "statement": "掌握作用域与闭包",
                "outcomes": ["能解释作用域", "能解释闭包"],
                "requirements": [
                    {"point_id": "k1", "outcome": "能解释作用域"},
                    {"point_id": "k2", "outcome": "能解释闭包"},
                ],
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
    return course_id, goal_id


def _seed_goal_id(base: str, learner_id: str, api_key: str, course_id: str) -> str:
    """**建一个目标并给出它的标识** ✓✓--**进度页认目标标识** ✓✓ ✓✓。

    **跟 ``_seed_review`` 的那一份是两回事** ✗✗--**那一份带诊断与复习历史**
    ✗✗--**这一份只要目标** ✗✗--**「目标带着那一对」这件事本身要能单独验**
    ✗✗ ✓✓。

    Args:
        base: 服务根地址 ✓✓。
        learner_id: 学习者标识 ✓✓。
        api_key: 明文凭证 ✓✓。
        course_id: 课程标识 ✓✓。

    Returns:
        目标标识 ✓✓。
    """
    with httpx.Client(base_url=f"{base}/api/v1", timeout=30) as client:
        response = client.post(
            "/goals",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "learner_id": learner_id,
                "course_id": course_id,
                "statement": "掌握作用域",
                "outcomes": ["能解释作用域"],
                "requirements": [{"point_id": "k1", "outcome": "能解释作用域"}],
                "daily_effort": {"minutes_per_day": 30},
            },
        )
        response.raise_for_status()
    return str(response.json()["id"])


def _register_practice_exercise(base: str, api_key: str, course_id: str) -> None:
    """**登记一道练习** ✓✓--**界面里没有生成入口** ✗✗--**生成要调模型** ✗✗ ✓✓。

    **所以这一步走接口** ✓✓--**界面那部分等生成入口接上了再说** ✗✗ ✓✓。

    Args:
        base: 服务根地址 ✓✓。
        api_key: 明文凭证 ✓✓。
        course_id: 课程标识 ✓✓。
    """
    with httpx.Client(base_url=f"{base}/api/v1", timeout=30) as client:
        response = client.post(
            "/exercises",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "course_id": course_id,
                "type": "choice",
                "prompt": "函数内的变量在函数外能访问到吗？",
                "difficulty": "basic",
                "point_ids": ["k2"],
                "choices": [
                    {"id": "a", "text": "能"},
                    {"id": "b", "text": "不能"},
                ],
                "correct_choices": ["b"],
            },
        )
        response.raise_for_status()


# --- 凭证链路 -------------------------------------------------------------


def test_registering_a_learner_makes_the_page_work(screen: Screen, base_url: str) -> None:
    """**登记学习者之后页面就能用了** ✓✓--**这是 Day 70 那个洞的回归测试** ✓✓。

    **凭证存下来了** ✓✓--**之后的请求才带得上** ✓✓--**带不上就全是 401**
    ✗✗--**而 401 在页面上只是一条不起眼的错误** ✗✗ ✓✓。

    Args:
        screen: 浏览器页面 ✓✓。
        base_url: 服务根地址 ✓✓。
    """
    _open(screen.page, f"{base_url}/ui/index.html")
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

    **五页只显示一行提示，正文藏起来，也不发任何请求** ✓✓--**没凭证时去请求
    只会拿到一串 401** ✗✗ ✓✓。

    Args:
        screen: 浏览器页面 ✓✓。
        base_url: 服务根地址 ✓✓。
    """
    _open(screen.page, f"{base_url}/ui/dashboard.html")

    assert screen.page.locator("#context-empty").is_visible()
    assert not screen.page.locator("#page-body").is_visible()
    assert not screen.page.locator("#context-bar").is_visible()
    assert screen.failures == []


# --- 登录 -----------------------------------------------------------------


def test_logging_in_with_a_key_gets_you_back_in(screen: Screen, base_url: str) -> None:
    """**切换之后能用密钥登录回来** ✓✓--**这才是「登录」** ✓✓。

    **密钥只在登记那一刻给一次** ✓✓--**换台电脑就靠它** ✓✓--**没有它，这个
    浏览器什么都做不了** ✗✗ ✓✓。

    Args:
        screen: 浏览器页面 ✓✓。
        base_url: 服务根地址 ✓✓。
    """
    page = screen.page
    learner_id, api_key = _register(page, base_url)

    # **「切换」就是唯一的出口** ✓✓--**它把密钥从这台机器上抹掉** ✓✓ ✓✓。
    page.click("#switch")
    page.wait_for_selector("#message .notice:has-text('已切换')")
    assert page.evaluate("() => localStorage.getItem('aglc.apikey')") is None
    assert page.evaluate("() => localStorage.getItem('aglc.learner')") == ""

    page.fill("#api-key", api_key)
    page.click("#login")
    page.wait_for_selector("#message .notice:has-text('登录了')")

    assert page.evaluate("() => localStorage.getItem('aglc.apikey')") == api_key
    assert page.evaluate("() => localStorage.getItem('aglc.learner')") == learner_id
    assert page.locator("#message .error").count() == 0
    assert screen.failures == []


def test_a_wrong_key_does_not_take_over_the_session(
    screen: Screen,
    base_url: str,
) -> None:
    """**错的密钥不能被存成当前学习者** ✗✗--**先问再存** ✓✓ ✓✓。

    **为什么** ✗✗--**先存再问的话** ✗✗--**一把错的密钥就把原来那个学习者踢下线
    了** ✗✗--**而学习者不知道自己被顶掉了** ✗✗ ✓✓。

    Args:
        screen: 浏览器页面 ✓✓。
        base_url: 服务根地址 ✓✓。
    """
    page = screen.page
    _register(page, base_url)

    # **先切换走** ✗✗--**回到「你是谁」那张表单** ✓✓--**这时候那把密钥已经不在
    # 这台机器上了** ✓✓ ✓✓。
    page.click("#switch")
    page.wait_for_selector("#message .notice:has-text('已切换')")
    assert page.evaluate("() => localStorage.getItem('aglc.learner')") == ""
    assert page.evaluate("() => localStorage.getItem('aglc.apikey')") is None

    page.fill("#api-key", "aglc.learner-nobody.secret")
    page.click("#login")
    page.wait_for_selector("#message .error")

    # **错的密钥没有被存下** ✗✗--**这台机器上仍然没有学习者** ✓✓ ✓✓。
    assert page.evaluate("() => localStorage.getItem('aglc.learner')") == ""
    assert page.evaluate("() => localStorage.getItem('aglc.apikey')") is None


def test_the_session_page_can_generate_an_exercise(screen: Screen, base_url: str) -> None:
    """**会话页能出一道练习** ✓✓--**界面这一侧不再是「只能登记」** ✓✓ ✓✓。

    **P5-7** ✓✓--**生成器有、端点有、界面也能用** ✓✓--**不然「机制有、端点无」只是
    换了个地方** ✗✗ ✓✓。

    Args:
        screen: 浏览器页面 ✓✓。
        base_url: 服务根地址 ✓✓。
    """
    page = screen.page
    learner_id, api_key = _register(page, base_url)
    _seed_station(
        base_url,
        learner_id,
        api_key,
        at=time.time() - 14 * 86400,
    )

    _open_with_context(page, base_url, "session.html")
    page.fill("#point-id", "k1")
    page.click("#start")
    page.wait_for_selector("#session-label")
    page.click("#generate-exercise")
    page.wait_for_selector("#exercises tbody tr")

    assert "作用域" in page.locator("#exercises").inner_text()
    assert page.locator("#message .error").count() == 0
    assert screen.failures == []


def test_the_session_page_can_ask_socratically(screen: Screen, base_url: str) -> None:
    """**会话页能选苏格拉底式** ✓✓--**教练回的是一个问题** ✓✓ ✓✓。

    **这条是 P0-H 在界面这一侧的落点** ✓✓--**端点接上了不算「产品里有」** ✗✗--
    **界面上选得到才算** ✗✗ ✓✓。

    **答完之后还有回应** ✓✓--**这是 P0-J 在界面这一侧的落点** ✓✓--**只问不答
    的苏格拉底式在界面上看不出来** ✗✗ ✓✓。

    Args:
        screen: 浏览器页面 ✓✓。
        base_url: 服务根地址 ✓✓。
    """
    page = screen.page
    learner_id, api_key = _register(page, base_url)
    _seed_station(base_url, learner_id, api_key, at=time.time() - 14 * 86400)

    _open_with_context(page, base_url, "session.html")
    page.fill("#point-id", "k1")
    page.select_option("#mode", "socratic")
    page.click("#start")
    page.wait_for_selector("#session-label")

    assert "苏格拉底式" in page.locator("#session-label").inner_text()

    page.fill("#ask", "闭包是什么？")
    page.click("#ask-button")
    page.wait_for_selector("#thread .msg.coach")

    coach = page.locator("#thread .msg.coach").last.inner_text()
    assert "苏格拉底式" in coach

    # **回答上一问 → 教练按判断回应** ✓✓--**界面上看得见** ✓✓。
    page.fill("#ask", "闭包就是函数记住了外面的变量")
    page.click("#ask-button")
    page.wait_for_function("document.querySelectorAll('#thread .msg.coach').length >= 2")

    assert page.locator("#thread .msg.coach").count() == 2
    assert "苏格拉底式" in page.locator("#thread .msg.coach").last.inner_text()
    assert page.locator("#message .error").count() == 0
    assert screen.failures == []


# --- 看板 -----------------------------------------------------------------


def test_the_board_shows_the_time_dimension(screen: Screen, base_url: str) -> None:
    """**看板有时间维度** ✓✓--**一句话，不画图** ✓✓（ADR-0064 ✓✓）。

    **它说的是事实** ✓✓--**练了几次、最近什么时候、跟上次比是高了低了** ✓✓--
    **没有曲线，也没有推测** ✓✓ ✓✓。

    Args:
        screen: 浏览器页面 ✓✓。
        base_url: 服务根地址 ✓✓。
    """
    page = screen.page
    learner_id, api_key = _register(page, base_url)
    course_id, _goal_id = _seed_station(
        base_url,
        learner_id,
        api_key,
        at=time.time() - 14 * 86400,
    )
    _seed_attempts(
        base_url,
        learner_id,
        api_key,
        course_id,
        at=time.time() - 86400,
    )

    _open_with_context(page, base_url, "dashboard.html")
    page.wait_for_selector("#points .item-title")

    row = page.locator("#points tbody tr", has=page.locator(".item-title")).first
    text = row.inner_text()
    assert "练了 2 次" in text, text
    assert "比上次高了" in text, text

    assert screen.failures == []


def test_the_board_shows_the_reviews_that_are_due(screen: Screen, base_url: str) -> None:
    """**看板把到期复习显示出来** ✓✓--**带名字、带时刻、带为什么** ✓✓ ✓✓。

    **数据是造出来的** ✓✓--**界面只看它渲染出什么** ✓✓--**渲染对了，界面就是
    对的** ✓✓ ✓✓。

    Args:
        screen: 浏览器页面 ✓✓。
        base_url: 服务根地址 ✓✓。
    """
    learner_id, api_key = _register(screen.page, base_url)
    _seed_review(
        base_url,
        learner_id,
        api_key,
        at=time.time() - 14 * 86400,
    )

    _open_with_context(screen.page, base_url, "dashboard.html")
    screen.page.wait_for_selector("#reviews .item-title")

    reviews = screen.page.locator("#reviews").inner_text()
    assert "作用域" in reviews
    assert "复习" in reviews
    assert screen.page.locator("#message .error").count() == 0
    assert screen.failures == []


def test_the_due_reviews_link_to_the_session_for_that_point(
    screen: Screen,
    base_url: str,
) -> None:
    """**看板上的复习能直接开始** ✓✓--**点一下参数就都填好了** ✓✓ ✓✓。

    **以前学习者要手抄那个知识点标识** ✗✗--**换个页面抄一遍** ✗✗--**看板报了
    一个事实，学习者却没法直接去做** ✗✗ ✓✓。

    Args:
        screen: 浏览器页面 ✓✓。
        base_url: 服务根地址 ✓✓。
    """
    page = screen.page
    learner_id, api_key = _register(page, base_url)
    course_id = _seed_review(
        base_url,
        learner_id,
        api_key,
        at=time.time() - 14 * 86400,
    )

    _open_with_context(page, base_url, "dashboard.html")
    page.wait_for_selector("#reviews a")

    page.click("#reviews a")
    page.wait_for_selector("#point-id")
    assert page.input_value("#point-id") == "k1"
    assert learner_id in page.locator("#context-learner").inner_text()
    assert course_id in page.locator("#context-course").inner_text()


def test_the_diagnosis_page_shows_what_it_could_not_judge(
    screen: Screen,
    base_url: str,
) -> None:
    """**诊断页把降级显示出来** ✓✓--**「这次没测到什么」要看得见** ✓✓ ✓✓。

    **有映射缺失的证据时** ✓✓，诊断页要说「N 道题没对上考点」✗✗（P1-E ✓✓）；
    **没有降级时不出现** ✓✓ ✓✓。

    Args:
        screen: 浏览器页面 ✓✓。
        base_url: 服务根地址 ✓✓。
    """
    page = screen.page
    learner_id, api_key = _register(page, base_url)
    headers = {"Authorization": f"Bearer {api_key}"}
    with httpx.Client(base_url=f"{base_url}/api/v1", timeout=30) as client:
        course = client.post(
            "/courses",
            json={
                "title": "Python 基础",
                "points": [{"id": "k1", "title": "作用域", "summary": "会解释作用域"}],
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
            },
        )
        goal.raise_for_status()
        goal_id = str(goal.json()["id"])
        mapped = client.post(
            f"/goals/{goal_id}/exercises",
            headers=headers,
            json={
                "prompt": "变量在函数外能访问到吗？",
                "point_id": "k1",
                "expected_answer": "不能",
            },
        )
        mapped.raise_for_status()
        unmapped = client.post(
            f"/goals/{goal_id}/exercises",
            headers=headers,
            json={"prompt": "下面代码输出什么？", "expected_answer": "全局"},
        )
        unmapped.raise_for_status()
        recorded = client.post(
            f"/goals/{goal_id}/diagnoses",
            headers=headers,
            json={
                "at": time.time() - 86400,
                "verdicts": [
                    {
                        "point_id": "k1",
                        "verdict": "known",
                        "reason": "答对了",
                        "evidence": [
                            {
                                "exercise_id": mapped.json()["id"],
                                "answer": "不能",
                                "grading": "correct",
                            },
                        ],
                    },
                ],
                "unmapped_evidence": [
                    {
                        "exercise_id": unmapped.json()["id"],
                        "answer": "不知道",
                        "grading": "correct",
                    },
                ],
            },
        )
        recorded.raise_for_status()

    # **诊断页没有身份表单** ✓✓--**目标从上下文来** ✓✓（Day 84 ✓✓）。
    page.evaluate("(goal) => localStorage.setItem('aglc.goal', goal)", goal_id)
    _open(page, f"{base_url}/ui/diagnosis.html")
    page.wait_for_selector("#diagnoses .item-title")
    text = page.locator("#diagnoses").inner_text()
    assert "1 道题没对上考点" in text, text
    assert "没有计入判定" in text, text
    assert screen.failures == []


def test_the_progress_page_reads_the_context_from_the_address(
    screen: Screen,
    base_url: str,
) -> None:
    """**进度页认地址里的参数** ✓✓--**点进来就有数据** ✓✓ ✓✓。

    **以前那一条是死胡同** ✗✗--**「学习目标」页的「看进度」按钮传了参数** ✗✗，
    **而进度页根本不读** ✗✗--**点进去永远是空的** ✗✗--**学习者要自己再抄一遍
    那两个标识** ✗✗ ✗✗。

    **进度的身份是「（学习者, 课程）」这一对** ✓✓（ADR-0018 ✓✓）--**所以那
    一对就是参数** ✓✓ ✓✓。

    Args:
        screen: 浏览器页面 ✓✓。
        base_url: 服务根地址 ✓✓。
    """
    page = screen.page
    learner_id, api_key = _register(page, base_url)
    course_id = _seed_review(
        base_url,
        learner_id,
        api_key,
        at=time.time() - 14 * 86400,
    )

    _open(page, f"{base_url}/ui/progress.html?learner={learner_id}&course={course_id}")

    # **不用再点一次** ✗✗--**参数齐了就该自己加载** ✗✗ ✓✓。
    page.wait_for_selector("#progress table tbody tr")
    progress = page.locator("#progress").inner_text()
    assert "k1" in progress, progress
    assert learner_id in page.locator("#context-learner").inner_text()
    assert course_id in page.locator("#context-course").inner_text()
    assert screen.failures == []


def test_the_progress_page_also_takes_a_goal(screen: Screen, base_url: str) -> None:
    """**进度页也认目标标识** ✓✓--**计划页只有目标** ✓✓--**它也要能过去** ✓✓ ✓✓。

    **目标正好带着「（学习者, 课程）」这一对** ✓✓--**所以问它一次就够了**
    ✓✓ ✓✓。

    Args:
        screen: 浏览器页面 ✓✓。
        base_url: 服务根地址 ✓✓。
    """
    page = screen.page
    learner_id, api_key = _register(page, base_url)
    course_id = _seed_review(
        base_url,
        learner_id,
        api_key,
        at=time.time() - 14 * 86400,
    )
    goal_id = _seed_goal_id(base_url, learner_id, api_key, course_id)

    _open(page, f"{base_url}/ui/progress.html?goal={goal_id}")
    page.wait_for_selector("#progress table tbody tr")
    assert learner_id in page.locator("#context-learner").inner_text()
    assert course_id in page.locator("#context-course").inner_text()
    assert screen.failures == []


def test_the_links_to_the_progress_page_carry_the_context(
    screen: Screen,
    base_url: str,
) -> None:
    """**通往进度页的链接都带着上下文** ✓✓--**点进去不用再填一遍** ✓✓ ✓✓。

    **「点进去看到的是空的」就是死胡同** ✗✗--**页面已经知道是谁、哪门课了**
    ✗✗--**链接就该带过去** ✗✗ ✓✓。

    Args:
        screen: 浏览器页面 ✓✓。
        base_url: 服务根地址 ✓✓。
    """
    page = screen.page
    learner_id, api_key = _register(page, base_url)
    course_id = _seed_review(
        base_url,
        learner_id,
        api_key,
        at=time.time() - 14 * 86400,
    )

    # **「学习台」页的「看进度」按钮** ✓✓--**它手里有课程标识** ✓✓。
    _open(page, f"{base_url}/ui/index.html")
    page.click("#goals button:has-text('看进度')")
    page.wait_for_selector("#progress table tbody tr")
    assert learner_id in page.locator("#context-learner").inner_text()
    assert course_id in page.locator("#context-course").inner_text()

    # **会话页的上下文条** ✓✓--**它跟着链接带来的那一对走** ✓✓。
    _open(page, f"{base_url}/ui/session.html?learner={learner_id}&course={course_id}&point=k1")
    assert learner_id in page.locator("#context-learner").inner_text()
    assert course_id in page.locator("#context-course").inner_text()
    assert page.input_value("#point-id") == "k1"
    assert screen.failures == []


# --- 完整闭环 -------------------------------------------------------------


def _make_course(page: Any, base: str) -> str:
    """**建一门课** ✓✓--**表单藏在折叠区里，先把它展开** ✓✓ ✓✓。

    Args:
        page: 浏览器页面 ✓✓。
        base: 服务根地址 ✓✓。

    Returns:
        课程标识 ✓✓。
    """
    _open(page, f"{base}/ui/index.html")
    # **页面现在有两个折叠区** ✗✗--**要按标识点那个建课的** ✓✓ ✓✓。
    page.click("#course-details summary")
    page.fill("#course-title", "Python 基础")
    page.fill(
        "#course-points",
        "k1 | 作用域 | 会解释作用域\nk2 | 闭包 | 会解释闭包",
    )
    page.click("#create-course")
    page.wait_for_selector("#message .notice:has-text('课程建好了')")
    course_id = page.input_value("#course-id")
    assert course_id
    return str(course_id)


def _make_goal(page: Any) -> str:
    """**建一个目标** ✓✓--**两个点都要** ✓✓--**诊断只覆盖一个** ✓✓ ✓✓。

    Args:
        page: 浏览器页面 ✓✓。

    Returns:
        目标标识 ✓✓。
    """
    page.fill("#goal-statement", "掌握作用域与闭包")
    page.fill("#goal-outcomes", "能解释作用域\n能解释闭包")
    page.fill("#goal-requirements", "k1 | 能解释作用域\nk2 | 能解释闭包")
    page.click("#create-goal")
    page.wait_for_selector("#message .notice:has-text('目标建好了')")
    notice = page.locator("#message").inner_text()
    match = re.search(r"目标建好了（(.+?)）", notice)
    assert match, notice
    return str(match.group(1))


def _activate_goal(page: Any) -> None:
    """**激活它** ✓✓--**草稿不能规划** ✓✓ ✓✓。

    Args:
        page: 浏览器页面 ✓✓。
    """
    page.click("#goals button:has-text('激活它')")
    page.wait_for_selector("#message .notice:has-text('状态改了')")


def _diagnose(page: Any, base: str) -> None:
    """**做一次诊断** ✓✓--**加一道题、答它、提交** ✓✓ ✓✓。

    **答「对」** ✓✓--**所以这个点被判成「会」** ✓✓--**计划那一步会把它同步进
    进度** ✓✓（ADR-0027 ✓✓）✓✓。

    Args:
        page: 浏览器页面 ✓✓。
        base: 服务根地址 ✓✓。
    """
    _open_with_context(page, base, "diagnosis.html")
    page.wait_for_selector("#exercises")
    page.click("main details summary")
    page.fill("#ex-point", "k1")
    page.fill("#ex-prompt", "x = 1 在函数外能访问到吗？")
    page.fill("#ex-answer", "不能")
    page.click("#create-exercise")
    page.wait_for_selector("#message .notice:has-text('题加好了')")
    # **等表格真的重画完再填** ✓✓--**加完题会重新渲染** ✗✗--**提示先出来、表格
    # 后换** ✗✗--**填到旧输入框上等于没填** ✗✗--**那一步会「至少答一道题」**
    # ✗✗--**所以等行数对上，不等「有行」** ✗✗--**旧表格本来就有行** ✗✗ ✓✓。
    page.wait_for_function("() => document.querySelectorAll('#exercises tbody tr').length === 1")
    page.fill("#exercises tbody tr:first-child td:nth-child(3) input", "不能")
    page.select_option("#exercises tbody tr:first-child td:nth-child(4) select", "correct")
    page.click("#record")
    page.wait_for_selector("#message .notice:has-text('诊断记下了')")


def _make_plan(page: Any, base: str) -> str:
    """**排一份计划** ✓✓--**诊断 → 进度 → 计划是一步** ✓✓（ADR-0027 ✓✓）✓✓。

    **k1 已经会了** ✓✓--**所以计划里只剩 k2** ✓✓--**范围 = 要求的点 − 已学会**
    ✓✓（ADR-0024 ✓✓）✓✓。

    Args:
        page: 浏览器页面 ✓✓。
        base: 服务根地址 ✓✓。

    Returns:
        计划的文字 ✓✓。
    """
    _open_with_context(page, base, "plan.html")
    page.click("#generate")
    page.wait_for_selector("#plan table tbody tr")
    plan = page.locator("#plan").inner_text()
    assert "闭包" in plan, plan
    assert "作用域" not in plan, plan
    # **估时标成「约」** ✓✓--**估出来的不是承诺** ✓✓（P1-F ✓✓）✓✓。
    tooltip = page.locator(".unit-bar").first.get_attribute("title") or ""
    assert "约" in tooltip and "分钟" in tooltip, tooltip
    return str(plan)


def _practice(page: Any, base: str) -> None:
    """**做一道练习** ✓✓--**会话 → 选题 → 作答 → 反馈** ✓✓ ✓✓。

    Args:
        page: 浏览器页面 ✓✓。
        base: 服务根地址 ✓✓。
    """
    _open_with_context(page, base, "session.html")
    page.fill("#point-id", "k2")
    page.click("#start")
    page.wait_for_selector("#exercises button:has-text('做这道')")
    page.click("#exercises button:has-text('做这道')")
    page.wait_for_selector("#exercise-detail input[type='radio']")
    page.check("#exercise-detail input[type='radio']")
    page.click("#submit-answer")
    page.wait_for_selector("#feedback .item-title, #feedback p:not(.empty)")


def _read_board(page: Any, base: str) -> tuple[str, str]:
    """**看一屏看板** ✓✓--**知识点那一段与下一步** ✓✓ ✓✓。

    Args:
        page: 浏览器页面 ✓✓。
        base: 服务根地址 ✓✓。

    Returns:
        知识点那一段的文字与下一步的文字 ✓✓。
    """
    _open_with_context(page, base, "dashboard.html")
    page.wait_for_selector("#points .item-title")
    return (
        page.locator("#points").inner_text(),
        page.locator("#next-step").inner_text(),
    )


def test_a_learner_can_walk_the_whole_loop(screen: Screen, base_url: str) -> None:
    """**一个人能在界面里走完整条闭环** ✓✓--**这是验收标准，不是接口清单** ✓✓。

    **九步** ✓✓--**登记 → 建课 → 建目标 → 激活 → 诊断 → 计划 → 练习 → 作答 →
    看板** ✓✓ ✓✓。

    **为什么要有这一条** ✓✓--**「接口都通」不等于「学习者走得完」** ✗✗--**这条
    走的是界面** ✓✓--**每一步都是真的点** ✓✓ ✓✓。

    **练习那一步是登记的,不是生成的** ✗✗--**生成要调模型** ✗✗--**界面里没有
    生成入口** ✗✗--**那是已知欠账** ✗✗（Day 60 主题笔记 §八 ✓✓）✓✓。

    Args:
        screen: 浏览器页面 ✓✓。
        base_url: 服务根地址 ✓✓。
    """
    page = screen.page

    # 1. 登记学习者——凭证就在这一刻拿到。
    _, api_key = _register(page, base_url)

    # 2. 建课 → 3. 建目标 → 4. 激活。
    course_id = _make_course(page, base_url)
    _make_goal(page)
    _activate_goal(page)

    # 5. 诊断 → 6. 计划。
    _diagnose(page, base_url)
    _make_plan(page, base_url)

    # 7. 练习（登记的）→ 8. 作答与反馈。
    _register_practice_exercise(base_url, api_key, course_id)
    _practice(page, base_url)

    # 9. 看板——一屏看完。
    board, next_step = _read_board(page, base_url)
    assert "已学会" in board, board
    assert "未开始" in board, board
    # **下一步是还没学会的那个** ✓✓--**计划是快照，进度会往前走** ✓✓ ✓✓。
    assert "闭包" in next_step, next_step
    assert screen.failures == []


# --- 六个页面 -------------------------------------------------------------


# --- 首页学习台 ----------------------------------------------------------


def test_the_home_page_shows_the_whole_loop_on_one_screen(
    screen: Screen,
    base_url: str,
) -> None:
    """**首页一屏给出整个闭环** ✓✓--**这是第一期验收的第 1 条** ✓✓。

    **六段导轨、下一步、到期复习、刚发生了什么、知识点与薄弱点** ✓✓--**全在一屏**
    ✓✓--**学习者不用自己在六页之间找** ✗✗ ✓✓。

    Args:
        screen: 浏览器页面 ✓✓。
        base_url: 服务根地址 ✓✓。
    """
    page = screen.page
    learner_id, api_key = _register(page, base_url)
    course_id, goal_id = _seed_station(
        base_url,
        learner_id,
        api_key,
        at=time.time() - 14 * 86400,
    )

    _open(page, f"{base_url}/ui/index.html")
    page.wait_for_selector("#rail li.current")

    assert "当前学习者" in page.locator("#current-learner").inner_text()
    assert page.input_value("#goal-select") == goal_id
    assert course_id in page.locator("#goal-course").inner_text()

    # **六段各一段** ✓✓--**诊断与计划已经走过，学习是当前段** ✓✓ ✓✓。
    assert page.locator("#rail li").count() == 6
    assert page.locator("#rail li.done").count() == 2
    assert "学习" in page.locator("#rail li.current").inner_text()
    assert page.locator("#rail li.todo").count() == 3

    # **下一步是还没学会的那个** ✓✓--**它在旅程第三步里** ✓✓（ADR-0090）--
    # **「去会话页学它」带上学习者与课程** ✓✓ ✓✓。
    assert "闭包" in page.locator("#journey-next").inner_text()
    assert page.locator("#next-block").count() == 0
    href = page.locator("#start-link").get_attribute("href") or ""
    assert "learner=" in href, href
    assert "course=" in href, href
    assert "point=" not in href, href

    # **到期复习能直接开始** ✓✓--**链接带着那个知识点** ✓✓ ✓✓。
    assert "作用域" in page.locator("#reviews").inner_text()
    review_href = page.locator("#reviews a.review-start").first.get_attribute("href") or ""
    assert "point=k1" in review_href, review_href

    assert "第 1 版" in page.locator("#changes").inner_text()

    # **知识点那一段是紧凑的** ✓✓--**一个已学会，一个还没开始** ✓✓ ✓✓。
    points = page.locator("#points").inner_text()
    assert "已学会" in points, points
    assert "未开始" in points, points
    assert page.locator("#weaknesses").count() == 1
    assert screen.failures == []


def test_the_home_page_asks_who_you_are_only_once(
    screen: Screen,
    base_url: str,
) -> None:
    """**身份只问一次** ✓✓--**这是第一期验收的第 2 条** ✓✓。

    **没有凭证就出登记表单** ✓✓--**有了就只显示「当前学习者 + 切换」** ✓✓--
    **六页各问一遍是白问** ✗✗ ✓✓。

    Args:
        screen: 浏览器页面 ✓✓。
        base_url: 服务根地址 ✓✓。
    """
    page = screen.page
    _open(page, f"{base_url}/ui/index.html")

    assert page.locator("#register-form").is_visible()
    assert not page.locator("#identity-bar").is_visible()
    assert not page.locator("#station").is_visible()

    page.fill("#learner-name", "小林")
    page.click("#register-learner")
    page.wait_for_selector("#message .notice:has-text('登记好了')")

    assert not page.locator("#register-form").is_visible()
    assert page.locator("#identity-bar").is_visible()
    assert page.locator("#switch").is_visible()

    # **切换** ✓✓--**把这台机器上记着的都抹掉** ✓✓--**目标也算** ✓✓ ✓✓。
    page.click("#switch")
    page.wait_for_selector("#message .notice:has-text('已切换')")

    assert page.evaluate("() => localStorage.getItem('aglc.goal')") in (None, "")
    assert page.locator("#register-form").is_visible()
    assert screen.failures == []


def test_the_home_links_start_the_session_without_starting_it(
    screen: Screen,
    base_url: str,
) -> None:
    """**链接把人送到会话页，但不替他开会话** ✓✓--**验收第 3 条** ✓✓。

    **会话有副作用** ✗✗--**建记录、教练答一句** ✗✗--**自动开始就是替学习者做
    决定** ✗✗ ✓✓。

    Args:
        screen: 浏览器页面 ✓✓。
        base_url: 服务根地址 ✓✓。
    """
    page = screen.page
    learner_id, api_key = _register(page, base_url)
    _seed_station(
        base_url,
        learner_id,
        api_key,
        at=time.time() - 14 * 86400,
    )

    _open(page, f"{base_url}/ui/index.html")
    page.wait_for_selector("#start-link")
    page.click("#start-link")
    page.wait_for_selector("#start")

    assert "session.html" in page.url, page.url
    assert "learner=" in page.url, page.url
    assert "course=" in page.url, page.url
    # **没有自动开始** ✓✓--**会话标签是空的** ✓✓ ✓✓。
    assert page.locator("#session-label").inner_text().strip() == ""

    # **复习那条链接把知识点也带上** ✓✓--**不用手抄那个标识** ✗✗ ✓✓。
    _open(page, f"{base_url}/ui/index.html")
    page.wait_for_selector("#reviews a.review-start")
    page.click("#reviews a.review-start")
    page.wait_for_selector("#point-id")

    assert page.input_value("#point-id") == "k1"
    assert page.locator("#session-label").inner_text().strip() == ""
    assert screen.failures == []


def test_the_six_old_urls_still_work_without_redirects(
    screen: Screen,
    base_url: str,
) -> None:
    """**六个旧地址都还在** ✓✓--**这是第一期验收的第 4 条** ✓✓。

    **不重定向** ✓✓--**重定向了就是「旧地址没了」** ✗✗--**演示指南与 CI 都在点
    这些地址** ✗✗ ✓✓。

    Args:
        screen: 浏览器页面 ✓✓。
        base_url: 服务根地址 ✓✓。
    """
    page = screen.page
    learner_id, api_key = _register(page, base_url)
    page.add_init_script(
        f"localStorage.setItem('aglc.learner', {json.dumps(learner_id)});"
        f"localStorage.setItem('aglc.apikey', {json.dumps(api_key)});",
    )

    for name in _PAGES:
        _open(page, f"{base_url}/ui/{name}")
        page.wait_for_load_state("networkidle")
        assert page.url.endswith(f"/ui/{name}"), page.url

    assert screen.failures == []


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
        _open(screen.page, f"{base_url}/ui/{page}")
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
        _open(screen.page, f"{base_url}/ui/{page}")
        screen.page.wait_for_load_state("networkidle")

    script_errors = [item for item in screen.failures if item.startswith("JS 报错")]
    assert script_errors == []


# --- 五页的只读上下文条（第二期 · ADR-0088）------------------------------

_FIVE_PAGES = (
    "diagnosis.html",
    "plan.html",
    "progress.html",
    "session.html",
    "dashboard.html",
)
"""**除首页以外的五页** ✓✓--**它们的身份不再问第二遍** ✓✓ ✓✓。"""


def test_the_five_pages_show_the_context_without_asking(
    screen: Screen,
    base_url: str,
) -> None:
    """**五页只读上下文条** ✓✓--**验收的第 1 条** ✓✓。

    **身份输入框全没了** ✗✗--**代之以一条只读上下文条** ✓✓--**学习者、目标、
    课程都在上面写着** ✓✓ ✓✓。

    Args:
        screen: 浏览器页面 ✓✓。
        base_url: 服务根地址 ✓✓。
    """
    page = screen.page
    learner_id, api_key = _register(page, base_url)
    course_id, goal_id = _seed_station(
        base_url,
        learner_id,
        api_key,
        at=time.time() - 14 * 86400,
    )

    for name in _FIVE_PAGES:
        _open_with_context(page, base_url, name)
        page.wait_for_selector("#context-bar")
        assert page.locator("#context-learner").inner_text().find(learner_id) >= 0
        assert page.locator("#context-course").inner_text().find(course_id) >= 0
        goal_text = page.locator("#context-goal").inner_text()
        assert goal_id in goal_text or "掌握作用域与闭包" in goal_text, goal_text
        assert page.locator("#refresh").count() == 1
        # **身份输入框一个都不剩** ✓✓--**只有一个「刷新」** ✓✓。
        assert (
            page.locator(
                "input#learner-id, input#course-id, input#goal-id, select#goal-id, #load"
            ).count()
            == 0
        )

    assert screen.failures == []


def test_the_five_pages_hide_everything_without_a_credential(
    screen: Screen,
    base_url: str,
) -> None:
    """**没凭证就只留一行提示** ✓✓--**正文藏起来，也不发请求** ✓✓--**验收的第 3 条** ✓✓。

    Args:
        screen: 浏览器页面 ✓✓。
        base_url: 服务根地址 ✓✓。
    """
    page = screen.page
    for name in _FIVE_PAGES:
        _open(page, f"{base_url}/ui/{name}")
        assert page.locator("#context-empty").is_visible()
        assert "学习台" in page.locator("#context-empty").inner_text()
        assert not page.locator("#page-body").is_visible()

    assert screen.failures == []


def test_switching_from_a_page_goes_back_to_the_station(
    screen: Screen,
    base_url: str,
) -> None:
    """**五页的「切换」回到学习台** ✓✓--**并把这台机器上记着的抹掉** ✓✓--**验收的第 4 条** ✓✓。

    Args:
        screen: 浏览器页面 ✓✓。
        base_url: 服务根地址 ✓✓。
    """
    page = screen.page
    learner_id, api_key = _register(page, base_url)
    _seed_station(
        base_url,
        learner_id,
        api_key,
        at=time.time() - 14 * 86400,
    )

    _open_with_context(page, base_url, "plan.html")
    page.wait_for_selector("#context-switch")
    page.click("#context-switch")
    page.wait_for_selector("#register-form")

    assert page.url.endswith("/ui/index.html"), page.url
    assert page.evaluate("() => localStorage.getItem('aglc.apikey')") is None
    assert page.evaluate("() => localStorage.getItem('aglc.goal')") in (None, "")
    assert screen.failures == []


def test_the_static_next_step_blocks_are_gone(
    screen: Screen,
    base_url: str,
) -> None:
    """**三页的静态「接下来」没了** ✓✓--**两个数据段还在** ✓✓--**验收的第 5 条** ✓✓。

    **进度页与看板的「接下来」是现算的事实** ✗✗--**那不是样板话** ✗✗ ✓✓。

    Args:
        screen: 浏览器页面 ✓✓。
        base_url: 服务根地址 ✓✓。
    """
    page = screen.page
    learner_id, api_key = _register(page, base_url)
    _seed_station(
        base_url,
        learner_id,
        api_key,
        at=time.time() - 14 * 86400,
    )

    for name in ("diagnosis.html", "plan.html", "session.html"):
        _open_with_context(page, base_url, name)
        assert page.locator("h2:has-text('接下来')").count() == 0, name
        assert page.locator("#progress-link").count() == 0, name

    for name in ("progress.html", "dashboard.html"):
        _open_with_context(page, base_url, name)
        assert page.locator("#next-step").count() == 1, name

    assert screen.failures == []


def test_the_rail_lives_only_on_the_home_page(
    screen: Screen,
    base_url: str,
) -> None:
    """**导轨只在首页** ✓✓--**五页带「回学习台」的链接** ✓✓--**验收的第 6 条** ✓✓。

    Args:
        screen: 浏览器页面 ✓✓。
        base_url: 服务根地址 ✓✓。
    """
    page = screen.page
    learner_id, api_key = _register(page, base_url)
    _seed_station(
        base_url,
        learner_id,
        api_key,
        at=time.time() - 14 * 86400,
    )

    for name in _FIVE_PAGES:
        _open_with_context(page, base_url, name)
        assert page.locator("#rail").count() == 0, name
        assert page.locator("#context-station").get_attribute("href") == "/ui/index.html", name

    _open(page, f"{base_url}/ui/index.html")
    page.wait_for_selector("#rail li")
    assert page.locator("#rail li").count() == 6
    assert screen.failures == []


def test_a_wrong_key_makes_a_page_say_so(screen: Screen, base_url: str) -> None:
    """**坏凭证要说人话** ✓✓--**而且留得下去学习台的出口** ✓✓--**验收的第 3 条** ✓✓。

    **401 冒上来** ✓✓--**页面自己说「凭证无效，去登记一次」** ✓✓--**同时回到
    那一行提示** ✓✓--**坏凭证也得有路走** ✗✗ ✓✓。

    Args:
        screen: 浏览器页面 ✓✓。
        base_url: 服务根地址 ✓✓。
    """
    page = screen.page
    learner_id, api_key = _register(page, base_url)
    _seed_station(
        base_url,
        learner_id,
        api_key,
        at=time.time() - 14 * 86400,
    )

    _open(page, f"{base_url}/ui/index.html")
    page.wait_for_selector("#rail li")
    page.evaluate("() => localStorage.setItem('aglc.apikey', 'aglc.learner-nobody.secret')")

    _open(page, f"{base_url}/ui/dashboard.html")
    page.wait_for_selector("#message .error")

    message = page.locator("#message").inner_text()
    assert "凭证" in message, message
    assert "登记" in message, message
    # **坏凭证也留得下出口** ✓✓--**不然学习者就卡在这儿了** ✗✗ ✓✓。
    assert page.locator("#context-empty").is_visible()


def test_refreshing_a_page_loads_it_again(screen: Screen, base_url: str) -> None:
    """**「刷新」重新解析上下文并重载** ✓✓--**不是手填** ✓✓ ✓✓。

    Args:
        screen: 浏览器页面 ✓✓。
        base_url: 服务根地址 ✓✓。
    """
    page = screen.page
    learner_id, api_key = _register(page, base_url)
    _seed_station(
        base_url,
        learner_id,
        api_key,
        at=time.time() - 14 * 86400,
    )

    _open_with_context(page, base_url, "plan.html")
    page.wait_for_selector("#plan table tbody tr")

    with page.expect_response(lambda response: "/plan/versions" in response.url):
        page.click("#refresh")

    page.wait_for_selector("#plan table tbody tr")
    assert page.locator("#context-bar").is_visible()
    assert screen.failures == []


# --- 首页的旅程（第三期 · ADR-0089）--------------------------------------


def _seed_fresh_goal(
    base: str,
    learner_id: str,
    api_key: str,
) -> tuple[str, str]:
    """**造一个「还没排好计划」的目标** ✓✓--**旅程正是为它准备的** ✓✓。

    **它要求两个点** ✓✓--**k1 判「会」、k2 判「不会」** ✓✓--**于是计划里只剩
    k2** ✓✓--**范围 = 要求的点 − 已学会** ✓✓（ADR-0024 ✓✓）✓✓。

    Args:
        base: 服务根地址 ✓✓。
        learner_id: 学习者标识 ✓✓。
        api_key: 明文凭证 ✓✓。

    Returns:
        课程标识与目标标识 ✓✓。
    """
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
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "learner_id": learner_id,
                "course_id": course_id,
                "statement": "掌握作用域与闭包",
                "outcomes": ["能解释作用域", "能解释闭包"],
                "requirements": [
                    {"point_id": "k1", "outcome": "能解释作用域"},
                    {"point_id": "k2", "outcome": "能解释闭包"},
                ],
                "daily_effort": {"minutes_per_day": 30},
            },
        )
        goal.raise_for_status()
    return course_id, str(goal.json()["id"])


def test_the_journey_shows_up_when_the_goal_has_no_plan(
    screen: Screen,
    base_url: str,
) -> None:
    """**目标没排好计划时，首页出现「旅程」** ✓✓--**验收第 1 条** ✓✓。

    **排好计划之后它还在** ✓✓--**前两步收成一行摘要、后两步可做** ✓✓
    （ADR-0090 取代了第三期的「排完让位」✓✓）✓✓。

    Args:
        screen: 浏览器页面 ✓✓。
        base_url: 服务根地址 ✓✓。
    """
    page = screen.page
    learner_id, api_key = _register(page, base_url)
    _seed_fresh_goal(base_url, learner_id, api_key)

    _open(page, f"{base_url}/ui/index.html")
    page.wait_for_selector("#journey:visible")
    assert page.locator("#journey-generate").is_visible()
    assert page.locator("#journey-plan-button").is_visible()

    # **排好计划的目标也还有旅程** ✓✓--**只是前两步收起来了** ✓✓。
    _, planned_goal_id = _seed_station(
        base_url,
        learner_id,
        api_key,
        at=time.time() - 14 * 86400,
    )
    _open(page, f"{base_url}/ui/index.html")
    # **记住那个目标再重载** ✓✓--**页面会自己选中它** ✓✓--**不手动切** ✗✗--
    # **手动切会与页面自己那次加载赛跑** ✗✗--**谁后画完谁说了算** ✗✗ ✓✓。
    page.evaluate("(id) => localStorage.setItem('aglc.goal', id)", planned_goal_id)
    _open(page, f"{base_url}/ui/index.html")
    # **等这一屏真的换成那个目标** ✓✓--**切换会重画整块** ✓✓。
    page.wait_for_function(
        "(id) => {"
        " const select = document.getElementById('goal-select');"
        " const journey = document.getElementById('journey');"
        " const practice = document.getElementById('journey-step-practice');"
        " return select.value === id"
        "   && journey !== null"
        "   && !journey.hidden"
        "   && practice !== null"
        "   && !practice.hidden;"
        "}",
        arg=planned_goal_id,
    )
    assert page.locator("#journey").is_visible()
    assert not page.locator("#journey-step-diagnose").is_visible()
    assert not page.locator("#journey-step-plan").is_visible()
    assert page.locator("#journey-plan").is_visible()
    assert screen.failures == []


def test_the_journey_generates_a_question_for_every_point(
    screen: Screen,
    base_url: str,
) -> None:
    """**旅程第一步为每个要求点生成一道题** ✓✓--**验收第 2 条** ✓✓。

    Args:
        screen: 浏览器页面 ✓✓。
        base_url: 服务根地址 ✓✓。
    """
    page = screen.page
    learner_id, api_key = _register(page, base_url)
    _seed_fresh_goal(base_url, learner_id, api_key)

    _open(page, f"{base_url}/ui/index.html")
    page.wait_for_selector("#journey:visible")
    page.click("#journey-generate")
    page.wait_for_selector("#journey-questions li")

    rows = page.locator("#journey-questions li")
    assert rows.count() == 2
    texts = rows.all_inner_texts()
    assert any("作用域" in text for text in texts), texts
    assert any("闭包" in text for text in texts), texts
    assert screen.failures == []


def test_the_journey_records_the_diagnosis(screen: Screen, base_url: str) -> None:
    """**旅程里答完能提交诊断** ✓✓--**每个点一条判定** ✓✓--**验收第 3 条** ✓✓。

    **判「会」的那条带依据** ✓✓--**「会 / 不会」没有依据会被领域层拒绝**
    ✓✓（ADR-0023 ✓✓）✓✓。

    Args:
        screen: 浏览器页面 ✓✓。
        base_url: 服务根地址 ✓✓。
    """
    page = screen.page
    learner_id, api_key = _register(page, base_url)
    course_id, goal_id = _seed_fresh_goal(base_url, learner_id, api_key)

    _open(page, f"{base_url}/ui/index.html")
    page.wait_for_selector("#journey:visible")
    page.click("#journey-generate")
    page.wait_for_selector("#journey-questions li")

    rows = page.locator("#journey-questions li")
    rows.nth(0).locator("textarea").fill("变量只在定义它的函数里可见。")
    rows.nth(0).locator("select").select_option("known")
    rows.nth(1).locator("textarea").fill("不太确定闭包是什么。")
    rows.nth(1).locator("select").select_option("gap")
    page.click("#journey-submit")
    page.wait_for_selector("#message .notice:has-text('诊断记下了')")

    with httpx.Client(base_url=f"{base_url}/api/v1", timeout=30) as client:
        response = client.get(
            f"/goals/{goal_id}/diagnoses",
            headers={"Authorization": f"Bearer {api_key}"},
        )
    response.raise_for_status()
    diagnoses = response.json()
    assert len(diagnoses) == 1
    verdicts = diagnoses[0]["verdicts"]
    assert len(verdicts) == 2
    known = [item for item in verdicts if item["verdict"] == "known"]
    assert len(known) == 1
    assert known[0]["evidence"], known
    assert screen.failures == []
    assert course_id


def test_the_journey_makes_a_plan(screen: Screen, base_url: str) -> None:
    """**旅程第二步能排计划** ✓✓--**诊断 → 进度 → 计划是一步** ✓✓--**验收第 4、5 条** ✓✓。

    **判「会」的点不进计划范围** ✓✓--**判「不会」的进** ✓✓（ADR-0024 ✓✓）✓✓。

    Args:
        screen: 浏览器页面 ✓✓。
        base_url: 服务根地址 ✓✓。
    """
    page = screen.page
    learner_id, api_key = _register(page, base_url)
    _, goal_id = _seed_fresh_goal(base_url, learner_id, api_key)

    _open(page, f"{base_url}/ui/index.html")
    page.wait_for_selector("#journey:visible")
    page.click("#journey-generate")
    page.wait_for_selector("#journey-questions li")

    rows = page.locator("#journey-questions li")
    rows.nth(0).locator("textarea").fill("变量只在定义它的函数里可见。")
    rows.nth(0).locator("select").select_option("known")
    rows.nth(1).locator("textarea").fill("不太确定闭包是什么。")
    rows.nth(1).locator("select").select_option("gap")
    page.click("#journey-submit")
    page.wait_for_selector("#message .notice:has-text('诊断记下了')")

    page.click("#journey-plan-button")
    page.wait_for_selector("#journey-plan")

    # **前两步收成一行摘要** ✓✓--**计划第几版、几个单元、去哪儿看全** ✓✓
    # （ADR-0090：不再是一段「计划排好了」的说明）✓✓。
    summary = page.locator("#journey-plan").inner_text()
    assert "诊断已提交" in summary, summary
    assert "计划第 1 版" in summary, summary
    assert "1 个单元" in summary, summary
    assert page.locator("#journey-plan a:has-text('看完整计划')").count() == 1

    # **判「会」的点不进计划范围，判「不会」的进** ✓✓--**验收第 5 条** ✓✓。
    with httpx.Client(base_url=f"{base_url}/api/v1", timeout=30) as client:
        versions = client.get(
            f"/goals/{goal_id}/plan/versions",
            headers={"Authorization": f"Bearer {api_key}"},
        )
    versions.raise_for_status()
    payload = versions.json()
    units = payload[-1]["plan"]["units"]
    assert units, payload
    assert all(unit["point_id"] != "k1" for unit in units), units
    assert any(unit["point_id"] == "k2" for unit in units), units

    # **旅程不走** ✓✓--**前两步收成一行摘要、第 3 步接管「接下来」** ✓✓
    # （ADR-0090 取代了第三期的「排完让位」✗✗）。
    assert page.locator("#journey").is_visible()
    assert not page.locator("#journey-step-diagnose").is_visible()
    assert page.locator("#journey-step-practice").is_visible()
    assert page.locator("#next-block").count() == 0

    # **导轨「诊断」「计划」两段变 done、「学习」段成为 current** ✓✓--**验收第 6 条** ✓✓。
    done = page.locator("#rail li.done")
    assert done.count() == 2, page.locator("#rail").inner_text()
    done_names = done.all_inner_texts()
    assert any("诊断" in name for name in done_names), done_names
    assert any("计划" in name for name in done_names), done_names
    current = page.locator("#rail li.current")
    assert current.count() == 1
    assert "学习" in current.inner_text()
    assert screen.failures == []


def test_the_journey_does_not_ask_who_you_are(screen: Screen, base_url: str) -> None:
    """**旅程不引入任何身份输入** ✓✓--**也不自动开始会话** ✓✓--**验收第 10 条** ✓✓。

    **会话有副作用** ✗✗--**自动开始就是替学习者做决定** ✗✗（ADR-0081 ✓✓）✓✓。

    Args:
        screen: 浏览器页面 ✓✓。
        base_url: 服务根地址 ✓✓。
    """
    page = screen.page
    learner_id, api_key = _register(page, base_url)
    _seed_fresh_goal(base_url, learner_id, api_key)

    sessions: list[str] = []
    page.on(
        "request",
        lambda request: (
            sessions.append(request.url) if request.url.endswith("/api/v1/sessions") else None
        ),
    )
    _open(page, f"{base_url}/ui/index.html")
    page.wait_for_selector("#journey:visible")
    page.click("#journey-generate")
    page.wait_for_selector("#journey-questions li")
    rows = page.locator("#journey-questions li")
    rows.nth(0).locator("textarea").fill("变量只在定义它的函数里可见。")
    rows.nth(0).locator("select").select_option("known")
    rows.nth(1).locator("textarea").fill("不太确定闭包是什么。")
    rows.nth(1).locator("select").select_option("gap")
    page.click("#journey-submit")
    page.wait_for_selector("#message .notice:has-text('诊断记下了')")
    page.click("#journey-plan-button")
    page.wait_for_selector("#journey-plan")

    # **旅程里没有身份输入** ✓✓--**它用的是学习台的上下文** ✓✓。
    assert page.locator("#journey input#learner-id, #journey input#course-id").count() == 0
    # **旅程不自动开始会话** ✓✓--**会话有副作用** ✓✓（ADR-0081 ✓✓）✓✓。
    assert sessions == []
    assert screen.failures == []


# --- 首页的旅程：练一道与看评估（第四期 · ADR-0090）---------------------


def test_the_journey_keeps_going_after_the_plan(
    screen: Screen,
    base_url: str,
) -> None:
    """**排好计划之后旅程还在** ✓✓--**前两步收成摘要、后两步可做** ✓✓。

    **ADR-0090 取代了第三期的「排完让位」** ✗✗：练习与评估只发生在计划之后，
    旅程要是走了，它们就没有地方可做了。**「接下来」并进第三步** ✓✓——
    同一个单元只说一次（ADR-0015）✓✓。

    Args:
        screen: 浏览器页面 ✓✓。
        base_url: 服务根地址 ✓✓。
    """
    page = screen.page
    learner_id, api_key = _register(page, base_url)
    _, goal_id = _seed_station(
        base_url,
        learner_id,
        api_key,
        at=time.time() - 14 * 86400,
    )

    _open(page, f"{base_url}/ui/index.html")
    page.wait_for_selector("#journey-step-practice:visible")

    assert page.locator("#journey").is_visible()
    # **前两步收成一行摘要** ✓✓--**它们不再是按钮** ✓✓。
    assert page.locator("#journey-step-diagnose").count() == 1
    assert not page.locator("#journey-step-diagnose").is_visible()
    assert not page.locator("#journey-step-plan").is_visible()
    summary = page.locator("#journey-plan").inner_text()
    assert "计划第 1 版" in summary, summary
    assert page.locator("#journey-plan a:has-text('看完整计划')").count() == 1

    # **第三步接住了「接下来」** ✓✓--**单元名、位置与时长都在这里** ✓✓；
    # **独立的那一块没了** ✓✓--**同一个单元不说两遍** ✓✓。
    assert page.locator("#next-block").count() == 0
    target = page.locator("#journey-next").inner_text()
    assert "闭包" in target, target
    assert "第" in page.locator("#journey-practice-meta").inner_text()
    assert page.locator("#journey-practice").is_enabled()
    assert "去会话页学它" in target, target

    # **第四步先给空态** ✓✓--**没作答就没有评估** ✓✓--**那不是 0 分** ✓✓。
    assert page.locator("#journey-step-assess").is_visible()
    assert "还没有作答" in page.locator("#journey-feedback").inner_text()
    assert screen.failures == []
    assert goal_id


def test_the_journey_practices_and_assesses(screen: Screen, base_url: str) -> None:
    """**旅程里能练一道并当场看到评估** ✓✓--**验收第 3、4、5 条** ✓✓。

    **题是对着看板的下一步出的** ✓✓--**不让人手抄标识** ✗✗（ADR-0081）；
    **答案不外泄** ✓✓（ADR-0063）；**提交一次服务端走完四步** ✓✓（ADR-0027）✓✓。

    Args:
        screen: 浏览器页面 ✓✓。
        base_url: 服务根地址 ✓✓。
    """
    page = screen.page
    learner_id, api_key = _register(page, base_url)
    _seed_station(
        base_url,
        learner_id,
        api_key,
        at=time.time() - 14 * 86400,
    )

    _open(page, f"{base_url}/ui/index.html")
    page.wait_for_selector("#journey-practice:visible")

    with page.expect_response(
        lambda response: "/exercises/generate" in response.url,
    ) as generated:
        page.click("#journey-practice")
    payload = generated.value.json()
    # **答案不外泄** ✓✓--**正确选项与合作答案都不发给浏览器** ✗✗ ✓✓。
    assert "correct_choices" not in payload, payload
    assert "expected_answer" not in payload, payload
    # **考的是计划里还没学会的那个点** ✓✓--**不用手抄** ✗✗ ✓✓。
    assert generated.value.request.post_data_json["point_ids"] == ["k2"]

    page.wait_for_selector("#journey-exercise .choice")
    assert "闭包" in page.locator("#journey-exercise").inner_text()
    page.locator("#journey-exercise input[type='radio']").first.check()
    page.click("#journey-submit-answer")
    page.wait_for_selector("#journey-feedback .item-title")

    feedback = page.locator("#journey-feedback").inner_text()
    assert "这次练的是「闭包」" in feedback, feedback
    assert "分" in feedback, feedback
    assert "次尝试" in feedback, feedback
    assert screen.failures == []


def test_a_right_answer_moves_the_plan_forward(
    screen: Screen,
    base_url: str,
) -> None:
    """**答对了，那个点就学会、计划往前走** ✓✓--**验收第 6、7 条** ✓✓。

    **mock 的选择题「a」是对的** ✓✓--**判定是确定的** ✓✓；答对之后
    导轨的「练习」「评估」两段一起变 done（证据与掌握度估计同源）✓✓。

    Args:
        screen: 浏览器页面 ✓✓。
        base_url: 服务根地址 ✓✓。
    """
    page = screen.page
    learner_id, api_key = _register(page, base_url)
    _seed_station(
        base_url,
        learner_id,
        api_key,
        at=time.time() - 14 * 86400,
    )

    _open(page, f"{base_url}/ui/index.html")
    page.wait_for_selector("#journey-practice:visible")
    page.click("#journey-practice")
    page.wait_for_selector("#journey-exercise .choice")
    page.check("#journey-exercise input[value='a']")
    page.click("#journey-submit-answer")
    page.wait_for_selector("#journey-feedback .item-title")

    assert "对" in page.locator("#journey-feedback .item-title").inner_text()

    # **导轨上「练习」「评估」两段变 done** ✓✓--**验收第 7 条** ✓✓。
    done = page.locator("#rail li.done").all_inner_texts()
    assert any("练习" in name for name in done), done
    assert any("评估" in name for name in done), done

    # **那个点学会、下一步前移** ✓✓--**计划里的点都学完了** ✓✓。
    page.wait_for_function(
        "() => document.getElementById('journey-next').innerText.includes('都练过了')"
    )
    row = page.locator("#points li:has-text('闭包')").inner_text()
    assert "已学会" in row, row
    assert screen.failures == []


def test_a_wrong_answer_leaves_the_progress_alone(
    screen: Screen,
    base_url: str,
) -> None:
    """**答错了不动进度，但证据与掌握度估计照样留下** ✓✓--**验收第 6 条** ✓✓。

    **证据不等于学会** ✓✓（ADR-0018）--「未开始」还是「未开始」✓✓；
    **可掌握度已经有一个估计了** ✓✓--**而那也不是 0** ✓✓（ADR-0023）✓✓。

    Args:
        screen: 浏览器页面 ✓✓。
        base_url: 服务根地址 ✓✓。
    """
    page = screen.page
    learner_id, api_key = _register(page, base_url)
    _seed_station(
        base_url,
        learner_id,
        api_key,
        at=time.time() - 14 * 86400,
    )

    _open(page, f"{base_url}/ui/index.html")
    page.wait_for_selector("#journey-practice:visible")
    page.click("#journey-practice")
    page.wait_for_selector("#journey-exercise .choice")
    page.check("#journey-exercise input[value='b']")
    page.click("#journey-submit-answer")
    page.wait_for_selector("#journey-feedback .item-title")

    assert "错" in page.locator("#journey-feedback .item-title").inner_text()

    # **进度不动** ✓✓--**那个点还是「未开始」** ✓✓。
    row = page.locator("#points li:has-text('闭包')").inner_text()
    assert "未开始" in row, row
    # **但评估留下了估计** ✓✓--**没有证据才说「还没有练习证据」** ✗✗ ✓✓。
    assert "还没有练习证据" not in row, row
    assert "%" in row, row
    assert screen.failures == []


def test_the_journey_practices_without_starting_a_session(
    screen: Screen,
    base_url: str,
) -> None:
    """**旅程里练一道不建会话** ✓✓--**验收第 8 条** ✓✓。

    **会话有副作用** ✗✗--**建记录、教练答一句** ✗✗--**旅程只做练习与评估**
    ✓✓（ADR-0081）✓✓；学习仍然在会话页 ✓✓。

    Args:
        screen: 浏览器页面 ✓✓。
        base_url: 服务根地址 ✓✓。
    """
    page = screen.page
    learner_id, api_key = _register(page, base_url)
    _seed_station(
        base_url,
        learner_id,
        api_key,
        at=time.time() - 14 * 86400,
    )

    sessions: list[str] = []
    page.on(
        "request",
        lambda request: (
            sessions.append(request.url) if request.url.endswith("/api/v1/sessions") else None
        ),
    )
    _open(page, f"{base_url}/ui/index.html")
    page.wait_for_selector("#journey-practice:visible")
    page.click("#journey-practice")
    page.wait_for_selector("#journey-exercise .choice")
    page.locator("#journey-exercise input[type='radio']").first.check()
    page.click("#journey-submit-answer")
    page.wait_for_selector("#journey-feedback .item-title")

    # **旅程里没有身份输入** ✓✓--**它用的是学习台的上下文** ✓✓。
    assert (
        page.locator(
            "#journey input#learner-id, #journey input#course-id, #journey input#goal-id"
        ).count()
        == 0
    )
    # **不自动开始会话** ✓✓--**会话有副作用** ✓✓（ADR-0081）✓✓。
    assert sessions == []
    assert screen.failures == []


def test_the_plan_page_adjusts_a_plan_through_the_event_stream(
    screen: Screen,
    base_url: str,
) -> None:
    """**计划页的调整流程走通** ✓✓--**事件流带着凭证** ✓✓（Day 89 · ADR-0093）。

    **事件流改成自己用 fetch 读** ✓✓--**EventSource 带不了 Authorization 头**
    ✗✗--**凭证进不了请求** ✗✗（ADR-0070 ✓✓）；**这一条守住「改完之后它还通」**
    ✓✓--**今天这条流没有浏览器覆盖** ✗✗ ✓✓。

    Args:
        screen: 浏览器页面 ✓✓。
        base_url: 服务根地址 ✓✓。
    """
    page = screen.page
    learner_id, api_key = _register(page, base_url)
    _seed_station(
        base_url,
        learner_id,
        api_key,
        at=time.time() - 14 * 86400,
    )

    _open_with_context(page, base_url, "plan.html")
    page.wait_for_selector("#plan table tbody tr")
    # **「调整计划」先把那一段露出来** ✓✓--**调整的入口是折叠着的** ✓✓。
    page.click("#replan")
    page.wait_for_selector("#adjust-reason:visible")
    page.fill("#adjust-reason", "最近没时间")
    page.click("#adjust-submit")

    # **事件真的流过来了** ✓✓--**凭证在请求头里** ✓✓--**401 会记进 failures**
    # ✗✗--**所以这条用例就是守住「流还是通的」** ✓✓ ✓✓。
    page.wait_for_selector("#events p", timeout=30000)
    page.wait_for_function(
        "() => {"
        " const text = document.getElementById('events').innerText;"
        " return text.includes('waiting_confirmation')"
        "   || text.includes('succeeded')"
        "   || text.includes('failed');"
        "}",
        timeout=30000,
    )
    events = page.locator("#events").inner_text()
    assert "queued" in events, events
    assert "failed" not in events, events

    # **要人点头的那一步** ✓✓--**点头这一下也要能走通** ✓✓ ✓✓。
    if "waiting_confirmation" in events:
        page.wait_for_selector("#approve:visible", timeout=15000)
        # **要人点头的那一步得说清「哪一版」** ✓✓--**指纹就在提示里** ✓✓
        # （ADR-0058 ✓✓）✓✓。
        proposal = page.locator("#adjustment").inner_text()
        assert "指纹" in proposal, proposal
        page.click("#approve")
        page.wait_for_selector("#message .notice:has-text('记下了')")

    assert screen.failures == []
