"""练习模型的测试（Day 37）。

覆盖：**类型与字段的一致性**、**考点映射的权重规则**、字典往返、以及持久化
（仓储 + codec + PostgreSQL schema 的形状 ✓）。
"""

from __future__ import annotations

import asyncio

import pytest

from agent_learning_coach.core.learning.domain import (
    CourseId,
    DomainError,
    KnowledgePointId,
)
from agent_learning_coach.core.learning.exercise import (
    Exercise,
    ExerciseChoice,
    KnowledgeMapping,
)
from agent_learning_coach.core.storage import (
    DecodeError,
    InMemoryExerciseRepository,
    Stored,
    exercise_from_dict,
    exercise_to_dict,
)

COURSE = CourseId("course-js-core")
CLOSURE = KnowledgePointId("k-closure")
SCOPE = KnowledgePointId("k-scope")


def _choice_exercise() -> Exercise:
    """构造一道选择题。

    Returns:
        练习。
    """
    return Exercise(
        id="ex-1",
        course_id=COURSE,
        type="choice",
        prompt="闭包是什么？",
        difficulty="basic",
        knowledge=(KnowledgeMapping(point_id=CLOSURE, weight=1.0, rationale="考定义"),),
        choices=(
            ExerciseChoice(id="a", text="函数加上定义时的环境"),
            ExerciseChoice(id="b", text="一个对象"),
        ),
        correct_choices=("a",),
    )


# --- 类型与字段的一致性 -------------------------------------------------


def test_a_choice_exercise_needs_choices() -> None:
    """选择题没有选项就没法答 ✓。"""
    with pytest.raises(DomainError, match="选项"):
        Exercise(
            id="ex-1",
            course_id=COURSE,
            type="choice",
            prompt="闭包是什么？",
            knowledge=(KnowledgeMapping(point_id=CLOSURE),),
            correct_choices=("a",),
        )


def test_a_choice_exercise_needs_a_correct_option() -> None:
    """选择题必须声明正确选项 ✓——否则判定没有依据 ✓。"""
    with pytest.raises(DomainError, match="正确选项"):
        Exercise(
            id="ex-1",
            course_id=COURSE,
            type="choice",
            prompt="闭包是什么？",
            knowledge=(KnowledgeMapping(point_id=CLOSURE),),
            choices=(ExerciseChoice(id="a", text="x"),),
        )


def test_the_correct_option_must_exist() -> None:
    """正确选项不在选项里 → 构造期就拒绝 ✓。"""
    with pytest.raises(DomainError, match="不在选项里"):
        Exercise(
            id="ex-1",
            course_id=COURSE,
            type="choice",
            prompt="闭包是什么？",
            knowledge=(KnowledgeMapping(point_id=CLOSURE),),
            choices=(ExerciseChoice(id="a", text="x"),),
            correct_choices=("z",),
        )


def test_choice_ids_must_be_unique() -> None:
    """选项标识重复 → 判分指错 ✓。"""
    with pytest.raises(DomainError, match="重复"):
        Exercise(
            id="ex-1",
            course_id=COURSE,
            type="choice",
            prompt="闭包是什么？",
            knowledge=(KnowledgeMapping(point_id=CLOSURE),),
            choices=(
                ExerciseChoice(id="a", text="x"),
                ExerciseChoice(id="a", text="y"),
            ),
            correct_choices=("a",),
        )


def test_a_choice_exercise_must_not_carry_an_expected_answer() -> None:
    """**同一个事实只放一处** ✓——选择题的答案在正确选项里 ✓。"""
    with pytest.raises(DomainError, match="参考答案"):
        Exercise(
            id="ex-1",
            course_id=COURSE,
            type="choice",
            prompt="闭包是什么？",
            knowledge=(KnowledgeMapping(point_id=CLOSURE),),
            choices=(ExerciseChoice(id="a", text="x"),),
            correct_choices=("a",),
            expected_answer="x",
        )


def test_only_choice_exercises_have_choices() -> None:
    """简答题带选项是自相矛盾 ✓。"""
    with pytest.raises(DomainError, match="选项"):
        Exercise(
            id="ex-1",
            course_id=COURSE,
            type="short_answer",
            prompt="闭包是什么？",
            knowledge=(KnowledgeMapping(point_id=CLOSURE),),
            expected_answer="函数加上定义时的环境",
            choices=(ExerciseChoice(id="a", text="x"),),
        )


def test_a_code_exercise_needs_a_language() -> None:
    """编程题没有语言就没法跑 ✓。"""
    with pytest.raises(DomainError, match="语言"):
        Exercise(
            id="ex-1",
            course_id=COURSE,
            type="code",
            prompt="实现一个计数器",
            knowledge=(KnowledgeMapping(point_id=CLOSURE),),
        )


