"""练习生成的测试（Day 38）。

覆盖：**结构层与领域层两道闸**、**质量闸**（题面泄露答案 / 选项重复 / 难度不符）、
**带反馈重试**、**重试边界**（调用失败不上抛重试 ✓），以及 **id 的可复现性** ✓。
"""

from __future__ import annotations

import asyncio
import json
from typing import Any

import pytest

from agent_learning_coach.core.learning.domain import CourseId, KnowledgePointId
from agent_learning_coach.core.learning.exercise import derive_exercise_id
from agent_learning_coach.core.learning.exercise_generation import (
    ExercisePointBrief,
    PracticeExerciseGenerationError,
    PracticeExerciseGenerator,
    PracticeExerciseRequest,
)
from agent_learning_coach.core.llm.errors import LLMError
from agent_learning_coach.core.llm.mock import MockLLMClient
from agent_learning_coach.core.llm.models import LLMResponse
from agent_learning_coach.core.llm.types import Message

COURSE = CourseId("course-js-core")
CLOSURE = KnowledgePointId("k-closure")

GOOD_CHOICE: dict[str, Any] = {
    "prompt": "下面哪个说法准确地描述了闭包？",
    "difficulty": "basic",
    "choices": [
        {"id": "a", "text": "函数加上它定义时所处的环境"},
        {"id": "b", "text": "一个只能访问全局变量的函数"},
    ],
    "correct_choices": ["a"],
    "expected_answer": "",
    "language": "",
    "starter_code": "",
    "rationales": ["要求辨认闭包的定义，暴露是否理解「函数 + 创建时的环境」。"],
}


def _request(**kwargs: object) -> PracticeExerciseRequest:
    """构造出题请求。

    Args:
        kwargs: 覆盖字段。

    Returns:
        请求。
    """
    defaults: dict[str, object] = {
        "course_id": COURSE,
        "exercise_type": "choice",
        "points": (
            ExercisePointBrief(
                point_id=CLOSURE,
                title="闭包",
                summary="函数加上它定义时所处的环境",
            ),
        ),
        "difficulty": "basic",
    }
    defaults.update(kwargs)
    return PracticeExerciseRequest(**defaults)  # type: ignore[arg-type]


def _client(*outputs: dict[str, Any]) -> MockLLMClient:
    """构造一个依次返回这些输出的客户端。

    Args:
        outputs: 模型输出。

    Returns:
        客户端。
    """
    queue = list(outputs)
    seen: list[int] = []

    def handler(_request: object) -> LLMResponse:
        """按顺序返回输出。

        Args:
            _request: 模型请求。

        Returns:
            响应。
        """
        index = len(seen)
        seen.append(index)
        payload = queue[min(index, len(queue) - 1)]
        return LLMResponse(
            model="mock",
            contents=[Message(role="assistant", content=json.dumps(payload))],
        )

    return MockLLMClient(handler=handler)


# --- 正常路径 -----------------------------------------------------------


def test_a_generated_exercise_carries_the_requested_mapping() -> None:
    """**考点与权重由请求给，模型只写理由** ✓✓。"""
    generator = PracticeExerciseGenerator(client=_client(GOOD_CHOICE))

    exercise = asyncio.run(generator.generate(_request()))

    assert exercise.type == "choice"
    assert exercise.difficulty == "basic"
    assert exercise.course_id == COURSE
    assert exercise.point_ids == (CLOSURE,)
    assert exercise.knowledge[0].weight == 1.0
    assert "闭包" in exercise.knowledge[0].rationale


def test_the_options_keep_their_ids() -> None:
    """选项标识原样保留 ✓——判分要引用「第几个选项」 ✓。"""
    generator = PracticeExerciseGenerator(client=_client(GOOD_CHOICE))

    exercise = asyncio.run(generator.generate(_request()))

    assert [choice.id for choice in exercise.choices] == ["a", "b"]
    assert exercise.correct_choices == ("a",)


def test_a_code_exercise_takes_the_language_from_the_request() -> None:
    """**语言由调用方给** ✓——它是课程侧的事实 ✓。"""
    output = {
        "prompt": "实现一个计数器，每次调用返回加一后的值。",
        "difficulty": "basic",
        "choices": [],
        "correct_choices": [],
        "expected_answer": "",
        "language": "",
        "starter_code": "function makeCounter() {}",
        "rationales": ["要求写出闭包计数器，暴露是否理解状态被闭包持有。"],
    }
    generator = PracticeExerciseGenerator(client=_client(output))

    exercise = asyncio.run(
        generator.generate(
            _request(exercise_type="code", language="javascript"),
        ),
    )

    assert exercise.type == "code"
    assert exercise.language == "javascript"


# --- 质量闸 -------------------------------------------------------------


def test_a_mismatched_difficulty_is_rejected() -> None:
    """**难度必须与请求一致** ✓✓。"""
    output = dict(GOOD_CHOICE, difficulty="advanced")
    generator = PracticeExerciseGenerator(client=_client(output))

    with pytest.raises(PracticeExerciseGenerationError, match="难度"):
        asyncio.run(generator.generate(_request()))


def test_a_leaked_answer_is_rejected() -> None:
    """**题面里写出正确选项，这道题就废了** ✓✓。"""
    output = dict(
        GOOD_CHOICE,
        prompt="下面哪个说法准确地描述了闭包？注意：函数加上它定义时所处的环境",
    )
    generator = PracticeExerciseGenerator(client=_client(output))

    with pytest.raises(PracticeExerciseGenerationError, match="泄露"):
        asyncio.run(generator.generate(_request()))


