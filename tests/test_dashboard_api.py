"""学习看板的契约测试（Day 61）。

**测五件事** ✓✓：

1. **一屏拿齐** ✓✓--**进度、掌握度、薄弱点、计划、计划变更** ✓✓；
2. **「不知道」显示成「不知道」** ✓✓--**没有证据就没有掌握度** ✓✓，
   **不是 0** ✓✓（ADR-0023 ✓✓）✓✓；
3. **没有证据的点不算薄弱** ✓✓--**「不知道」不是「弱」** ✓✓ ✓✓；
4. **下一步是第一个没学会的单元** ✓✓--**计划是快照，进度会往前走** ✓✓ ✓✓；
5. **不给目标就只看课程级的部分** ✓✓--**看板不替学习者选目标** ✗✗ ✓✓。

**完全离线** ✓✓——``TestClient`` 在进程内跑 ✓✓，**不联网、不连数据库** ✓✓。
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


def _course(client: TestClient) -> tuple[str, str]:
    """**登记学习者与两点的课程** ✓✓。

    **第二个点依赖第一个** ✓✓--**前置关系要能测出「根因 vs 症状」** ✓✓ ✓✓。

    **``requires`` 的方向是「source 依赖 target」** ✓✓--**target 是 source 的前置**
    ✓✓（**写反了前置闭包会静默空掉** ✓✓）✓✓。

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
            "points": [
                {"id": "k1", "title": "作用域", "summary": "会解释作用域"},
                {"id": "k2", "title": "闭包", "summary": "会解释闭包"},
            ],
            "relations": [{"source": "k2", "target": "k1", "kind": "requires"}],
        },
    ).json()
    return str(learner["id"]), str(course["id"])


