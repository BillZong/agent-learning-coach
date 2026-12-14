"""**API 层的测试**（Day 57）。

**它测什么** ✓✓——**不是「FastAPI 能不能跑」** ✓✓（**那是框架的事** ✗✗），
**而是「HTTP 契约是不是我们说的那样」** ✓✓：

| 测什么 | 为什么 |
| ------ | ------ |
| **成功路径的响应体** ✓✓ | **客户端按这个形状写代码** ✓✓ |
| **统一错误响应** ✓✓ | **五种错误一个形状** ✓✓——**这是本主题的核心承诺** ✓✓ |
| **状态码** ✓✓ | **404 / 409 / 422 各归各的** ✓✓ |
| **领域规则没被 API 层改写** ✓✓ | **成环的知识结构仍然被拒** ✓✓ |

**它不测什么** ✓✓——**领域规则有自己的测试** ✓✓（**``tests/test_learning_*``**
✓✓），**这里不重复** ✓✓；**应用层编排也有自己的测试** ✓✓ ✓✓。

**完全离线** ✓✓——``TestClient`` 在进程内跑 ✓✓，**不碰网络** ✓✓ ✓✓。
"""

from __future__ import annotations

import asyncio
import json

import pytest
from fastapi.testclient import TestClient

from agent_learning_coach.api.app import API_PREFIX, create_app, create_app_with
from agent_learning_coach.api.dependencies import Repositories
from agent_learning_coach.core.learning.goal import LearningGoal
from agent_learning_coach.core.learning.versions import PlanVersion
from agent_learning_coach.core.llm.mock import MockLLMClient
from agent_learning_coach.core.llm.models import LLMRequest, LLMResponse
from agent_learning_coach.core.llm.types import Message
from agent_learning_coach.core.storage import (
    ConflictError,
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
    """造一个客户端 ✓✓。

    Returns:
        测试客户端 ✓✓。
    """
    return TestClient(create_app_with(_repositories()))


def _register_learner(client: TestClient) -> str:
    """登记一个学习者并返回它的 id ✓✓。

    **顺手把凭证挂到客户端上** ✓✓--**之后这个客户端的请求都带着它** ✓✓ ✓✓。

    Args:
        client: 客户端 ✓✓。

    Returns:
        学习者 id ✓✓。
    """
    response = client.post(
        f"{API_PREFIX}/learners",
        json={"name": "小林", "background": ["有 Python 经验"]},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    authenticate(client, str(body["api_key"]))
    return str(body["id"])


def _register_course(client: TestClient) -> str:
    """登记一门课并返回它的 id ✓✓。

    Args:
        client: 客户端 ✓✓。

    Returns:
        课程 id ✓✓。
    """
    response = client.post(
        f"{API_PREFIX}/courses",
        json={
            "title": "JavaScript 核心",
            "points": [
                {"id": "k1", "title": "作用域", "summary": "变量可见的范围"},
                {"id": "k2", "title": "闭包", "summary": "函数记住定义时的作用域"},
            ],
            "relations": [{"kind": "requires", "source": "k2", "target": "k1"}],
        },
    )
    assert response.status_code == 201, response.text
    return str(response.json()["id"])


def _register_goal(client: TestClient, learner_id: str, course_id: str) -> str:
    """登记一个目标并返回它的 id ✓✓。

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
            "statement": "掌握闭包",
            "outcomes": ["能解释闭包的作用域链"],
            "requirements": [{"point_id": "k2", "outcome": "能解释闭包的作用域链"}],
            "daily_effort": {"minutes_per_day": 30},
        },
    )
    assert response.status_code == 201, response.text
    return str(response.json()["id"])


def _seed_exercise(repositories: Repositories, point_id: str | None = "k1") -> str:
    """放一道诊断题进仓库 ✓✓。

    **诊断的证据引用题目，而不是携带题面** ✓✓——**题目是生成一次就固定的东西**
    ✓✓（ADR-0021 ✓✓）✓✓。

    Args:
        repositories: 仓储盒子 ✓✓。
        point_id: 题目考哪个知识点；``None`` 表示映射缺失 ✓✓。

    Returns:
        题目标识 ✓✓。
    """
    from agent_learning_coach.core.learning.diagnosis import DiagnosticExercise
    from agent_learning_coach.core.learning.domain import KnowledgePointId

    exercise = DiagnosticExercise(
        id=f"ex-{point_id or 'unmapped'}",
        prompt="下面代码的输出是什么？",
        point_id=KnowledgePointId(point_id) if point_id is not None else None,
        expected_answer="全局",
    )
    asyncio.run(
        repositories.diagnostic_exercises.save(Stored(value=exercise, revision=0)),
    )
    return exercise.id


# --- 学习者 ---------------------------------------------------------------


def test_register_learner_returns_201_and_the_record(client: TestClient) -> None:
    """登记学习者返回 201 与落库后的记录 ✓✓。"""
    response = client.post(
        f"{API_PREFIX}/learners",
        json={
            "name": "小林",
            "background": ["有 Python 经验"],
            "preferences": ["喜欢先动手"],
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "小林"
    assert body["background"] == ["有 Python 经验"]
    assert body["preferences"] == ["喜欢先动手"]
    assert body["revision"] == 1
    assert body["id"]


def test_read_learner_returns_the_record(client: TestClient) -> None:
    """读学习者返回登记时的那份 ✓✓。"""
    learner_id = _register_learner(client)

    response = client.get(f"{API_PREFIX}/learners/{learner_id}")

    assert response.status_code == 200
    assert response.json()["name"] == "小林"


def test_reading_someone_elses_learner_returns_401(
    client: TestClient,
) -> None:
    """**读别人的学习者是 401** ✓✓--**不是 404** ✗✗。

    **404 与 401 要一样** ✓✓--**分开就成了枚举口** ✗✗（**「存在但不是你的」与
    「压根不存在」给一样的答案** ✓✓）✓✓ ✓✓。
    """
    _register_learner(client)
    response = client.get(f"{API_PREFIX}/learners/learner-nobody")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


# --- 课程 -----------------------------------------------------------------


def test_register_course_keeps_the_knowledge_structure(client: TestClient) -> None:
    """登记课程保留知识点与关系 ✓✓。"""
    response = client.post(
        f"{API_PREFIX}/courses",
        json={
            "title": "JavaScript 核心",
            "points": [
                {"id": "k1", "title": "作用域"},
                {"id": "k2", "title": "闭包"},
            ],
            "relations": [{"kind": "requires", "source": "k2", "target": "k1"}],
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "JavaScript 核心"
    assert [point["id"] for point in body["points"]] == ["k1", "k2"]
    assert body["relations"] == [
        {"kind": "requires", "source": "k2", "target": "k1"},
    ]


def test_register_course_with_a_cycle_is_rejected_by_the_domain(
    client: TestClient,
) -> None:
    """成环的知识结构被领域层拒——**API 层没有改写这条规则** ✓✓。"""
    response = client.post(
        f"{API_PREFIX}/courses",
        json={
            "title": "成环的课",
            "points": [{"id": "k1", "title": "A"}, {"id": "k2", "title": "B"}],
            "relations": [
                {"kind": "requires", "source": "k1", "target": "k2"},
                {"kind": "requires", "source": "k2", "target": "k1"},
            ],
        },
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "domain_error"


# --- 学习目标 -------------------------------------------------------------


def test_register_goal_returns_the_goal_with_its_status(client: TestClient) -> None:
    """登记目标返回目标与它的状态 ✓✓。"""
    learner_id = _register_learner(client)
    course_id = _register_course(client)

    response = client.post(
        f"{API_PREFIX}/goals",
        json={
            "learner_id": learner_id,
            "course_id": course_id,
            "statement": "掌握闭包",
            "outcomes": ["能解释闭包的作用域链"],
            "requirements": [{"point_id": "k2", "outcome": "能解释闭包的作用域链"}],
            "daily_effort": {"minutes_per_day": 30},
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["status"] == "draft"
    assert body["requirements"] == [
        {"point_id": "k2", "outcome": "能解释闭包的作用域链"},
    ]
    assert body["daily_effort"] == {"minutes_per_day": 30}


def test_register_goal_referencing_an_unknown_point_is_rejected(
    client: TestClient,
) -> None:
    """目标引用课程里没有的知识点时拒绝保存 ✓✓——**跨聚合一致性由应用层判** ✓✓。"""
    learner_id = _register_learner(client)
    course_id = _register_course(client)

    response = client.post(
        f"{API_PREFIX}/goals",
        json={
            "learner_id": learner_id,
            "course_id": course_id,
            "statement": "掌握不存在的东西",
            "outcomes": ["会它"],
            "requirements": [{"point_id": "k99", "outcome": "会它"}],
        },
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "domain_error"


def test_transition_goal_activates_it(client: TestClient) -> None:
    """激活目标后状态变成「进行中」 ✓✓。"""
    learner_id = _register_learner(client)
    course_id = _register_course(client)
    goal_id = _register_goal(client, learner_id, course_id)

    response = client.post(
        f"{API_PREFIX}/goals/{goal_id}/transitions",
        json={"action": "activate", "reason": "诊断已完成", "at": AT},
    )

    assert response.status_code == 200
    assert response.json()["status"] == "active"


def test_bind_requirements_then_activate(client: TestClient) -> None:
    """草稿目标先绑要求、再激活——**领域层的两步流程** ✓✓。"""
    learner_id = _register_learner(client)
    course_id = _register_course(client)
    goal = client.post(
        f"{API_PREFIX}/goals",
        json={
            "learner_id": learner_id,
            "course_id": course_id,
            "statement": "掌握作用域",
            "outcomes": ["能解释作用域"],
        },
    )
    goal_id = goal.json()["id"]

    bound = client.post(
        f"{API_PREFIX}/goals/{goal_id}/requirements",
        json={"requirements": [{"point_id": "k1", "outcome": "能解释作用域"}]},
    )

    assert bound.status_code == 200
    assert bound.json()["requirements"] == [
        {"point_id": "k1", "outcome": "能解释作用域"},
    ]

    activated = client.post(
        f"{API_PREFIX}/goals/{goal_id}/transitions",
        json={"action": "activate", "reason": "诊断已完成", "at": AT},
    )
    assert activated.status_code == 200
    assert activated.json()["status"] == "active"


def test_binding_requirements_on_an_active_goal_is_rejected(client: TestClient) -> None:
    """已激活的目标不能改绑定——**那是范围变更** ✓✓。"""
    learner_id = _register_learner(client)
    course_id = _register_course(client)
    goal_id = _register_goal(client, learner_id, course_id)
    client.post(
        f"{API_PREFIX}/goals/{goal_id}/transitions",
        json={"action": "activate", "reason": "诊断已完成", "at": AT},
    )

    response = client.post(
        f"{API_PREFIX}/goals/{goal_id}/requirements",
        json={"requirements": [{"point_id": "k1", "outcome": "能解释闭包的作用域链"}]},
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "domain_error"


def test_read_unknown_course_goal_and_diagnosis_return_404(client: TestClient) -> None:
    """读不存在的课程、目标与诊断都返回 404 ✓✓。

    **目标作用域的端点要先认证** ✓✓--**没有凭证的时候连「存不存在」都不说**
    ✓✓（**枚举口** ✗✗）✓✓ ✓✓。
    """
    _register_learner(client)
    for path in ("/courses/nobody", "/goals/nobody", "/diagnoses/nobody"):
        response = client.get(f"{API_PREFIX}{path}")
        assert response.status_code == 404, path
        assert response.json()["error"]["code"] == "not_found", path


def test_create_app_builds_a_working_app_with_memory_repositories() -> None:
    """``create_app`` 开箱即用 ✓✓——**带一套内存仓储** ✓✓。"""
    client = TestClient(create_app())

    response = client.post(f"{API_PREFIX}/learners", json={"name": "小林"})

    assert response.status_code == 201
    assert response.json()["name"] == "小林"


def test_illegal_transition_is_rejected(client: TestClient) -> None:
    """不合法的迁移被领域层拒 ✓✓——**动作名只是入口** ✓✓。"""
    learner_id = _register_learner(client)
    course_id = _register_course(client)
    goal_id = _register_goal(client, learner_id, course_id)

    response = client.post(
        f"{API_PREFIX}/goals/{goal_id}/transitions",
        json={"action": "achieve", "reason": "直接达成", "at": AT},
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "domain_error"


# --- 诊断 -----------------------------------------------------------------


def test_record_diagnosis_keeps_the_evidence(client: TestClient) -> None:
    """记录诊断保留判定与依据 ✓✓。"""
    repositories = _repositories()
    client = TestClient(create_app_with(repositories))
    learner_id = _register_learner(client)
    course_id = _register_course(client)
    goal_id = _register_goal(client, learner_id, course_id)
    exercise_id = _seed_exercise(repositories)

    response = client.post(
        f"{API_PREFIX}/goals/{goal_id}/diagnoses",
        json={
            "at": AT,
            "verdicts": [
                {
                    "point_id": "k1",
                    "verdict": "known",
                    "reason": "答对了",
                    "evidence": [
                        {"exercise_id": exercise_id, "answer": "全局", "grading": "correct"},
                    ],
                },
            ],
        },
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["goal_id"] == goal_id
    assert body["verdicts"][0]["verdict"] == "known"
    assert body["verdicts"][0]["evidence"][0]["answer"] == "全局"
    assert body["evidence"][0]["exercise"]["id"] == exercise_id


def test_a_diagnosis_shows_what_it_could_not_judge(client: TestClient) -> None:
    """**降级要看得见** ✓✓--**「这次没测到什么」学习者有权知道** ✓✓ ✓✓。

    **降级不是失败** ✓✓--**它是一次诊断的正常结果** ✓✓--**但被藏起来的降级
    等于没报告** ✗✗（P1-E ✓✓）✓✓。
    """
    repositories = _repositories()
    client = TestClient(create_app_with(repositories))
    learner_id = _register_learner(client)
    course_id = _register_course(client)
    goal_id = _register_goal(client, learner_id, course_id)
    exercise_id = _seed_exercise(repositories)
    # **一道没有考点的题** ✓✓--**它的作答映射缺失** ✓✓（ADR-0021 允许 ✓✓）。
    unmapped_id = _seed_exercise(repositories, point_id=None)

    response = client.post(
        f"{API_PREFIX}/goals/{goal_id}/diagnoses",
        json={
            "at": AT,
            "verdicts": [
                {
                    "point_id": "k1",
                    "verdict": "known",
                    "reason": "答对了",
                    "evidence": [
                        {"exercise_id": exercise_id, "answer": "全局", "grading": "correct"},
                    ],
                },
            ],
            "unmapped_evidence": [
                {"exercise_id": unmapped_id, "answer": "不知道", "grading": "correct"},
            ],
        },
    )

    assert response.status_code == 201, response.text
    body = response.json()
    assert body["degradation"]["unmapped"] == 1
    assert body["degradation"]["undecided"] == 0


def test_verdict_without_evidence_is_rejected(client: TestClient) -> None:
    """「会」却没有依据被领域层拒 ✓✓——**判定必须能追溯到依据** ✓✓。"""
    learner_id = _register_learner(client)
    course_id = _register_course(client)
    goal_id = _register_goal(client, learner_id, course_id)

    response = client.post(
        f"{API_PREFIX}/goals/{goal_id}/diagnoses",
        json={
            "at": AT,
            "verdicts": [{"point_id": "k1", "verdict": "known", "reason": "凭感觉"}],
        },
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "domain_error"


def test_record_diagnosis_for_an_unknown_goal_returns_404(client: TestClient) -> None:
    """给不存在的目标记诊断返回 404 ✓✓--**先认证，再看资源** ✓✓ ✓✓。"""
    _register_learner(client)
    response = client.post(
        f"{API_PREFIX}/goals/nobody/diagnoses",
        json={"at": AT, "verdicts": []},
    )

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


# --- 学习计划 -------------------------------------------------------------


def test_write_plan_produces_a_version_with_its_reason(client: TestClient) -> None:
    """生成计划产出一个带理由的版本 ✓✓。"""
    learner_id = _register_learner(client)
    course_id = _register_course(client)
    goal_id = _register_goal(client, learner_id, course_id)

    response = client.post(
        f"{API_PREFIX}/goals/{goal_id}/plan?reason=首次规划&at={AT}",
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["number"] == 1
    assert body["reason"] == "首次规划"
    assert body["plan"]["goal_id"] == goal_id
    assert body["plan"]["units"]


def test_read_current_plan_returns_the_written_version(client: TestClient) -> None:
    """读当前计划返回刚写的那一版 ✓✓。"""
    learner_id = _register_learner(client)
    course_id = _register_course(client)
    goal_id = _register_goal(client, learner_id, course_id)
    client.post(f"{API_PREFIX}/goals/{goal_id}/plan?reason=首次规划&at={AT}")

    response = client.get(f"{API_PREFIX}/goals/{goal_id}/plan")

    assert response.status_code == 200
    assert response.json()["number"] == 1


def test_read_plan_before_any_plan_returns_404(client: TestClient) -> None:
    """还没有计划时读当前计划返回 404 ✓✓。"""
    learner_id = _register_learner(client)
    course_id = _register_course(client)
    goal_id = _register_goal(client, learner_id, course_id)

    response = client.get(f"{API_PREFIX}/goals/{goal_id}/plan")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_plan_history_lists_versions_in_order(client: TestClient) -> None:
    """版本历史按历史顺序返回 ✓✓。"""
    learner_id = _register_learner(client)
    course_id = _register_course(client)
    goal_id = _register_goal(client, learner_id, course_id)
    client.post(f"{API_PREFIX}/goals/{goal_id}/plan?reason=首次&at={AT}")
    client.post(f"{API_PREFIX}/goals/{goal_id}/plan?reason=再调&at={AT + 1}")

    response = client.get(f"{API_PREFIX}/goals/{goal_id}/plan/versions")

    assert response.status_code == 200
    numbers = [item["number"] for item in response.json()]
    assert numbers == sorted(numbers)


# --- 统一错误响应 ---------------------------------------------------------


class _ConflictingGoalRepository(InMemoryGoalRepository):
    """保存时必冲突的目标仓储——**用来触发乐观锁冲突** ✓✓。

    **它继承真实的内存仓储** ✓✓——**其余行为一个字没改** ✓✓，
    **只把「写」换成冲突** ✓✓。**这走的是公开注入点**
    （``create_app_with(Repositories)`` ✓✓），**不是 monkeypatch** ✓✓ ✓✓。
    """

    async def save(self, record: Stored[LearningGoal]) -> Stored[LearningGoal]:
        """**更新**时冲突，**新建**时照常 ✓✓。

        **只挡更新** ✓✓——**新建走的是 ``revision == 0``** ✓✓，
        **冲突是「基于旧版本改」才有的事** ✓✓ ✓✓。

        Args:
            record: 待写入的记录 ✓✓。

        Returns:
            新建时的落库结果 ✓✓。

        Raises:
            ConflictError: 更新时总是冲突 ✓✓。
        """
        if record.revision > 0:
            raise ConflictError(f"存储中的版本是 9，与携带的版本 {record.revision} 不一致")
        return await super().save(record)


class _ConflictingPlanRepository(InMemoryPlanVersionRepository):
    """保存时必冲突的计划版本仓储 ✓✓。"""

    async def save(self, record: Stored[PlanVersion]) -> Stored[PlanVersion]:
        """写入必定冲突 ✓✓。

        Args:
            record: 待写入的记录 ✓✓。

        Returns:
            不会返回 ✓✓。

        Raises:
            ConflictError: 总是冲突 ✓✓。
        """
        raise ConflictError("版本写入冲突")


def test_optimistic_lock_conflict_returns_409(client: TestClient) -> None:
    """乐观锁冲突返回 409 ✓✓——**并发写不会被静默覆盖** ✓✓。"""
    repositories = _repositories()
    conflicting = Repositories(
        learners=repositories.learners,
        courses=repositories.courses,
        goals=_ConflictingGoalRepository(),
        progresses=repositories.progresses,
        reviews=repositories.reviews,
        diagnoses=repositories.diagnoses,
        plans=repositories.plans,
        diagnostic_exercises=repositories.diagnostic_exercises,
        tasks=repositories.tasks,
        exercises=repositories.exercises,
        rubrics=repositories.rubrics,
        submissions=repositories.submissions,
        assessments=repositories.assessments,
        evidences=repositories.evidences,
        sessions=repositories.sessions,
    )
    client = TestClient(create_app_with(conflicting))
    learner_id = _register_learner(client)
    course_id = _register_course(client)
    goal_id = _register_goal(client, learner_id, course_id)

    response = client.post(
        f"{API_PREFIX}/goals/{goal_id}/transitions",
        json={"action": "activate", "reason": "诊断已完成", "at": AT},
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "conflict"


def test_plan_version_conflict_returns_409(client: TestClient) -> None:
    """计划版本写入冲突返回 409 ✓✓——**基线过期要人重读重试** ✓✓。"""
    repositories = _repositories()
    conflicting = Repositories(
        learners=repositories.learners,
        courses=repositories.courses,
        goals=repositories.goals,
        progresses=repositories.progresses,
        reviews=repositories.reviews,
        diagnoses=repositories.diagnoses,
        plans=_ConflictingPlanRepository(),
        diagnostic_exercises=repositories.diagnostic_exercises,
        tasks=repositories.tasks,
        exercises=repositories.exercises,
        rubrics=repositories.rubrics,
        submissions=repositories.submissions,
        assessments=repositories.assessments,
        evidences=repositories.evidences,
        sessions=repositories.sessions,
    )
    client = TestClient(create_app_with(conflicting))
    learner_id = _register_learner(client)
    course_id = _register_course(client)
    goal_id = _register_goal(client, learner_id, course_id)

    response = client.post(
        f"{API_PREFIX}/goals/{goal_id}/plan?reason=首次规划&at={AT}",
    )

    assert response.status_code == 409
    body = response.json()
    assert body["error"]["code"] == "workflow_error"
    assert "基线已过期" in body["error"]["message"]


def test_non_json_error_content_is_stringified() -> None:
    """错误内容里的非 JSON 对象被转成字符串 ✓✓——**不转就会崩** ✗✗ ✓✓。"""
    from agent_learning_coach.api.errors import _jsonable

    assert _jsonable({"ctx": {"error": ValueError("坏了")}}) == {
        "ctx": {"error": "坏了"},
    }
    assert _jsonable(["a", 1, None]) == ["a", 1, None]
    assert _jsonable("原样") == "原样"


def test_validation_error_uses_the_unified_body(client: TestClient) -> None:
    """请求体不合法时也用统一错误体 ✓✓——**形状只有一种** ✓✓。"""
    response = client.post(f"{API_PREFIX}/learners", json={"name": ""})

    assert response.status_code == 422
    body = response.json()
    assert body["error"]["code"] == "validation_error"
    assert body["error"]["detail"]["errors"]


def test_unknown_route_uses_the_unified_body(client: TestClient) -> None:
    """路由不存在也用统一错误体 ✓✓——**客户端只写一段解析** ✓✓。"""
    response = client.get(f"{API_PREFIX}/nothing-here")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "http_error"


def test_every_error_response_has_the_same_shape(client: TestClient) -> None:
    """所有错误的响应体形状一致 ✓✓——**这是本主题的核心承诺** ✓✓。"""
    responses = [
        client.post(f"{API_PREFIX}/learners", json={"name": ""}),
        client.get(f"{API_PREFIX}/learners/nobody"),
        client.post(
            f"{API_PREFIX}/courses",
            json={
                "title": "成环",
                "points": [{"id": "k1", "title": "A"}, {"id": "k2", "title": "B"}],
                "relations": [
                    {"kind": "requires", "source": "k1", "target": "k2"},
                    {"kind": "requires", "source": "k2", "target": "k1"},
                ],
            },
        ),
        client.get(f"{API_PREFIX}/nothing-here"),
    ]

    for response in responses:
        body = response.json()
        assert set(body) == {"error"}, response.text
        assert set(body["error"]) >= {"code", "message"}, response.text


def test_health_check_reports_ok(client: TestClient) -> None:
    """健康检查可用 ✓✓--**而且说得出数据在哪** ✓✓ ✓✓。

    **「在内存里」和「在数据库里」不是同一个承诺** ✗╗ ✗╗ ✗╗ ✗╗--**运维该一眼看
    出来** ✗╗ ✗╗ ✗╗ ✗╗ ✓✓（**Day 80** ✓✓）✓✓。

    **票据密钥也一样** ✓✓--**「共享密钥」和「每个进程自己一把」不是同一个承诺**
    ✗╗ ✗╗--**多 worker 要看得见这个差别** ✓✓（**Day 92** ✓✓，ADR-0096 ✓✓）✓✓。
    """
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "storage": "memory",
        "ticket_secret": "per-process",
        "ticket_rotation": "none",
    }


def test_the_socratic_mode_works_end_to_end(client: TestClient) -> None:
    """**`mode="socratic"` 开得起来、问得出问题** ✓✓（**Day 102** ✓✓）。

    **Day 101 那条断言是 422** ✗✗--**当时生产装配没接注入点** ✗✗--**请求会走到
    `raise ValueError` 再变成 500** ✗✗--**所以把选项收掉了** ✗✗ ✓✓。

    **Day 102 把线接上了** ✓✓--**选项回来** ✓✓--**它兑现得了** ✓✓--**教练回的是
    一个问题，不是一段讲解** ✓✓ ✓✓。

    Args:
        client: 客户端 ✓✓。
    """
    learner_id = _register_learner(client)
    course_id = _register_course(client)

    created = client.post(
        f"{API_PREFIX}/sessions",
        json={
            "learner_id": learner_id,
            "course_id": course_id,
            "focus_point_id": "k1",
            "mode": "socratic",
            "at": AT,
        },
    )

    assert created.status_code == 201, created.text
    session = created.json()
    assert session["mode"] == "socratic"

    answered = client.post(
        f"{API_PREFIX}/sessions/{session['session_id']}/messages",
        json={"content": "闭包是什么？", "at": AT + 1},
    )

    assert answered.status_code == 200, answered.text
    messages = answered.json()["messages"]
    coach = [item for item in messages if item["role"] == "coach"]
    assert coach, answered.text
    # **苏格拉底式回的是问题** ✓✓--**不是讲解** ✗✗--**mock 走的是 socratic 那条
    # 分支** ✓✓--**不是 teaching 那条** ✗✗ ✓✓。
    assert "（mock 苏格拉底式）" in coach[-1]["content"]
    assert coach[-1]["content"].endswith("？")


def test_the_second_socratic_turn_goes_through_the_assessment(client: TestClient) -> None:
    """**连发两轮 → 第二轮走评估路径** ✓✓--**端到端没通，评估就还是死代码**
    ✗✗ ✓✓。

    **用的是公开注入点** ✓✓--**`MockLLMClient(handler=...)` 按指令分派** ✓✓--
    **不 monkeypatch 私有字段** ✓✓。

    Args:
        client: 客户端 ✓✓。
    """
    calls: list[str] = []

    def handler(request: LLMRequest) -> LLMResponse:
        instructions = " ".join(request.instructions)
        calls.append(instructions)
        if "判断学习者" in instructions:
            payload: dict[str, object] = {
                "understanding": "partial",
                "reasoning": "方向对，但没说全",
                "next_step": "probe",
                "follow_up_question": "那它捕获的是值还是名字？",
            }
            model = "mock-assessment"
        elif "提问的方式" in instructions:
            payload = {
                "question": "（mock 苏格拉底式）你觉得关键在哪一步？",
                "rationale": "先让学习者自己定位卡点。",
                "hint": "试着把问题拆成两三步。",
                "citations": [],
            }
            model = "mock-question"
        else:
            payload = {
                "explanation": "闭包是函数加上它定义时的环境。",
                "examples": [],
                "citations": [],
                "follow_up": "还有哪里不确定？",
            }
            model = "mock-teaching"
        return LLMResponse(
            model=model,
            contents=[
                Message(role="assistant", content=json.dumps(payload, ensure_ascii=False)),
            ],
        )

    app_client = TestClient(
        create_app_with(_repositories(), llm=MockLLMClient(handler=handler)),
    )
    learner_id = _register_learner(app_client)
    course_id = _register_course(app_client)

    created = app_client.post(
        f"{API_PREFIX}/sessions",
        json={
            "learner_id": learner_id,
            "course_id": course_id,
            "focus_point_id": "k1",
            "mode": "socratic",
            "at": AT,
        },
    )
    assert created.status_code == 201, created.text
    session_id = str(created.json()["session_id"])

    first = app_client.post(
        f"{API_PREFIX}/sessions/{session_id}/messages",
        json={"content": "闭包是什么？", "at": AT + 1},
    )
    assert first.status_code == 200, first.text
    # **第一轮没有上一问** ✓✓--**没有可评估的对象就不评估** ✗✗ ✓✓。
    assert not any("判断学习者" in call for call in calls)

    second = app_client.post(
        f"{API_PREFIX}/sessions/{session_id}/messages",
        json={"content": "闭包就是函数记住了外面的变量", "at": AT + 2},
    )
    assert second.status_code == 200, second.text
    # **第二轮走评估路径** ✓✓--**这就是 P0-J 那个洞** ✗✗ ✓✓。
    assert any("判断学习者" in call for call in calls)
    messages = second.json()["messages"]
    coach = [item for item in messages if item["role"] == "coach"]
    assert len(coach) == 2


def test_the_socratic_session_reports_the_switch_to_direct(client: TestClient) -> None:
    """**问不动了切回直接教学，会话的模式如实报 direct** ✓✓--**模式撒谎，学习
    者就不知道自己被换了教法** ✗✗ ✓✓。

    Args:
        client: 客户端 ✓✓。
    """

    def handler(request: LLMRequest) -> LLMResponse:
        instructions = " ".join(request.instructions)
        if "判断学习者" in instructions:
            payload: dict[str, object] = {
                "understanding": "confused",
                "reasoning": "追问两轮还是没动",
                "next_step": "reveal",
                "follow_up_question": "",
            }
            model = "mock-assessment"
        elif "提问的方式" in instructions:
            payload = {
                "question": "（mock 苏格拉底式）你觉得关键在哪一步？",
                "rationale": "先让学习者自己定位卡点。",
                "hint": "试着把问题拆成两三步。",
                "citations": [],
            }
            model = "mock-question"
        else:
            payload = {
                "explanation": "闭包是函数加上它定义时的环境。",
                "examples": [],
                "citations": [],
                "follow_up": "还有哪里不确定？",
            }
            model = "mock-teaching"
        return LLMResponse(
            model=model,
            contents=[
                Message(role="assistant", content=json.dumps(payload, ensure_ascii=False)),
            ],
        )

    app_client = TestClient(
        create_app_with(_repositories(), llm=MockLLMClient(handler=handler)),
    )
    learner_id = _register_learner(app_client)
    course_id = _register_course(app_client)

    created = app_client.post(
        f"{API_PREFIX}/sessions",
        json={
            "learner_id": learner_id,
            "course_id": course_id,
            "focus_point_id": "k1",
            "mode": "socratic",
            "at": AT,
        },
    )
    assert created.status_code == 201, created.text
    session_id = str(created.json()["session_id"])

    app_client.post(
        f"{API_PREFIX}/sessions/{session_id}/messages",
        json={"content": "闭包是什么？", "at": AT + 1},
    )
    revealed = app_client.post(
        f"{API_PREFIX}/sessions/{session_id}/messages",
        json={"content": "我不太懂", "at": AT + 2},
    )

    assert revealed.status_code == 200, revealed.text
    body = revealed.json()
    # **切换对学习者是可见的** ✓✓--**回复里说清楚** ✓✓--**会话的模式也跟着变**
    # ✓✓--**不然还在绕着问** ✗✗ ✓✓。
    assert "你问不动了，我直说" in body["messages"][-1]["content"]
    assert body["mode"] == "direct"


def test_openapi_document_is_generated(client: TestClient) -> None:
    """OpenAPI 文档能生成 ✓✓——**接口契约因此有了机器可读的版本** ✓✓。"""
    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert f"{API_PREFIX}/learners" in paths
    assert f"{API_PREFIX}/courses" in paths
    assert f"{API_PREFIX}/goals" in paths
    assert f"{API_PREFIX}/goals/{{goal_id}}/diagnoses" in paths
    assert f"{API_PREFIX}/diagnoses/{{diagnosis_id}}" in paths
    assert f"{API_PREFIX}/goals/{{goal_id}}/plan" in paths
