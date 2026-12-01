"""学习复盘：**这一阶段发生了什么、还差什么、下一步做什么**。

四段演示：

1. **三段结构** ✓✓——**结论 / 判断依据 / 证据** ✓✓（**照搬 Agent 的反思** ✓✓）；
2. **失败原因** ✓✓——**从评估记录里抽** ✓✓，**不是猜的** ✓✓；
3. **下一步** ✓✓——**建议必须带理由** ✓✓；
4. **它不宣称「效果」** ✓✓——**没有对照就没有效果结论** ✓✓ ✓✓。
"""

from __future__ import annotations

from agent_learning_coach.core.learning.domain import (
    CourseId,
    GoalId,
    KnowledgePointId,
    LearnerId,
)
from agent_learning_coach.core.learning.evaluation import evaluate_rubric
from agent_learning_coach.core.learning.mastery import EstimatedMastery
from agent_learning_coach.core.learning.progress import LearningProgress
from agent_learning_coach.core.learning.reflection import (
    failures_from_evaluation,
    reflect,
)
from agent_learning_coach.core.learning.remediation import PrerequisiteGap
from agent_learning_coach.core.learning.rubric import (
    PerformanceLevel,
    Rubric,
    RubricCriterion,
    derive_rubric_id,
)
from agent_learning_coach.core.learning.submission import Submission, SubmittedAnswer

LEARNER = LearnerId("l1")
COURSE = CourseId("course-1")
GOAL = GoalId("goal-1")
CLOSURE = KnowledgePointId("k-closure")
SCOPE = KnowledgePointId("k-scope")


def _rubric() -> Rubric:
    """构造一份评分标准。

    Returns:
        评分标准 ✓。
    """
    return Rubric(
        id=derive_rubric_id(COURSE, "ex-closure"),
        course_id=COURSE,
        exercise_id="ex-closure",
        structure="holistic",
        level="output",
        criteria=(
            RubricCriterion(
                id="c1",
                name="定义",
                description="定义说清没有。",
                weight=1.0,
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
            ),
        ),
    )


def _progress() -> LearningProgress:
    """构造一份进度——**学会了作用域，没学会闭包** ✓✓。

    Returns:
        进度 ✓。
    """
    progress = LearningProgress(learner_id=LEARNER, course_id=COURSE)
    progress = progress.start(SCOPE, at=0.0, reason="开始学")
    return progress.complete(SCOPE, at=DAY, reason="学会了")


DAY = 86400.0


def _estimate(point_id: KnowledgePointId, mastery: float, certainty: float) -> EstimatedMastery:
    """构造一个掌握度估计。

    Args:
        point_id: 知识点。
        mastery: 掌握度。
        certainty: 置信度。

    Returns:
        估计 ✓。
    """
    return EstimatedMastery(
        point_id=point_id,
        mastery=mastery,
        evidence_count=2,
        evidence_weight=1.4,
        updated_at=5 * DAY,
        certainty=certainty,
        evidence_ids=(f"ev-{point_id}-1", f"ev-{point_id}-2"),
    )


def main() -> None:
    """跑一遍学习复盘的演示。"""
    submission = Submission(
        id="sub-1",
        learner_id=LEARNER,
        exercise_id="ex-closure",
        attempt=1,
        answer=SubmittedAnswer(kind="text", text="闭包？"),
        status="submitted",
        submitted_at=5 * DAY,
    )
    evaluation = evaluate_rubric(_rubric(), submission)
    failures = failures_from_evaluation(evaluation, _rubric())
    gaps = (
        PrerequisiteGap(
            point_id=SCOPE,
            blocks=(CLOSURE,),
            impact=2,
            mastery=0.2,
            certainty=0.8,
            reason="前置不足：k-scope 学过但没通过验证；卡住 k-closure",
        ),
    )

    reflection = reflect(
        goal_id=GOAL,
        learner_id=LEARNER,
        course_id=COURSE,
        progress=_progress(),
        estimates=(_estimate(CLOSURE, 0.33, 0.62),),
        failures=failures,
        gaps=gaps,
        at=10 * DAY,
    )

    print("=== 1. 三段结构 ===\n")
    print(f"  结论：{reflection.verdict}")
    print(f"  判断依据：{reflection.assessment}")
    print(f"  证据：{'、'.join(reflection.evidence)}")
    print()
    print("（**照搬 Agent 的反思** ✓✓（ADR-0013 ✓✓）——**结论 / 判断依据 / 证据** ✓✓）")
    print("（**标识由内容推导** ✓✓——**同样的事实算出同样的复盘** ✓✓）\n")

    print("=== 2. 失败原因 ===\n")
    for failure in reflection.failures:
        print(f"  · {failure.label()}：{failure.detail}")
        print(f"      落在 {failure.point_id}")
    print()
    print("（**从评估记录里抽** ✓✓——**不是猜的** ✓✓）")
    print("（**映射不上就说映射不上** ✓✓——**猜一个知识点比空着更糟** ✓✓）\n")

    print("=== 3. 下一步 ===\n")
    for step in reflection.next_steps:
        print(f"  · {step.point_id}——{step.reason}")
    print()
    print("（**建议必须带理由** ✓✓——**「为什么先做它」要能回答** ✓✓）\n")

    print("=== 4. 它不宣称「效果」 ===\n")
    print(reflection.render())
    print()
    print("（**没有对照就没有效果结论** ✓✓——**能说「学会了哪些」，不能说「因为计划所以学会了」**")
    print("  ✓✓）")


if __name__ == "__main__":
    main()
