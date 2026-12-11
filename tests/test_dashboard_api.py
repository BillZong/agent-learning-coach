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

import asyncio
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

from agent_learning_coach.api.app import API_PREFIX, create_app_with
from agent_learning_coach.api.dependencies import Repositories
from agent_learning_coach.core.learning.domain import CourseId, KnowledgePointId, LearnerId
from agent_learning_coach.core.learning.progress import LearningProgress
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
    Stored,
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
def repos() -> Repositories:
    """造一套内存仓储 ✓✓。

    **测试要自己往里写** ✓✓--**看板的复习段要一份「已学会」的进度** ✓✓。

    Returns:
        仓储盒子 ✓✓。
    """
    return _repositories()


@pytest.fixture
def client(repos: Repositories) -> Iterator[TestClient]:
    """造一个客户端 ✓✓。

    Yields:
        测试客户端 ✓✓。
    """
    with TestClient(create_app_with(repos)) as test_client:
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
    now: float | None = None,
) -> dict[str, Any]:
    """**读一次看板** ✓✓。

    Args:
        client: 客户端 ✓✓。
        learner_id: 学习者 id ✓✓。
        course_id: 课程 id ✓✓。
        goal_id: 目标 id ✓✓；不给时为空 ✓✓。
        now: 当前时刻（epoch 秒） ✓✓；不给时为空 ✓✓--**那就是「不知道」** ✓✓。

    Returns:
        看板 ✓✓。
    """
    params: dict[str, str] = {"learner_id": learner_id, "course_id": course_id}
    if goal_id is not None:
        params["goal_id"] = goal_id
    if now is not None:
        params["now"] = str(now)
    response = client.get(f"{API_PREFIX}/dashboard", params=params)
    assert response.status_code == 200, response.text
    body: dict[str, Any] = response.json()
    return body


def _seed_learned(
    repos: Repositories,
    learner_id: str,
    course_id: str,
    point_id: str,
    *,
    at: float,
) -> None:
    """**写一份「已学会」的进度** ✓✓。

    **只有「已学会」的点才是复习候选** ✓✓--**没学会的复习不了** ✓✓，
    **所以这一段要一份真的学会了的进度** ✓✓ ✓✓。

    Args:
        repos: 仓储盒子 ✓✓。
        learner_id: 学习者 id ✓✓。
        course_id: 课程 id ✓✓。
        point_id: 哪个点学会了 ✓✓。
        at: 学会的时刻 ✓✓。
    """
    progress = (
        LearningProgress(learner_id=LearnerId(learner_id), course_id=CourseId(course_id))
        .start(KnowledgePointId(point_id), at=at, reason="开始学")
        .complete(KnowledgePointId(point_id), at=at, reason="学会了")
    )
    asyncio.run(repos.progresses.save(Stored(value=progress, revision=0)))


def _record_review(
    client: TestClient,
    learner_id: str,
    course_id: str,
    point_id: str,
    *,
    at: float,
) -> None:
    """**记一次复习** ✓✓。

    Args:
        client: 客户端 ✓✓。
        learner_id: 学习者 id ✓✓。
        course_id: 课程 id ✓✓。
        point_id: 复习哪个点 ✓✓。
        at: 复习时刻 ✓✓。
    """
    response = client.post(
        f"{API_PREFIX}/reviews",
        params={"learner_id": learner_id, "course_id": course_id},
        json={"point_id": point_id, "at": at, "passed": True},
    )
    assert response.status_code == 201, response.text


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


def test_the_board_carries_the_mastery_history(client: TestClient) -> None:
    """**看板带时间维度** ✓✓--**每一步都是「截至那一刻」的估计** ✓✓ ✓✓。

    **曲线的最后一个样本就是当前估计** ✓✓--**两处不会打架** ✓✓ ✓✓。
    """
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
    client.post(
        f"{API_PREFIX}/submissions",
        json={
            "learner_id": learner_id,
            "exercise_id": exercise_id,
            "kind": "choices",
            "choices": ["b"],
            "at": AT + 2,
        },
    )

    board = _dashboard(client, learner_id, course_id)

    point = next(item for item in board["points"] if item["point_id"] == "k1")
    history = point["mastery_history"]
    assert [sample["at"] for sample in history] == [AT + 1, AT + 2]
    assert history[-1]["mastery"] == point["mastery"]
    # **后来答对了 → 曲线往上走** ✓✓ ✓✓。
    assert history[-1]["mastery"] > history[0]["mastery"]


def test_a_point_without_evidence_has_no_history(client: TestClient) -> None:
    """**没有证据就没有曲线** ✓✓--**空列表不是「掌握度是 0」** ✗✗（ADR-0023 ✓✓）
    ✓✓。
    """
    learner_id, course_id = _course(client)

    board = _dashboard(client, learner_id, course_id)

    point = next(item for item in board["points"] if item["point_id"] == "k1")
    assert point["mastery"] is None
    assert point["mastery_history"] == []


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


# --- 到期复习 -------------------------------------------------------------


def test_due_reviews_show_up_on_the_board(client: TestClient, repos: Repositories) -> None:
    """**到期的复习上屏** ✓✓--**而且说清为什么该复习** ✓✓ ✓✓。

    **只有「已学会」的点才是候选** ✓✓--**没学会的复习不了** ✓✓--**所以这里
    只有一个到期** ✓✓--**另一个点从没学过** ✗✗ ✓✓。
    """
    learner_id, course_id = _course(client)
    _seed_learned(repos, learner_id, course_id, "k1", at=AT)

    board = _dashboard(client, learner_id, course_id, now=AT + 2 * 86400)

    assert board["reviews_at"] == AT + 2 * 86400
    assert len(board["due_reviews"]) == 1
    review = board["due_reviews"][0]
    assert review["point_id"] == "k1"
    assert review["reason"]
    assert review["interval_days"] == 1


