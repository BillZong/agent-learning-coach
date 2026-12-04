"""复习接口的测试（Day 68 · ADR-0072 · P4-8）。

**它验的是「接口能通」之外的两件事** ✓✓：

1. **端点要求凭证** ✓✓--**学习者作用域的端点不认「学习者标识是参数」** ✓✓
   （**S-1** ✓✓）✓✓；
2. **复习记录真的落进了仓储** ✓✓--**记完就能读回来** ✓✓ ✓✓。

**进度是直接写进仓储的** ✓✓--**接口里没有「写进度」的端点** ✗✗--**进度是学习
闭环与练习流程的产物** ✓✓--**这里要测的是复习端点** ✓✓--**不该为了测它把整条
闭环再跑一遍** ✗✗ ✓✓。
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

import pytest
from fastapi.testclient import TestClient

from agent_learning_coach.api.app import API_PREFIX, create_app_with
from agent_learning_coach.api.dependencies import Repositories
from agent_learning_coach.core.learning.domain import CourseId, KnowledgePointId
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

COURSE = CourseId("course-1")
POINT = KnowledgePointId("k1")


@dataclass
class _Harness:
    """一套客户端与它的仓储 ✓✓。"""

    client: TestClient
    """测试客户端 ✓✓--**已经带凭证** ✓✓ ✓✓。"""

    repositories: Repositories
    """仓储盒子 ✓✓--**测试要自己往里写** ✓✓ ✓✓。"""

    learner_id: str
    """学习者标识 ✓✓--**注册时拿到的** ✓✓ ✓✓。"""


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
def harness() -> _Harness:
    """登记一个学习者并造出客户端 ✓✓--**顺便挂上凭证** ✓✓ ✓✓。

    Returns:
        夹具 ✓✓。
    """
    repositories = _repositories()
    client = TestClient(create_app_with(repositories))
    response = client.post(f"{API_PREFIX}/learners", json={"name": "小林"})
    assert response.status_code == 201, response.text
    body = response.json()
    authenticate(client, str(body["api_key"]))
    return _Harness(
        client=client,
        repositories=repositories,
        learner_id=str(body["id"]),
    )


def _seed_progress(harness: _Harness) -> None:
    """写一份「已学会」的进度 ✓✓。

    Args:
        harness: 夹具 ✓✓。
    """
    from agent_learning_coach.core.learning.domain import LearnerId

    progress = (
        LearningProgress(learner_id=LearnerId(harness.learner_id), course_id=COURSE)
        .start(POINT, at=1000.0, reason="开始学")
        .complete(POINT, at=1000.0, reason="学会了")
    )
    asyncio.run(harness.repositories.progresses.save(Stored(value=progress, revision=0)))


def test_recording_a_review_returns_the_history(harness: _Harness) -> None:
    """**记一次复习，返回整份历史** ✓✓ ✓✓。"""
    _seed_progress(harness)

    response = harness.client.post(
        f"{API_PREFIX}/reviews",
        params={"learner_id": harness.learner_id, "course_id": str(COURSE)},
        json={"point_id": str(POINT), "at": 2000.0, "passed": True},
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert len(body["records"]) == 1
    assert body["records"][0]["point_id"] == str(POINT)
    assert body["records"][0]["passed"] is True


def test_the_review_is_stored_in_the_repository(harness: _Harness) -> None:
    """**复习记录真的落进了仓储** ✓✓--**接口返回的不是编出来的** ✓✓ ✓✓。"""
    from agent_learning_coach.core.learning.domain import LearnerId

    _seed_progress(harness)

    harness.client.post(
        f"{API_PREFIX}/reviews",
        params={"learner_id": harness.learner_id, "course_id": str(COURSE)},
        json={"point_id": str(POINT), "at": 2000.0, "passed": True},
    )

    stored = asyncio.run(
        harness.repositories.reviews.load(LearnerId(harness.learner_id), COURSE),
    )

    assert stored is not None
    assert len(stored.value.records) == 1


def test_due_reviews_are_listed_when_the_interval_has_passed(harness: _Harness) -> None:
    """**到期了就列出来** ✓✓--**间隔到了才算数** ✓✓ ✓✓。

    **学会是 1000 秒时** ✓✓--**默认间隔 1 天** ✓✓--**所以 1000 + 86400 秒之后才
    到期** ✓✓--**2000 秒时还没到期** ✗✗ ✓✓。
    """
    _seed_progress(harness)

    response = harness.client.get(
        f"{API_PREFIX}/reviews/due",
        params={
            "learner_id": harness.learner_id,
            "course_id": str(COURSE),
            "now": 1000.0 + 2 * 86400,
        },
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert len(body) == 1
    assert body[0]["point_id"] == str(POINT)
    assert body[0]["interval_days"] == 1


def test_due_reviews_needs_a_time(harness: _Harness) -> None:
    """**没有时刻就答不了这个问题** ✓✓--**422** ✗✗ ✓✓。

    **默认当成 0 会变成「什么都不到期」** ✗✗--**那是把「不知道」说成「没有」**
    ✗✗--**看板那一段也是这么分的** ✓✓（ADR-0023 ✓✓）✓✓。
    """
    _seed_progress(harness)

    response = harness.client.get(
        f"{API_PREFIX}/reviews/due",
        params={"learner_id": harness.learner_id, "course_id": str(COURSE)},
    )

    assert response.status_code == 422


def test_recording_a_review_needs_a_credential(harness: _Harness) -> None:
    """**没有凭证就是 401** ✗✗--**学习者标识是参数，不是凭证** ✗✗ ✓✓ ✓✓。"""
    _seed_progress(harness)
    harness.client.headers.pop("Authorization", None)

    response = harness.client.post(
        f"{API_PREFIX}/reviews",
        params={"learner_id": harness.learner_id, "course_id": str(COURSE)},
        json={"point_id": str(POINT), "at": 2000.0, "passed": True},
    )

    assert response.status_code == 401


def test_another_learner_cannot_record_a_review(harness: _Harness) -> None:
    """**别人的进度不能记复习** ✗✗--**学习者作用域是隔离的** ✗✗ ✓✓ ✓✓。

    **不一致是 401 而不是 403** ✗✗--**分开就成了枚举口** ✗✗（**同 S-1 的定
    义** ✓✓）✓✓ ✓✓。
    """
    _seed_progress(harness)

    response = harness.client.post(
        f"{API_PREFIX}/reviews",
        params={"learner_id": "someone-else", "course_id": str(COURSE)},
        json={"point_id": str(POINT), "at": 2000.0, "passed": True},
    )

    assert response.status_code == 401
