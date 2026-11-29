"""练习生成质量测试集的执行（Day 38）。

数据在 ``tests/data/practice_exercise_cases.json``：每条用例是一次**固定的模型
输出**，加上期望结果（通过 / 拒绝 + 拒绝理由里应出现的关键词）。

与诊断题的测试集（``tests/data/exercise_cases.json`` ✓）同构 ✓✓，但多了一层
**质量闸** ✓✓——题面泄露答案、选项重复、出题理由太短 ✓✓：这三类题目**格式
合法、业务也成立**，但**这道题废了** ✓✓。

用例写成数据而不是写死在代码里，是为了**改一条规则时能立刻看出影响了哪些
用例** ✓✓——加一条校验、删一条校验，都在这个文件里看得见 ✓。
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import pytest

from agent_learning_coach.core.learning.domain import CourseId, KnowledgePointId
from agent_learning_coach.core.learning.exercise_generation import (
    ExercisePointBrief,
    PracticeExerciseGenerationError,
    PracticeExerciseGenerator,
    PracticeExerciseRequest,
)
from agent_learning_coach.core.llm.mock import MockLLMClient
from agent_learning_coach.core.llm.models import LLMResponse
from agent_learning_coach.core.llm.types import Message

CASES_PATH = Path(__file__).parent / "data" / "practice_exercise_cases.json"

COURSE = CourseId("course-js-core")
CLOSURE = KnowledgePointId("k-closure")


def _load_cases() -> list[dict[str, Any]]:
    """读取测试集。

    Returns:
        用例列表。
    """
    payload = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    return list(payload["cases"])


def _client_for(output: object) -> MockLLMClient:
    """构造一个返回指定输出的 Mock 客户端。

    Args:
        output: 模型输出；字符串按原文返回，其余按 JSON 返回。

    Returns:
        Mock 客户端。
    """

    def handler(request):  # type: ignore[no-untyped-def]
        """返回固定输出。

        Args:
            request: 模型请求。

        Returns:
            响应。
        """
        text = output if isinstance(output, str) else json.dumps(output, ensure_ascii=False)
        return LLMResponse(
            model="mock-model",
            contents=[Message(role="assistant", content=text)],
        )

    return MockLLMClient(handler=handler)


def _request(case: dict[str, Any]) -> PracticeExerciseRequest:
    """按用例构造出题请求。

    Args:
        case: 一条用例。

    Returns:
        请求。
    """
    return PracticeExerciseRequest(
        course_id=COURSE,
        exercise_type=case.get("exercise_type", "choice"),
        points=(
            ExercisePointBrief(
                point_id=CLOSURE,
                title="闭包",
                summary="函数记住了创建时的作用域",
            ),
        ),
        difficulty="basic",
    )


@pytest.mark.parametrize("case", _load_cases(), ids=lambda case: case["name"])
def test_practice_exercise_case(case: dict[str, Any]) -> None:
    """测试集里的每条用例都按期望结果执行。

    Args:
        case: 一条用例。
    """
    client = _client_for(case["output"])
    generator = PracticeExerciseGenerator(client, max_attempts=1)

    if case["expect"] == "accepted":
        exercise = asyncio.run(generator.generate(_request(case)))
        assert exercise.course_id == COURSE
        assert exercise.difficulty == "basic"
        assert exercise.point_ids == (CLOSURE,)
        return

    with pytest.raises(PracticeExerciseGenerationError) as info:
        asyncio.run(generator.generate(_request(case)))
    assert case["reason_contains"] in str(info.value)


def test_dataset_covers_every_layer() -> None:
    """测试集必须同时覆盖结构层、领域层与质量闸——只测一层等于没测另一层。"""
    layers = {case["layer"] for case in _load_cases()}

    assert "structure" in layers
    assert "domain" in layers
    assert "quality" in layers
    assert "pass" in layers


def test_dataset_has_at_least_one_accepted_case() -> None:
    """**要有通过的用例** ✓——否则测试集只会证明「什么都被拒」 ✓✓。"""
    accepted = [case for case in _load_cases() if case["expect"] == "accepted"]

    assert len(accepted) >= 2
