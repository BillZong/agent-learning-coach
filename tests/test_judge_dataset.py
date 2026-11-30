"""判官与规则评分的分歧测试集的执行（Day 41）。

数据在 ``tests/data/judge_cases.json`` ✓✓：每条用例是**同一份作答** ✓✓，加上
规则评分与判官各自的结论 ✓✓，以及**分歧在哪个维度** ✓✓。

**这个数据集测的不是「谁对」** ✓✓——是「**两者在哪些地方不同、为什么不同**」
✓✓。规则评分看**标记** ✓✓，判官看**语义** ✓✓；分歧的方向本身是信息 ✓✓：

- **规则偏严**（假阴性 ✓✓）：同义说法答对了，标记没命中 ✓✓；
- **规则偏松**（假阳性 ✓✓）：标记堆上了，说的却不是那件事 ✓✓——**这一类更危险**
  ✓✓，因为它会直接写进掌握度 ✓✓。

判官一侧用**固定的模型输出** ✓✓（脚本化 ✓✓）——这样测的是「判官的结果能不能被
接住、被比较」 ✓✓，不是「模型每次答得一样」 ✗✗（那是 Day 46 的真实模型回归
✓✓）。
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import pytest

from agent_learning_coach.core.learning.domain import KnowledgePointId
from agent_learning_coach.core.learning.evaluation import compare_evaluations, evaluate_rubric
from agent_learning_coach.core.learning.judge import LLMRubricJudge
from agent_learning_coach.core.learning.rubric import (
    PerformanceLevel,
    Rubric,
    RubricCriterion,
)
from agent_learning_coach.core.learning.submission import Submission, SubmittedAnswer
from agent_learning_coach.core.llm.mock import MockLLMClient
from agent_learning_coach.core.llm.models import LLMResponse
from agent_learning_coach.core.llm.types import Message

CASES_PATH = Path(__file__).parent / "data" / "judge_cases.json"


def _load() -> dict[str, Any]:
    """读取测试集。

    Returns:
        负载 ✓。
    """
    payload: dict[str, Any] = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    return payload


def _rubric(payload: dict[str, Any]) -> Rubric:
    """从负载构造评分标准。

    Args:
        payload: 负载。

    Returns:
        评分标准 ✓。
    """
    return Rubric(
        id=str(payload["id"]),
        course_id=str(payload["course_id"]),  # type: ignore[arg-type]
        exercise_id=str(payload["exercise_id"]),
        structure=str(payload["structure"]),  # type: ignore[arg-type]
        level=str(payload["level"]),  # type: ignore[arg-type]
        criteria=tuple(
            RubricCriterion(
                id=str(item["id"]),
                name=str(item["name"]),
                description=str(item["description"]),
                weight=float(item["weight"]),
                levels=tuple(
                    PerformanceLevel(
                        id=str(level["id"]),
                        score=float(level["score"]),
                        descriptor=str(level["descriptor"]),
                        required=tuple(str(marker) for marker in level.get("required", [])),
                        forbidden=tuple(str(marker) for marker in level.get("forbidden", [])),
                    )
                    for level in item["levels"]
                ),
                point_ids=tuple(
                    KnowledgePointId(str(point_id)) for point_id in item.get("point_ids", [])
                ),
            )
            for item in payload["criteria"]
        ),
    )


def _submission(case: dict[str, Any]) -> Submission:
    """构造提交。

    Args:
        case: 用例。

    Returns:
        提交 ✓。
    """
    return Submission(
        id=f"sub-{case['name']}",
        learner_id="l1",  # type: ignore[arg-type]
        exercise_id="ex-closure",
        attempt=1,
        answer=SubmittedAnswer(kind="text", text=str(case["answer"])),
        status="submitted",
        submitted_at=100.0,
    )


def _client(case: dict[str, Any]) -> MockLLMClient:
    """构造返回该用例预期结论的客户端。

    Args:
        case: 用例。

    Returns:
        客户端 ✓。
    """
    expected: dict[str, str] = case["judge_levels"]
    evidence: dict[str, list[str]] = case["judge_evidence"]
    payload = {
        "criteria": [
            {
                "criterion_id": criterion_id,
                "level_id": level_id,
                "evidence": evidence.get(criterion_id, []),
                "rationale": "",
            }
            for criterion_id, level_id in expected.items()
        ],
    }

    def handler(_request: object) -> LLMResponse:
        """返回固定输出。

        Args:
            _request: 模型请求。

        Returns:
            响应 ✓。
        """
        return LLMResponse(
            model="mock",
            contents=[Message(role="assistant", content=json.dumps(payload, ensure_ascii=False))],
        )

    return MockLLMClient(handler=handler)


def _cases() -> list[dict[str, Any]]:
    """读取用例。

    Returns:
        用例列表 ✓。
    """
    return list(_load()["cases"])


@pytest.mark.parametrize("case", _cases(), ids=lambda case: case["name"])
def test_the_rule_evaluator_matches_the_expectation(case: dict[str, Any]) -> None:
    """**规则评分的结论要与记录一致** ✓✓。"""
    rubric = _rubric(_load()["rubric"])

    evaluation = evaluate_rubric(rubric, _submission(case))

    assert {item.criterion_id: item.level_id for item in evaluation.criteria} == case["rule_levels"]


@pytest.mark.parametrize("case", _cases(), ids=lambda case: case["name"])
def test_the_judge_matches_the_expectation(case: dict[str, Any]) -> None:
    """**判官的结论要与记录一致** ✓✓。"""
    rubric = _rubric(_load()["rubric"])
    judge = LLMRubricJudge(client=_client(case))

    evaluation = asyncio.run(judge.judge(rubric, _submission(case)))

    assert {item.criterion_id: item.level_id for item in evaluation.criteria} == case[
        "judge_levels"
    ]


@pytest.mark.parametrize("case", _cases(), ids=lambda case: case["name"])
def test_the_divergence_is_recorded(case: dict[str, Any]) -> None:
    """**分歧点要与记录一致** ✓✓——分歧本身是信息 ✓✓。"""
    rubric = _rubric(_load()["rubric"])
    judge = LLMRubricJudge(client=_client(case))

    ruled = evaluate_rubric(rubric, _submission(case))
    judged = asyncio.run(judge.judge(rubric, _submission(case)))
    divergence = compare_evaluations(ruled, judged)

    assert [item.criterion_id for item in divergence.criteria] == case["diverging_criteria"]
    assert divergence.agrees == (not case["diverging_criteria"])


def test_the_dataset_covers_both_directions() -> None:
    """**两个方向都要有案例** ✓✓——只测一个方向就等于没测另一个 ✓✓。"""
    layers = {case["layer"] for case in _cases()}

    assert "rule_false_negative" in layers
    assert "rule_false_positive" in layers
    assert "agreement" in layers


def test_the_false_positive_case_is_the_dangerous_one() -> None:
    """**规则评分的假阳性必须被覆盖** ✓✓。

    **假阳性会直接写进掌握度** ✓✓——比假阴性严重得多 ✓✓。
    """
    cases = {case["name"]: case for case in _cases()}

    false_positive = cases["规则偏松：标记堆砌但答的不是那件事"]
    assert false_positive["rule_levels"]["c1"] == "full"
    assert false_positive["judge_levels"]["c1"] == "none"
    assert set(false_positive["diverging_criteria"]) == {"c1", "c2", "c3"}