def _goal(client: TestClient, learner_id: str, course_id: str) -> str:
    """**登记一个要求掌握两个点的目标** ✓✓。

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
            "outcomes": ["能解释闭包的作用域链"],
            "requirements": [
                {"point_id": "k1", "outcome": "能解释闭包的作用域链"},
                {"point_id": "k2", "outcome": "能解释闭包的作用域链"},
            ],
            "daily_effort": {"minutes_per_day": 30},
        },
    )
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return str(body["id"])


def _exercise(client: TestClient, course_id: str, point_id: str) -> str:
    """**登记一道选择题** ✓✓。

    Args:
        client: 客户端 ✓✓。
        course_id: 课程 id ✓✓。
        point_id: 这道题考哪个点 ✓✓。

    Returns:
        练习 id ✓✓。
    """
    response = client.post(
        f"{API_PREFIX}/exercises",
        json={
            "course_id": course_id,
            "type": "choice",
            "prompt": "函数内的变量在函数外能访问到吗？",
            "difficulty": "basic",
            "point_ids": [point_id],
            "choices": [{"id": "a", "text": "能"}, {"id": "b", "text": "不能"}],
            "correct_choices": ["b"],
        },
    )
    assert response.status_code == 201, response.text
    body: dict[str, Any] = response.json()
    return str(body["id"])


def _dashboard(
    client: TestClient,
    learner_id: str,
    course_id: str,
    goal_id: str | None = None,
) -> dict[str, Any]:
    """**读一次看板** ✓✓。

    Args:
        client: 客户端 ✓✓。
        learner_id: 学习者 id ✓✓。
        course_id: 课程 id ✓✓。
        goal_id: 目标 id ✓✓；不给时为空 ✓✓。

    Returns:
        看板 ✓✓。
    """
    params: dict[str, str] = {"learner_id": learner_id, "course_id": course_id}
    if goal_id is not None:
        params["goal_id"] = goal_id
    response = client.get(f"{API_PREFIX}/dashboard", params=params)
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


# --- 一屏拿齐 -------------------------------------------------------------


def test_a_brand_new_learner_sees_an_empty_board(client: TestClient) -> None:
    """**什么都没有的时候要说「没有」** ✓✓--**不拿空计划冒充「都学会了」** ✗✗ ✓✓。"""
    learner_id, course_id = _course(client)

    board = _dashboard(client, learner_id, course_id)

    assert board["next_step"]["kind"] == "empty"
    assert board["next_step"]["detail"]
    assert board["plan"] is None
    assert board["changes"] == []


def test_the_board_lists_every_point_with_its_state(client: TestClient) -> None:
    """**每个知识点都在清单里** ✓✓--**而且用的是课程里的名字** ✓✓ ✓✓。"""
    learner_id, course_id = _course(client)

    board = _dashboard(client, learner_id, course_id)

    assert [item["point_id"] for item in board["points"]] == ["k1", "k2"]
    assert [item["title"] for item in board["points"]] == ["作用域", "闭包"]
    assert all(item["state"] == "not_started" for item in board["points"])


def test_a_point_without_evidence_has_no_mastery(client: TestClient) -> None:
    """**「不知道」不是 0** ✓✓--**没有证据就没有掌握度** ✓✓ ✓✓。"""
    learner_id, course_id = _course(client)

    board = _dashboard(client, learner_id, course_id)

    point = board["points"][0]
    assert point["mastery"] is None
    assert point["certainty"] is None
    assert point["evidence"] == []


def test_a_point_without_evidence_is_not_a_weakness(client: TestClient) -> None:
    """**「不知道」不是「弱」** ✓✓--**没有证据就不进薄弱点** ✓✓ ✓✓。"""
    learner_id, course_id = _course(client)

    board = _dashboard(client, learner_id, course_id)

    assert board["weaknesses"] == []
    assert all(item["weak"] is False for item in board["points"])


def test_evidence_gives_a_mastery_estimate(client: TestClient) -> None:
    """**有证据就有掌握度** ✓✓--**而且是现算的** ✓✓ ✓✓。"""
    learner_id, course_id = _course(client)
    exercise_id = _exercise(client, course_id, "k1")
    client.post(
        f"{API_PREFIX}/submissions",
        json={
            "learner_id": learner_id,
            "exercise_id": exercise_id,
            "kind": "choices",
            "choices": ["b"],
            "at": AT + 1,
        },
    )

    board = _dashboard(client, learner_id, course_id)

    point = next(item for item in board["points"] if item["point_id"] == "k1")
    assert point["mastery"] is not None
    assert point["certainty"] is not None
    assert point["evidence"]


# --- 下一步 ---------------------------------------------------------------


def test_the_next_step_is_the_first_unlearned_unit(client: TestClient) -> None:
    """**下一步是计划里第一个没学会的** ✓✓--**已学会的要跳过** ✓✓ ✓✓。"""
    learner_id, course_id = _course(client)
    goal_id = _goal(client, learner_id, course_id)
    client.post(f"{API_PREFIX}/goals/{goal_id}/plan?reason=首次规划&at={AT}")

    board = _dashboard(client, learner_id, course_id, goal_id)

    assert board["next_step"]["kind"] == "unit"
    assert board["next_step"]["title"] == "作用域"
    assert board["next_step"]["detail"]
    assert board["next_step"]["estimated_minutes"]


def test_the_next_step_skips_what_was_learned(client: TestClient) -> None:
    """**学会一个就往前走一格** ✓✓--**计划是快照，下一步要现算** ✓✓ ✓✓。"""
    learner_id, course_id = _course(client)
    goal_id = _goal(client, learner_id, course_id)
    client.post(f"{API_PREFIX}/goals/{goal_id}/plan?reason=首次规划&at={AT}")
    exercise_id = _exercise(client, course_id, "k1")
    client.post(
        f"{API_PREFIX}/submissions",
        json={
            "learner_id": learner_id,
            "exercise_id": exercise_id,
            "kind": "choices",
            "choices": ["b"],
            "at": AT + 1,
        },
    )

    board = _dashboard(client, learner_id, course_id, goal_id)

    assert board["next_step"]["kind"] == "unit"
    assert board["next_step"]["title"] == "闭包"


def test_without_a_goal_there_is_no_plan_section(client: TestClient) -> None:
    """**不给目标就只看课程级的部分** ✓✓--**看板不替学习者选目标** ✗✗ ✓✓。"""
    learner_id, course_id = _course(client)
    goal_id = _goal(client, learner_id, course_id)
    client.post(f"{API_PREFIX}/goals/{goal_id}/plan?reason=首次规划&at={AT}")

    board = _dashboard(client, learner_id, course_id)

    assert board["plan"] is None
    assert board["goal_id"] is None
    assert board["points"]


def test_an_unknown_goal_is_reported(client: TestClient) -> None:
    """**给了不存在的目标要说清楚** ✓✓--**不是「没有计划」** ✗✗ ✓✓。"""
    learner_id, course_id = _course(client)

    response = client.get(
        f"{API_PREFIX}/dashboard",
        params={"learner_id": learner_id, "course_id": course_id, "goal_id": "goal-nobody"},
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


# --- 计划与计划变更 -------------------------------------------------------


def test_the_board_shows_the_current_plan(client: TestClient) -> None:
    """**当前计划在看板里** ✓✓--**连它的单元一起** ✓✓ ✓✓。"""
    learner_id, course_id = _course(client)
    goal_id = _goal(client, learner_id, course_id)
    client.post(f"{API_PREFIX}/goals/{goal_id}/plan?reason=首次规划&at={AT}")

    board = _dashboard(client, learner_id, course_id, goal_id)

    assert board["plan"] is not None
    assert board["plan"]["number"] == 1
    assert board["plan"]["reason"] == "首次规划"
    assert board["plan"]["plan"]["units"]


def test_the_board_lists_plan_changes(client: TestClient) -> None:
    """**计划改过什么、每次为什么** ✓✓--**在看板上一眼看到** ✓✓ ✓✓。

    **内容没变就不产生新版本** ✓✓--**所以要先学会一个点** ✓✓（**范围随之变小**
    ✓✓），**再规划才会出版本 2** ✓✓ ✓✓。
    """
    learner_id, course_id = _course(client)
    goal_id = _goal(client, learner_id, course_id)
    client.post(f"{API_PREFIX}/goals/{goal_id}/plan?reason=首次规划&at={AT}")

    exercise_id = _exercise(client, course_id, "k1")
    client.post(
        f"{API_PREFIX}/submissions",
        json={
            "learner_id": learner_id,
            "exercise_id": exercise_id,
            "kind": "choices",
            "choices": ["b"],
            "at": AT + 1,
        },
    )
    client.post(f"{API_PREFIX}/goals/{goal_id}/plan?reason=学会了就收窄范围&at={AT + 2}")

    board = _dashboard(client, learner_id, course_id, goal_id)

    assert len(board["changes"]) == 2
    assert [item["number"] for item in board["changes"]] == [1, 2]
    assert board["changes"][1]["reason"] == "学会了就收窄范围"
    assert board["changes"][1]["removed"] == ["k1"]
    assert board["changes"][1]["summary"]


# --- 薄弱点 ---------------------------------------------------------------


def test_a_wrong_answer_shows_up_as_a_weakness(client: TestClient) -> None:
    """**答错了要显出来** ✓✓--**而且说清为什么** ✓✓ ✓✓。"""
    learner_id, course_id = _course(client)
    exercise_id = _exercise(client, course_id, "k1")
    client.post(
        f"{API_PREFIX}/submissions",
        json={
            "learner_id": learner_id,
            "exercise_id": exercise_id,
            "kind": "choices",
            "choices": ["a"],
            "at": AT + 1,
        },
    )

    board = _dashboard(client, learner_id, course_id)

    assert len(board["weaknesses"]) == 1
    weakness = board["weaknesses"][0]
    assert weakness["point_id"] == "k1"
    assert weakness["title"] == "作用域"
    assert weakness["explanation"]
    assert weakness["root_cause"] is True
    # **解释里用名字，不用标识** ✓✓--**「k-closure」没人看得懂** ✓✓
    # **它说的是「补好能解锁谁」** ✓✓——**那个点叫「闭包」** ✓✓，**不叫 k2** ✗✗ ✓✓。
    assert "闭包" in weakness["explanation"]
    assert "k2" not in weakness["explanation"]
