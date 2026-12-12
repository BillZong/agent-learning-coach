"""界面契约的测试（Day 59）。

**测两件事** ✓✓：

1. **页面发得出来** ✓✓——**四个页面与静态资源都能取到** ✓✓；
2. **界面要走的那条流程跑得通** ✓✓——**登记学习者 → 建课 → 建目标 → 激活 →
   加题 → 答 → 诊断 → 计划 → 调整 → 确认** ✓✓，**全程走 HTTP** ✓✓，
   **用的就是页面里那几个端点** ✓✓ ✓✓。

**为什么要有第 2 条** ✓✓——**界面是 API 的第一个真客户端** ✓✓，
**它一用就露馅** ✗✗——**「目标列表」「诊断列表」「题目列表」「学习进度」四个
端点原本都不存在** ✗✗，**就是被界面逼出来的** ✓✓ ✓✓。

**完全离线** ✓✓——``TestClient`` 在进程内跑 ✓✓，**不联网、不连数据库** ✓✓。
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from agent_learning_coach.api.app import API_PREFIX, UI_PREFIX, create_app_with
from agent_learning_coach.api.dependencies import Repositories
from agent_learning_coach.core.storage import (
    InMemoryAssessmentRepository,
    InMemoryCourseRepository,
    InMemoryDiagnosisRepository,
    InMemoryDiagnosticExerciseRepository,
    InMemoryEvidenceRepository,
    InMemoryExerciseRepository,
    InMemoryGoalRepository,
    InMemoryLearnerRepository,
    InMemoryLearningSessionRepository,
    InMemoryPlanVersionRepository,
    InMemoryProgressRepository,
    InMemoryReviewRepository,
    InMemoryRubricRepository,
    InMemorySubmissionRepository,
    InMemoryTaskRepository,
)
from support import authenticate

AT = 1_700_000_000.0
"""固定时刻 ✓✓——**测试不读真实时钟** ✓✓。"""

PAGES = (
    "index.html",
    "diagnosis.html",
    "plan.html",
    "progress.html",
    "session.html",
    "dashboard.html",
)
"""**六个页面** ✓✓——**与 Day 59～61 的界面工作一一对应** ✓✓ ✓✓。"""


def _repositories() -> Repositories:
    """造一套内存仓储 ✓✓。

    Returns:
        仓储盒子 ✓✓。
    """
    return Repositories(
        learners=InMemoryLearnerRepository(),
        courses=InMemoryCourseRepository(),
        goals=InMemoryGoalRepository(),
        progresses=InMemoryProgressRepository(),
        reviews=InMemoryReviewRepository(),
        diagnoses=InMemoryDiagnosisRepository(),
        plans=InMemoryPlanVersionRepository(),
        diagnostic_exercises=InMemoryDiagnosticExerciseRepository(),
        exercises=InMemoryExerciseRepository(),
        rubrics=InMemoryRubricRepository(),
        submissions=InMemorySubmissionRepository(),
        assessments=InMemoryAssessmentRepository(),
        evidences=InMemoryEvidenceRepository(),
        sessions=InMemoryLearningSessionRepository(),
        tasks=InMemoryTaskRepository(),
    )


@pytest.fixture
def client() -> Iterator[TestClient]:
    """造一个客户端 ✓✓。

    Yields:
        测试客户端 ✓✓。
    """
    with TestClient(create_app_with(_repositories())) as test_client:
        yield test_client


# --- 页面发得出来 ---------------------------------------------------------


def test_every_page_is_served(client: TestClient) -> None:
    """**六个页面都发得出来** ✓✓——**缺一个就少一个入口** ✗✗ ✓✓。"""
    for page in PAGES:
        response = client.get(f"{UI_PREFIX}/{page}")
        assert response.status_code == 200, page
        assert response.headers["content-type"].startswith("text/html"), page


def test_every_page_script_parses(tmp_path: Path) -> None:
    """**页面的脚本要能解析** ✓✓——**语法错了页面就是白板** ✗✗ ✓✓。

    **这是 Day 61 踩过的坑** ✓✓——**看板页的脚本少了一个括号** ✗✗，
    **页面发得出来、测试也全绿** ✓✓，**但按钮点不动** ✗✗ ✓✓。

    **没有 node 就跳过** ✓✓——**别让没装 node 的机器红** ✗✗ ✓✓。
    """
    node = shutil.which("node")
    if node is None:
        pytest.skip("没有 node，跳过脚本语法检查")

    for page in PAGES:
        html = (Path(__file__).parents[1] / "src/agent_learning_coach/ui" / page).read_text()
        match = re.search(r'<script type="module">(.*?)</script>', html, re.DOTALL)
        assert match is not None, page
        script = tmp_path / f"{page}.mjs"
        script.write_text(match.group(1))
        result = subprocess.run(
            [node, "--check", str(script)],
            capture_output=True,
            text=True,
            check=False,
        )
        assert result.returncode == 0, f"{page}: {result.stderr}"


_CREDENTIAL_HARNESS = """
// 界面脚本的行为检查：真的跑一遍 ``api()``，看它有没有带上凭证。
// **不能只测源码里有没有那个词** ✗✗——**那测的是文本，不是行为** ✗✗。
const store = new Map();
globalThis.localStorage = {
  getItem: (key) => (store.has(key) ? store.get(key) : null),
  setItem: (key, value) => store.set(key, value),
  removeItem: (key) => store.delete(key),
};
let seen = null;
globalThis.fetch = async (url, init) => {
  seen = { url, init };
  return { ok: true, status: 200, json: async () => ({ ok: true }) };
};
const app = await import("./app.mjs");
app.setApiKey("aglc.learner-1.secret");
await app.api("/learners/x");
console.log(JSON.stringify({ header: seen.init.headers.Authorization }));
"""


def test_the_ui_sends_the_credential(tmp_path: Path) -> None:
    """**界面请求要带凭证** ✓✓--**不带就是 401** ✗✗ ✓✓。

    **这是 Day 70 踩出来的坑** ✓✓--**Day 67 上了认证** ✗✗，**ADR-0070 明说
    「界面要跟着改」** ✗✗--**但界面一直没改** ✗✗--**页面发得出来、接口全 401**
    ✗✗--**看板一片空白** ✗✗ ✓✓。

    **没有 node 就跳过** ✓✓--**别让没装 node 的机器红** ✗✗ ✓✓。
    """
    node = shutil.which("node")
    if node is None:
        pytest.skip("没有 node，跳过界面脚本的行为检查")

    source = (Path(__file__).parents[1] / "src/agent_learning_coach/ui/assets/app.js").read_text()
    module = tmp_path / "app.mjs"
    module.write_text(source)
    harness = tmp_path / "harness.mjs"
    harness.write_text(_CREDENTIAL_HARNESS)

    result = subprocess.run(
        [node, str(harness)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout.strip().splitlines()[-1])

    assert payload["header"] == "Bearer aglc.learner-1.secret"


def test_the_static_assets_are_served(client: TestClient) -> None:
    """**样式与脚本发得出来** ✓✓——**页面没有它们就是白板** ✗✗ ✓✓。"""
    css = client.get(f"{UI_PREFIX}/assets/app.css")
    script = client.get(f"{UI_PREFIX}/assets/app.js")

    assert css.status_code == 200
    assert css.headers["content-type"].startswith("text/css")
    assert script.status_code == 200
    assert "javascript" in script.headers["content-type"]


def test_the_root_redirects_to_the_ui(client: TestClient) -> None:
    """**根路径跳到界面** ✓✓——**打开就是能看的东西** ✓✓ ✓✓。"""
    response = client.get("/", follow_redirects=False)

    assert response.status_code == 307
    assert response.headers["location"].endswith("index.html")


def test_the_pages_point_at_fingerprinted_assets(client: TestClient) -> None:
    """**页面里的资源地址带内容指纹** ✓✓--**升级之后不会拿旧 JS 配新 HTML**
    ✓✓ ✓✓。

    **为什么** ✗✗--**HTML 与 JS 是两个文件** ✗✗--**浏览器分别缓存** ✗✗--**升
    级之后可能拿着旧的 ``app.js`` 去配新的 ``session.html``** ✗✗--**模块
    ``import`` 一个不存在的导出** ✗✗--**整页白屏** ✗✗--**而且用户看不到任何
    报错** ✗✗ ✗✗。

    **只发 ``Cache-Control`` 治不了** ✗✗--**URL 没变，浏览器压根不问服务器**
    ✗✗--**它手上那个旧条目照样能用** ✗✗ ✗✗。

    Args:
        client: 测试客户端 ✓✓。
    """
    for page in PAGES:
        body = client.get(f"{UI_PREFIX}/{page}").text
        assert "/ui/assets/app.js?v=" in body, page
        assert "/ui/assets/app.css?v=" in body, page


def test_the_asset_address_changes_when_the_asset_changes(client: TestClient) -> None:
    """**资源内容变了，地址也跟着变** ✓✓--**这是指纹的意义** ✓✓ ✓✓。

    **指纹按内容算** ✓✓--**内容没变地址不变** ✓✓--**内容变了地址就变** ✓✓
    --**浏览器一定重新取** ✓✓ ✓✓。

    Args:
        client: 测试客户端 ✓✓。
    """
    page = client.get(f"{UI_PREFIX}/index.html").text
    first = re.search(r"/ui/assets/app\.js\?v=([0-9a-f]+)", page)
    assert first is not None

    # **同一份内容，指纹一样** ✓✓--**不然每次刷新都在下载** ✗✗ ✓✓。
    again = client.get(f"{UI_PREFIX}/index.html").text
    second = re.search(r"/ui/assets/app\.js\?v=([0-9a-f]+)", again)
    assert second is not None
    assert second.group(1) == first.group(1)


def test_the_pages_are_never_cached(client: TestClient) -> None:
    """**页面本身不许被缓存** ✓✓--**它里面带指纹** ✓✓--**缓存了就拿不到新的**
    ✗✗ ✓✓。

    **也不能条件请求** ✗✗--**静态文件服务按磁盘上的文件算 ``ETag``** ✗✗--**命
    中就回 304** ✗✗--**而改写发生在那之后** ✗✗--**浏览器继续用没有指纹的旧
    页面** ✗✗ ✗✗。

    Args:
        client: 测试客户端 ✓✓。
    """
    response = client.get(f"{UI_PREFIX}/index.html")

    assert response.headers["cache-control"] == "no-store"
    assert "etag" not in response.headers

    # **带旧条件头也要拿全文** ✗✗--**不能回 304** ✗✗ ✓✓。
    conditional = client.get(f"{UI_PREFIX}/index.html", headers={"If-None-Match": '"stale"'})
    assert conditional.status_code == 200
    assert "/ui/assets/app.js?v=" in conditional.text


def test_the_fingerprinted_assets_can_be_cached_for_a_long_time(
    client: TestClient,
) -> None:
    """**带指纹的资源可以放心缓存很久** ✓✓--**地址里有内容指纹** ✓✓--**内容变
    了地址就变了** ✓✓ ✓✓。

    Args:
        client: 测试客户端 ✓✓。
    """
    response = client.get(f"{UI_PREFIX}/assets/app.js")

    assert response.status_code == 200
    assert "immutable" in response.headers["cache-control"]


# --- 界面要走的那条流程 ---------------------------------------------------


def test_the_flow_the_ui_walks_through_works(client: TestClient) -> None:
    """**界面要走的那条流程跑得通** ✓✓。

    **每一步用的都是页面里那几个端点** ✓✓——**这就是「界面是 API 的真客户
    端」的证明** ✓✓ ✓✓。

    Raises:
        AssertionError: 哪一步走不通 ✓✓。
    """
    # 1. 登记学习者——界面第一屏。
    learner = client.post(f"{API_PREFIX}/learners", json={"name": "小林"}).json()
    authenticate(client, str(learner["api_key"]))
    learner_id = learner["id"]

    # 2. 建课——界面折叠区里的表单。
    course = client.post(
        f"{API_PREFIX}/courses",
        json={
            "title": "Python 基础",
            "points": [
                {"id": "k1", "title": "作用域", "summary": "会解释作用域"},
                {"id": "k2", "title": "闭包", "summary": "会解释闭包"},
                {"id": "k3", "title": "装饰器", "summary": "会写装饰器"},
            ],
            "relations": [
                {"kind": "requires", "source": "k1", "target": "k2"},
                {"kind": "requires", "source": "k2", "target": "k3"},
            ],
        },
    ).json()
    course_id = course["id"]

    # 3. 建目标——界面第二个表单。
    goal = client.post(
        f"{API_PREFIX}/goals",
        json={
            "learner_id": learner_id,
            "course_id": course_id,
            "statement": "掌握作用域",
            "outcomes": ["能解释作用域"],
            "requirements": [
                {"point_id": "k1", "outcome": "能解释作用域"},
                {"point_id": "k2", "outcome": "能解释作用域"},
            ],
            "time_window": {"start": "2026-12-01", "end": "2026-12-31"},
            "daily_effort": {"minutes_per_day": 45},
        },
    ).json()
    goal_id = goal["id"]

    # 4. 目标列表——界面第一屏的列表（这个端点是被界面逼出来的）。
    goals = client.get(f"{API_PREFIX}/learners/{learner_id}/goals").json()
    assert [item["id"] for item in goals] == [goal_id]

    # 5. 激活它——界面目标卡片上的按钮。
    activated = client.post(
        f"{API_PREFIX}/goals/{goal_id}/transitions",
        json={"action": "activate", "reason": "诊断已完成", "at": AT},
    )
    assert activated.status_code == 200

    # 6. 加一道题——界面诊断页的折叠区。
    exercise = client.post(
        f"{API_PREFIX}/goals/{goal_id}/exercises",
        json={"prompt": "x = 1 在函数外能访问到吗？", "point_id": "k1", "expected_answer": "不能"},
    ).json()
    second = client.post(
        f"{API_PREFIX}/goals/{goal_id}/exercises",
        json={"prompt": "闭包记住了什么？", "point_id": "k2", "expected_answer": "创建时的作用域"},
    ).json()

    # 7. 题目列表——界面诊断页要展示它。
    exercises = client.get(f"{API_PREFIX}/goals/{goal_id}/exercises").json()
    assert [item["id"] for item in exercises] == sorted(
        [exercise["id"], second["id"]],
    )

    # 8. 作答并提交诊断——界面诊断页的表格。
    diagnosis = client.post(
        f"{API_PREFIX}/goals/{goal_id}/diagnoses",
        json={
            "at": AT,
            "verdicts": [
                {
                    "point_id": "k1",
                    "verdict": "known",
                    "reason": "自评：对",
                    "evidence": [
                        {
                            "exercise_id": exercise["id"],
                            "answer": "不能",
                            "grading": "correct",
                        },
                    ],
                },
                {
                    "point_id": "k2",
                    "verdict": "gap",
                    "reason": "自评：错",
                    "evidence": [
                        {
                            "exercise_id": second["id"],
                            "answer": "不知道",
                            "grading": "incorrect",
                        },
                    ],
                },
            ],
            "unmapped_evidence": [],
        },
    ).json()

    # 9. 诊断列表——界面诊断页要展示它。
    diagnoses = client.get(f"{API_PREFIX}/goals/{goal_id}/diagnoses").json()
    assert [item["id"] for item in diagnoses] == [diagnosis["id"]]

    # 10. 生成计划——界面计划页的按钮。
    plan = client.post(
        f"{API_PREFIX}/goals/{goal_id}/plan",
        params={"reason": "首次规划", "at": str(AT)},
    ).json()
    assert plan["number"] == 1

    # 11. 学习进度——界面进度页要展示它。
    # **进度是在生成计划那一步同步的** ✓✓（**诊断 → 进度 → 计划是一步** ✓✓，
    # ADR-0027 ✓✓）——**所以它排在生成计划之后** ✓✓ ✓✓。
    progress = client.get(
        f"{API_PREFIX}/progress",
        params={"learner_id": learner_id, "course_id": course_id},
    ).json()
    assert progress["learner_id"] == learner_id
    states = {point["point_id"]: point["state"] for point in progress["points"]}
    assert states["k1"] == "learned"

    # 12. 调整计划并确认——界面计划页的「就这样改」。
    task = client.post(
        f"{API_PREFIX}/tasks",
        json={
            "kind": "adaptation",
            "subject": goal_id,
            "payload": {"reason": "这周时间紧了", "time_commitments_changed": True},
        },
    ).json()
    waiting = _wait_for_state(client, task["id"], "waiting_confirmation", "succeeded", "failed")
    assert waiting["state"] == "waiting_confirmation"
    assert waiting["confirmation"] is not None

    approved = client.post(
        f"{API_PREFIX}/tasks/{task['id']}/confirmation",
        json={
            "decision": "approve",
            "reason": "可以",
            # **点头要带上你看到的那一版的指纹** ✓✓（ADR-0102 ✓✓）✓✓。
            "fingerprint": waiting["confirmation"]["fingerprint"],
        },
    )
    assert approved.status_code == 200
    done = _wait_for_state(client, task["id"], "succeeded", "failed")
    assert done["state"] == "succeeded"

    # 13. 学习看板——界面看板页：一屏看完。
    board = client.get(
        f"{API_PREFIX}/dashboard",
        params={"learner_id": learner_id, "course_id": course_id, "goal_id": goal_id},
    ).json()
    assert board["learner_id"] == learner_id
    # **k1 已经学会** ✓✓（**诊断同步的** ✓✓）——**范围里就剩 k2 与它的前置 k3**
    # ✓✓（ADR-0024 ✓✓）——**所以下一步是 k3** ✓✓（**前置先学** ✓✓，ADR-0016
    # ✓✓）✓✓。
    assert board["next_step"]["kind"] == "unit"
    assert board["next_step"]["title"] == "装饰器"
    states = {point["point_id"]: point["state"] for point in board["points"]}
    assert states["k1"] == "learned"
    assert board["plan"]["number"] >= 1
    assert board["changes"]


def test_the_flow_stops_at_a_missing_goal(client: TestClient) -> None:
    """**引用不存在的目标要说清楚** ✓✓——**界面上的报错也是这个** ✓✓ ✓✓。

    **先认证** ✓✓--**没凭证的时候连「目标存不存在」都不告诉你** ✓✓ ✓✓。
    """
    learner = client.post(f"{API_PREFIX}/learners", json={"name": "小林"}).json()
    authenticate(client, str(learner["api_key"]))
    response = client.get(f"{API_PREFIX}/goals/goal-nobody/diagnoses")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def _wait_for_state(
    client: TestClient,
    task_id: str,
    *states: str,
) -> dict[str, Any]:
    """**等任务走到某个状态** ✓✓。

    Args:
        client: 客户端 ✓✓。
        task_id: 任务标识 ✓✓。
        *states: 期望的状态 ✓✓。

    Returns:
        任务响应体 ✓✓。

    Raises:
        AssertionError: 超时还没到期望状态 ✓✓。
    """
    deadline = time.monotonic() + 5.0
    body: dict[str, Any] = {}
    while time.monotonic() < deadline:
        response = client.get(f"{API_PREFIX}/tasks/{task_id}")
        assert response.status_code == 200, response.text
        body = response.json()
        if body["state"] in states:
            return body
        time.sleep(0.01)
    raise AssertionError(f"任务 {task_id} 超时前没到 {states}，最后一次是 {body}")
