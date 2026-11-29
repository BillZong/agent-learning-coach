"""练习设计：四种类型、一道题多个考点、落库与取回。

五段演示：

1. **四种类型**——选择题 / 简答题 / 编程题 / 开放题；
2. **类型与字段的一致性**——选择题不能带参考答案，开放题不能有标准答案；
3. **考点映射与权重**——一道题 60% 考闭包、40% 考作用域；
4. **落库与取回**——仓储 + codec（**读的时候再构造一次领域对象** ✓）；
5. **按知识点查题**——Phase 3 最常用的查询。

**为什么类型是必填**：类型的差别不是外观差别，是「**谁来判**」的差别 ✓——
选择题能自动判、编程题能跑测试、开放题只能靠判官 + rubric ✓✓。
"""

from __future__ import annotations

import asyncio

from agent_learning_coach.core.learning.domain import CourseId, DomainError, KnowledgePointId
from agent_learning_coach.core.learning.exercise import (
    Exercise,
    ExerciseChoice,
    KnowledgeMapping,
)
from agent_learning_coach.core.storage import InMemoryExerciseRepository, Stored

COURSE = CourseId("course-js-core")
CLOSURE = KnowledgePointId("k-closure")
SCOPE = KnowledgePointId("k-scope")


def _choice() -> Exercise:
    """构造一道选择题。

    Returns:
        练习。
    """
    return Exercise(
        id="ex-choice",
        course_id=COURSE,
        type="choice",
        prompt="闭包是什么？",
        difficulty="basic",
        knowledge=(KnowledgeMapping(point_id=CLOSURE, weight=1.0, rationale="考定义"),),
        choices=(
            ExerciseChoice(id="a", text="函数加上它定义时所处的环境"),
            ExerciseChoice(id="b", text="一个普通的对象"),
        ),
        correct_choices=("a",),
    )


def _short_answer() -> Exercise:
    """构造一道简答题。

    Returns:
        练习。
    """
    return Exercise(
        id="ex-short",
        course_id=COURSE,
        type="short_answer",
        prompt="用自己的话说清楚闭包捕获的是什么。",
        difficulty="intermediate",
        knowledge=(
            KnowledgeMapping(point_id=CLOSURE, weight=0.6, rationale="主要考捕获"),
            KnowledgeMapping(point_id=SCOPE, weight=0.4, rationale="顺带考作用域"),
        ),
        expected_answer="闭包捕获的是变量与其绑定，而不是当时的值。",
    )


def _code() -> Exercise:
    """构造一道编程题。

    Returns:
        练习。
    """
    return Exercise(
        id="ex-code",
        course_id=COURSE,
        type="code",
        prompt="实现一个计数器：每调用一次返回值加一。",
        difficulty="advanced",
        knowledge=(KnowledgeMapping(point_id=CLOSURE, weight=1.0, rationale="考闭包的应用"),),
        language="javascript",
        starter_code="function makeCounter() {\n  // 在这里实现\n}\n",
    )


def _open() -> Exercise:
    """构造一道开放题。

    Returns:
        练习。
    """
    return Exercise(
        id="ex-open",
        course_id=COURSE,
        type="open",
        prompt="说说闭包在业务代码里能用在哪。",
        difficulty="intermediate",
        knowledge=(KnowledgeMapping(point_id=CLOSURE, weight=1.0, rationale="考迁移"),),
    )


async def main() -> None:
    """跑一遍练习设计演示。"""
    exercises = (_choice(), _short_answer(), _code(), _open())

    print("=== 1. 四种类型 ===\n")
    for exercise in exercises:
        print(f"- {exercise.id}｜类型 {exercise.type}｜难度 {exercise.difficulty}")
        print(f"  题面：{exercise.prompt}")
        points = "、".join(str(point_id) for point_id in exercise.point_ids)
        print(f"  考点：{points}（权重 {[m.weight for m in exercise.knowledge]}）")
        if exercise.choices:
            print(f"  选项：{[choice.text for choice in exercise.choices]}")
        if exercise.expected_answer:
            print(f"  参考答案：{exercise.expected_answer}")
        if exercise.language:
            print(f"  语言：{exercise.language}")
    print()
    print("（**类型的差别是「谁来判」的差别**：选择题自动判、编程题跑测试、开放题靠判官 + rubric）")
    print("（开放题**没有**参考答案——这是它与简答题的分界）\n")

    print("=== 2. 类型与字段的一致性 ===\n")
    try:
        Exercise(
            id="ex-bad",
            course_id=COURSE,
            type="open",
            prompt="开放题却有标准答案",
            knowledge=(KnowledgeMapping(point_id=CLOSURE),),
            expected_answer="标准答案",
        )
    except DomainError as error:
        print(f"开放题带标准答案 → 拒绝：{error}")
    print()
    print("（**同一个事实只放一处**——选择题的答案在正确选项里，开放题没有答案）")
    print("（矛盾在**构造期**就被拒绝，不等到落库）\n")

    print("=== 3. 考点映射与权重 ===\n")
    short = _short_answer()
    for mapping in short.knowledge:
        print(f"- {mapping.point_id}：权重 {mapping.weight}｜{mapping.rationale}")
    print(f"权重之和：{sum(m.weight for m in short.knowledge)}")
    print()
    print("（**一道题可以考多个知识点**，权重表达「这道题的分各归谁」）")
    print("（权重之和必须是 1——否则「分」无从分配）\n")

    print("=== 4. 落库与取回 ===\n")
    repository = InMemoryExerciseRepository()
    for exercise in exercises:
        await repository.save(Stored(value=exercise, revision=0))

    loaded = await repository.load("ex-short")
    assert loaded is not None
    print(f"取回 {loaded.value.id}：{loaded.value.prompt}")
    print(f"考点权重：{loaded.value.weight_of(SCOPE)}")
    print()
    print("（**读的时候再构造一次领域对象**——非法数据出不来领域层）\n")

    print("=== 5. 按知识点查题 ===\n")
    for point_id in (CLOSURE, SCOPE):
        listed = await repository.list_for_point(point_id)
        print(f"{point_id}：{len(listed)} 道题 → {[r.value.id for r in listed]}")
    print()
    print("（Phase 3 最常用的查询：**这个知识点有哪些题可练**）")


if __name__ == "__main__":
    asyncio.run(main())
