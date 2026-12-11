"""异步任务 API：提交、事件流、取消，以及**学习者侧的确认入口**。

跑法::

    uv run python examples/async_task.py

脚本用 ``TestClient`` 在**进程内**跑一遍真实的 HTTP 链路 ✓✓——**不联网、不连
数据库** ✓✓。

演示七件事：

1. **提交任务** ✓✓——**立刻返回 202 与任务 id** ✓✓，**不等它做完** ✓✓。
2. **任务状态** ✓✓——**它停在「等人确认」** ✓✓。
3. **事件流（SSE）** ✓✓——**从提交到收尾，一条条讲完** ✓✓。
4. **断线重连** ✓✓——**带 ``Last-Event-ID`` 回来，接着收** ✓✓。
5. **学习者点头** ✓✓——**计划落成新版本** ✓✓（**「P4-3 学习者侧确认入口」**
   ✓✓）。
6. **学习者说「不」** ✓✓——**理由被记下来** ✓✓（**「没答」与「说不」是两回事**
   ✓✓）。
7. **叫停与统一错误响应** ✓✓。

**它证明的是「接口契约」** ✓✓——**业务规则归领域层，这里只看 HTTP 形状** ✓✓
✓✓。
"""

from __future__ import annotations

import json
import time
from typing import Any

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

AT = 1_700_000_000.0
"""固定时刻 ✓✓——**示例不读真实时钟** ✓✓。"""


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


def _show(title: str, response: object) -> None:
    """打印一段响应 ✓✓。

    Args:
        title: 标题 ✓✓。
        response: 响应 ✓✓。
    """
    status = getattr(response, "status_code", "?")
    print(f"\n--- {title}({status}) ---")
    body = getattr(response, "text", "")
    try:
        print(json.dumps(json.loads(body), ensure_ascii=False, indent=2))
    except (json.JSONDecodeError, TypeError):
        print(body)


def _wait_for_state(
    client: TestClient,
    task_id: str,
    *states: str,
    api_key: str,
) -> dict[str, Any]:
    """等任务走到某个状态 ✓✓。

    Args:
        client: 客户端 ✓✓。
        task_id: 任务标识 ✓✓。
        *states: 期望的状态 ✓✓。
        api_key: 明文凭证 ✓✓--**读任务也要凭证** ✓✓。

    Returns:
        任务响应体 ✓✓。
    """
    deadline = time.monotonic() + 5.0
    body: dict[str, Any] = {}
    while time.monotonic() < deadline:
        response = client.get(f"{API_PREFIX}/tasks/{task_id}", headers=_auth(api_key))
        body = response.json()
        if body["state"] in states:
            return body
        time.sleep(0.01)
    return body


def _auth(api_key: str) -> dict[str, str]:
    """**这次请求带谁的凭证** ✓✓--**三个学习者三把钥匙** ✓✓。

    **任务归它的主体的主人** ✓✓（ADR-0093 ✓✓）--**不能用别人的钥匙替别人提任务**
    ✗✗ ✓✓。

    Args:
        api_key: 明文凭证 ✓✓。

    Returns:
        请求头 ✓✓。
    """
    return {"Authorization": f"Bearer {api_key}"}


def _seed_goal(client: TestClient, name: str) -> tuple[str, str]:
    """登记学习者、课程与目标，并给它一份计划 ✓✓。

    **每个演示都要一个自己的目标** ✓✓——**计划改了之后就没有下一次可调的了**
    ✗✗，**三段演示要用三个目标** ✓✓ ✓✓。

    Args:
        client: 客户端 ✓✓。
        name: 学习者名字 ✓✓。

    Returns:
        目标 id 与这个学习者的明文凭证 ✓✓--**三个学习者三把钥匙** ✓✓--**谁的事
        用谁的钥匙** ✓✓（ADR-0093 ✓✓）✓✓。
    """
    learner = client.post(f"{API_PREFIX}/learners", json={"name": name})
    body = learner.json()
    learner_id = body["id"]
    api_key = str(body["api_key"])
    course = client.post(
        f"{API_PREFIX}/courses",
        json={
            "title": "Python 基础",
            "points": [
                {"id": "k1", "title": "作用域", "summary": "会解释作用域"},
                {"id": "k2", "title": "闭包", "summary": "会解释闭包"},
            ],
            "relations": [],
        },
    )
    course_id = course.json()["id"]
    goal = client.post(
        f"{API_PREFIX}/goals",
        headers=_auth(api_key),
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
        headers=_auth(api_key),
        json={"requirements": [{"point_id": "k1", "outcome": "能解释作用域"}]},
    )
    client.post(
        f"{API_PREFIX}/goals/{goal_id}/transitions",
        headers=_auth(api_key),
        json={"action": "activate", "reason": "诊断已完成", "at": AT},
    )
    client.post(
        f"{API_PREFIX}/goals/{goal_id}/plan?reason=首次规划&at={AT}",
        headers=_auth(api_key),
    )
    return goal_id, api_key


