"""学习证据：把评估结果记成「某个知识点上的事实」。

四段演示：

1. **一次评估 → 若干条证据**——维度分数分摊到知识点 ✓✓；
2. **二元判定 → 证据**——按题目的考点权重分 ✓✓；
3. **判不了就没有证据** ✓✓——没有事实就没有证据 ✓✓；
4. **证据是事实，不是解读** ✓✓——「该多大影响掌握度」是 Day 43 的事 ✓✓。
"""

from __future__ import annotations

import asyncio

from agent_learning_coach.core.application.assessment import AssessmentService
from agent_learning_coach.core.learning.domain import CourseId, KnowledgePointId, LearnerId
from agent_learning_coach.core.learning.evaluation import evaluate_rubric, judge_answer
from agent_learning_coach.core.learning.exercise import (
    Exercise,
    ExerciseChoice,
    KnowledgeMapping,
)
from agent_learning_coach.core.learning.rubric import (
    PerformanceLevel,
    Rubric,
    RubricCriterion,
    derive_rubric_id,
)
from agent_learning_coach.core.learning.submission import Submission, SubmittedAnswer
from agent_learning_coach.core.storage import InMemoryEvidenceRepository

LEARNER = LearnerId("l1")
COURSE = CourseId("course-js-core")
CLOSURE = KnowledgePointId("k-closure")
SCOPE = KnowledgePointId("k-scope")


def _criterion(
    criterion_id: str,
    name: str,
    weight: float,
    point_ids: tuple[KnowledgePointId, ...],
    markers: tuple[str, str, str],
) -> RubricCriterion:
    """构造一个评分维度。

    Args:
        criterion_id: 维度标识。
        name: 维度名。
        weight: 权重。
        point_ids: 指向的知识点。
        markers: 三级标记。

    Returns:
        维度 ✓。
    """
    return RubricCriterion(
        id=criterion_id,
        name=name,
        description=f"{name}：看作答里有没有说清楚。",
        weight=weight,
        levels=(
            PerformanceLevel(id="none", score=0.0, descriptor="只提到", required=(markers[0],)),
            PerformanceLevel(
                id="basic",
                score=0.5,
                descriptor="说了一半",
                required=(markers[0], markers[1]),
            ),
            PerformanceLevel(
                id="full",
                score=1.0,
                descriptor="说清了",
                required=(markers[0], markers[1], markers[2]),
            ),
        ),
        point_ids=point_ids,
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
            _criterion("c1", "定义说清", 0.5, (CLOSURE,), ("闭包", "定义", "作用域")),
            _criterion("c2", "给了例子", 0.3, (CLOSURE, SCOPE), ("例子", "计数器", "作用域")),
            _criterion("c3", "表述准确", 0.2, (SCOPE,), ("解释", "准确", "清晰")),
        ),
    )


def _submission(text: str) -> Submission:
    """构造一条文本提交。

    Args:
        text: 文本答案。

    Returns:
        提交 ✓。
    """
    return Submission(
        id="sub-1",
        learner_id=LEARNER,
        exercise_id="ex-closure",
        attempt=1,
        answer=SubmittedAnswer(kind="text", text=text),
        status="submitted",
        submitted_at=1_700_000_000.0,
    )


def _choice_exercise() -> Exercise:
    """构造一道有两个考点的选择题。

    Returns:
        题目 ✓。
    """
    return Exercise(
        id="ex-choice",
        course_id=COURSE,
        type="choice",
        prompt="下面哪些说法描述了闭包？",
        difficulty="basic",
        knowledge=(
            KnowledgeMapping(point_id=CLOSURE, weight=0.7, rationale="考闭包的定义。"),
            KnowledgeMapping(point_id=SCOPE, weight=0.3, rationale="考作用域。"),
        ),
        choices=(
            ExerciseChoice(id="a", text="函数加上它定义时所处的环境"),
            ExerciseChoice(id="b", text="只能访问全局变量的函数"),
        ),
        correct_choices=("a",),
    )


