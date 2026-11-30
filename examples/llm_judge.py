"""LLM 判官：按 rubric 给开放作答打分，并给出可核对的依据。

四段演示：

1. **判官怎么给分**——逐维度给档位 + **依据** ✓✓；
2. **依据门禁**——编造的依据被拒 ✓✓（有分就要有据 ✓✓）；
3. **规则 vs 判官**——同一份作答，两种结论 ✓✓，分歧被记下来 ✓✓；
4. **两者怎么选**——规则**可复现** ✓✓，判官**读得懂** ✓✓ ✓✓。

模型用 Mock 客户端（不触网 ✓），因此这个示例跑出来的结果完全一致 ✓。
"""

from __future__ import annotations

import asyncio
import json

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
from agent_learning_coach.core.llm.mock import MockLLMClient
from agent_learning_coach.core.llm.models import LLMResponse
from agent_learning_coach.core.llm.types import Message

COURSE = CourseId("course-js-core")
POINT = KnowledgePointId("k-closure")
ANSWER = "闭包是函数加上定义时的作用域，举个计数器的例子，解释得准确清晰。"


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
                descriptor="只提到了最低限度",
                required=(markers[0],),
            ),
            PerformanceLevel(
                id="basic",
                score=0.5,
                descriptor="说了一半",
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
            _criterion("c2", "给了例子", 0.3, ("例子", "计数器", "作用域")),
            _criterion("c3", "表述准确", 0.2, ("解释", "准确", "清晰")),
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


def _client(payload: dict[str, object]) -> MockLLMClient:
    """构造一个返回指定输出的客户端。

    Args:
        payload: 模型输出。

    Returns:
        客户端 ✓。
    """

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


GOOD_OUTPUT: dict[str, object] = {
    "criteria": [
        {
            "criterion_id": "c1",
            "level_id": "full",
            "evidence": ["闭包是函数加上定义时的作用域"],
            "rationale": "说清了闭包是什么。",
        },
        {
            "criterion_id": "c2",
            "level_id": "full",
            "evidence": ["举个计数器的例子"],
            "rationale": "用了典型例子。",
        },
        {
            "criterion_id": "c3",
            "level_id": "full",
            "evidence": ["解释得准确清晰"],
            "rationale": "表达准确。",
        },
    ],
}

FABRICATED_OUTPUT: dict[str, object] = {
    "criteria": [
        {
            "criterion_id": "c1",
            "level_id": "full",
            "evidence": ["他还提到了原型链"],
            "rationale": "理解全面。",
        },
        {
            "criterion_id": "c2",
            "level_id": "none",
            "evidence": [],
            "rationale": "没有例子。",
        },
        {
            "criterion_id": "c3",
            "level_id": "none",
            "evidence": [],
            "rationale": "没有解释。",
        },
    ],
}


async def main() -> None:
    """跑一遍判官的演示。"""
    rubric = _rubric()

    print("=== 1. 判官怎么给分 ===\n")
    judge = LLMRubricJudge(client=_client(GOOD_OUTPUT))
    evaluation = await judge.judge(rubric, _submission(ANSWER))
    print(f"总分：{evaluation.total_score:.2f}（评估器：{evaluation.evaluator}）")
    for item in evaluation.criteria:
        print(f"  · {item.criterion_id} → {item.level_id}（{item.score} 分）")
        for quote in item.evidence:
            print(f"      依据：「{quote}」")
    print()
    print("（**依据逐字来自作答** ✓✓——学习者能核对，老师能复核 ✓✓）")
    print("（**档位只能从标准里选** ✓✓——分数只有一个来源：rubric ✓✓）\n")

    print("=== 2. 依据门禁 ===\n")
    bad_judge = LLMRubricJudge(client=_client(FABRICATED_OUTPUT), max_attempts=1)
    try:
        await bad_judge.judge(rubric, _submission(ANSWER))
    except JudgeError as error:
        print(f"编造的依据 → 拒绝：{error}")
    print()
    print("（**说「他写了原型链」，得指出哪句写了** ✓✓——指不出来的就是编的 ✓✓）")
    print("（**有分就要有据** ✓✓——拿不出依据的维度只能给最低档 ✓✓）\n")

    print("=== 3. 规则 vs 判官 ===\n")
    ruled = evaluate_rubric(rubric, _submission(ANSWER))
    divergence = compare_evaluations(ruled, evaluation)
    print(f"规则评分总分：{ruled.total_score:.2f}｜判官总分：{evaluation.total_score:.2f}")
    if divergence.agrees:
        print("逐维度一致 ✓")
    else:
        for difference in divergence.criteria:
            print(
                f"  · {difference.criterion_id}：规则给 {difference.rule_level_id}，"
                f"判官给 {difference.judge_level_id}",
            )
    print()
    print("（**规则看标记，判官看语义** ✓✓——分歧的方向本身是信息 ✓✓）")
    print("（**规则偏松更危险** ✓✓——它会直接写进掌握度 ✓✓）\n")

    print("=== 4. 两者怎么选 ===\n")
    print("规则评分：**每次同一个结果** ✓✓，依据是「缺了哪个标记」 ✓✓")
    print("判官：**读得懂同义说法** ✓✓，依据是「他写的哪一句」 ✓✓")
    print("共同底线：**都只在 rubric 给定的档位里选** ✓✓——分数的来源只有一个 ✓✓")
    print()
    print(
        "（**判官不可信，所以给它上枷锁** ✓✓：档位封闭 ✓✓、依据要逐字 ✓✓、"
        "有分要有据 ✓✓、不做两两比较（没有位置偏差 ✓✓）、判官不是答题者"
        "（没有自我偏好 ✓✓））"
    )


if __name__ == "__main__":
    asyncio.run(main())