def main() -> None:
    """跑一遍演示 ✓✓。"""
    with TestClient(create_app_with(_repositories())) as client:
        # 三个目标，三段演示——**计划改过之后就没有下一次可调的了** ✓✓。
        goal_id, first_key = _seed_goal(client, "小林")
        second_goal_id, second_key = _seed_goal(client, "小周")
        third_goal_id, third_key = _seed_goal(client, "小郑")

        # 1. 提交任务——立刻返回，不等它做完。
        submitted = client.post(
            f"{API_PREFIX}/tasks",
            headers=_auth(first_key),
            json={
                "kind": "adaptation",
                "subject": goal_id,
                "payload": {
                    "reason": "这周时间变了，重新排一次",
                    "time_commitments_changed": True,
                },
            },
        )
        _show("1. 提交任务", submitted)
        task_id = submitted.json()["id"]

        # 2. 它停在等人确认。
        waiting = _wait_for_state(
            client,
            task_id,
            "waiting_confirmation",
            "succeeded",
            api_key=first_key,
        )
        _show("2. 任务状态", client.get(f"{API_PREFIX}/tasks/{task_id}", headers=_auth(first_key)))
        print(f"（等的是：{waiting.get('confirmation', {}).get('summary')}）")

        # 3. 事件流——**先换一张一次性票** ✓✓（EventSource 带不了头 ✓✓，
        # ADR-0095 ✓✓）。
        ticket = client.post(
            f"{API_PREFIX}/tasks/{task_id}/events/ticket",
            headers=_auth(first_key),
        ).json()["ticket"]
        stream = client.get(
            f"{API_PREFIX}/tasks/{task_id}/events",
            params={"ticket": ticket},
        )
        print("\n--- 3. 事件流（SSE，凭票开）---")
        print(stream.text.strip())

        # 4. 断线重连——带 Last-Event-ID 回来。
        # SSE 每条事件的最后一行是 "id: <序号>"——那就是游标。
        last_id = stream.text.strip().splitlines()[-1].removeprefix("id: ")
        # **票只用一次** ✓✓--**重连要再换一张** ✓✓（ADR-0095 ✓✓）。
        resumed_ticket = client.post(
            f"{API_PREFIX}/tasks/{task_id}/events/ticket",
            headers=_auth(first_key),
        ).json()["ticket"]
        resumed = client.get(
            f"{API_PREFIX}/tasks/{task_id}/events",
            params={"ticket": resumed_ticket},
            headers={"Last-Event-ID": last_id},
        )
        print("\n--- 4. 断线重连（Last-Event-ID）---")
        print(f"最后收到的序号：{last_id}；重连后收到：{resumed.text.strip()!r}")

        # 5. 学习者点头——计划落成新版本。
        approved = client.post(
            f"{API_PREFIX}/tasks/{task_id}/confirmation",
            headers=_auth(first_key),
            json={"decision": "approve", "reason": "可以，这样排"},
        )
        _show("5. 学习者点头", approved)
        _wait_for_state(client, task_id, "succeeded", "failed", api_key=first_key)
        _show(
            "5b. 点头之后",
            client.get(f"{API_PREFIX}/tasks/{task_id}", headers=_auth(first_key)),
        )

        # 6. 学习者说「不」——理由被记下来。
        second = client.post(
            f"{API_PREFIX}/tasks",
            headers=_auth(second_key),
            json={
                "kind": "adaptation",
                "subject": second_goal_id,
                "payload": {
                    "reason": "再排一次",
                    "time_commitments_changed": True,
                },
            },
        )
        second_id = second.json()["id"]
        _wait_for_state(
            client,
            second_id,
            "waiting_confirmation",
            "succeeded",
            api_key=second_key,
        )
        rejected = client.post(
            f"{API_PREFIX}/tasks/{second_id}/confirmation",
            headers=_auth(second_key),
            json={"decision": "reject", "reason": "这周没时间，下次再说"},
        )
        _show("6. 学习者说「不」", rejected)

        # 7. 叫停与统一错误响应。
        third = client.post(
            f"{API_PREFIX}/tasks",
            headers=_auth(third_key),
            json={
                "kind": "adaptation",
                "subject": third_goal_id,
                "payload": {
                    "reason": "排一次",
                    "time_commitments_changed": True,
                },
            },
        )
        third_id = third.json()["id"]
        _wait_for_state(
            client,
            third_id,
            "waiting_confirmation",
            "succeeded",
            api_key=third_key,
        )
        cancelled = client.post(
            f"{API_PREFIX}/tasks/{third_id}/cancel",
            headers=_auth(third_key),
            json={"reason": "不用了"},
        )
        _show("7. 叫停", cancelled)
        _show(
            "7b. 统一错误响应",
            client.get(f"{API_PREFIX}/tasks/task-nobody", headers=_auth(third_key)),
        )


if __name__ == "__main__":
    main()
