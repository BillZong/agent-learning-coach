"""学习交互的契约测试（Day 60）。

**测四件事** ✓✓：

1. **会话开得起来、读得到** ✓✓；
2. **练习登记得进去、列得出来** ✓✓——**而且响应里没有答案** ✓✓；
3. **作答提交得上去，反馈当场回来** ✓✓——**判定、分数、逐维度** ✓✓；
4. **问一句、答一句** ✓✓——**消息进会话** ✓✓ ✓✓。

**「响应里没有答案」是这一页最要紧的一条** ✓✓——**把正确选项发给浏览器等于
把题抄在客户端** ✗✗ ✓✓。

**完全离线** ✓✓——``TestClient`` 在进程内跑 ✓✓，**不联网、不连数据库** ✓✓。
"""

from __future__ import annotations

from collections.abc import Iterator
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
def client() -> Iterator[TestClient]:
    """造一个客户端 ✓✓。

    Yields:
        测试客户端 ✓✓。
    """
    with TestClient(create_app_with(_repositories())) as test_client:
        yield test_client


def _seed(client: TestClient) -> tuple[str, str]:
    """**登记学习者与课程** ✓✓。

    Args:
        client: 客户端 ✓✓。

    Returns:
        学习者 id 与课程 id ✓✓。
    """
    learner = client.post(f"{API_PREFIX}/learners", json={"name": "小林"}).json()
    authenticate(client, str(learner["api_key"]))
    course = client.post(
        f"{API_PREFIX}/courses",
        json={
            "title": "Python 基础",
            "points": [{"id": "k1", "title": "作用域", "summary": "会解释作用域"}],
            "relations": [],
        },
    ).json()
    return str(learner["id"]), str(course["id"])


