"""练习生成：模型出题 → 三道闸 → 落库。

五段演示：

1. **出一道合格的题**——考点与权重由请求给，模型只写理由 ✓；
2. **质量闸**——题面泄露答案 / 选项重复 / 难度不符，一律拒掉 ✓；
3. **带反馈重试**——模型能看见自己错在哪，重试才有意义 ✓；
4. **落库**——**同内容不重复入库**（重复生成是覆盖，不是追加 ✓）；
5. **按知识点取题**——Phase 3 最常用的查询 ✓。

模型用 Mock 客户端（不触网 ✓），因此这个示例在离线环境里跑出来的结果完全
一致 ✓。
"""

from __future__ import annotations

import asyncio
import json
from typing import Any

from agent_learning_coach.core.application.practice import PracticeService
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
from agent_learning_coach.core.storage import InMemoryExerciseRepository

COURSE = CourseId("course-js-core")
CLOSURE = KnowledgePointId("k-closure")

GOOD: dict[str, Any] = {
    "prompt": "下面哪个说法准确地描述了闭包？",
    "difficulty": "basic",
    "choices": [
        {"id": "a", "text": "函数加上它定义时所处的环境"},
        {"id": "b", "text": "只能访问全局变量的函数"},
    ],
    "correct_choices": ["a"],
    "expected_answer": "",
    "language": "",
    "starter_code": "",
    "rationales": ["要求辨认闭包的定义，暴露是否理解「函数 + 创建时的环境」。"],
}

LEAKED: dict[str, Any] = {
    **GOOD,
    "prompt": "下面哪个说法准确地描述了闭包？注意：函数加上它定义时所处的环境",
}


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


def _request() -> PracticeExerciseRequest:
    """构造出题请求。

    Returns:
        请求。
    """
    return PracticeExerciseRequest(
        course_id=COURSE,
        exercise_type="choice",
        points=(
            ExercisePointBrief(
                point_id=CLOSURE,
                title="闭包",
                summary="函数记住了创建时的作用域",
            ),
        ),
        difficulty="basic",
    )


async def main() -> None:
    """跑一遍练习生成演示。"""
    print("=== 1. 出一道合格的题 ===\n")
    generator = PracticeExerciseGenerator(client=_client(GOOD))
    exercise = await generator.generate(_request())
    print(f"标识：{exercise.id}")
    print(f"题面：{exercise.prompt}")
    print(f"类型：{exercise.type}｜难度：{exercise.difficulty}")
    print(f"考点：{[str(p) for p in exercise.point_ids]}")
    for mapping in exercise.knowledge:
        print(f"  {mapping.point_id}｜权重 {mapping.weight}｜{mapping.rationale}")
    print(f"选项：{[(c.id, c.text) for c in exercise.choices]}")
    print()
    print("（**考点与权重由请求给**——模型只写理由 ✓✓）")
    print("（**标识由内容推导**——同样的内容永远是同一道题 ✓✓）\n")

    print("=== 2. 质量闸 ===\n")
    bad_generator = PracticeExerciseGenerator(client=_client(LEAKED), max_attempts=1)
    try:
        await bad_generator.generate(_request())
    except PracticeExerciseGenerationError as error:
        print(f"题面泄露答案 → 拒绝：{error}")
    print()
    print("（**学习者读了题面就会做，这道题就废了** ✓✓）")
    print("（除了领域不变量，另有三道质量闸：泄露答案 / 选项重复 / 难度不符 ✓✓）\n")

    print("=== 3. 带反馈重试 ===\n")
    retry_client = _client({**GOOD, "difficulty": "advanced"}, GOOD)
    retry_generator = PracticeExerciseGenerator(client=retry_client, max_attempts=2)
    retried = await retry_generator.generate(_request())
    print(f"第一次难度不对 → 重试 → 拿到 {retried.difficulty}")
    print(f"模型调用次数：{len(retry_client.requests)}")
    print()
    print("（**模型能看见自己错在哪，重试才有意义** ✓✓）")
    print("（**调用失败（超时、限流）不上抛重试** ✓——重试不会让超时变好 ✓✓）\n")

    print("=== 4. 落库 ===\n")
    repository = InMemoryExerciseRepository()
    service = PracticeService(
        generator=PracticeExerciseGenerator(client=_client(GOOD), max_attempts=1),
        repository=repository,
    )
    first = await service.generate(_request())
    second = await service.generate(_request())
    print(f"第一次：新建={first.created}")
    print(f"第二次：新建={second.created}（同内容，命中已有记录 ✓）")
    print(f"库里一共 {len(await repository.list_for_point(CLOSURE))} 道题")
    print()
    print("（**重复生成是覆盖，不是追加** ✓✓——否则重跑一次生成就多一道题 ✓）\n")

    print("=== 5. 按知识点取题 ===\n")
    listed = await repository.list_for_point(CLOSURE)
    for record in listed:
        print(f"- {record.value.id}｜{record.value.prompt}")
    print()
    print("（Phase 3 最常用的查询：**这个知识点有哪些题可练** ✓✓）")


if __name__ == "__main__":
    asyncio.run(main())
