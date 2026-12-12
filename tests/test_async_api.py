"""异步任务 API 的测试 ✓✓。

**测的是 HTTP 契约** ✓✓——**不是「FastAPI 能不能跑」** ✗✗。
**每一个用例都走完整的链路**：**提交 → 后台跑 → 查状态 → 收事件 → 回答确认**
✓✓ ✓✓。

**完全离线** ✓✓——``TestClient`` 在进程内跑 ✓✓，**不联网、不连数据库** ✓✓。

**为什么要用 ``with TestClient(...)``** ✓✓：**后台任务活在请求的事件循环里**
✓✓——**不用 ``with`` 的话每次请求都起一个临时循环，循环一关后台任务就死了**
✗✗ ✓✓ ✓✓。
"""

from __future__ import annotations

import time
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from agent_learning_coach.api.app import API_PREFIX, create_app_with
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

_TIMEOUT_SECONDS = 5.0
"""**等后台任务最多等多久** ✓✓——**超了就当失败** ✓✓，**不无限等** ✓✓ ✓✓。"""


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

    **用 ``with``** ✓✓——**后台任务要活得比请求久** ✓✓。

    Yields:
        测试客户端 ✓✓。
    """
    with TestClient(create_app_with(_repositories())) as test_client:
        yield test_client


def _wait_for_state(
    client: TestClient,
    task_id: str,
    *states: str,
) -> dict[str, Any]:
    """**等任务走到某个状态** ✓✓。

    **轮询而不是死等** ✓✓——**后台任务什么时候跑完，客户端不知道** ✓✓，
    **但「它该到哪个状态」是确定的** ✓✓ ✓✓。

    Args:
        client: 客户端 ✓✓。
        task_id: 任务标识 ✓✓。
        *states: 期望的状态 ✓✓——**到了任意一个就算等到了** ✓✓。

    Returns:
        任务响应体 ✓✓。

    Raises:
        AssertionError: 超时还没到期望状态 ✓✓。
    """
    deadline = time.monotonic() + _TIMEOUT_SECONDS
    body: dict[str, Any] = {}
    while time.monotonic() < deadline:
        response = client.get(f"{API_PREFIX}/tasks/{task_id}")
        assert response.status_code == 200, response.text
        body = response.json()
        if body["state"] in states:
            return body
        time.sleep(0.01)
    raise AssertionError(f"任务 {task_id} 超时前没到 {states}，最后一次是 {body}")


def _events(client: TestClient, task_id: str, *, after: int = 0) -> list[dict[str, Any]]:
    """**读任务的事件** ✓✓。

    Args:
        client: 客户端 ✓✓。
        task_id: 任务标识 ✓✓。
        after: 从第几条之后开始 ✓✓。

    Returns:
        事件列表 ✓✓。
    """
    ticket = _ticket(client, task_id)
    response = client.get(
        f"{API_PREFIX}/tasks/{task_id}/events",
        params={"ticket": ticket, "after": after},
    )
    assert response.status_code == 200, response.text
    return _parse_sse(response.text)


def _ticket(client: TestClient, task_id: str) -> str:
    """**用凭证换一张事件流票据** ✓✓（ADR-0095 ✓✓）。

    Args:
        client: 客户端 ✓✓。
        task_id: 任务标识 ✓✓。

    Returns:
        票面 ✓✓。
    """
    response = client.post(f"{API_PREFIX}/tasks/{task_id}/events/ticket")
    assert response.status_code == 200, response.text
    return str(response.json()["ticket"])


def _parse_sse(text: str) -> list[dict[str, object]]:
    """**把 SSE 文本拆成事件** ✓✓。

    **格式是 ``event: <种类>`` / ``data: <json>`` / ``id: <序号>``** ✓✓——
    **每条事件以空行结束** ✓✓ ✓✓。

    Args:
        text: SSE 响应体 ✓✓。

    Returns:
        事件列表 ✓✓——**每项带 ``event``、``id`` 与解析后的 ``data``** ✓✓。
    """
    import json

    events: list[dict[str, Any]] = []
    for block in text.split("\n\n"):
        if not block.strip():
            continue
        item: dict[str, Any] = {}
        for line in block.splitlines():
            name, _, value = line.partition(": ")
            if name == "data":
                item["data"] = json.loads(value)
            else:
                item[name] = value
        events.append(item)
    return events


def _authenticate(client: TestClient) -> str:
    """**登记一个学习者并把凭证挂到客户端上** ✓✓--**任务端点要凭证** ✓✓。

    Args:
        client: 客户端 ✓✓。

    Returns:
        学习者 id ✓✓。
    """
    learner = client.post(f"{API_PREFIX}/learners", json={"name": "小林"})
    authenticate(client, str(learner.json()["api_key"]))
    return str(learner.json()["id"])


def _register_goal(client: TestClient) -> str:
    """**登记一个学习者、课程与目标** ✓✓——**目标有计划才能自适应** ✓✓。

    Args:
        client: 客户端 ✓✓。

    Returns:
        目标 id ✓✓。
    """
    learner = client.post(f"{API_PREFIX}/learners", json={"name": "小林"})
    authenticate(client, str(learner.json()["api_key"]))
    learner_id = learner.json()["id"]
    course = client.post(
        f"{API_PREFIX}/courses",
        json={
            "title": "Python 基础",
            "points": [
                {"id": "k1", "title": "变量", "summary": "会写变量"},
                {"id": "k2", "title": "函数", "summary": "会写函数"},
            ],
            "relations": [],
        },
    )
    course_id = course.json()["id"]
    goal = client.post(
        f"{API_PREFIX}/goals",
        json={
            "learner_id": learner_id,
            "course_id": course_id,
            "statement": "掌握作用域",
            "outcomes": ["能解释作用域"],
        },
    )
    goal_id = str(goal.json()["id"])
    client.post(
        f"{API_PREFIX}/goals/{goal_id}/requirements",
        json={"requirements": [{"point_id": "k1", "outcome": "能解释作用域"}]},
    )
    client.post(
        f"{API_PREFIX}/goals/{goal_id}/transitions",
        json={"action": "activate", "reason": "诊断已完成", "at": AT},
    )
    client.post(
        f"{API_PREFIX}/goals/{goal_id}/plan?reason=首次规划&at={AT}",
    )
    return goal_id


# --- 提交与查询 -----------------------------------------------------------


def test_submit_returns_202_and_a_task_id(client: TestClient) -> None:
    """**提交任务返回 202 与任务 id** ✓✓——**不是「办完了」** ✓✓ ✓✓。"""
    goal_id = _register_goal(client)
    response = client.post(
        f"{API_PREFIX}/tasks",
        json={"kind": "adaptation", "subject": goal_id, "payload": {"reason": "补薄弱点"}},
    )

    assert response.status_code == 202
    body = response.json()
    assert body["id"].startswith("task-")
    assert body["kind"] == "adaptation"
    assert body["subject"] == goal_id


def test_the_same_idempotency_key_gives_the_same_task(client: TestClient) -> None:
    """**同一个幂等键重发，返回同一个任务** ✓✓--**不该变成两件事** ✗✗ ✓✓。"""
    goal_id = _register_goal(client)
    payload = {"kind": "adaptation", "subject": goal_id, "payload": {"reason": "补薄弱点"}}

    first = client.post(f"{API_PREFIX}/tasks", json=payload, headers={"Idempotency-Key": "k-1"})
    second = client.post(f"{API_PREFIX}/tasks", json=payload, headers={"Idempotency-Key": "k-1"})

    assert first.status_code == 202
    assert second.status_code == 202
    assert first.json()["id"] == second.json()["id"]


def test_without_a_key_two_submissions_are_two_tasks(client: TestClient) -> None:
    """**不给键就是两次活动** ✓✓--**任务是一次活动，不是一个结论** ✓✓ ✓✓。"""
    goal_id = _register_goal(client)
    payload = {"kind": "adaptation", "subject": goal_id, "payload": {"reason": "补薄弱点"}}

    first = client.post(f"{API_PREFIX}/tasks", json=payload)
    second = client.post(f"{API_PREFIX}/tasks", json=payload)

    assert first.json()["id"] != second.json()["id"]


def test_unknown_task_kind_is_rejected(client: TestClient) -> None:
    """**没人接的任务种类被拒** ✓✓——**422** ✓✓ ✓✓。"""
    _authenticate(client)
    response = client.post(
        f"{API_PREFIX}/tasks",
        json={"kind": "不存在的种类", "subject": "g1"},
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "domain_error"


def test_read_unknown_task_returns_404(client: TestClient) -> None:
    """**读不存在的任务返回 404** ✓✓。"""
    _authenticate(client)
    response = client.get(f"{API_PREFIX}/tasks/task-nobody")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


# --- 事件流 ---------------------------------------------------------------


def test_event_stream_reports_the_whole_lifecycle(client: TestClient) -> None:
    """**事件流把整段经历讲完** ✓✓——**从提交到收尾** ✓✓ ✓✓。"""
    goal_id = _register_goal(client)
    submitted = client.post(
        f"{API_PREFIX}/tasks",
        json={
            "kind": "adaptation",
            "subject": goal_id,
            "payload": {"reason": "补薄弱点", "time_commitments_changed": True},
        },
    )
    task_id = submitted.json()["id"]

    body = _wait_for_state(client, task_id, "waiting_confirmation", "succeeded", "failed")

    events = _events(client, task_id)
    kinds = [str(item["event"]) for item in events]
    assert kinds[0] == "queued"
    assert "started" in kinds
    assert kinds[-1] == "waiting_confirmation"
    assert body["state"] == "waiting_confirmation"


def test_event_stream_resumes_from_the_last_event_id(client: TestClient) -> None:
    """**断线重连从最后一条接着发** ✓✓——**不从头再发一遍** ✓✓ ✓✓。"""
    goal_id = _register_goal(client)
    submitted = client.post(
        f"{API_PREFIX}/tasks",
        json={
            "kind": "adaptation",
            "subject": goal_id,
            "payload": {"reason": "补薄弱点", "time_commitments_changed": True},
        },
    )
    task_id = submitted.json()["id"]
    _wait_for_state(client, task_id, "waiting_confirmation", "succeeded", "failed")

    everything = _events(client, task_id)
    last_id = str(everything[-1]["id"])

    response = client.get(
        f"{API_PREFIX}/tasks/{task_id}/events",
        params={"ticket": _ticket(client, task_id)},
        headers={"Last-Event-ID": last_id},
    )

    assert response.status_code == 200
    assert response.text.strip() == ""


def test_event_ids_are_the_sequence_numbers(client: TestClient) -> None:
    """**事件的 id 就是序号** ✓✓——**客户端拿它当游标** ✓✓ ✓✓。"""
    goal_id = _register_goal(client)
    submitted = client.post(
        f"{API_PREFIX}/tasks",
        json={
            "kind": "adaptation",
            "subject": goal_id,
            "payload": {"reason": "补薄弱点", "time_commitments_changed": True},
        },
    )
    task_id = submitted.json()["id"]
    _wait_for_state(client, task_id, "waiting_confirmation", "succeeded", "failed")

    events = _events(client, task_id)

    assert [int(item["id"]) for item in events] == list(range(1, len(events) + 1))


def test_event_stream_for_an_unknown_task_returns_404(client: TestClient) -> None:
    """**不存在的任务换不到票** ✓✓——**404 落在换票那一步** ✓✓。"""
    _authenticate(client)
    response = client.post(f"{API_PREFIX}/tasks/task-nobody/events/ticket")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_the_event_stream_needs_a_ticket(client: TestClient) -> None:
    """**没有票开不了流** ✓✓——**票替 Authorization 头** ✓✓（ADR-0095 ✓✓）。"""
    goal_id = _register_goal(client)
    submitted = client.post(
        f"{API_PREFIX}/tasks",
        json={"kind": "adaptation", "subject": goal_id, "payload": {"reason": "补薄弱点"}},
    )
    task_id = submitted.json()["id"]

    response = client.get(f"{API_PREFIX}/tasks/{task_id}/events")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_a_ticket_can_be_used_more_than_once(client: TestClient) -> None:
    """**无状态的代价：同一张票在过期前能再用** ✗✗——**这是明说的取舍** ✓✓。

    **防重放要有共享状态** ✗✗——**那就回到单进程假设** ✗✗；**换来的是多 worker**
    ✓✓（ADR-0096 ✓✓）——**窗口 60 秒、权限只有一条任务的事件流** ✓✓ ✓✓。
    """
    goal_id = _register_goal(client)
    submitted = client.post(
        f"{API_PREFIX}/tasks",
        json={"kind": "adaptation", "subject": goal_id, "payload": {"reason": "补薄弱点"}},
    )
    task_id = submitted.json()["id"]
    ticket = _ticket(client, task_id)

    first = client.get(
        f"{API_PREFIX}/tasks/{task_id}/events",
        params={"ticket": ticket},
    )
    second = client.get(
        f"{API_PREFIX}/tasks/{task_id}/events",
        params={"ticket": ticket},
    )

    assert first.status_code == 200, first.text
    assert second.status_code == 200, second.text


def test_a_ticket_is_bound_to_its_task(client: TestClient) -> None:
    """**票是给哪条任务的，就只能开哪条任务** ✓✓ ✓✓。"""
    goal_id = _register_goal(client)
    first = client.post(
        f"{API_PREFIX}/tasks",
        json={"kind": "adaptation", "subject": goal_id, "payload": {"reason": "补薄弱点"}},
    ).json()["id"]
    second = client.post(
        f"{API_PREFIX}/tasks",
        json={"kind": "adaptation", "subject": goal_id, "payload": {"reason": "再排一次"}},
    ).json()["id"]

    response = client.get(
        f"{API_PREFIX}/tasks/{second}/events",
        params={"ticket": _ticket(client, first)},
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


# --- 取消 -----------------------------------------------------------------


def test_cancel_stops_a_waiting_task(client: TestClient) -> None:
    """**叫停一个等着确认的任务** ✓✓。"""
    goal_id = _register_goal(client)
    submitted = client.post(
        f"{API_PREFIX}/tasks",
        json={
            "kind": "adaptation",
            "subject": goal_id,
            "payload": {"reason": "补薄弱点", "time_commitments_changed": True},
        },
    )
    task_id = submitted.json()["id"]
    _wait_for_state(client, task_id, "waiting_confirmation")

    response = client.post(
        f"{API_PREFIX}/tasks/{task_id}/cancel",
        json={"reason": "这周没时间"},
    )

    assert response.status_code == 200
    assert response.json()["state"] == "cancelled"


def test_cancelling_a_finished_task_is_rejected(client: TestClient) -> None:
    """**叫停一个到终态的任务被拒** ✓✓——**422** ✓✓ ✓✓。"""
    goal_id = _register_goal(client)
    submitted = client.post(
        f"{API_PREFIX}/tasks",
        json={
            "kind": "adaptation",
            "subject": goal_id,
            "payload": {"reason": "补薄弱点", "time_commitments_changed": True},
        },
    )
    task_id = submitted.json()["id"]
    _wait_for_state(client, task_id, "waiting_confirmation")

    client.post(f"{API_PREFIX}/tasks/{task_id}/cancel", json={"reason": "算了"})
    response = client.post(
        f"{API_PREFIX}/tasks/{task_id}/cancel",
        json={"reason": "再叫停一次"},
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "domain_error"


# --- 确认（P4-3 学习者侧确认入口） -----------------------------------------


def test_learner_can_approve_an_adaptation(client: TestClient) -> None:
    """**学习者点头，计划就落成新版本** ✓✓——**「P4-3 学习者侧确认入口」** ✓✓。

    **这是 Phase 4 验收里欠着的那一条** ✓✓——**机制全有，但学习者看不到、也没法
    说** ✗✗——**这一段就是那个入口** ✓✓ ✓✓。
    """
    goal_id = _register_goal(client)
    submitted = client.post(
        f"{API_PREFIX}/tasks",
        json={
            "kind": "adaptation",
            "subject": goal_id,
            "payload": {"reason": "补薄弱点", "time_commitments_changed": True},
        },
    )
    task_id = submitted.json()["id"]
    waiting = _wait_for_state(client, task_id, "waiting_confirmation")

    assert waiting["confirmation"] is not None
    assert waiting["confirmation"]["kind"] == "adaptation"
    assert waiting["confirmation"]["fingerprint"]

    response = client.post(
        f"{API_PREFIX}/tasks/{task_id}/confirmation",
        json={
            "decision": "approve",
            "reason": "可以",
            # **点头要带上你看到的那一版的指纹** ✓✓--**确认的是具体的一版** ✓✓
            "fingerprint": waiting["confirmation"]["fingerprint"],
        },
    )
    assert response.status_code == 200

    done = _wait_for_state(client, task_id, "succeeded", "failed")
    assert done["state"] == "succeeded"
    assert done["result"] is not None
    assert done["result"]["kind"] == "plan_version"


def test_approving_with_the_wrong_fingerprint_is_refused(client: TestClient) -> None:
    """**拿旧提案换新批准是不行的** ✗✗--**指纹对不上就拒** ✓✓。

    **「确认的是具体的一版」** ✓✓（ADR-0058 ✓✓）--**提案变了，指纹就变** ✓✓
    ✓✓。
    """
    goal_id = _register_goal(client)
    submitted = client.post(
        f"{API_PREFIX}/tasks",
        json={
            "kind": "adaptation",
            "subject": goal_id,
            "payload": {"reason": "补薄弱点", "time_commitments_changed": True},
        },
    )
    task_id = submitted.json()["id"]
    waiting = _wait_for_state(client, task_id, "waiting_confirmation")
    fingerprint = waiting["confirmation"]["fingerprint"]

    # **不带指纹** ✗✗--**「你看到的是哪一版？」没人答** ✗✗
    missing = client.post(
        f"{API_PREFIX}/tasks/{task_id}/confirmation",
        json={"decision": "approve", "reason": "可以"},
    )
    assert missing.status_code == 422

    # **指纹对不上** ✗✗--**你批准的不是一个提案** ✗✗
    drifted = client.post(
        f"{API_PREFIX}/tasks/{task_id}/confirmation",
        json={"decision": "approve", "reason": "可以", "fingerprint": "000000"},
    )
    assert drifted.status_code == 422
    assert "提案变了" in drifted.json()["error"]["message"]

    # **对上了才成** ✓✓
    ok = client.post(
        f"{API_PREFIX}/tasks/{task_id}/confirmation",
        json={"decision": "approve", "reason": "可以", "fingerprint": fingerprint},
    )
    assert ok.status_code == 200


def test_learner_can_reject_an_adaptation(client: TestClient) -> None:
    """**学习者说「不」，理由被记下来** ✓✓。

    **「没答」与「说不」是两回事** ✓✓——**拒绝之后任务停在「被拒绝」** ✓✓，
    **不是「失败」** ✗✗ ✓✓。
    """
    goal_id = _register_goal(client)
    submitted = client.post(
        f"{API_PREFIX}/tasks",
        json={
            "kind": "adaptation",
            "subject": goal_id,
            "payload": {"reason": "补薄弱点", "time_commitments_changed": True},
        },
    )
    task_id = submitted.json()["id"]
    _wait_for_state(client, task_id, "waiting_confirmation")

    response = client.post(
        f"{API_PREFIX}/tasks/{task_id}/confirmation",
        json={"decision": "reject", "reason": "这周没时间"},
    )

    assert response.status_code == 200
    assert response.json()["state"] == "rejected"
    events = _events(client, task_id)
    assert events[-1]["event"] == "rejected"
    assert "这周没时间" in str(events[-1]["data"]["message"])


def test_rejecting_without_a_reason_is_rejected(client: TestClient) -> None:
    """**拒绝要说理由** ✓✓——**没有理由就说不清为什么** ✗✗ ✓✓。"""
    goal_id = _register_goal(client)
    submitted = client.post(
        f"{API_PREFIX}/tasks",
        json={
            "kind": "adaptation",
            "subject": goal_id,
            "payload": {"reason": "补薄弱点", "time_commitments_changed": True},
        },
    )
    task_id = submitted.json()["id"]
    _wait_for_state(client, task_id, "waiting_confirmation")

    response = client.post(
        f"{API_PREFIX}/tasks/{task_id}/confirmation",
        json={"decision": "reject", "reason": "  "},
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "domain_error"


def test_answering_a_task_that_is_not_waiting_is_rejected(client: TestClient) -> None:
    """**不在等人确认的任务不接受回答** ✓✓——**422** ✓✓ ✓✓。"""
    goal_id = _register_goal(client)
    submitted = client.post(
        f"{API_PREFIX}/tasks",
        json={
            "kind": "adaptation",
            "subject": goal_id,
            "payload": {"reason": "补薄弱点", "time_commitments_changed": True},
        },
    )
    task_id = submitted.json()["id"]
    _wait_for_state(client, task_id, "waiting_confirmation")
    client.post(
        f"{API_PREFIX}/tasks/{task_id}/confirmation",
        json={"decision": "reject", "reason": "先拒绝"},
    )

    response = client.post(
        f"{API_PREFIX}/tasks/{task_id}/confirmation",
        json={"decision": "approve", "reason": "再点头"},
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "domain_error"


def test_task_without_confirmation_needed_succeeds_directly(client: TestClient) -> None:
    """**不需要确认的任务直接成功** ✓✓——**不是所有调整都要人点头** ✓✓ ✓✓。"""
    goal_id = _register_goal(client)
    submitted = client.post(
        f"{API_PREFIX}/tasks",
        json={"kind": "adaptation", "subject": goal_id, "payload": {"reason": "例行检查"}},
    )
    task_id = submitted.json()["id"]

    done = _wait_for_state(client, task_id, "succeeded", "failed")

    assert done["state"] == "succeeded"
