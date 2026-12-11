"""API 认证的测试（Day 67 · S-1）。

**认证解决的是什么问题** ✓✓--**学习者标识是请求参数，不是凭证** ✗✗--
**知道 id 就能读别人的数据** ✗✗ ✗✗（安全评审 S-1 ✓✓）✓✓。

**测六件事** ✓✓：

1. **登记时给一把钥匙** ✓✓--**明文只出现一次** ✗✗ ✓✓；
2. **没有凭证就是 401** ✓✓ ✓✓；
3. **错的凭证也是 401** ✓✓ ✓✓；
4. **别人的凭证读别人的数据也是 401** ✓✓--**404 与 401 一样** ✓✓--**分开就成了
   枚举口** ✗✗ ✓✓ ✓✓；
5. **库里没有明文** ✗✗ ✓✓；
6. **同一把钥匙能正常用** ✓✓ ✓✓。

**完全离线** ✓✓--**内存仓储 + 脚本化模型** ✓✓ ✓✓。
"""

from __future__ import annotations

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
        tasks=InMemoryTaskRepository(),
        exercises=InMemoryExerciseRepository(),
        rubrics=InMemoryRubricRepository(),
        submissions=InMemorySubmissionRepository(),
        assessments=InMemoryAssessmentRepository(),
        evidences=InMemoryEvidenceRepository(),
        sessions=InMemoryLearningSessionRepository(),
    )


@pytest.fixture
def repositories() -> Iterator[Repositories]:
    """**一套带学习者的仓储** ✓✓。

    Yields:
        仓储盒子 ✓✓。
    """
    yield _repositories()


@pytest.fixture
def client(repositories: Repositories) -> Iterator[TestClient]:
    """造一个客户端 ✓✓。

    Yields:
        测试客户端 ✓✓。
    """
    with TestClient(create_app_with(repositories)) as test_client:
        yield test_client


def _register(client: TestClient, name: str = "小林") -> dict[str, Any]:
    """**登记一个学习者** ✓✓--**返回带 api_key 的响应体** ✓✓ ✓✓。

    Args:
        client: 客户端 ✓✓。
        name: 名字 ✓✓。

    Returns:
        响应体 ✓✓。
    """
    response = client.post(f"{API_PREFIX}/learners", json={"name": name})
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


def test_registration_issues_a_key_once(client: TestClient) -> None:
    """**登记时给一把钥匙** ✓✓--**明文只出现这一次** ✗✗ ✓✓。"""
    body = _register(client)

    assert body["api_key"]
    assert body["api_key"].startswith("aglc.")


def test_the_key_is_not_stored_in_plaintext(
    client: TestClient,
    repositories: Repositories,
) -> None:
    """**库里没有明文** ✗✗--**只有哈希** ✗✗ ✓✓。"""
    body = _register(client)
    api_key = str(body["api_key"])

    record = asyncio_run_learner(repositories, str(body["id"]))

    assert api_key not in record.credential_hash
    assert record.credential_hash.startswith("pbkdf2_sha256$")


def asyncio_run_learner(repositories: Repositories, learner_id: str) -> Any:
    """**读出学习者记录** ✓✓。

    Args:
        repositories: 仓储盒子 ✓✓。
        learner_id: 学习者标识 ✓✓。

    Returns:
        学习者 ✓✓。
    """
    import asyncio

    from agent_learning_coach.core.learning.domain import LearnerId

    record = asyncio.run(repositories.learners.load(LearnerId(learner_id)))
    assert record is not None
    return record.value


def test_who_am_i_returns_the_learner_of_the_key(client: TestClient) -> None:
    """**「我是谁」问的是这把钥匙对应的人** ✓✓--**界面登录靠它** ✓✓ ✓✓。"""
    body = _register(client)

    response = client.get(
        f"{API_PREFIX}/learners/me",
        headers={"Authorization": f"Bearer {body['api_key']}"},
    )

    assert response.status_code == 200, response.text
    assert response.json()["id"] == body["id"]
    assert response.json()["name"] == body["name"]


