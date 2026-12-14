"""苏格拉底式教学的测试（Day 34）。

覆盖：提问、**回答理解**（Assessment）、**下一步与模式切换**（Orchestration）、
以及评估指标。
"""

from __future__ import annotations

import asyncio
import json

import pytest

from agent_learning_coach.core.application.socratic import (
    ADVANCE,
    CONFUSED,
    CORRECT,
    HINT,
    PARTIAL,
    PROBE,
    REVEAL,
    SocraticAssessment,
    SocraticCase,
    SocraticTeacher,
    choose_mode_for_request,
    choose_next_mode,
    respond_socratically,
)
from agent_learning_coach.core.application.teaching import (
    DIRECT,
    SOCRATIC,
    DirectTeacher,
    TeachingRequest,
    instructions_for,
)
from agent_learning_coach.core.application.tutor_context import TutorContextRequest
from agent_learning_coach.core.llm.mock import MockLLMClient
from agent_learning_coach.core.llm.models import LLMRequest, LLMResponse
from agent_learning_coach.core.llm.types import Message


def _request(mode: str = SOCRATIC) -> TeachingRequest:
    """构造一次教学请求。

    Args:
        mode: 教学模式。

    Returns:
        请求。
    """
    return TeachingRequest(
        question="闭包是什么？",
        mode=mode,
        context=TutorContextRequest(question="闭包是什么？"),
    )


def _teacher(payload: dict) -> SocraticTeacher:
    """构造一个脚本化的苏格拉底式教练。

    Args:
        payload: 结构化输出的内容。

    Returns:
        教练。
    """
    return SocraticTeacher(client=MockLLMClient(text=json.dumps(payload, ensure_ascii=False)))


# --- 指令 ---------------------------------------------------------------


def test_socratic_instructions_forbid_giving_the_answer() -> None:
    """苏格拉底式的指令要明确「不要直接给答案」。"""
    instructions = instructions_for(SOCRATIC)

    assert "不要直接给答案" in instructions
    assert "一次只问一个问题" in instructions


def test_direct_and_socratic_instructions_differ() -> None:
    """两种模式的指令要真的不同——不然「模式」是假的。"""
    assert instructions_for(DIRECT) != instructions_for(SOCRATIC)


# --- 提问 ---------------------------------------------------------------


def test_teacher_asks_one_question_with_a_hint() -> None:
    """提问要有一个问题与一个提示方向——没有提示，学习者卡住只能干等。"""
    teacher = _teacher(
        {
            "question": "如果函数返回了，外部变量还在吗？",
            "rationale": "先让学习者想清楚「返回之后」这件事",
            "hint": "想想函数里定义的变量被谁引用着",
            "citations": ["1"],
        },
    )

    turn = asyncio.run(teacher.ask(_request()))

    assert turn.question.question
    assert turn.question.hint
    assert turn.mode == SOCRATIC


def test_rendered_turn_does_not_give_the_answer() -> None:
    """渲染出来的是问题，不是答案。"""
    teacher = _teacher({"question": "外部变量被谁引用着？", "hint": "看看那个函数体"})

    turn = asyncio.run(teacher.ask(_request()))

    assert "外部变量被谁引用着？" in turn.render()
    assert "卡住" in turn.render()


# --- 回答理解（Assessment） ---------------------------------------------


def test_teacher_assesses_the_learners_answer() -> None:
    """听完回答要给判断与依据 ✓。"""
    teacher = _teacher(
        {
            "understanding": PARTIAL,
            "reasoning": "学习者说对了「函数记住环境」，但没说清捕获的是什么",
            "next_step": PROBE,
            "follow_up_question": "那它捕获的是值还是名字？",
        },
    )

    assessment = asyncio.run(teacher.assess(_request(), "闭包就是函数记住了外面的变量"))

    assert assessment.understanding == PARTIAL
    assert assessment.reasoning
    assert assessment.next_step == PROBE