async def main() -> None:
    """跑一遍学习证据的演示。"""
    repository = InMemoryEvidenceRepository()
    service = AssessmentService(repository=repository)
    rubric = _rubric()

    print("=== 1. 一次评估 → 若干条证据 ===\n")
    evaluation = evaluate_rubric(
        rubric,
        _submission("闭包是函数加上定义时的作用域，举个计数器的例子，解释得准确清晰。"),
    )
    print(f"评估总分：{evaluation.total_score:.2f}")
    evidences = await service.record_evaluation(evaluation, rubric, source="practice")
    for evidence in evidences:
        print(
            f"  · {evidence.point_id}｜{evidence.source}｜"
            f"得分 {evidence.score:.2f}｜分量 {evidence.weight:.2f}",
        )
    print()
    print(
        "（**维度分数按维度权重分给该维度指向的知识点** ✓✓——一个维度指向多个知识点时**均分** ✓✓）"
    )
    print("（**各知识点的得分之和就是这次评估的总分** ✓✓）\n")

    print("=== 2. 二元判定 → 证据 ===\n")
    exercise = _choice_exercise()
    submission = Submission(
        id="sub-2",
        learner_id=LEARNER,
        exercise_id="ex-choice",
        attempt=1,
        answer=SubmittedAnswer(kind="choices", choices=("a",)),
        status="submitted",
        submitted_at=1_700_000_100.0,
    )
    judgement = judge_answer(exercise, submission)
    judgement_evidences = await service.record_judgement(
        judgement,
        exercise,
        submission,
        source="practice",
    )
    print(f"判定：{judgement.verdict}")
    for evidence in judgement_evidences:
        print(
            f"  · {evidence.point_id}｜{evidence.source}｜"
            f"得分 {evidence.score:.2f}｜分量 {evidence.weight:.2f}",
        )
    print()
    print("（**按题目的考点权重分** ✓✓——「这道题的分有多少归这个点」 ✓✓✓）\n")

    print("=== 3. 判不了就没有证据 ===\n")
    open_exercise = Exercise(
        id="ex-open",
        course_id=COURSE,
        type="open",
        prompt="用自己的话说说什么是闭包？",
        difficulty="basic",
        knowledge=(KnowledgeMapping(point_id=CLOSURE, weight=1.0, rationale="考闭包的定义。"),),
    )
    open_submission = Submission(
        id="sub-3",
        learner_id=LEARNER,
        exercise_id="ex-open",
        attempt=1,
        answer=SubmittedAnswer(kind="text", text="闭包就是闭包。"),
        status="submitted",
        submitted_at=1_700_000_200.0,
    )
    undecided = judge_answer(open_exercise, open_submission)
    undecided_evidences = await service.record_judgement(
        undecided,
        open_exercise,
        open_submission,
        source="practice",
    )
    print(f"判定：{undecided.verdict}｜产生的证据条数：{len(undecided_evidences)}")
    print()
    print("（**没有事实就没有证据** ✓✓——判不了的作答既不支持也不反对任何知识点 ✓✓）\n")

    print("=== 4. 证据是事实，不是解读 ===\n")
    stored = await repository.list_for_learner_course(LEARNER, COURSE)
    demo_count = len(evidences) + len(judgement_evidences)
    print(f"库里一共 {len(stored)} 条证据（{demo_count} 条来自上面的演示）")
    for record in stored[:3]:
        evidence = record.value
        print(f"  · {evidence.id}｜{evidence.point_id}｜{evidence.source}｜{evidence.evaluator}")
    print()
    print("（**证据只回答「这次得了多少分、占多大分量、什么时候」** ✓✓）")
    print("（**「这份证据该多大影响掌握度」是解读规则** ✓✓——那是 Day 43 的事 ✓✓）")
    print("（**诊断与练习的来源要分开记** ✓✓——两者的区分度不同 ✓✓✓）")


if __name__ == "__main__":
    asyncio.run(main())
