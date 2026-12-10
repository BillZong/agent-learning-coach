"""一键造一个能看的学习者。

跑法::

    uv run python examples/seed_demo.py           # 造数据，并把那块看板打印出来
    uv run python examples/seed_demo.py --serve   # 造数据并起服务，浏览器里看

**它演示的是这个产品** ✓✓--**不是 agent 的那套运行时** ✓✓（那个是
``examples/learning_journey.py`` ✓✓）。

**造出来的东西都是真算出来的** ✓✓--**进度来自一次诊断** ✓✓，**计划来自规划
器** ✓✓，**复习到期来自复习历史与进度** ✓✓，**薄弱点来自评估证据** ✓✓--**不是
手画的一块看板** ✗✗ ✓✓。

**看板上会有五样东西** ✓✓：

1. **接下来** ✓✓--**先说下一步，不报「你落后了」** ✓✓；
2. **该复习的** ✓✓--**一周前复习过、间隔翻倍，今天到期** ✓✓；
3. **知识点** ✓✓--**一个已学会、一个还没** ✓✓；
4. **薄弱点** ✓✓--**答错的那个点** ✓✓；
5. **当前计划与变更** ✓✓ ✓✓。

**不需要凭证** ✓✓--**模型是 mock 的** ✓✓，**数据在内存里** ✗✗--**进程一退就没
了** ✗✗--**所以要看界面就用 ``--serve``** ✓✓ ✓✓。
"""

from __future__ import annotations

import asyncio
import json
import sys
import time
from typing import Any

import uvicorn
from fastapi.testclient import TestClient

from agent_learning_coach.api.app import API_PREFIX, create_app_with
from agent_learning_coach.api.dependencies import Repositories
from agent_learning_coach.core.learning.diagnosis import DiagnosticExercise
from agent_learning_coach.core.learning.domain import CourseId, KnowledgePointId
from agent_learning_coach.core.learning.exercise import (
    Exercise,
    ExerciseChoice,
    KnowledgeMapping,
    derive_exercise_id,
)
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

DAY = 86400
"""一天有多少秒 ✓✓。"""

NOW = time.time()
"""**造数据的「现在」** ✓✓--**就是真实的此刻** ✓✓--**看板上那些日期得看起来是
活的** ✓✓--**一个写死的时刻会让人以为板子坏了** ✗✗ ✓✓。

**时刻由调用方给** ✓✓--**领域层不读时钟** ✓✓--**读时钟的是这个示例** ✓✓ ✓✓。
"""

SCOPE = KnowledgePointId("k1")
"""作用域 ✓✓。"""

CLOSURE = KnowledgePointId("k2")
"""闭包 ✓✓。"""

_STATE_LABELS = {
    "not_started": "未开始",
    "in_progress": "学习中",
    "learned": "已学会",
}
"""**学习状态的中文说法** ✓✓--**界面上也是这么写的** ✓✓ ✓✓。"""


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