def test_duplicated_options_are_rejected() -> None:
    """**两个选项一样，这道题没法判** ✓✓。"""
    output = dict(
        GOOD_CHOICE,
        choices=[
            {"id": "a", "text": "函数加上它定义时所处的环境"},
            {"id": "b", "text": "函数加上它定义时所处的环境"},
        ],
    )
    generator = PracticeExerciseGenerator(client=_client(output))

    with pytest.raises(PracticeExerciseGenerationError, match="重复"):
        asyncio.run(generator.generate(_request()))


def test_a_missing_rationale_is_rejected() -> None:
    """**理由的条数要与考点对得上** ✓✓。"""
    output = dict(GOOD_CHOICE, rationales=[])
    generator = PracticeExerciseGenerator(client=_client(output))

    with pytest.raises(PracticeExerciseGenerationError, match="出题理由"):
        asyncio.run(generator.generate(_request()))


def test_a_type_mismatch_is_rejected_by_the_domain() -> None:
    """**选择题却没给正确选项** → 领域层拒绝 ✓✓。"""
    output = dict(GOOD_CHOICE, correct_choices=[])
    generator = PracticeExerciseGenerator(client=_client(output))

    with pytest.raises(PracticeExerciseGenerationError):
        asyncio.run(generator.generate(_request()))


# --- 重试边界 -----------------------------------------------------------


def test_a_failed_attempt_is_retried_with_feedback() -> None:
    """**失败要带反馈重试** ✓✓——模型能看见自己错在哪才有意义 ✓。"""
    bad = dict(GOOD_CHOICE, difficulty="advanced")
    client = _client(bad, GOOD_CHOICE)
    generator = PracticeExerciseGenerator(client=client, max_attempts=2)

    exercise = asyncio.run(generator.generate(_request()))

    assert exercise.difficulty == "basic"
    assert len(client.requests) == 2
    assert "上一次生成的练习不合格" in client.requests[1].instructions[-1]


def test_exhausting_the_attempts_fails() -> None:
    """**重试耗尽即失败，不合格题目不外流** ✓✓（ADR-0021 ✓）。"""
    bad = dict(GOOD_CHOICE, difficulty="advanced")
    generator = PracticeExerciseGenerator(client=_client(bad), max_attempts=2)

    with pytest.raises(PracticeExerciseGenerationError) as info:
        asyncio.run(generator.generate(_request()))

    assert info.value.attempts == 2
    assert "难度" in info.value.message


def test_a_call_failure_is_not_retried() -> None:
    """**调用失败不是「题目不合格」** ✓✓——重试不会让超时变好 ✓。"""
    client = MockLLMClient(handler=_raise_error)
    generator = PracticeExerciseGenerator(client=client, max_attempts=3)

    with pytest.raises(PracticeExerciseGenerationError, match="调用模型失败"):
        asyncio.run(generator.generate(_request()))

    assert len(client.requests) == 1


def test_max_attempts_must_be_at_least_one() -> None:
    """重试次数下限 ✓。"""
    with pytest.raises(ValueError, match="max_attempts"):
        PracticeExerciseGenerator(client=_client(GOOD_CHOICE), max_attempts=0)


# --- 标识 ---------------------------------------------------------------


def test_the_id_is_derived_from_the_content() -> None:
    """**同样的内容永远是同一道题** ✓✓。"""
    generator = PracticeExerciseGenerator(client=_client(GOOD_CHOICE))

    first = asyncio.run(generator.generate(_request()))
    second = asyncio.run(generator.generate(_request()))

    assert first.id == second.id


def test_different_content_gives_a_different_id() -> None:
    """内容不同就是另一道题 ✓。"""
    other = dict(GOOD_CHOICE, prompt="下面哪个说法准确地描述了作用域？")

    first = asyncio.run(PracticeExerciseGenerator(client=_client(GOOD_CHOICE)).generate(_request()))
    second = asyncio.run(PracticeExerciseGenerator(client=_client(other)).generate(_request()))

    assert first.id != second.id


def test_the_derived_id_is_stable_across_calls() -> None:
    """**同一份内容推导出的 id 永远一样** ✓✓（哈希不用进程随机的 ``hash()`` ✓）。"""
    first = derive_exercise_id(
        course_id=COURSE,
        exercise_type="choice",
        prompt="题面",
        choices=(),
    )
    second = derive_exercise_id(
        course_id=COURSE,
        exercise_type="choice",
        prompt="题面",
        choices=(),
    )

    assert first == second
    assert first.startswith("ex-")


def test_the_derived_id_is_scoped_by_course() -> None:
    """**内容相同不等于同一道题** ✓✓——两门课可以有字面相同的一道题 ✓✓。

    标识混了会怎样：一道课会拿到**另一道课的题** ✓✗（课程归属是实体的身份
    的一部分 ✓✓，ADR-0039 ✓）。
    """
    first = derive_exercise_id(
        course_id=CourseId("course-a"),
        exercise_type="choice",
        prompt="题面",
        choices=(),
    )
    second = derive_exercise_id(
        course_id=CourseId("course-b"),
        exercise_type="choice",
        prompt="题面",
        choices=(),
    )

    assert first != second


def test_two_courses_keep_their_own_exercise() -> None:
    """**两门课生成同一道题，各拿各的** ✓✓（不是一门课抢走另一门的 ✓✗）。"""
    generator = PracticeExerciseGenerator(client=_client(GOOD_CHOICE))

    first = asyncio.run(generator.generate(_request()))
    second = asyncio.run(generator.generate(_request(course_id=CourseId("course-b"))))

    assert first.id != second.id
    assert first.course_id == COURSE
    assert second.course_id == CourseId("course-b")


def _raise_error(_request: object) -> LLMResponse:
    """总是失败的处理器。

    Args:
        _request: 模型请求。

    Raises:
        LLMError: 总是抛。
    """
    raise LLMError("服务不可用")