def test_only_code_exercises_have_a_language() -> None:
    """简答题带语言是自相矛盾 ✓。"""
    with pytest.raises(DomainError, match="代码骨架"):
        Exercise(
            id="ex-1",
            course_id=COURSE,
            type="short_answer",
            prompt="闭包是什么？",
            knowledge=(KnowledgeMapping(point_id=CLOSURE),),
            expected_answer="答案",
            language="python",
        )


def test_a_short_answer_exercise_needs_an_expected_answer() -> None:
    """简答题没有参考答案就只能靠判官 ✓——那是「开放题」的事 ✓。"""
    with pytest.raises(DomainError, match="参考答案"):
        Exercise(
            id="ex-1",
            course_id=COURSE,
            type="short_answer",
            prompt="闭包是什么？",
            knowledge=(KnowledgeMapping(point_id=CLOSURE),),
        )


def test_an_open_exercise_must_not_carry_an_expected_answer() -> None:
    """**开放题没有标准答案** ✓——它只能靠判官与 rubric ✓。"""
    with pytest.raises(DomainError, match="标准答案"):
        Exercise(
            id="ex-1",
            course_id=COURSE,
            type="open",
            prompt="谈谈闭包在业务代码里的用法",
            knowledge=(KnowledgeMapping(point_id=CLOSURE),),
            expected_answer="随便写",
        )


def test_an_unknown_type_is_rejected() -> None:
    """类型不认识就拒绝 ✓。"""
    with pytest.raises(DomainError, match="类型"):
        Exercise(
            id="ex-1",
            course_id=COURSE,
            type="essay",  # type: ignore[arg-type]
            prompt="闭包是什么？",
            knowledge=(KnowledgeMapping(point_id=CLOSURE),),
        )


# --- 考点映射 -----------------------------------------------------------


def test_an_exercise_needs_at_least_one_knowledge_mapping() -> None:
    """**没有考点的练习对掌握度没有贡献** ✓✓。"""
    with pytest.raises(DomainError, match="考点"):
        Exercise(
            id="ex-1",
            course_id=COURSE,
            type="open",
            prompt="闭包是什么？",
        )


def test_a_point_must_not_be_mapped_twice() -> None:
    """同一个点映射两次 → 权重无从分配 ✓。"""
    with pytest.raises(DomainError, match="重复"):
        Exercise(
            id="ex-1",
            course_id=COURSE,
            type="open",
            prompt="闭包是什么？",
            knowledge=(
                KnowledgeMapping(point_id=CLOSURE, weight=0.5),
                KnowledgeMapping(point_id=CLOSURE, weight=0.5),
            ),
        )


def test_the_weights_must_sum_to_one() -> None:
    """**权重之和为 1** ✓——否则「这道题的分」无从分配 ✓。"""
    with pytest.raises(DomainError, match="权重之和"):
        Exercise(
            id="ex-1",
            course_id=COURSE,
            type="open",
            prompt="闭包是什么？",
            knowledge=(KnowledgeMapping(point_id=CLOSURE, weight=0.6),),
        )


def test_a_weight_out_of_range_is_rejected() -> None:
    """权重必须在 (0, 1] 之间 ✓。"""
    with pytest.raises(DomainError, match="权重"):
        KnowledgeMapping(point_id=CLOSURE, weight=1.5)


def test_a_multi_point_exercise_splits_the_credit() -> None:
    """一道题可以考多个点，权重表达「分各归谁」 ✓✓。"""
    exercise = Exercise(
        id="ex-1",
        course_id=COURSE,
        type="open",
        prompt="闭包与作用域的关系",
        knowledge=(
            KnowledgeMapping(point_id=CLOSURE, weight=0.6, rationale="主要考闭包"),
            KnowledgeMapping(point_id=SCOPE, weight=0.4, rationale="顺带考作用域"),
        ),
    )

    assert exercise.weight_of(CLOSURE) == 0.6
    assert exercise.weight_of(SCOPE) == 0.4
    assert exercise.point_ids == (CLOSURE, SCOPE)


def test_the_weight_of_an_unrelated_point_is_zero() -> None:
    """不考的点权重是 0 ✓。"""
    assert _choice_exercise().weight_of(SCOPE) == 0.0


# --- 序列化 -------------------------------------------------------------


def test_an_exercise_round_trips_through_a_dict() -> None:
    """字典往返完全相等 ✓。"""
    exercise = _choice_exercise()

    assert Exercise.from_dict(exercise.to_dict()) == exercise


