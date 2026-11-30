"""置信度估计：**掌握到什么程度** 与 **有多可信** 是两句话。

五段演示：

1. **一次全对** —— 估计是 0.67，**确信度只有 0.18** ✓✓；
2. **证据越多** —— 估计收敛，**确信度上升** ✓✓；
3. **矛盾的证据** —— 掌握度停在中间，**置信度更低** ✓✓；
4. **难题的证据** —— 少信一些：估计更靠近先验，**置信度更低** ✓✓；
5. **没有证据** —— 两个数字都没有 ✓✓（「不知道」不是「确定不会」 ✓✓）。
"""

from __future__ import annotations

from agent_learning_coach.core.learning.domain import CourseId, KnowledgePointId, LearnerId
from agent_learning_coach.core.learning.evidence import AssessmentEvidence
from agent_learning_coach.core.learning.mastery import (
    difficulty_reliability,
    estimate_mastery,
)

LEARNER = LearnerId("l1")
COURSE = CourseId("course-js-core")
CLOSURE = KnowledgePointId("k-closure")


def _evidence(
    score: float,
    evidence_id: str,
    *,
    exercise_id: str = "ex-closure",
) -> AssessmentEvidence:
    """构造一条证据。

    Args:
        score: 分数。
        evidence_id: 标识。
        exercise_id: 题目标识。

    Returns:
        证据 ✓。
    """
    return AssessmentEvidence(
        id=evidence_id,
        learner_id=LEARNER,
        course_id=COURSE,
        point_id=CLOSURE,
        source="practice",
        score=score,
        weight=1.0,
        at=100.0,
        submission_id=f"sub-{evidence_id}",
        exercise_id=exercise_id,
    )


def _show(title: str, estimate: object) -> None:
    """打印一个估计。

    Args:
        title: 标题。
        estimate: 估计 ✓。
    """
    print(f"{title}")
    print(f"  掌握度 {estimate.mastery:.2f}｜置信度 {estimate.certainty:.2f}")  # type: ignore[attr-defined]


def main() -> None:
    """跑一遍置信度模型的演示。"""
    print("=== 1. 一次全对 ===\n")
    one = estimate_mastery((_evidence(1.0, "ev-1"),))
    _show("全对一次：", one)
    print()
    print("（**掌握度 0.67** ✓✓——那是**估计** ✓✓）")
    print("（**置信度 0.18** ✓✓——那是**我们有多确信** ✓✓）")
    print("（**同一个后验的两个数** ✓✓：均值是掌握度 ✓✓，散布是置信度 ✓✓）\n")

    print("=== 2. 证据越多 ===\n")
    many = estimate_mastery(
        tuple(_evidence(1.0, f"ev-{index}") for index in range(1, 6)),
    )
    _show("全对五次：", many)
    print()
    print("（**估计从 0.67 收敛到 0.86** ✓✓——后验被证据拉走 ✓✓）")
    print("（**置信度从 0.18 涨到 0.57** ✓✓——后验变窄 ✓✓）")
    print("（**「掌握度」与「置信度」不是一回事** ✓✓——一个说多少 ✓✓，一个说多确定 ✓✓）\n")

    print("=== 3. 矛盾的证据 ===\n")
    mixed = estimate_mastery(
        (
            _evidence(1.0, "ev-1"),
            _evidence(0.0, "ev-2"),
            _evidence(1.0, "ev-3"),
            _evidence(0.0, "ev-4"),
        ),
    )
    _show("四次里两次错：", mixed)
    print()
    print("（**矛盾不会让估计乱跳** ✓✓——它被摊平在后验里 ✓✓）")
    print("（**但置信度掉得比一致时多** ✓✓——**矛盾就是更不确定** ✓✓）\n")

    print("=== 4. 难题的证据 ===\n")
    easy = estimate_mastery((_evidence(1.0, "ev-1", exercise_id="ex-easy"),))
    hard = estimate_mastery(
        (_evidence(1.0, "ev-1", exercise_id="ex-hard"),),
        reliability_by_exercise={"ex-hard": difficulty_reliability("advanced")},
    )
    _show("简单题全对：", easy)
    _show("难题全对：", hard)
    print()
    print("（**难题的证据少信一些** ✓✓——估计更靠近先验 ✓✓，**置信度更低** ✓✓）")
    print("（**方向不变** ✓✓——答得好还是往上走 ✓✓，**只是走得更近** ✓✓）")
    print("（**这三个数字没有实证** ✓✓——**形状是「越难越不信」** ✓✓，**值等校准** ✓✓）\n")

    print("=== 5. 没有证据 ===\n")
    print("  掌握度 None｜置信度 None")
    print()
    print("（**没有证据就没有掌握度，也没有置信度** ✓✓）")
    print("（**「不知道」不是「确定不会」** ✓✓——给个 0.5 等于**假装知道** ✓✗）")


if __name__ == "__main__":
    main()
