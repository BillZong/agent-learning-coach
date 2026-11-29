"""Rubric 设计：把「按什么标准判」写成可执行的东西。

四段演示：

1. **一份评分标准长什么样**——维度、权重、档位、以及**每个维度指向哪个知识点**
   ✓✓；
2. **按标准打分**——定档、总分、反馈 ✓✓（**完全确定性** ✓✓）；
3. **错误分类**——缺了什么、多了什么 ✓✓；
4. **判不了也是答案**——开放题没有标准时的 `undecided` ✓✓。
"""

from __future__ import annotations

from agent_learning_coach.core.learning.domain import CourseId, KnowledgePointId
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

COURSE = CourseId("course-js-core")
POINT = KnowledgePointId("k-closure")


def _levels(*specs: tuple[str, float, str, tuple[str, ...]]) -> tuple[PerformanceLevel, ...]:
    """构造档位序列。

    Args:
        specs: (标识, 分数, 描述, 要求标记) 的序列。

    Returns:
        档位元组 ✓。
    """
    return tuple(
        PerformanceLevel(
            id=level_id,
            score=score,
            descriptor=descriptor,
            required=required,
        )
        for level_id, score, descriptor, required in specs
    )


def _rubric() -> Rubric:
    """构造一份分析型评分标准。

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
            RubricCriterion(
                id="c1",
                name="定义说清",
                description="有没有说清闭包是什么。",
                weight=0.4,
                levels=_levels(
                    ("none", 0.0, "提到了闭包，但没说清它是什么", ("闭包",)),
                    ("basic", 0.5, "说清了闭包是什么，但没说清作用域", ("闭包", "定义")),
                    ("full", 1.0, "说清了闭包是函数加上创建时的作用域", ("闭包", "定义", "作用域")),
                ),
                point_ids=(POINT,),
            ),
            RubricCriterion(
                id="c2",
                name="给了例子",
                description="有没有用一个具体例子说明。",
                weight=0.3,
                levels=_levels(
                    ("none", 0.0, "提到了例子，但没说到点子上", ("例子",)),
                    ("basic", 0.5, "用计数器举例，但没说清作用域", ("例子", "计数器")),
                    ("full", 1.0, "用计数器这个典型例子说明", ("例子", "计数器", "作用域")),
                ),
                point_ids=(POINT,),
            ),
            RubricCriterion(
                id="c3",
                name="表述准确",
                description="说得清楚，不含糊。",
                weight=0.3,
                levels=_levels(
                    ("none", 0.0, "解释了一句，但没说清", ("解释",)),
                    ("basic", 0.5, "解释得准确，但不够清晰", ("解释", "准确")),
                    ("full", 1.0, "解释准确而且清晰", ("解释", "准确", "清晰")),
                ),
                point_ids=(POINT,),
            ),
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
        learner_id="l1",  # type: ignore[arg-type]
        exercise_id="ex-closure",
        attempt=1,
        answer=SubmittedAnswer(kind="text", text=text),
        status="submitted",
        submitted_at=1_700_000_000.0,
    )


def _open_exercise() -> Exercise:
    """构造一道开放题。

    Returns:
        题目 ✓。
    """
    return Exercise(
        id="ex-closure",
        course_id=COURSE,
        type="open",
        prompt="用自己的话说说什么是闭包？",
        difficulty="basic",
        knowledge=(KnowledgeMapping(point_id=POINT, weight=1.0, rationale="考闭包的定义。"),),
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
        knowledge=(KnowledgeMapping(point_id=POINT, weight=1.0, rationale="考闭包的定义。"),),
        choices=(
            ExerciseChoice(id="a", text="函数加上它定义时所处的环境"),
            ExerciseChoice(id="b", text="只能访问全局变量的函数"),
        ),
        correct_choices=("a",),
    )


def main() -> None:
    """跑一遍 rubric 设计的演示。"""
    rubric = _rubric()

    print("=== 1. 一份评分标准长什么样 ===\n")
    print(f"标识：{rubric.id}｜结构：{rubric.structure}｜层级：{rubric.level}")
    for criterion in rubric.criteria:
        print(f"\n维度「{criterion.name}」（权重 {criterion.weight}）")
        print(f"  看什么：{criterion.description}")
        print(f"  指向知识点：{[str(point_id) for point_id in criterion.point_ids]}")
        for level in criterion.levels:
            markers = "、".join(level.required)
            print(f"  · {level.id}（{level.score} 分）：{level.descriptor}｜要求：{markers}")
    print()
    print(
        "（**权重之和为 1** ✓✓——**没有聚合规则，两个评分者即使每维度都一样，总分也可能不同** ✓✓✓）"
    )
    print("（**每个维度都指向知识点** ✓✓——**构造性对齐** ✓✓；没有知识点的维度对掌握度没有贡献 ✓✓）")
    print("（**档位之间要有质的差别** ✓✓——「清楚指出 / 指出」这种只差副词程度的写法不算分档 ✓✓）\n")

    print("=== 2. 按标准打分 ===\n")
    evaluation = evaluate_rubric(
        rubric,
        _submission("闭包是函数加上定义时的作用域，举个计数器的例子，解释得准确清晰。"),
    )
    print(f"总分：{evaluation.total_score:.2f}")
    for item in evaluation.criteria:
        print(f"  · {item.criterion_id} → {item.level_id}（{item.score} 分，权重 {item.weight}）")
    print()
    print("反馈：")
    for line in evaluation.feedback:
        print(f"  · {line}")
    print()
    print("（**完全确定性** ✓✓——同一份作答评两次结果一样 ✓✓✓）")
    print("（**反馈用 rubric 自己的话** ✓✓——学习者能对上号 ✓✓）\n")

    print("=== 3. 错误分类 ===\n")
    weak = evaluate_rubric(rubric, _submission("闭包就是闭包。"))
    print(f"总分：{weak.total_score:.2f}")
    for item in weak.criteria:
        error = item.error
        if error is None:
            continue
        print(f"  · {item.criterion_id}｜{error.kind}｜{error.detail}")
    print()
    print(
        "（**missing** = 该有的没有 ✓✓；**incorrect** = 有了不该有的 ✓✓；"
        "**incomplete** = 部分达到 ✓✓）"
    )
    print("（**能照着改** ✓✓——「缺了『作用域』这个要点」比「不够好」有用得多 ✓✓✓）\n")

    print("=== 4. 判不了也是答案 ===\n")
    undecided = judge_answer(_open_exercise(), _submission("闭包就是闭包。"))
    print(f"开放题没有标准 → {undecided.verdict}（分数：{undecided.score}）")
    print(f"说明：{undecided.detail}")
    correct = judge_answer(
        _choice_exercise(),
        Submission(
            id="sub-2",
            learner_id="l1",  # type: ignore[arg-type]
            exercise_id="ex-choice",
            attempt=1,
            answer=SubmittedAnswer(kind="choices", choices=("a",)),
            status="submitted",
            submitted_at=1_700_000_000.0,
        ),
    )
    print(f"选择题选对 → {correct.verdict}（分数：{correct.score}）")
    print()
    print("（**「判不了」是一等状态** ✓✓——不是「算错」 ✓✓（ADR-0023 ✓✓）")
    print(
        "（**规则评分 vs 模型评分** ✓✓：规则**每次同一个结果** ✓✓；模型可能每次"
        "不同 ✗✗——所以先做规则 ✓✓）"
    )


if __name__ == "__main__":
    main()