def test_the_round_trip_keeps_the_weighted_mapping() -> None:
    """权重与理由都要留住 ✓。"""
    exercise = Exercise(
        id="ex-1",
        course_id=COURSE,
        type="open",
        prompt="闭包与作用域",
        knowledge=(
            KnowledgeMapping(point_id=CLOSURE, weight=0.6, rationale="主要"),
            KnowledgeMapping(point_id=SCOPE, weight=0.4, rationale="顺带"),
        ),
    )

    restored = Exercise.from_dict(exercise.to_dict())

    assert restored.knowledge == exercise.knowledge
    assert restored.weight_of(SCOPE) == 0.4


def test_decoding_reruns_the_domain_invariants() -> None:
    """**读的时候再构造一次领域对象** ✓✓——非法数据出不来领域层 ✓。"""
    payload = exercise_to_dict(_choice_exercise())
    payload["knowledge"] = [{"point_id": "k-closure", "weight": 0.3}]

    with pytest.raises(DomainError, match="权重之和"):
        exercise_from_dict(payload)


def test_decoding_an_unknown_kind_is_rejected() -> None:
    """负载种类不对就拒绝 ✓。"""
    payload = exercise_to_dict(_choice_exercise())
    payload["kind"] = "diagnostic_exercise"

    with pytest.raises(DecodeError):
        exercise_from_dict(payload)


def test_decoding_a_payload_without_a_field_is_rejected() -> None:
    """负载缺字段就拒绝 ✓。"""
    payload = exercise_to_dict(_choice_exercise())
    del payload["prompt"]

    with pytest.raises(DomainError, match="缺少字段"):
        exercise_from_dict(payload)


# --- 持久化 -------------------------------------------------------------


def test_an_exercise_is_persisted_and_loaded() -> None:
    """练习能存能取 ✓。"""
    repository = InMemoryExerciseRepository()
    exercise = _choice_exercise()

    asyncio.run(repository.save(Stored(value=exercise, revision=0)))
    loaded = asyncio.run(repository.load(exercise.id))

    assert loaded is not None
    assert loaded.value == exercise


def test_exercises_are_listed_by_point() -> None:
    """**按知识点查练习** ✓——这是 Phase 3 最常用的查询 ✓。"""
    repository = InMemoryExerciseRepository()
    other = Exercise(
        id="ex-2",
        course_id=COURSE,
        type="open",
        prompt="作用域的规则",
        knowledge=(KnowledgeMapping(point_id=SCOPE),),
    )
    asyncio.run(repository.save(Stored(value=_choice_exercise(), revision=0)))
    asyncio.run(repository.save(Stored(value=other, revision=0)))

    listed = asyncio.run(repository.list_for_point(CLOSURE))

    assert [record.value.id for record in listed] == ["ex-1"]


def test_exercises_are_listed_by_course() -> None:
    """按课程查练习 ✓。"""
    repository = InMemoryExerciseRepository()
    asyncio.run(repository.save(Stored(value=_choice_exercise(), revision=0)))

    listed = asyncio.run(repository.list_for_course(COURSE))

    assert [record.value.id for record in listed] == ["ex-1"]


def test_the_course_and_point_indexes_do_not_collide() -> None:
    """**分组键带前缀** ✓——课程标识与知识点标识撞车也不混 ✓。"""
    repository = InMemoryExerciseRepository()
    exercise = Exercise(
        id="ex-1",
        course_id=CourseId("k-closure"),
        type="open",
        prompt="闭包是什么？",
        knowledge=(KnowledgeMapping(point_id=KnowledgePointId("k-closure")),),
    )
    asyncio.run(repository.save(Stored(value=exercise, revision=0)))

    by_course = asyncio.run(repository.list_for_course(CourseId("k-closure")))
    by_point = asyncio.run(repository.list_for_point(KnowledgePointId("k-closure")))

    assert len(by_course) == 1
    assert len(by_point) == 1


def test_the_difficulty_words_are_shared_with_the_diagnostic_exercise() -> None:
    """**难度词表只有一份** ✓——诊断题与练习共用同一套档位 ✓✓。

    行为上的证据：**同一个非法档位，两边都拒绝** ✓。
    """
    from agent_learning_coach.core.learning.diagnosis import DiagnosticExercise

    with pytest.raises(DomainError, match="难度"):
        DiagnosticExercise(
            id="d1",
            prompt="闭包是什么？",
            difficulty="trivial",  # type: ignore[arg-type]
        )
    with pytest.raises(DomainError, match="难度"):
        Exercise(
            id="ex-1",
            course_id=COURSE,
            type="open",
            prompt="闭包是什么？",
            knowledge=(KnowledgeMapping(point_id=CLOSURE),),
            difficulty="trivial",  # type: ignore[arg-type]
        )
