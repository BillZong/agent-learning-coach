"""**生成诊断题的端点测试**（Day 85 · ADR-0089）。

**它测什么** ✓✓：

| 测什么 | 为什么 |
| ------ | ------ |
| **端点的 HTTP 契约** ✓✓ | **界面要按这个形状调** ✓✓ |
| **同内容不重复入库** ✓✓ | **重复生成是覆盖，不是追加** ✓✓（ADR-0021 ✓✓） |
| **只认目标的主人** ✓✓ | **别人的目标 401** ✓✓（ADR-0070 ✓✓） |
| **mock 也能出题** ✓✓ | **演示与 CI 不断** ✓✓（Day 75 的教训 ✓✓） |

**完全离线** ✓✓——``TestClient`` 在进程内跑 ✓✓，**不碰网络** ✓✓ ✓✓。
"""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from agent_learning_coach.api.app import API_PREFIX, create_app_with
from agent_learning_coach.api.dependencies import Repositories
from agent_learning_coach.core.llm.mock import FailingLLMClient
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
def client() -> TestClient:
    """造一个客户端 ✓✓--**默认用 mock 模型** ✓✓。

    Returns:
        测试客户端 ✓✓。
    """
    return TestClient(create_app_with(_repositories()))


def _register_learner(client: TestClient) -> str:
    """登记一个学习者并挂上凭证 ✓✓。

    Args:
        client: 客户端 ✓✓。

    Returns:
        学习者 id ✓✓。
    """
    response = client.post(f"{API_PREFIX}/learners", json={"name": "小林"})
    assert response.status_code == 201, response.text
    body = response.json()
    authenticate(client, str(body["api_key"]))
    return str(body["id"])


def _register_course(client: TestClient) -> str:
    """登记一门课 ✓✓。

    Args:
        client: 客户端 ✓✓。

    Returns:
        课程 id ✓✓。
    """
    response = client.post(
        f"{API_PREFIX}/courses",
        json={
            "title": "Python 基础",
            "points": [
                {"id": "k1", "title": "作用域", "summary": "变量可见的范围"},
                {"id": "k2", "title": "闭包", "summary": "函数记住定义时的作用域"},
            ],
        },
    )
    assert response.status_code == 201, response.text
    return str(response.json()["id"])


def _register_goal(client: TestClient, learner_id: str, course_id: str) -> str:
    """登记一个目标（要求两个点）✓✓。

    Args:
        client: 客户端 ✓✓。
        learner_id: 学习者 id ✓✓。
        course_id: 课程 id ✓✓。

    Returns:
        目标 id ✓✓。
    """
    response = client.post(
        f"{API_PREFIX}/goals",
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
    assert response.status_code == 201, response.text
    return str(response.json()["id"])


def test_generating_covers_every_point_the_goal_asks_for(client: TestClient) -> None:
    """**不给点就覆盖目标要求的全部点** ✓✓--**诊断是给目标服务的** ✓✓ ✓✓。"""
    learner_id = _register_learner(client)
    course_id = _register_course(client)
    goal_id = _register_goal(client, learner_id, course_id)

    response = client.post(f"{API_PREFIX}/goals/{goal_id}/exercises/generate", json={})

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["created"] is True
    assert {item["point_id"] for item in body["exercises"]} == {"k1", "k2"}
    assert all(item["prompt"] for item in body["exercises"])
    assert all(item["expected_answer"] for item in body["exercises"])


def test_the_same_questions_are_not_stored_twice(client: TestClient) -> None:
    """**同内容不重复入库** ✓✓--**第二次拿回同一条** ✓✓--**200 而不是 201** ✓✓。

    **重复生成是覆盖，不是追加** ✓✓（ADR-0021 ✓✓）--**不然每点一次就多一道
    题** ✗✗ ✓✓。
    """
    learner_id = _register_learner(client)
    course_id = _register_course(client)
    goal_id = _register_goal(client, learner_id, course_id)

    first = client.post(f"{API_PREFIX}/goals/{goal_id}/exercises/generate", json={})
    second = client.post(f"{API_PREFIX}/goals/{goal_id}/exercises/generate", json={})

    assert first.status_code == 201
    assert second.status_code == 200, second.text
    assert second.json()["created"] is False
    assert [item["id"] for item in first.json()["exercises"]] == [
        item["id"] for item in second.json()["exercises"]
    ]


def test_generating_for_somebody_elses_goal_returns_401(client: TestClient) -> None:
    """**别人的目标 401** ✓✓--**不是 404** ✗✗（ADR-0070 ✓✓）✓✓。"""
    learner_id = _register_learner(client)
    course_id = _register_course(client)
    goal_id = _register_goal(client, learner_id, course_id)

    other = client.post(f"{API_PREFIX}/learners", json={"name": "别人"})
    other_key = str(other.json()["api_key"])
    response = client.post(
        f"{API_PREFIX}/goals/{goal_id}/exercises/generate",
        headers={"Authorization": f"Bearer {other_key}"},
        json={},
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_generating_for_a_point_the_goal_does_not_ask_for_returns_404(
    client: TestClient,
) -> None:
    """**要考目标没要求的点 404** ✓✓--**那不是它要诊断的东西** ✗✗ ✓✓。"""
    learner_id = _register_learner(client)
    course_id = _register_course(client)
    goal_id = _register_goal(client, learner_id, course_id)

    response = client.post(
        f"{API_PREFIX}/goals/{goal_id}/exercises/generate",
        json={"point_ids": ["k9"]},
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_the_mock_client_can_produce_questions(client: TestClient) -> None:
    """**默认的 mock 客户端也能出题** ✓✓--**演示与 CI 不断** ✓✓。

    **题面要提到那个知识点** ✓✓--**领域层据此判断「题目针对这个点」** ✓✓
    （ADR-0021 ✓✓）✓✓。
    """
    learner_id = _register_learner(client)
    course_id = _register_course(client)
    goal_id = _register_goal(client, learner_id, course_id)

    response = client.post(f"{API_PREFIX}/goals/{goal_id}/exercises/generate", json={})

    assert response.status_code == 201, response.text
    for item in response.json()["exercises"]:
        assert item["difficulty"] == "intermediate"
        assert "作用域" in item["prompt"] or "闭包" in item["prompt"]


def test_a_failing_model_gives_a_meaningful_error() -> None:
    """**模型调不通时给有意义的错误** ✓✓--**不是空壳 500** ✗✗ ✓✓。

    **上游不可用，不是请求错了** ✓✓--**所以是 503** ✓✓--**空壳 500 会让人
    以为是自己写错了** ✗✗ ✓✓。
    """
    client = TestClient(
        create_app_with(_repositories(), llm=FailingLLMClient("模型挂了")),
    )
    learner_id = _register_learner(client)
    course_id = _register_course(client)
    goal_id = _register_goal(client, learner_id, course_id)

    response = client.post(f"{API_PREFIX}/goals/{goal_id}/exercises/generate", json={})

    assert response.status_code == 503, response.text
    body = response.json()
    assert body["error"]["code"] == "generation_failed"
    assert "模型挂了" in body["error"]["message"]
