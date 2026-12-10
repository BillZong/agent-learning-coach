"""HTTP 接口：从登记学习者到拿到学习计划。

跑法::

    uv run python examples/api_service.py

脚本用 ``TestClient`` 在**进程内**跑一遍真实的 HTTP 链路 ✓✓——**不联网、不连
数据库** ✓✓。

演示七件事：

1. **登记学习者** ✓✓——**学习者第一次有了落库的地方** ✓✓（**端口是今天补上的**
   ✓✓）。
2. **登记课程** ✓✓——**知识点与依赖关系一起进去** ✓✓。
3. **登记目标** ✓✓——**跨聚合一致性当场生效** ✓✓（**引用不存在的知识点会被拒**
   ✓✓）。
4. **推进目标状态** ✓✓——**动作名只是入口，迁移表说了算** ✓✓。
5. **记录诊断** ✓✓——**题面不在请求里** ✓✓（**题目是生成一次就固定的东西**
   ✓✓）。
6. **生成计划** ✓✓——**走的是已有的学习闭环用例** ✓✓。
7. **统一错误响应** ✓✓——**四种错误，一个形状** ✓✓。

**它证明的是「接口契约」** ✓✓——**业务规则归领域层，这里只看 HTTP 形状** ✓✓
✓✓。
"""

from __future__ import annotations

import asyncio
import json

from fastapi.testclient import TestClient

from agent_learning_coach.api.app import API_PREFIX, create_app_with
from agent_learning_coach.api.dependencies import Repositories
from agent_learning_coach.core.learning.diagnosis import DiagnosticExercise
from agent_learning_coach.core.learning.domain import KnowledgePointId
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


def _show(title: str, body: object) -> None:
    """打印一段响应 ✓✓。

    Args:
        title: 小标题 ✓✓。
        body: 响应体 ✓✓。
    """
    print(f"\n--- {title} ---")
    print(json.dumps(body, ensure_ascii=False, indent=2))


def main() -> None:
    """跑一遍完整的 HTTP 链路 ✓✓。"""
    repositories = _repositories()
    client = TestClient(create_app_with(repositories))

    # 1. 登记学习者
    learner = client.post(
        f"{API_PREFIX}/learners",
        json={"name": "小林", "background": ["有 Python 经验"], "preferences": ["先动手"]},
    )
    _show(f"登记学习者（{learner.status_code}）", learner.json())
    learner_id = learner.json()["id"]
    # **凭证挂在客户端上** ✓✓--**建目标、开会话、提交作答都只认这个人自己的**
    # ✓✓（ADR-0070 ✓✓，Day 87/88 补齐 ✓✓）✓✓。
    client.headers["Authorization"] = f"Bearer {learner.json()['api_key']}"

    # 2. 登记课程
    course = client.post(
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
    _show(f"登记课程（{course.status_code}）", course.json())
    course_id = course.json()["id"]

    # 3. 登记目标
    goal = client.post(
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
    _show(f"登记目标（{goal.status_code}）", goal.json())
    goal_id = goal.json()["id"]

    # 4. 推进目标状态
    transition = client.post(
        f"{API_PREFIX}/goals/{goal_id}/transitions",
        json={"action": "activate", "reason": "诊断已完成", "at": AT},
    )
    _show(f"激活目标（{transition.status_code}）", transition.json())

    # 5. 放一道诊断题进仓库（题面由生成侧负责，不走 HTTP）
    exercise = DiagnosticExercise(
        id="ex-closure",
        prompt="下面这段代码里的函数能访问到哪个变量？",
        point_id=KnowledgePointId("k2"),
        expected_answer="定义时的作用域",
    )
    asyncio.run(
        repositories.diagnostic_exercises.save(Stored(value=exercise, revision=0)),
    )

    # 6. 记录诊断
    diagnosis = client.post(
        f"{API_PREFIX}/goals/{goal_id}/diagnoses",
        json={
            "at": AT,
            "verdicts": [
                {
                    "point_id": "k2",
                    "verdict": "gap",
                    "reason": "答错了作用域链",
                    "evidence": [
                        {
                            "exercise_id": "ex-closure",
                            "answer": "全局作用域",
                            "grading": "incorrect",
                        },
                    ],
                },
            ],
        },
    )
    _show(f"记录诊断（{diagnosis.status_code}）", diagnosis.json())

    # 7. 生成计划
    plan = client.post(
        f"{API_PREFIX}/goals/{goal_id}/plan?reason=首次规划&at={AT}",
    )
    _show(f"生成计划（{plan.status_code}）", plan.json())

    current = client.get(f"{API_PREFIX}/goals/{goal_id}/plan")
    _show(f"读当前计划（{current.status_code}）", current.json())

    # 8. 统一错误响应：四种错误，一个形状
    print("\n--- 统一错误响应 ---")
    for title, response in [
        (
            "请求体不合法",
            client.post(f"{API_PREFIX}/learners", json={"name": ""}),
        ),
        (
            "引用的记录不存在",
            client.get(f"{API_PREFIX}/learners/nobody"),
        ),
        (
            "内容违反领域规则",
            client.post(
                f"{API_PREFIX}/courses",
                json={
                    "title": "成环的课",
                    "points": [{"id": "k1", "title": "A"}, {"id": "k2", "title": "B"}],
                    "relations": [
                        {"kind": "requires", "source": "k1", "target": "k2"},
                        {"kind": "requires", "source": "k2", "target": "k1"},
                    ],
                },
            ),
        ),
        (
            "路由不存在",
            client.get(f"{API_PREFIX}/nothing-here"),
        ),
    ]:
        print(f"\n{title}（{response.status_code}）：")
        print(json.dumps(response.json(), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