def _seed(repositories: Repositories) -> tuple[str, str, str, str]:
    """**把一个学习者造出来** ✓✓--**每一步都走真的链路** ✓✓ ✓✓。

    Args:
        repositories: 仓储盒子 ✓✓。

    Returns:
        学习者标识、明文凭证、课程标识与目标标识 ✓✓。
    """
    client = TestClient(create_app_with(repositories))

    learner = client.post(
        f"{API_PREFIX}/learners",
        json={"name": "小林", "background": ["有 Python 经验"], "preferences": ["先动手"]},
    )
    learner_id = str(learner.json()["id"])
    api_key = str(learner.json()["api_key"])
    headers = {"Authorization": f"Bearer {api_key}"}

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
    course_id = str(course.json()["id"])

    goal = client.post(
        f"{API_PREFIX}/goals",
        headers=headers,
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
    goal_id = str(goal.json()["id"])
    client.post(
        f"{API_PREFIX}/goals/{goal_id}/transitions",
        headers=headers,
        json={"action": "activate", "reason": "诊断已完成", "at": NOW - 20 * DAY},
    )

    # 诊断题直接进仓库——题面是生成侧的事，不走 HTTP。
    for exercise in (
        DiagnosticExercise(
            id="ex-scope",
            prompt="下面这段代码里的 x 在函数外能访问到吗？",
            point_id=SCOPE,
            expected_answer="不能",
        ),
        DiagnosticExercise(
            id="ex-closure",
            prompt="闭包记住的是哪一层的作用域？",
            point_id=CLOSURE,
            expected_answer="定义时的作用域",
        ),
    ):
        asyncio.run(
            repositories.diagnostic_exercises.save(Stored(value=exercise, revision=0)),
        )

    # 诊断：作用域会了，闭包不会——两周前。
    client.post(
        f"{API_PREFIX}/goals/{goal_id}/diagnoses",
        headers=headers,
        json={
            "at": NOW - 14 * DAY,
            "verdicts": [
                {
                    "point_id": "k1",
                    "verdict": "known",
                    "reason": "自评：作用域那道题答对了",
                    "evidence": [
                        {
                            "exercise_id": "ex-scope",
                            "answer": "不能",
                            "grading": "correct",
                        },
                    ],
                },
                {
                    "point_id": "k2",
                    "verdict": "gap",
                    "reason": "自评：闭包那道题答错了",
                    "evidence": [
                        {
                            "exercise_id": "ex-closure",
                            "answer": "全局作用域",
                            "grading": "incorrect",
                        },
                    ],
                },
            ],
            "unmapped_evidence": [],
        },
    )

    # 计划——诊断 → 进度 → 计划是一步（ADR-0027）。
    client.post(
        f"{API_PREFIX}/goals/{goal_id}/plan?reason=首次规划&at={NOW - 14 * DAY}",
        headers=headers,
    )

    # 复习记录：两天前复习过一次，记住了——于是间隔翻倍，今天到期。
    client.post(
        f"{API_PREFIX}/reviews",
        headers=headers,
        params={"learner_id": learner_id, "course_id": course_id},
        json={
            "point_id": "k1",
            "at": NOW - 2 * DAY,
            "passed": True,
        },
    )

    # **再排一次计划** ✓✓--**复习到期了，复习单元要排进去** ✓✓--**它排在最前面**
    # ✓✓（**P4-2** ✓✓）✓✓。
    client.post(
        f"{API_PREFIX}/goals/{goal_id}/plan?reason=复习到期&at={NOW}",
        headers=headers,
    )

    # 一道选择题——**答错的那次作答就是薄弱点的来源** ✓✓。
    # **选择题走确定性判定** ✓✓--**不需要判官，也不需要评分标准** ✓✓
    # （**文本题要评分标准，而 mock 判官产不出证据** ✗✗--**那样的薄弱点要真模型
    # 才有** ✗✗ ✓✓）。
    prompt = "下面这个闭包返回之后，还能访问到外层的 count 吗？"
    choices = (
        ExerciseChoice(id="a", text="能，一直都在"),
        ExerciseChoice(id="b", text="不能，返回后就没了"),
    )
    knowledge = (KnowledgeMapping(point_id=CLOSURE, weight=1.0, rationale="考闭包的作用域链。"),)
    practice = Exercise(
        id=derive_exercise_id(
            course_id=CourseId(course_id),
            exercise_type="choice",
            prompt=prompt,
            choices=choices,
            correct_choices=("a",),
            expected_answer="",
            language="",
            starter_code="",
            knowledge=knowledge,
        ),
        course_id=CourseId(course_id),
        type="choice",
        prompt=prompt,
        difficulty="basic",
        knowledge=knowledge,
        choices=choices,
        correct_choices=("a",),
        expected_answer="",
        language="",
        starter_code="",
    )
    asyncio.run(repositories.exercises.save(Stored(value=practice, revision=0)))

    client.post(
        f"{API_PREFIX}/submissions",
        headers=headers,
        json={
            "learner_id": learner_id,
            "exercise_id": practice.id,
            "kind": "choices",
            "choices": ["b"],
            "at": NOW - DAY,
        },
    )

    return learner_id, api_key, course_id, goal_id


def _board(
    client: TestClient,
    learner_id: str,
    course_id: str,
    goal_id: str,
    api_key: str,
) -> dict[str, Any]:
    """**读一次看板** ✓✓--**学习者看到的那一块** ✓✓ ✓✓。

    Args:
        client: 客户端 ✓✓。
        learner_id: 学习者标识 ✓✓。
        course_id: 课程标识 ✓✓。
        goal_id: 目标标识 ✓✓--**不给它就没有计划那一段** ✗✗ ✓✓。
        api_key: 明文凭证 ✓✓--**看板是学习者作用域的** ✗✗--**要带上** ✓✓ ✓✓。

    Returns:
        看板 ✓✓。
    """
    response = client.get(
        f"{API_PREFIX}/dashboard",
        headers={"Authorization": f"Bearer {api_key}"},
        params={
            "learner_id": learner_id,
            "course_id": course_id,
            "goal_id": goal_id,
            "now": NOW,
        },
    )
    body: dict[str, Any] = response.json()
    return body


def main() -> None:
    """造一个学习者 ✓✓--**打印看板，或者起服务** ✓✓ ✓✓。"""
    repositories = _repositories()
    learner_id, api_key, course_id, goal_id = _seed(repositories)

    client = TestClient(create_app_with(repositories))
    board = _board(client, learner_id, course_id, goal_id, api_key)
    if "error" in board:
        print(json.dumps(board, ensure_ascii=False, indent=2))
        raise SystemExit(1)

    print("=== 看板（学习者看到的那一屏）===\n")
    print(f"下一步：{board['next_step']['detail']}")
    for review in board["due_reviews"]:
        print(f"该复习：{review['point_id']}（{review['reason']}）")
    for point in board["points"]:
        state = _STATE_LABELS.get(point["state"], point["state"])
        print(f"知识点：{point['title']}——{state}")
    for weakness in board["weaknesses"]:
        print(f"薄弱点：{weakness['title']}——{weakness['explanation']}")
    plan = board["plan"]
    if plan is not None:
        units = plan["plan"]["units"]
        reviews_in_plan = [unit for unit in units if unit["kind"] == "review"]
        print(f"当前计划：第 {plan['number']} 版，{len(units)} 个单元")
        for unit in reviews_in_plan:
            print(f"计划里的复习单元：{unit['title']}（{unit['reason']}）")

    print("\n=== 想在浏览器里看 ===\n")
    print(f"学习者标识：{learner_id}")
    print(f"密钥：{api_key}")
    print(f"课程标识：{course_id}")
    print(f"目标标识：{goal_id}")
    print("命令：uv run python examples/seed_demo.py --serve")
    print("然后打开 http://127.0.0.1:8000 ：")
    print("  1. 在「学习台」把密钥粘到「你的密钥」那一栏，点「用这把密钥登录」；")
    print("  2. 学习台会自己选中目标并给出下一步；")
    print("  3. 首页的「旅程」是四步：诊断 → 计划 → 练一道 → 看评估——")
    print("     练的那道题对着计划里下一个还没学会的单元，答对它就学会、下一步前移；")
    print("  4. 其余五页的上下文条已经带着学习者、目标与课程，打开即加载。")

    if "--serve" not in sys.argv:
        return

    app = create_app_with(repositories)
    print("\n服务起在 http://127.0.0.1:8000 —— Ctrl-C 停。\n")
    uvicorn.run(app, host="127.0.0.1", port=8000, log_level="warning")


if __name__ == "__main__":
    main()