def test_without_a_time_the_board_does_not_know(client: TestClient, repos: Repositories) -> None:
    """**没给时刻就是「不知道」** ✓✓--**不是「没有到期」** ✗✗ ✓✓。

    **空的复习段有两种意思** ✓✓--**看 ``reviews_at`` 才分得清** ✓✓--**这是
    「不知道」那一档** ✓✓（ADR-0023 ✓✓）✓✓。
    """
    learner_id, course_id = _course(client)
    _seed_learned(repos, learner_id, course_id, "k1", at=AT)

    board = _dashboard(client, learner_id, course_id)

    assert board["reviews_at"] is None
    assert board["due_reviews"] == []


def test_before_the_interval_there_really_is_nothing_due(
    client: TestClient,
    repos: Repositories,
) -> None:
    """**给了时刻但没到期，那是真的没有** ✓✓--**跟「不知道」分得开** ✓✓ ✓✓。

    **间隔到了才算数** ✓✓--**学会是一天前，就还没到期** ✗✗ ✓✓。
    """
    learner_id, course_id = _course(client)
    _seed_learned(repos, learner_id, course_id, "k1", at=AT)

    board = _dashboard(client, learner_id, course_id, now=AT + 3600)

    assert board["reviews_at"] == AT + 3600
    assert board["due_reviews"] == []


def test_due_reviews_do_not_reorder_the_next_step(
    client: TestClient,
    repos: Repositories,
) -> None:
    """**看板不替计划重排** ✗✗ ✓✓--**复习进不进计划，由计划生成时决定** ✗✗ ✗✗。

    **这一版的计划是在复习到期之前写的** ✗✗ ✗✗--**计划是快照** ✓✓（ADR-0024
    ✓✓）--**所以它里面没有复习单元** ✗✗ ✗✗--**看板照实报出来** ✓✓--**同一个
    顺序不能放两处** ✓✓（ADR-0015 ✓✓）✓✓。

    **重新生成的计划会把复习排进去** ✓✓--**那是 Day 79 的 P4-2** ✓✓ ✓✓。
    """
    learner_id, course_id = _course(client)
    _seed_learned(repos, learner_id, course_id, "k1", at=AT)
    goal_id = _goal(client, learner_id, course_id)
    client.post(f"{API_PREFIX}/goals/{goal_id}/plan?reason=首次规划&at={AT}")

    board = _dashboard(client, learner_id, course_id, goal_id, now=AT + 2 * 86400)

    assert board["due_reviews"]
    assert board["next_step"]["kind"] == "unit"
    assert board["next_step"]["title"] == "闭包"


def test_the_reviews_are_the_learners_own(client: TestClient, repos: Repositories) -> None:
    """**复习是「这个学习者在这门课上」的** ✓✓--**别人的进度不能算到头上** ✗✗ ✓✓。

    **同一个学习者 id 换个课程也不是同一份复习** ✓✓--**复习历史的身份是
    ``(learner_id, course_id)`` 这一对** ✓✓（ADR-0018 ✓✓）✓✓。
    """
    learner_id, course_id = _course(client)
    _seed_learned(repos, learner_id, course_id, "k1", at=AT)

    other = client.post(
        f"{API_PREFIX}/courses",
        json={"title": "另一门课", "points": [{"id": "z1", "title": "别处"}]},
    ).json()
    board = _dashboard(client, learner_id, str(other["id"]), now=AT + 2 * 86400)

    assert board["due_reviews"] == []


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


# --- 复习进计划（Day 79 · P4-2）-------------------------------------------


def test_the_due_review_becomes_the_next_step(
    client: TestClient,
    repos: Repositories,
) -> None:
    """**到期复习是「接下来做什么」** ✓✓--**它排在计划最前面** ✓✓ ✓✓。

    **到期的事先做** ✓✓--**复习的点早就学会了** ✗✗ ✗✗--**但它正是「该做的」**
    ✓✓ ✓✓。
    """
    learner_id, course_id = _course(client)
    _seed_learned(repos, learner_id, course_id, "k1", at=AT)
    goal_id = _goal(client, learner_id, course_id)
    _record_review(client, learner_id, course_id, "k1", at=AT)

    client.post(
        f"{API_PREFIX}/goals/{goal_id}/plan?reason=复习到期&at={AT + 2 * 86400}",
    )
    board = _dashboard(
        client,
        learner_id,
        course_id,
        goal_id=goal_id,
        now=AT + 2 * 86400,
    )

    assert board["next_step"]["kind"] == "unit"
    assert board["next_step"]["unit_kind"] == "review"
    assert board["next_step"]["point_id"] == "k1"


def test_the_plan_carries_the_review_unit(
    client: TestClient,
    repos: Repositories,
) -> None:
    """**复习单元进计划了** ✓✓--**而且标出它是「复习」** ✓✓ ✓✓。"""
    learner_id, course_id = _course(client)
    _seed_learned(repos, learner_id, course_id, "k1", at=AT)
    goal_id = _goal(client, learner_id, course_id)
    _record_review(client, learner_id, course_id, "k1", at=AT)

    client.post(
        f"{API_PREFIX}/goals/{goal_id}/plan?reason=复习到期&at={AT + 2 * 86400}",
    )
    board = _dashboard(
        client,
        learner_id,
        course_id,
        goal_id=goal_id,
        now=AT + 2 * 86400,
    )

    assert board["plan"] is not None
    units = board["plan"]["plan"]["units"]
    assert units[0]["point_id"] == "k1"
    assert units[0]["kind"] == "review"
    assert all(unit["kind"] == "learn" for unit in units[1:])
