"""练习用例服务的测试（Day 38）。

覆盖：**生成 → 落库**、**同内容不重复入库**（重复生成是覆盖，不是追加 ✓✓）、
按知识点取题，以及从知识结构取出题简述。
"""

from __future__ import annotations

import asyncio
import json
from typing import Any

from agent_learning_coach.core.application.practice import (
    GeneratedPractice,
    PracticeService,
    briefs_for,
)
from agent_learning_coach.core.learning.domain import (
    CourseId,
    KnowledgePoint,
    KnowledgePointId,
    KnowledgeStructure,
)
from agent_learning_coach.core.learning.exercise_generation import (
    ExercisePointBrief,
    PracticeExerciseGenerator,
    PracticeExerciseRequest,
)
from agent_learning_coach.core.llm.mock import MockLLMClient
from agent_learning_coach.core.llm.models import LLMResponse
from agent_learning_coach.core.llm.types import Message
from agent_learning_coach.core.storage import InMemoryExerciseRepository

COURSE = CourseId("course-js-core")
CLOSURE = KnowledgePointId("k-closure")
SCOPE = KnowledgePointId("k-scope")

OUTPUT: dict[str, Any] = {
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
    "rationales": ["要求辨认闭包的定义，暴露是否理解捕获语义。"],
}


def _service() -> tuple[PracticeService, InMemoryExerciseRepository]:
    """构造练习服务。

    Returns:
        (服务, 仓储) ✓。
    """

    def handler(_request: object) -> LLMResponse:
        """返回固定输出。

        Args:
            _request: 模型请求。

        Returns:
            响应。
        """
        return LLMResponse(
            model="mock",
            contents=[Message(role="assistant", content=json.dumps(OUTPUT))],
        )

    repository = InMemoryExerciseRepository()
    service = PracticeService(
        generator=PracticeExerciseGenerator(MockLLMClient(handler=handler), max_attempts=1),
        repository=repository,
    )
    return service, repository


def _request(course_id: CourseId = COURSE) -> PracticeExerciseRequest:
    """构造出题请求。

    Args:
        course_id: 课程标识。

    Returns:
        请求。
    """
    return PracticeExerciseRequest(
        course_id=course_id,
        exercise_type="choice",
        points=(ExercisePointBrief(point_id=CLOSURE, title="闭包"),),
        difficulty="basic",
    )


def test_a_generated_exercise_is_persisted() -> None:
    """生成 → 落库 ✓✓。"""
    service, repository = _service()

    result = asyncio.run(service.generate(_request()))

    assert result.created
    stored = asyncio.run(repository.load(result.exercise.id))
    assert stored is not None
    assert stored.value == result.exercise


def test_the_same_content_is_not_stored_twice() -> None:
    """**重复生成是覆盖，不是追加** ✓✓——同内容永远是同一道题 ✓✓。"""
    service, repository = _service()

    first = asyncio.run(service.generate(_request()))
    second = asyncio.run(service.generate(_request()))

    assert first.created
    assert not second.created
    assert first.exercise.id == second.exercise.id
    assert len(asyncio.run(repository.list_for_point(CLOSURE))) == 1


def test_exercises_are_listed_by_point() -> None:
    """按知识点取题 ✓✓。"""
    service, _ = _service()

    asyncio.run(service.generate(_request()))
    listed = asyncio.run(service.list_for_point(CLOSURE))

    assert len(listed) == 1
    assert listed[0].value.point_ids == (CLOSURE,)


def test_the_generated_result_says_whether_it_is_new() -> None:
    """**「是新建的还是已有的」要说清楚** ✓✓。"""
    service, _ = _service()

    first = asyncio.run(service.generate(_request()))
    second = asyncio.run(service.generate(_request()))

    assert isinstance(first, GeneratedPractice)
    assert first.created is True
    assert second.created is False


def test_briefs_are_built_from_the_knowledge_structure() -> None:
    """**从知识结构取出题简述** ✓✓——名称与摘要来自课程侧 ✓。"""
    structure = KnowledgeStructure(
        points=(
            KnowledgePoint(id=SCOPE, title="作用域", summary="名字指向哪个绑定"),
            KnowledgePoint(id=CLOSURE, title="闭包", summary="函数加上定义时的环境"),
        ),
    )

    briefs = briefs_for(structure, (CLOSURE, SCOPE))

    assert [brief.title for brief in briefs] == ["闭包", "作用域"]
    assert briefs[0].summary == "函数加上定义时的环境"
    assert briefs[0].weight == 0.5


def test_briefs_of_no_points_are_empty() -> None:
    """没有考点就没有简述 ✓✓。"""
    structure = KnowledgeStructure(points=())

    assert briefs_for(structure, ()) == ()


def test_two_courses_do_not_share_one_exercise() -> None:
    """**两门课生成同一道题，各存各的** ✓✓。

    这是一条回归用例 ✓✓：标识按**课程作用域**推导 ✓✓——两门课可以有字面相同
    的一道题 ✓✓，但它们是**两道题** ✓✓；标识混了会怎样？一道课会拿到**另一道
    课的题** ✓✗（同内容命中已有记录 → 直接返回那条记录 ✓✗）。
    """
    service, repository = _service()
    other = CourseId("course-python-core")

    first = asyncio.run(service.generate(_request()))
    second = asyncio.run(service.generate(_request(course_id=other)))

    assert first.exercise.id != second.exercise.id
    assert first.exercise.course_id == COURSE
    assert second.exercise.course_id == other
    assert second.created
    assert len(asyncio.run(repository.list_for_point(CLOSURE))) == 2