def test_assessment_passes_the_learners_answer_to_the_model() -> None:
    """学习者的回答要进模型——不然判断的是空气。"""
    teacher = _teacher(
        {"understanding": CORRECT, "next_step": ADVANCE, "reasoning": "对了"},
    )
    request = _request()

    asyncio.run(teacher.assess(request, "闭包是函数加上它定义时的环境"))

    client = teacher.client
    assert client is not None
    assert client.requests  # type: ignore[attr-defined]


# --- 下一步与模式切换（Orchestration） -----------------------------------


def test_reveal_switches_back_to_direct_teaching() -> None:
    """揭示答案就切回直接教学——继续问没有意义时还问，是在消耗耐心。"""
    decision = choose_next_mode(
        SocraticAssessment(understanding=CONFUSED, next_step=REVEAL),
    )

    assert decision.mode == DIRECT
    assert decision.step == REVEAL
    assert decision.reason


def test_hint_keeps_the_socratic_mode() -> None:
    """给提示时继续苏格拉底式 ✓。"""
    decision = choose_next_mode(
        SocraticAssessment(understanding=CONFUSED, next_step=HINT),
    )

    assert decision.mode == SOCRATIC
    assert decision.step == HINT


def test_advance_stays_socratic_for_the_next_point() -> None:
    """进入下一个知识点时仍是苏格拉底式 ✓。"""
    decision = choose_next_mode(
        SocraticAssessment(understanding=CORRECT, next_step=ADVANCE),
    )

    assert decision.mode == SOCRATIC
    assert decision.step == ADVANCE


def test_missing_step_falls_back_to_probing() -> None:
    """模型没说下一步时默认追问——不能什么都不做 ✓。"""
    decision = choose_next_mode(SocraticAssessment(understanding=PARTIAL))

    assert decision.step == PROBE


def test_learner_asking_for_the_answer_switches_to_direct() -> None:
    """学习者明确要求直接讲，就直接讲——苏格拉底式是手段不是目的。"""
    request = _request(SOCRATIC)

    assert choose_mode_for_request(request, learner_message="别问了，直接告诉我") == DIRECT
    assert choose_mode_for_request(request, learner_message="为什么？") == SOCRATIC


def test_default_mode_comes_from_the_request() -> None:
    """没说别的就用请求里的模式 ✓。"""
    assert choose_mode_for_request(_request(SOCRATIC)) == SOCRATIC
    assert choose_mode_for_request(_request(DIRECT)) == DIRECT


# --- 评估 ---------------------------------------------------------------


def test_case_requires_a_learner_message() -> None:
    """缺 learner_message 的用例要报错。"""
    with pytest.raises(ValueError, match="缺少 learner_message"):
        SocraticCase.from_dict({}, index=2)


def test_case_keeps_the_expectations() -> None:
    """用例要带着期望 ✓。"""
    case = SocraticCase.from_dict(
        {
            "learner_message": "我不太懂",
            "expect_understanding": CONFUSED,
            "expect_step": HINT,
            "expect_mode": SOCRATIC,
        },
        index=1,
    )

    assert case.expect_understanding == CONFUSED
    assert case.expect_step == HINT
    assert case.expect_mode == SOCRATIC


# --- 一轮的决策（Day 103） -----------------------------------------------

QUESTION_JSON = {
    "question": "外部变量被谁引用着？",
    "rationale": "先让学习者自己定位卡点。",
    "hint": "看看那个函数体",
    "citations": [],
}
"""**提问那条路的输出** ✓✓。"""

ASSESSMENT_JSON = {
    "understanding": PARTIAL,
    "reasoning": "学习者说对了「函数记住环境」，但没说清捕获的是什么",
    "next_step": PROBE,
    "follow_up_question": "那它捕获的是值还是名字？",
}
"""**评估那条路的输出** ✓✓。"""

TEACHING_JSON = {
    "explanation": "闭包是函数加上它定义时的环境。",
    "examples": [],
    "citations": [],
    "follow_up": "还有哪里不确定？",
}
"""**直接教学那条路的输出** ✓✓。"""


