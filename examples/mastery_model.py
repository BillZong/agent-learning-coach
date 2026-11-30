"""掌握度模型：从证据估出「这个知识点掌握到什么程度」。

四段演示：

1. **证据 → 掌握度** ✓✓——规则是纯函数 ✓✓；
2. **一次作答不足以定论** ✓✓——先验把第一条证据压到三分之一 ✓✓；
3. **证据越多，越靠近观察到的表现** ✓✓；
4. **掌握度是解读，不落库** ✓✓——同一批证据永远算出同一个值 ✓✓。
"""

from __future__ import annotations

import asyncio

from agent_learning_coach.core.application.assessment import AssessmentService
from agent_learning_coach.core.application.mastery import EvidenceMasterySource
from agent_learning_coach.core.learning.domain import CourseId, KnowledgePointId, LearnerId
from agent_learning_coach.core.learning.evaluation import evaluate_rubric
from agent_learning_coach.core.learning.exercise import (
    Exercise,
    ExerciseChoice,
    KnowledgeMapping,
)
from agent_learning_coach.core.learning.mastery import estimate_mastery
from agent_learning_coach.core.learning.rubric import (
    PerformanceLevel,
    Rubric,
    RubricCriterion,
    derive_rubric_id,
)
from agent_learning_coach.core.learning.submission import Submission, SubmittedAnswer
from agent_learning_coach.core.storage import (
    InMemoryAssessmentRepository,
    InMemoryEvidenceRepository,
    InMemoryProgressRepository,
)

LEARNER = LearnerId("l1")
COURSE = CourseId("course-js-core")
CLOSURE = KnowledgePointId("k-closure")


def _criterion(criterion_id: str, name: str, weight: float) -> RubricCriterion:
    """构造一个评分维度。

    Args:
        criterion_id: 维度标识。
        name: 维度名。
        weight: 权重。

    Returns:
        维度 ✓。
    """
    return RubricCriterion(
        id=criterion_id,
        name=name,
        description=f"{name}：看作答里有没有说清楚。",
        weight=weight,
        levels=(
            PerformanceLevel(id="none", score=0.0, descriptor="只提到", required=("闭包",)),
            PerformanceLevel(
                id="basic",
                score=0.5,
                descriptor="说了一半",
                required=("闭包", "定义"),
            ),
            PerformanceLevel(
                id="full",
                score=1.0,
                descriptor="说清了",
                required=("闭包", "定义", "作用域"),
            ),
        ),
        point_ids=(CLOSURE,),
    )


def _rubric() -> Rubric:
    """构造一份三维度、权重和为 1 的评分标准。

    Returns:
        评分标准 ✓。
    """
    return Rubric(
        id=derive_rubric_id(COURSE, "ex-closure"),
        course_id=COURSE,
        exercise_id="ex-closure",
        structure="analytic",
        level="output",
        criteria=(
            _criterion("c1", "定义说清", 0.5),
            _criterion("c2", "给了例子", 0.3),
            _criterion("c3", "表述准确", 0.2),
        ),
    )


def _submission(text: str, submission_id: str) -> Submission:
    """构造一条文本提交。

    Args:
        text: 文本答案。
        submission_id: 提交标识。

    Returns:
        提交 ✓。
    """
    return Submission(
        id=submission_id,
        learner_id=LEARNER,
        exercise_id="ex-closure",
        attempt=1,
        answer=SubmittedAnswer(kind="text", text=text),
        status="submitted",
        submitted_at=1_700_000_000.0,
    )


def _choice_exercise() -> Exercise:
    """构造一道选择题。

    Returns:
        题目 ✓。
    """
    return Exercise(
        id="ex-choice",
        course_id=COURSE,
        type="choice",
        prompt="下面哪个说法准确地描述了闭包？",
        difficulty="basic",
        knowledge=(KnowledgeMapping(point_id=CLOSURE, weight=1.0, rationale="考闭包的定义。"),),
        choices=(ExerciseChoice(id="a", text="函数加上它定义时所处的环境"),),
        correct_choices=("a",),
    )


async def main() -> None:
    """跑一遍掌握度模型的演示。"""
    evidence_repository = InMemoryEvidenceRepository()
    assessment_repository = InMemoryAssessmentRepository()
    progress_repository = InMemoryProgressRepository()
    service = AssessmentService(
        repository=evidence_repository,
        assessments=assessment_repository,
    )
    rubric = _rubric()

    print("=== 1. 证据 → 掌握度 ===\n")
    evaluation = evaluate_rubric(
        rubric,
        _submission("闭包是函数加上定义时的作用域，举个计数器的例子，解释准确。", "sub-1"),
    )
    evidences = await service.record_evaluation(evaluation, rubric, source="practice")
    print(f"评估总分：{evaluation.total_score:.2f}｜产生的证据：{len(evidences)} 条")
    estimate = estimate_mastery(evidences)
    print(f"掌握度：{estimate.mastery:.2f}｜证据条数：{estimate.evidence_count}")
    print()
    print("（**掌握度是解读** ✓✓——事实是证据 ✓✓，掌握度是从证据算出来的 ✓✓）")
    print("（**没有证据就没有掌握度** ✓✓——「不知道」不是「确定不会」 ✓✓）\n")

    print("=== 2. 一次作答不足以定论 ===\n")
    one = estimate_mastery((evidences[0],))
    print(f"只有一条证据（全对）→ 掌握度 {one.mastery:.2f}")
    print()
    print("（**先验是均匀的 (1, 1)** ✓✓——第一条证据只占三分之一 ✓✓）")
    print("（**这是知识追踪的核心直觉** ✓✓——一次作答不足以定论 ✓✓）\n")

    print("=== 3. 证据越多，越靠近观察到的表现 ===\n")
    await service.record_evaluation(
        evaluate_rubric(
            rubric,
            _submission("闭包是函数加上定义时的作用域，例子也是计数器，解释准确。", "sub-2"),
        ),
        rubric,
        source="practice",
    )
    stored = await evidence_repository.list_for_point(LEARNER, COURSE, CLOSURE)
    more = estimate_mastery(tuple(item.value for item in stored))
    print(f"两条证据 → 掌握度 {more.mastery:.2f}")
    print()
    print("（**证据越多，估计越靠近观察到的表现** ✓✓——但**永远不越过它** ✓✓）")
    print("（**没做 guess / slip 的不对称** ✓✓——那两个参数要数据校准 ✓✓，Day 46 ✓✓）\n")

    print("=== 4. 掌握度是解读，不落库 ===\n")
    source = EvidenceMasterySource(
        evidence=evidence_repository,
        progresses=progress_repository,
    )
    records = await source.mastery(
        learner_id=LEARNER,
        course_id=COURSE,
        points=(CLOSURE,),
    )
    for record in records:
        print(f"  · {record.point_id}｜状态 {record.state}｜掌握度 {record.mastery}")
        print(f"      依据：{list(record.evidence)}")
    print()
    print("（**掌握度现算** ✓✓——证据是事实 ✓✓，掌握度是解读 ✓✓（ADR-0026 ✓✓）")
    print("（**同一批证据永远算出同一个值** ✓✓——规则是纯函数 ✓✓）")
    print("（**「状态」来自进度，「掌握度」来自证据** ✓✓——两个来源，各答各的 ✓✓）")


if __name__ == "__main__":
    asyncio.run(main())