def test_who_am_i_without_a_credential_is_401(client: TestClient) -> None:
    """**没有凭证就是 401** ✗✗--**「我是谁」也不能白问** ✗✗ ✓✓。"""
    _register(client)

    response = client.get(f"{API_PREFIX}/learners/me")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_who_am_i_with_a_wrong_key_is_401(client: TestClient) -> None:
    """**钥匙不对就是 401** ✗✗--**不告诉你它是谁** ✗✗ ✓✓。"""
    _register(client)

    response = client.get(
        f"{API_PREFIX}/learners/me",
        headers={"Authorization": "Bearer aglc.learner-nobody.secret"},
    )

    assert response.status_code == 401


def test_reading_without_a_credential_is_401(client: TestClient) -> None:
    """**没有凭证就是 401** ✓✓--**标识不是凭证** ✗✗ ✓✓。"""
    body = _register(client)

    response = client.get(f"{API_PREFIX}/learners/{body['id']}")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_reading_with_a_wrong_key_is_401(client: TestClient) -> None:
    """**错的凭证也是 401** ✓✓ ✓✓。"""
    body = _register(client)

    response = client.get(
        f"{API_PREFIX}/learners/{body['id']}",
        headers={"Authorization": "Bearer aglc.learner-x.not-a-real-key"},
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_reading_another_learner_with_your_own_key_is_401(client: TestClient) -> None:
    """**拿自己的钥匙读别人的数据也是 401** ✓✓--**枚举口要堵上** ✗✗ ✓✓。"""
    mine = _register(client, "小林")
    other = _register(client, "小红")

    response = client.get(
        f"{API_PREFIX}/learners/{other['id']}",
        headers={"Authorization": f"Bearer {mine['api_key']}"},
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_reading_with_its_own_key_works(client: TestClient) -> None:
    """**用自己的钥匙就能读自己的数据** ✓✓ ✓✓。"""
    body = _register(client)

    response = client.get(
        f"{API_PREFIX}/learners/{body['id']}",
        headers={"Authorization": f"Bearer {body['api_key']}"},
    )

    assert response.status_code == 200
    assert response.json()["id"] == body["id"]


def test_the_response_never_carries_the_hash(client: TestClient) -> None:
    """**读学习者不返回哈希** ✗✗--**哈希也不该到处传** ✗✗ ✓✓。"""
    body = _register(client)

    response = client.get(
        f"{API_PREFIX}/learners/{body['id']}",
        headers={"Authorization": f"Bearer {body['api_key']}"},
    )

    assert "credential_hash" not in response.text
    assert "pbkdf2" not in response.text


def test_the_key_survives_a_new_server(repositories: Repositories) -> None:
    """**同一把钥匙在新进程里照样能用** ✓✓--**它不是内存里的临时状态** ✗✗ ✓✓。"""
    from agent_learning_coach.core.application.authentication import AuthenticationService
    from agent_learning_coach.core.learning.domain import LearnerId

    first = TestClient(create_app_with(repositories))
    body = _register(first)
    api_key = str(body["api_key"])

    service = AuthenticationService(learners=repositories.learners)

    assert asyncio_run_authenticate(service, api_key) == LearnerId(str(body["id"]))


def asyncio_run_authenticate(service: Any, api_key: str) -> Any:
    """**跑一次认证** ✓✓。

    Args:
        service: 认证服务 ✓✓。
        api_key: 明文令牌 ✓✓。

    Returns:
        学习者标识 ✓✓。
    """
    import asyncio

    return asyncio.run(service.authenticate(api_key))


# --- 提交作答要凭证（Day 87 · ADR-0091）----------------------------------


def _submission_body(learner_id: str, exercise_id: str = "ex-whatever") -> dict[str, Any]:
    """一份最小的作答请求体 ✓✓。

    **题在不在不影响「先认证」这一步** ✓✓--**没凭证的时候连「题存不存在」都不说**
    ✗✗ ✓✓。

    Args:
        learner_id: 请求体里写的学习者 ✓✓。
        exercise_id: 题目标识 ✓✓。

    Returns:
        请求体 ✓✓。
    """
    return {
        "learner_id": learner_id,
        "exercise_id": exercise_id,
        "kind": "choices",
        "choices": ["a"],
        "at": 1_700_000_000.0,
    }


def test_submitting_without_a_credential_is_401(client: TestClient) -> None:
    """**没有凭证就不能提交作答** ✓✓--**它写的是这个人的证据与进度** ✗✗。

    **这一条一直写在 ADR-0070 §5 的表里，代码里漏了** ✗✗--Day 87 补齐 ✓✓。

    Args:
        client: 测试客户端 ✓✓。
    """
    body = _register(client)

    response = client.post(
        f"{API_PREFIX}/submissions",
        json=_submission_body(str(body["id"])),
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_submitting_with_a_wrong_key_is_401(client: TestClient) -> None:
    """**乱写的密钥也是 401** ✓✓--**不告诉它错在哪** ✗✗ ✓✓。

    Args:
        client: 测试客户端 ✓✓。
    """
    body = _register(client)

    response = client.post(
        f"{API_PREFIX}/submissions",
        headers={"Authorization": "Bearer aglc.learner-x.not-a-real-key"},
        json=_submission_body(str(body["id"])),
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_submitting_for_another_learner_is_401(client: TestClient) -> None:
    """**自己的凭证不能替别人交作业** ✓✓--**不一致就是 401，不给 403** ✗✗ ✓✓。

    **反过来是允许的** ✓✓--**拿着别人的密钥提交别人的** ✓✓--**凭证就是身份**
    ✓✓（ADR-0070 ✓✓）✓✓。

    Args:
        client: 测试客户端 ✓✓。
    """
    mine = _register(client, "小林")
    other = _register(client, "小红")

    response = client.post(
        f"{API_PREFIX}/submissions",
        headers={"Authorization": f"Bearer {mine['api_key']}"},
        json=_submission_body(str(other["id"])),
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_submitting_an_unknown_exercise_without_a_credential_is_401(
    client: TestClient,
) -> None:
    """**先认证，再看资源** ✓✓--**没凭证时连「题在不在」都不说** ✗✗ ✓✓。

    **否则「404 还是 401」就是一个存在性探针** ✗✗ ✓✓。

    Args:
        client: 测试客户端 ✓✓。
    """
    body = _register(client)

    response = client.post(
        f"{API_PREFIX}/submissions",
        json=_submission_body(str(body["id"]), exercise_id="ex-nobody"),
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


# --- 建目标、开会话、列会话也要凭证（Day 88 · ADR-0092）------------------


def _goal_body(learner_id: str, course_id: str = "course-unknown") -> dict[str, Any]:
    """一份最小的建目标请求体 ✓✓。

    **课程是个编的标识** ✓✓--**测的是「先认证」** ✓✓--**没凭证时不该泄露课程在不在**
    ✗✗ ✓✓。

    Args:
        learner_id: 请求体里写的学习者 ✓✓。
        course_id: 课程标识 ✓✓。

    Returns:
        请求体 ✓✓。
    """
    return {
        "learner_id": learner_id,
        "course_id": course_id,
        "statement": "掌握作用域",
        "outcomes": ["能解释作用域"],
    }


def _session_body(learner_id: str) -> dict[str, Any]:
    """一份最小的开会话请求体 ✓✓--**课程与知识点都是编的** ✓✓。

    Args:
        learner_id: 请求体里写的学习者 ✓✓。

    Returns:
        请求体 ✓✓。
    """
    return {
        "learner_id": learner_id,
        "course_id": "course-unknown",
        "focus_point_id": "k1",
        "mode": "direct",
        "at": 1_700_000_000.0,
    }


def test_registering_a_goal_without_a_credential_is_401(client: TestClient) -> None:
    """**没有凭证就不能给谁建目标** ✓✓--**目标得挂在某个学习者名下** ✗✗。

    **这一条一直写在 ADR-0070 §5 的表里，代码里漏了** ✗✗--Day 88 补齐 ✓✓。

    Args:
        client: 测试客户端 ✓✓。
    """
    body = _register(client)

    response = client.post(f"{API_PREFIX}/goals", json=_goal_body(str(body["id"])))

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_registering_a_goal_for_another_learner_is_401(client: TestClient) -> None:
    """**自己的凭证不能替别人建目标** ✓✓--**不一致就是 401** ✗✗ ✓✓。

    Args:
        client: 测试客户端 ✓✓。
    """
    mine = _register(client, "小林")
    other = _register(client, "小红")

    response = client.post(
        f"{API_PREFIX}/goals",
        headers={"Authorization": f"Bearer {mine['api_key']}"},
        json=_goal_body(str(other["id"])),
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_starting_a_session_without_a_credential_is_401(client: TestClient) -> None:
    """**没有凭证也开不了会话** ✓✓--**会话同样挂在学习者名下** ✗✗ ✓✓。

    Args:
        client: 测试客户端 ✓✓。
    """
    body = _register(client)

    response = client.post(f"{API_PREFIX}/sessions", json=_session_body(str(body["id"])))

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_starting_a_session_for_another_learner_is_401(client: TestClient) -> None:
    """**自己的凭证不能替别人开会话** ✓✓ ✓✓。

    Args:
        client: 测试客户端 ✓✓。
    """
    mine = _register(client, "小林")
    other = _register(client, "小红")

    response = client.post(
        f"{API_PREFIX}/sessions",
        headers={"Authorization": f"Bearer {mine['api_key']}"},
        json=_session_body(str(other["id"])),
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_listing_sessions_without_a_credential_is_401(client: TestClient) -> None:
    """**没有凭证列不了会话** ✓✓--**会话记录里有对话，那是学习者的事** ✗✗ ✓✓。

    Args:
        client: 测试客户端 ✓✓。
    """
    body = _register(client)

    response = client.get(
        f"{API_PREFIX}/sessions",
        params={"learner_id": str(body["id"]), "course_id": "course-unknown"},
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_listing_another_learners_sessions_is_401(client: TestClient) -> None:
    """**拿自己的钥匙列别人的会话也是 401** ✓✓--**不建枚举口** ✗✗ ✓✓。

    Args:
        client: 测试客户端 ✓✓。
    """
    mine = _register(client, "小林")
    other = _register(client, "小红")

    response = client.get(
        f"{API_PREFIX}/sessions",
        headers={"Authorization": f"Bearer {mine['api_key']}"},
        params={"learner_id": str(other["id"]), "course_id": "course-unknown"},
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


# --- 读诊断也要凭证（Day 88 续 · ADR-0092）-------------------------------


def _goal_id_for(client: TestClient, learner: dict[str, Any]) -> str:
    """**给某个学习者造一个目标** ✓✓--**课程是公开建的** ✓✓，**目标要用他自己的钥匙** ✓✓。

    Args:
        client: 测试客户端 ✓✓。
        learner: 学习者响应体（含 id 与 api_key）✓✓。

    Returns:
        目标标识 ✓✓。
    """
    headers = {"Authorization": f"Bearer {learner['api_key']}"}
    course = client.post(
        f"{API_PREFIX}/courses",
        json={
            "title": "Python 基础",
            "points": [{"id": "k1", "title": "作用域", "summary": "会解释作用域"}],
        },
    ).json()
    goal = client.post(
        f"{API_PREFIX}/goals",
        headers=headers,
        json={
            "learner_id": learner["id"],
            "course_id": course["id"],
            "statement": "掌握作用域",
            "outcomes": ["能解释作用域"],
        },
    ).json()
    return str(goal["id"])


def _diagnosis_id_for(client: TestClient, learner: dict[str, Any]) -> str:
    """**给某个学习者造一条诊断** ✓✓--**判定要带依据** ✓✓，所以先登记一道题** ✓✓。

    Args:
        client: 测试客户端 ✓✓。
        learner: 学习者响应体（含 id 与 api_key）✓✓。

    Returns:
        诊断标识 ✓✓。
    """
    headers = {"Authorization": f"Bearer {learner['api_key']}"}
    goal_id = _goal_id_for(client, learner)
    # **判定要带依据** ✓✓--**依据就是那道题的作答** ✓✓（ADR-0023 ✓✓）✓✓。
    exercise = client.post(
        f"{API_PREFIX}/goals/{goal_id}/exercises",
        headers=headers,
        json={"prompt": "变量在外层函数里还能访问到吗？", "point_id": "k1"},
    )
    assert exercise.status_code == 201, exercise.text
    diagnosis = client.post(
        f"{API_PREFIX}/goals/{goal_id}/diagnoses",
        headers=headers,
        json={
            "at": 1_700_000_000.0,
            "verdicts": [
                {
                    "point_id": "k1",
                    "verdict": "gap",
                    "reason": "不会",
                    "evidence": [
                        {
                            "exercise_id": exercise.json()["id"],
                            "answer": "不能访问",
                            "grading": "incorrect",
                        },
                    ],
                },
            ],
        },
    )
    assert diagnosis.status_code == 201, diagnosis.text
    return str(diagnosis.json()["id"])


def test_reading_a_diagnosis_without_a_credential_is_401(client: TestClient) -> None:
    """**没有凭证读不了诊断** ✓✓--**诊断里有学习者的作答与判定** ✗✗ ✓✓。

    Args:
        client: 测试客户端 ✓✓。
    """
    learner = _register(client)
    diagnosis_id = _diagnosis_id_for(client, learner)

    response = client.get(f"{API_PREFIX}/diagnoses/{diagnosis_id}")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_reading_another_learners_diagnosis_is_401(client: TestClient) -> None:
    """**拿自己的钥匙读别人的诊断也是 401** ✓✓--**不建枚举口** ✗✗ ✓✓。

    Args:
        client: 测试客户端 ✓✓。
    """
    mine = _register(client, "小林")
    other = _register(client, "小红")
    diagnosis_id = _diagnosis_id_for(client, other)

    response = client.get(
        f"{API_PREFIX}/diagnoses/{diagnosis_id}",
        headers={"Authorization": f"Bearer {mine['api_key']}"},
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_reading_your_own_diagnosis_works(client: TestClient) -> None:
    """**用自己的钥匙读自己的诊断照旧 200** ✓✓ ✓✓。

    Args:
        client: 测试客户端 ✓✓。
    """
    learner = _register(client)
    diagnosis_id = _diagnosis_id_for(client, learner)

    response = client.get(
        f"{API_PREFIX}/diagnoses/{diagnosis_id}",
        headers={"Authorization": f"Bearer {learner['api_key']}"},
    )

    assert response.status_code == 200, response.text
    assert response.json()["id"] == diagnosis_id


# --- 任务端点也要凭证（Day 89 · ADR-0093）--------------------------------


def _task_id_for(client: TestClient, learner: dict[str, Any]) -> str:
    """**给某个学习者造一个任务** ✓✓--**主体是目标标识** ✓✓（ADR-0093 ✓✓）。

    Args:
        client: 测试客户端 ✓✓。
        learner: 学习者响应体（含 id 与 api_key）✓✓。

    Returns:
        任务标识 ✓✓。
    """
    headers = {"Authorization": f"Bearer {learner['api_key']}"}
    course = client.post(
        f"{API_PREFIX}/courses",
        json={
            "title": "Python 基础",
            "points": [{"id": "k1", "title": "作用域", "summary": "会解释作用域"}],
        },
    ).json()
    goal = client.post(
        f"{API_PREFIX}/goals",
        headers=headers,
        json={
            "learner_id": learner["id"],
            "course_id": course["id"],
            "statement": "掌握作用域",
            "outcomes": ["能解释作用域"],
        },
    ).json()
    task = client.post(
        f"{API_PREFIX}/tasks",
        headers=headers,
        json={"kind": "adaptation", "subject": goal["id"], "payload": {"reason": "补薄弱点"}},
    )
    assert task.status_code == 202, task.text
    return str(task.json()["id"])


def test_submitting_a_task_without_a_credential_is_401(client: TestClient) -> None:
    """**没有凭证不能提交任务** ✓✓--**任务归它的主体的主人** ✓✓ ✓✓。

    Args:
        client: 测试客户端 ✓✓。
    """
    learner = _register(client)
    _task_id_for(client, learner)

    response = client.post(
        f"{API_PREFIX}/tasks",
        json={"kind": "adaptation", "subject": "g1", "payload": {"reason": "补薄弱点"}},
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_submitting_a_task_for_another_learners_goal_is_401(client: TestClient) -> None:
    """**自己的凭证不能替别人提交任务** ✓✓--**而且不建任务** ✓✓。

    Args:
        client: 测试客户端 ✓✓。
    """
    mine = _register(client, "小林")
    other = _register(client, "小红")
    headers = {"Authorization": f"Bearer {other['api_key']}"}
    course = client.post(
        f"{API_PREFIX}/courses",
        json={
            "title": "Python 基础",
            "points": [{"id": "k1", "title": "作用域", "summary": "会解释作用域"}],
        },
    ).json()
    goal = client.post(
        f"{API_PREFIX}/goals",
        headers=headers,
        json={
            "learner_id": other["id"],
            "course_id": course["id"],
            "statement": "掌握作用域",
            "outcomes": ["能解释作用域"],
        },
    ).json()
    versions_before = client.get(
        f"{API_PREFIX}/goals/{goal['id']}/plan/versions",
        headers=headers,
    ).json()

    response = client.post(
        f"{API_PREFIX}/tasks",
        headers={"Authorization": f"Bearer {mine['api_key']}"},
        json={"kind": "adaptation", "subject": goal["id"], "payload": {"reason": "补薄弱点"}},
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"
    # **没有任务被建出来** ✓✓--**所以计划版本一个也没多** ✓✓。
    versions_after = client.get(
        f"{API_PREFIX}/goals/{goal['id']}/plan/versions",
        headers=headers,
    ).json()
    assert len(versions_after) == len(versions_before)


def test_reading_a_task_without_a_credential_is_401(client: TestClient) -> None:
    """**没有凭证读不了任务** ✓✓--**任务里是学习者的计划与提案** ✗✗ ✓✓。

    Args:
        client: 测试客户端 ✓✓。
    """
    learner = _register(client)
    task_id = _task_id_for(client, learner)

    response = client.get(f"{API_PREFIX}/tasks/{task_id}")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_reading_another_learners_task_is_401(client: TestClient) -> None:
    """**拿自己的钥匙读别人的任务也是 401** ✓✓ ✓✓。

    Args:
        client: 测试客户端 ✓✓。
    """
    mine = _register(client, "小林")
    other = _register(client, "小红")
    task_id = _task_id_for(client, other)

    response = client.get(
        f"{API_PREFIX}/tasks/{task_id}",
        headers={"Authorization": f"Bearer {mine['api_key']}"},
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_reading_your_own_task_works(client: TestClient) -> None:
    """**用自己的钥匙读自己的任务照旧 200** ✓✓ ✓✓。

    Args:
        client: 测试客户端 ✓✓。
    """
    learner = _register(client)
    task_id = _task_id_for(client, learner)

    response = client.get(
        f"{API_PREFIX}/tasks/{task_id}",
        headers={"Authorization": f"Bearer {learner['api_key']}"},
    )

    assert response.status_code == 200, response.text
    assert response.json()["id"] == task_id


def test_minting_a_ticket_for_another_learners_task_is_401(
    client: TestClient,
) -> None:
    """**换票也要凭证** ✓✓--**拿自己的钥匙换别人任务的票是 401** ✓✓ ✓✓。

    **事件流本身凭票开** ✓✓（ADR-0095 ✓✓）--**所以「是不是这条任务的主人」在
    换票那一步判** ✓✓（ADR-0093 ✓✓）✓✓。

    Args:
        client: 测试客户端 ✓✓。
    """
    mine = _register(client, "小林")
    other = _register(client, "小红")
    task_id = _task_id_for(client, other)

    response = client.post(
        f"{API_PREFIX}/tasks/{task_id}/events/ticket",
        headers={"Authorization": f"Bearer {mine['api_key']}"},
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_opening_an_event_stream_without_a_ticket_is_401(client: TestClient) -> None:
    """**没有票开不了流** ✓✓——**凭证头在这儿不算数** ✓✓（ADR-0095 ✓✓）。

    Args:
        client: 测试客户端 ✓✓。
    """
    learner = _register(client)
    task_id = _task_id_for(client, learner)

    response = client.get(
        f"{API_PREFIX}/tasks/{task_id}/events",
        headers={"Authorization": f"Bearer {learner['api_key']}"},
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_cancelling_another_learners_task_is_401(client: TestClient) -> None:
    """**不能替别人叫停任务** ✓✓ ✓✓。

    Args:
        client: 测试客户端 ✓✓。
    """
    mine = _register(client, "小林")
    other = _register(client, "小红")
    task_id = _task_id_for(client, other)

    response = client.post(
        f"{API_PREFIX}/tasks/{task_id}/cancel",
        headers={"Authorization": f"Bearer {mine['api_key']}"},
        json={"reason": "不调了"},
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_answering_another_learners_confirmation_is_401(client: TestClient) -> None:
    """**不能替别人点头或说不** ✓✓--**那是学习者自己的决定** ✗✗ ✓✓。

    Args:
        client: 测试客户端 ✓✓。
    """
    mine = _register(client, "小林")
    other = _register(client, "小红")
    task_id = _task_id_for(client, other)

    response = client.post(
        f"{API_PREFIX}/tasks/{task_id}/confirmation",
        headers={"Authorization": f"Bearer {mine['api_key']}"},
        json={"decision": "approve"},
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


# --- 登记诊断题也要凭证（Day 90 · ADR-0094）------------------------------


def test_registering_a_diagnostic_exercise_without_a_credential_is_401(
    client: TestClient,
) -> None:
    """**没有凭证不能往目标里写题** ✓✓--**这是往别人的目标里写东西** ✗✗ ✓✓。

    **端点清单摊开时发现的漏项** ✓✓（ADR-0094 ✓✓）--**之前这一条完全开放** ✗✗ ✓✓。

    Args:
        client: 测试客户端 ✓✓。
    """
    learner = _register(client)
    goal_id = _goal_id_for(client, learner)

    response = client.post(
        f"{API_PREFIX}/goals/{goal_id}/exercises",
        json={"prompt": "变量在外层函数里还能访问到吗？", "point_id": "k1"},
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_registering_a_diagnostic_exercise_for_another_learners_goal_is_401(
    client: TestClient,
) -> None:
    """**拿自己的钥匙不能往别人的目标里写题** ✓✓ ✓✓。

    Args:
        client: 测试客户端 ✓✓。
    """
    mine = _register(client, "小林")
    other = _register(client, "小红")
    goal_id = _goal_id_for(client, other)

    response = client.post(
        f"{API_PREFIX}/goals/{goal_id}/exercises",
        headers={"Authorization": f"Bearer {mine['api_key']}"},
        json={"prompt": "变量在外层函数里还能访问到吗？", "point_id": "k1"},
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"