def _exercise(client: TestClient, course_id: str) -> dict[str, object]:
    """**登记一道选择题** ✓✓。

    Args:
        client: 客户端 ✓✓。
        course_id: 课程 id ✓✓。

    Returns:
        练习 ✓✓。
    """
    response = client.post(
        f"{API_PREFIX}/exercises",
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
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return body


# --- 会话 -----------------------------------------------------------------


def test_a_session_can_be_started_and_read(client: TestClient) -> None:
    """**开一场会话，再读回来** ✓✓。"""
    learner_id, course_id = _seed(client)

    created = client.post(
        f"{API_PREFIX}/sessions",
        json={
            "learner_id": learner_id,
            "course_id": course_id,
            "focus_point_id": "k1",
            "mode": "direct",
            "at": AT,
        },
    )
    assert created.status_code == 201, created.text
    session = created.json()
    assert session["messages"] == []

    read = client.get(f"{API_PREFIX}/sessions/{session['session_id']}")
    assert read.status_code == 200
    assert read.json()["session_id"] == session["session_id"]

    listed = client.get(
        f"{API_PREFIX}/sessions",
        params={"learner_id": learner_id, "course_id": course_id},
    )
    assert listed.status_code == 200
    assert [item["session_id"] for item in listed.json()] == [session["session_id"]]


def test_generating_an_exercise_creates_one(client: TestClient) -> None:
    """**「出一道练习」这条路通了** ✓✓--**题目真的进库了** ✓✓ ✓✓。

    **这是 P5-7** ✓✓--**生成器早就有** ✗✗--**但没有端点调它** ✗✗--**界面里只能
    「先登记一道」** ✗✗ ✓✓。
    """
    _learner_id, course_id = _seed(client)

    response = client.post(
        f"{API_PREFIX}/exercises/generate",
        json={
            "course_id": course_id,
            "point_ids": ["k1"],
            "type": "choice",
            "difficulty": "basic",
        },
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["course_id"] == course_id
    assert body["knowledge"] == ["k1"]
    assert body["prompt"]
    listed = client.get(f"{API_PREFIX}/exercises", params={"point_id": "k1"})
    assert [item["id"] for item in listed.json()] == [body["id"]]


def test_the_same_exercise_is_not_stored_twice(client: TestClient) -> None:
    """**同内容不重复入库** ✓✓--**再出一次拿回的还是那一条** ✓✓--**所以是 200** ✓✓ ✓✓。

    **标识由内容推导** ✓✓--**同一次出题得到同一个标识** ✓✓ ✓✓。
    """
    _learner_id, course_id = _seed(client)
    payload = {
        "course_id": course_id,
        "point_ids": ["k1"],
        "type": "choice",
        "difficulty": "basic",
    }

    first = client.post(f"{API_PREFIX}/exercises/generate", json=payload)
    second = client.post(f"{API_PREFIX}/exercises/generate", json=payload)

    assert first.status_code == 201, first.text
    assert second.status_code == 200, second.text
    assert first.json()["id"] == second.json()["id"]
    listed = client.get(f"{API_PREFIX}/exercises", params={"point_id": "k1"})
    assert len(listed.json()) == 1


def test_a_generated_exercise_does_not_carry_the_answer(client: TestClient) -> None:
    """**生成的题不外泄答案** ✓✓--**响应体里没有正确选项** ✓✓ ✓✓。

    **把正确选项发给浏览器等于把题抄在客户端** ✗✗ ✓✓。
    """
    _learner_id, course_id = _seed(client)

    response = client.post(
        f"{API_PREFIX}/exercises/generate",
        json={
            "course_id": course_id,
            "point_ids": ["k1"],
            "type": "choice",
            "difficulty": "basic",
        },
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert "correct_choices" not in body
    assert "expected_answer" not in body


def test_another_learner_cannot_read_the_conversation(client: TestClient) -> None:
    """**完整的对话只给它的主人** ✗✗--**S-2** ✓✓--**限制访问比脱敏更对** ✓✓ ✓✓。

    **会话里是学习者与教练的整段对话** ✗✗--**它没有脱敏** ✗✗--**所以靠的是
    「只有主人能读」** ✗✗--**这件事要有测试守着** ✗✗--**不然哪天守卫掉了没人
    知道** ✗✗ ✓✓。

    **别人的凭证读别人的会话也是 401** ✗✗--**404 与 401 一样** ✗✗--**分开就成了
    枚举口** ✗✗ ✓✓。
    """
    learner_id, course_id = _seed(client)
    session = client.post(
        f"{API_PREFIX}/sessions",
        json={
            "learner_id": learner_id,
            "course_id": course_id,
            "focus_point_id": "k1",
            "mode": "direct",
            "at": AT,
        },
    ).json()
    client.post(
        f"{API_PREFIX}/sessions/{session['session_id']}/messages",
        json={"content": "作用域到底怎么回事？", "at": AT + 1},
    )

    other = client.post(f"{API_PREFIX}/learners", json={"name": "小红"}).json()

    response = client.get(
        f"{API_PREFIX}/sessions/{session['session_id']}",
        headers={"Authorization": f"Bearer {other['api_key']}"},
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_reading_an_unknown_session_returns_404(client: TestClient) -> None:
    """**读不存在的会话返回 404** ✓✓--**先认证，再看资源** ✓✓ ✓✓。"""
    _seed(client)
    response = client.get(f"{API_PREFIX}/sessions/session-nobody")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_a_message_gets_an_answer(client: TestClient) -> None:
    """**问一句，答一句** ✓✓——**两条消息都进会话** ✓✓ ✓✓。"""
    learner_id, course_id = _seed(client)
    session = client.post(
        f"{API_PREFIX}/sessions",
        json={
            "learner_id": learner_id,
            "course_id": course_id,
            "focus_point_id": "k1",
            "mode": "direct",
            "at": AT,
        },
    ).json()

    response = client.post(
        f"{API_PREFIX}/sessions/{session['session_id']}/messages",
        json={"content": "作用域到底怎么回事？", "at": AT + 1},
    )

    assert response.status_code == 200, response.text
    messages = response.json()["messages"]
    assert [item["role"] for item in messages] == ["learner", "coach"]
    assert messages[0]["content"] == "作用域到底怎么回事？"
    assert messages[1]["content"]


# --- 练习 -----------------------------------------------------------------


def test_an_exercise_can_be_registered_and_listed(client: TestClient) -> None:
    """**登记一道练习，再列出来** ✓✓。"""
    _, course_id = _seed(client)
    exercise = _exercise(client, course_id)

    listed = client.get(f"{API_PREFIX}/exercises", params={"point_id": "k1"})

    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()] == [exercise["id"]]


def test_the_exercise_response_has_no_answers(client: TestClient) -> None:
    """**响应里没有答案** ✓✓--**把正确选项发给浏览器等于把题抄在客户端** ✗✗ ✓✓。"""
    _, course_id = _seed(client)
    _exercise(client, course_id)

    response = client.get(f"{API_PREFIX}/exercises", params={"point_id": "k1"})

    body = response.text
    # **选项本身要给** ✓✓--**不给就没法作答** ✓✓;
    # **「哪个选项是对的」不给** ✗✗ ✓✓。
    assert "correct_choices" not in body
    assert "expected_answer" not in body
    assert '"text":"不能"' in body


# --- 作答与反馈 -----------------------------------------------------------


def test_submitting_an_answer_returns_feedback(client: TestClient) -> None:
    """**提交作答，当场拿到反馈** ✓✓。"""
    learner_id, course_id = _seed(client)
    exercise = _exercise(client, course_id)

    response = client.post(
        f"{API_PREFIX}/submissions",
        json={
            "learner_id": learner_id,
            "exercise_id": exercise["id"],
            "kind": "choices",
            "choices": ["b"],
            "at": AT + 1,
        },
    )

    assert response.status_code == 201, response.text
    feedback = response.json()
    assert feedback["verdict"] == "correct"
    assert feedback["score"] == 1.0
    assert feedback["attempt"] == 1
    assert feedback["feedback"]


def test_a_wrong_answer_is_told_so(client: TestClient) -> None:
    """**答错了要直说** ✓✓--**「判不了」与「错」不是一回事** ✓✓ ✓✓。"""
    learner_id, course_id = _seed(client)
    exercise = _exercise(client, course_id)

    response = client.post(
        f"{API_PREFIX}/submissions",
        json={
            "learner_id": learner_id,
            "exercise_id": exercise["id"],
            "kind": "choices",
            "choices": ["a"],
            "at": AT + 1,
        },
    )

    assert response.status_code == 201, response.text
    assert response.json()["verdict"] == "incorrect"


def test_the_answer_must_match_the_exercise_type(client: TestClient) -> None:
    """**答案与题型不符要被拒** ✓✓——**领域规则在领域层** ✓✓ ✓✓。"""
    learner_id, course_id = _seed(client)
    exercise = _exercise(client, course_id)

    response = client.post(
        f"{API_PREFIX}/submissions",
        json={
            "learner_id": learner_id,
            "exercise_id": exercise["id"],
            "kind": "text",
            "text": "不能",
            "at": AT + 1,
        },
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "domain_error"


def test_submitting_to_an_unknown_exercise_is_rejected(client: TestClient) -> None:
    """**题不存在要说清楚** ✓✓。"""
    learner_id, _ = _seed(client)

    response = client.post(
        f"{API_PREFIX}/submissions",
        json={
            "learner_id": learner_id,
            "exercise_id": "ex-nobody",
            "kind": "text",
            "text": "不能",
            "at": AT + 1,
        },
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


# --- 界面 -----------------------------------------------------------------


def test_the_interaction_page_is_served(client: TestClient) -> None:
    """**学习交互页发得出来** ✓✓。"""
    response = client.get(f"{UI_PREFIX}/session.html")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/html")
