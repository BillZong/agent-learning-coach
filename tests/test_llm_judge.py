"""LLM 判官的测试（Day 41）。

覆盖：**正常判分** ✓✓、**依据必须逐字来自作答** ✓✓（编造的依据要被拒 ✓✓）、
**有分就要有据** ✓✓、**档位只能从标准里选** ✓✓、**维度要评全** ✓✓、**带反馈
重试** ✓✓、**调用失败不重试** ✓✓，以及**与规则评分的分歧比较** ✓✓。
"""

from __future__ import annotations

import asyncio
import json

import pytest

from agent_learning_coach.core.learning.domain import CourseId, KnowledgePointId
from agent_learning_coach.core.learning.evaluation import compare_evaluations, evaluate_rubric
from agent_learning_coach.core.learning.judge import JudgeError, LLMRubricJudge
from agent_learning_coach.core.learning.rubric import (
    PerformanceLevel,
    Rubric,
    RubricCriterion,
    derive_rubric_id,
)
from agent_learning_coach.core.learning.submission import Submission, SubmittedAnswer
from agent_learning_coach.core.llm.errors import LLMError
from agent_learning_coach.core.llm.mock import MockLLMClient
from agent_learning_coach.core.llm.models import LLMResponse
from agent_learning_coach.core.llm.types import Message

COURSE = CourseId("course-js-core")
POINT = KnowledgePointId("k-closure")
ANSWER = "闭包是函数加上定义时的作用域，作用域决定变量绑定到哪个环境。"
EVIDENCE_ONE = "闭包是函数加上定义时的作用域"
EVIDENCE_TWO = "作用域决定变量绑定到哪个环境"


def _criterion(
    criterion_id: str,
    name: str,
    weight: float,
    markers: tuple[str, str, str],
) -> RubricCriterion:
    """构造一个评分维度。

    Args:
        criterion_id: 维度标识。
        name: 维度名。
        weight: 权重。
        markers: 三级标记。

    Returns:
        维度 ✓。
    """
    return RubricCriterion(
        id=criterion_id,
        name=name,
        description=f"{name}：看作答里有没有说清楚。",
        weight=weight,
        levels=(
            PerformanceLevel(
                id="none",
                score=0.0,
                descriptor="没有提到",
                required=(markers[0],),
            ),
            PerformanceLevel(
                id="basic",
                score=0.5,
                descriptor="提到了，但没说清",
                required=(markers[0], markers[1]),
            ),
            PerformanceLevel(
                id="full",
                score=1.0,
                descriptor="说清了",
                required=(markers[0], markers[1], markers[2]),
            ),
        ),
        point_ids=(POINT,),
    )