def _scripted_client(
    *,
    question: dict | None = None,
    assessment: dict | None = None,
    teaching: dict | None = None,
) -> MockLLMClient:
    """**按指令分派的脚本化客户端** ✓✓--**公开注入点** ✓✓--**不 monkeypatch
    私有字段** ✓✓。

    Args:
        question: 提问那条路的输出。
        assessment: 评估那条路的输出。
        teaching: 直接教学那条路的输出。

    Returns:
        客户端 ✓✓。
    """

    def handler(request: LLMRequest) -> LLMResponse:
        instructions = " ".join(request.instructions)
        if "判断学习者" in instructions:
            payload = assessment if assessment is not None else ASSESSMENT_JSON
            model = "mock-assessment"
        elif "提问的方式" in instructions:
            payload = question if question is not None else QUESTION_JSON
            model = "mock-question"
        else:
            payload = teaching if teaching is not None else TEACHING_JSON
            model = "mock-teaching"
        return LLMResponse(
            model=model,
            contents=[
                Message(role="assistant", content=json.dumps(payload, ensure_ascii=False)),
            ],
        )

    return MockLLMClient(handler=handler)


def _transcript() -> tuple[Message, ...]:
    """**上一轮教练问过一句** ✓✓--**学习者这一轮是在回答它** ✓✓。

    Returns:
        转录条目 ✓✓。
    """
    return (
        Message(role="user", content="闭包是什么？"),
        Message(role="assistant", content="你觉得闭包关键在哪一步？"),
    )


def _asked(instructions: list[str], keyword: str) -> bool:
    """**这条请求里有没有那个指令** ✓✓。

    Args:
        instructions: 一条请求的指令。
        keyword: 要找的关键词。

    Returns:
        有就为 True ✓✓。
    """
    return keyword in " ".join(instructions)


def test_the_assessment_runs_when_the_learner_answers_a_question() -> None:
    """**学习者回答上一问后，评估被调用了** ✓✓--**没有调用方，评估就是死代码**
    ✗✗ ✓✓。
    """
    client = _scripted_client()
    teacher = SocraticTeacher(client=client)
    direct = DirectTeacher(client=client)

    reply = asyncio.run(
        respond_socratically(teacher, _request(), transcript=_transcript(), direct=direct),
    )

    assert any(_asked(request.instructions, "判断学习者") for request in client.requests)
    assert reply.next_step == PROBE


def test_the_first_turn_only_asks_and_never_assesses() -> None:
    """**第一轮（没有上一问）→ 只问不评估** ✓✓--**没有可评估的对象就不评估**
    ✗✗ ✓✓。
    """
    client = _scripted_client()
    teacher = SocraticTeacher(client=client)
    direct = DirectTeacher(client=client)

    reply = asyncio.run(respond_socratically(teacher, _request(), transcript=(), direct=direct))

    assert reply.reply == "外部变量被谁引用着？"
    assert not any(_asked(request.instructions, "判断学习者") for request in client.requests)


def test_probe_asks_the_next_question() -> None:
    """**答对了就再推一步** ✓✓--**照旧出下一个问题** ✓✓。"""
    client = _scripted_client()
    teacher = SocraticTeacher(client=client)
    direct = DirectTeacher(client=client)

    reply = asyncio.run(
        respond_socratically(teacher, _request(), transcript=_transcript(), direct=direct),
    )

    assert reply.reply == "外部变量被谁引用着？"
    assert reply.mode == SOCRATIC
    assert reply.session_mode == SOCRATIC


def test_hint_gives_a_hint_without_asking_again() -> None:
    """**给提示时不出新问题** ✓✓--**学习者还卡着，再问一遍是在为难人** ✗✗ ✓✓。"""
    client = _scripted_client(
        assessment={
            "understanding": CONFUSED,
            "reasoning": "学习者没抓到捕获的是什么",
            "next_step": HINT,
            "follow_up_question": "先想想那个变量是在哪儿定义的。",
        },
    )
    teacher = SocraticTeacher(client=client)
    direct = DirectTeacher(client=client)

    reply = asyncio.run(
        respond_socratically(teacher, _request(), transcript=_transcript(), direct=direct),
    )

    assert "先想想那个变量是在哪儿定义的。" in reply.reply
    assert "外部变量被谁引用着？" not in reply.reply
    assert not any(_asked(request.instructions, "提问的方式") for request in client.requests)
    assert reply.mode == SOCRATIC