def _rubric() -> Rubric:
    """构造一份三维度的评分标准。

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
            _criterion("c1", "定义说清", 0.5, ("闭包", "定义", "作用域")),
            _criterion("c2", "表述准确", 0.3, ("准确", "清楚", "环境")),
            _criterion("c3", "给了例子", 0.2, ("例子", "计数器", "作用域")),
        ),
    )


def _submission(text: str = ANSWER) -> Submission:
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
        submitted_at=100.0,
    )


def _output(*criteria: dict[str, object]) -> dict[str, object]:
    """构造判官的结构化输出。

    Args:
        criteria: 逐维度的结论。

    Returns:
        输出字典 ✓。
    """
    return {"criteria": list(criteria)}


def _judgement(
    criterion_id: str,
    level_id: str,
    evidence: list[str] | None = None,
) -> dict[str, object]:
    """构造一条维度结论。

    Args:
        criterion_id: 维度标识。
        level_id: 档位标识。
        evidence: 依据。

    Returns:
        结论字典 ✓。
    """
    return {
        "criterion_id": criterion_id,
        "level_id": level_id,
        "evidence": evidence or [],
        "rationale": "",
    }


def _client(*outputs: dict[str, object]) -> MockLLMClient:
    """构造一个依次返回这些输出的客户端。

    Args:
        outputs: 模型输出。

    Returns:
        客户端 ✓。
    """
    queue = list(outputs)
    seen: list[int] = []

    def handler(_request: object) -> LLMResponse:
        """按顺序返回输出。

        Args:
            _request: 模型请求。

        Returns:
            响应 ✓。
        """
        index = len(seen)
        seen.append(index)
        payload = queue[min(index, len(queue) - 1)]
        return LLMResponse(
            model="mock",
            contents=[Message(role="assistant", content=json.dumps(payload, ensure_ascii=False))],
        )

    return MockLLMClient(handler=handler)


GOOD = _output(
    _judgement("c1", "full", [EVIDENCE_ONE]),
    _judgement("c2", "basic", [EVIDENCE_TWO]),
    _judgement("c3", "none"),
)


def test_the_judge_scores_each_criterion() -> None:
    """**逐维度给档位与分数** ✓✓。"""
    judge = LLMRubricJudge(client=_client(GOOD))

    evaluation = asyncio.run(judge.judge(_rubric(), _submission()))

    assert evaluation.evaluator == "llm"
    assert evaluation.criteria[0].level_id == "full"
    assert evaluation.criteria[0].score == 1.0
    assert evaluation.criteria[1].level_id == "basic"
    assert evaluation.total_score == pytest.approx(0.5 * 1.0 + 0.3 * 0.5)


def test_the_judge_reports_the_evidence() -> None:
    """**依据逐字来自作答** ✓✓——这是判官的核心产物 ✓✓。"""
    judge = LLMRubricJudge(client=_client(GOOD))

    evaluation = asyncio.run(judge.judge(_rubric(), _submission()))

    assert evaluation.criteria[0].evidence == (EVIDENCE_ONE,)


def test_a_fabricated_evidence_is_rejected() -> None:
    """**编造的依据要被拒** ✓✓——那不是依据，是编的 ✓✓。"""
    output = _output(
        _judgement("c1", "full", ["他提到了原型链"]),
        _judgement("c2", "none"),
        _judgement("c3", "none"),
    )
    judge = LLMRubricJudge(client=_client(output), max_attempts=1)

    with pytest.raises(JudgeError) as info:
        asyncio.run(judge.judge(_rubric(), _submission()))

    assert "原话" in str(info.value)


def test_a_score_without_evidence_is_rejected() -> None:
    """**有分就要有据** ✓✓。"""
    output = _output(
        _judgement("c1", "full"),
        _judgement("c2", "none"),
        _judgement("c3", "none"),
    )
    judge = LLMRubricJudge(client=_client(output), max_attempts=1)

    with pytest.raises(JudgeError) as info:
        asyncio.run(judge.judge(_rubric(), _submission()))

    assert "依据" in str(info.value)


def test_a_level_outside_the_rubric_is_rejected() -> None:
    """**档位只能从标准里选** ✓✓——模型不许自己发明 ✓✓。"""
    output = _output(
        _judgement("c1", "excellent", [EVIDENCE_ONE]),
        _judgement("c2", "none"),
        _judgement("c3", "none"),
    )
    judge = LLMRubricJudge(client=_client(output), max_attempts=1)

    with pytest.raises(JudgeError) as info:
        asyncio.run(judge.judge(_rubric(), _submission()))

    assert "不在标准里" in str(info.value)


def test_a_missing_criterion_is_rejected() -> None:
    """**维度要评全** ✓✓。"""
    output = _output(_judgement("c1", "full", [EVIDENCE_ONE]))
    judge = LLMRubricJudge(client=_client(output), max_attempts=1)

    with pytest.raises(JudgeError) as info:
        asyncio.run(judge.judge(_rubric(), _submission()))

    assert "全部评分" in str(info.value)


def test_a_duplicated_criterion_is_rejected() -> None:
    """**同一维度给了两个结论** → 被拒 ✓✓。"""
    output = _output(
        _judgement("c1", "full", [EVIDENCE_ONE]),
        _judgement("c1", "basic", [EVIDENCE_ONE]),
        _judgement("c2", "none"),
        _judgement("c3", "none"),
    )
    judge = LLMRubricJudge(client=_client(output), max_attempts=1)

    with pytest.raises(JudgeError) as info:
        asyncio.run(judge.judge(_rubric(), _submission()))

    assert "多个结论" in str(info.value)


def test_the_judge_retries_with_feedback() -> None:
    """**第一次不合格 → 带反馈重试** ✓✓。"""
    bad = _output(
        _judgement("c1", "full", ["他提到了原型链"]),
        _judgement("c2", "none"),
        _judgement("c3", "none"),
    )
    client = _client(bad, GOOD)
    judge = LLMRubricJudge(client=client, max_attempts=2)

    evaluation = asyncio.run(judge.judge(_rubric(), _submission()))

    assert evaluation.criteria[0].level_id == "full"
    assert len(client.requests) == 2
    assert "上一次输出不合格" in client.requests[1].instructions[-1]


def test_a_call_failure_is_not_retried() -> None:
    """**调用失败不上抛重试** ✓✓——重试不会让超时变好 ✓✓。"""

    def handler(_request: object) -> LLMResponse:
        """总是失败。

        Args:
            _request: 模型请求。

        Raises:
            LLMError: 调用失败 ✓。
        """
        raise LLMError("服务不可用")

    client = MockLLMClient(handler=handler)
    judge = LLMRubricJudge(client=client, max_attempts=2)

    with pytest.raises(JudgeError) as info:
        asyncio.run(judge.judge(_rubric(), _submission()))

    assert "调用模型失败" in str(info.value)
    assert len(client.requests) == 1


def test_a_choice_answer_is_rejected() -> None:
    """**选择题不走判官** ✓✓。"""
    judge = LLMRubricJudge(client=_client(GOOD))

    submission = Submission(
        id="sub-2",
        learner_id="l1",  # type: ignore[arg-type]
        exercise_id="ex-closure",
        attempt=1,
        answer=SubmittedAnswer(kind="choices", choices=("a",)),
        status="submitted",
        submitted_at=100.0,
    )

    with pytest.raises(JudgeError):
        asyncio.run(judge.judge(_rubric(), submission))


def test_the_judge_and_the_rule_evaluator_agree_on_shape() -> None:
    """**两种评估器产出同一种结果** ✓✓——这样才能放在一起比 ✓✓。"""
    judge = LLMRubricJudge(client=_client(GOOD))

    judged = asyncio.run(judge.judge(_rubric(), _submission()))
    ruled = evaluate_rubric(_rubric(), _submission())

    assert type(judged) is type(ruled)
    assert judged.rubric_id == ruled.rubric_id
    assert judged.evaluator == "llm"
    assert ruled.evaluator == "rule"


def test_the_divergence_between_the_two_is_recorded() -> None:
    """**分歧要被记下来** ✓✓——它本身就是信息 ✓✓。"""
    judge = LLMRubricJudge(client=_client(GOOD))

    ruled = evaluate_rubric(_rubric(), _submission())
    judged = asyncio.run(judge.judge(_rubric(), _submission()))

    divergence = compare_evaluations(ruled, judged)

    # 规则评分看标记：「准确」「清楚」都不在作答里 → c2 只到 none；
    # 判官认为 c2 到了 basic。
    assert [item.criterion_id for item in divergence.criteria] == ["c2"]
    assert divergence.criteria[0].rule_level_id == "none"
    assert divergence.criteria[0].judge_level_id == "basic"
    assert not divergence.agrees


def test_two_identical_evaluations_do_not_diverge() -> None:
    """**一致就没有分歧** ✓✓。"""
    judge = LLMRubricJudge(client=_client(GOOD))

    judged = asyncio.run(judge.judge(_rubric(), _submission()))
    divergence = compare_evaluations(judged, judged)

    assert divergence.agrees
    assert divergence.criteria == ()