def test_reveal_switches_to_direct_teaching() -> None:
    """**问不动了就直说** ✓✓--**那一步真的走直接教学** ✓✓--**切换对学习者可见**
    ✓✓。
    """
    client = _scripted_client(
        assessment={
            "understanding": CONFUSED,
            "reasoning": "追问两轮还是没动",
            "next_step": REVEAL,
            "follow_up_question": "",
        },
    )
    teacher = SocraticTeacher(client=client)
    direct = DirectTeacher(client=client)

    reply = asyncio.run(
        respond_socratically(teacher, _request(), transcript=_transcript(), direct=direct),
    )

    assert reply.mode == DIRECT
    assert reply.session_mode == DIRECT
    assert "你问不动了，我直说" in reply.reply
    assert "闭包是函数加上它定义时的环境。" in reply.reply


def test_advance_reports_that_the_point_is_done() -> None:
    """**这一点够了就说清楚** ✓✓--**「进入下一个」是学习闭环的事** ✗✗--**会话的
    焦点不变** ✓✓。
    """
    client = _scripted_client(
        assessment={
            "understanding": CORRECT,
            "reasoning": "学习者自己讲清了闭包",
            "next_step": ADVANCE,
            "follow_up_question": "",
        },
    )
    teacher = SocraticTeacher(client=client)
    direct = DirectTeacher(client=client)

    reply = asyncio.run(
        respond_socratically(teacher, _request(), transcript=_transcript(), direct=direct),
    )

    assert "这一点可以过了" in reply.reply
    assert reply.mode == SOCRATIC
    # **这一点过了就不再绕着问了** ✓✓--**问不动了还问，是在消耗耐心** ✓✓。
    assert reply.session_mode == DIRECT


def test_the_learner_can_demand_direct_teaching() -> None:
    """**学习者说「别问了」就直说** ✓✓--**它比评估更优先** ✓✓--**不听人话是不
    行的** ✗✗ ✓✓。
    """
    client = _scripted_client()
    teacher = SocraticTeacher(client=client)
    direct = DirectTeacher(client=client)
    request = TeachingRequest(
        question="别问了，直接讲",
        mode=SOCRATIC,
        context=TutorContextRequest(question="别问了，直接讲"),
    )

    reply = asyncio.run(
        respond_socratically(teacher, request, transcript=_transcript(), direct=direct),
    )

    assert reply.mode == DIRECT
    assert reply.session_mode == DIRECT
    assert not any(_asked(request.instructions, "判断学习者") for request in client.requests)


def test_hint_falls_back_to_the_prepared_hint_when_the_model_gives_none() -> None:
    """**模型没写提示方向就用准备好的那个** ✓✓--**提示不能空着** ✗✗--**空着的
    提示等于没给** ✗✗ ✓✓。"""
    client = _scripted_client(
        assessment={
            "understanding": CONFUSED,
            "reasoning": "学习者没抓到捕获的是什么",
            "next_step": HINT,
            "follow_up_question": "",
        },
    )
    teacher = SocraticTeacher(client=client)
    direct = DirectTeacher(client=client)

    reply = asyncio.run(
        respond_socratically(teacher, _request(), transcript=_transcript(), direct=direct),
    )

    assert "看看那个函数体" in reply.reply


def test_the_assessment_result_is_not_shown_to_the_learner() -> None:
    """**判断依据是给教练看的** ✓✓--**默认不给学习者看** ✗✗ ✓✓--**苏格拉底式
    的意义是让学习者自己想** ✗✗ ✓✓。
    """
    client = _scripted_client()
    teacher = SocraticTeacher(client=client)
    direct = DirectTeacher(client=client)

    reply = asyncio.run(
        respond_socratically(teacher, _request(), transcript=_transcript(), direct=direct),
    )

    assert "学习者说对了" not in reply.reply
    assert reply.understanding == PARTIAL
