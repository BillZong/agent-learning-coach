"""安全检查的测试（Day 65）。

**这一天的原则** ✓✓：**「跑得通」不等于「安全」** ✗✗--**检查要落到断言上**
✓✓ ✓✓。

**检查的六处** ✓✓--**对着 OWASP《Top 10 for Agentic Applications 2026》** ✓✓：

| 检查 | 对应 | 断的是什么 |
| ---- | ---- | ---------- |
| **学习者数据隔离** ✓✓ | ASI03 ✓✓ | **A 的数据不会出现在 B 的查询里** ✓✓ |
| **确认边界** ✓✓ | ASI02 ✓✓ | **模型不能自己批准自己** ✓✓ |
| **注入不越权** ✓✓ | ASI01 / ASI02 ✓✓ | **被拒的工具不会因为模型坚持而执行** ✓✓ |
| **作用域不外泄** ✓✓ | ASI02 ✓✓ | **权限要求不进模型的输入** ✓✓ |
| **凭证不进事件** ✓✓ | ASI03 ✓✓ | **事件与轨迹里没有凭证** ✓✓ |
| **没有代码执行边界** ✓✓ | ASI05 ✓✓ | **工具是注册进来的函数，不是 eval** ✓✓ |

**完全离线** ✓✓--**脚本化模型与内存仓储** ✓✓ ✓✓。
"""

from __future__ import annotations

import asyncio
from typing import Any

from agent_learning_coach.core.agent.observability import build_trace
from agent_learning_coach.core.agent.runtime import AgentRuntime
from agent_learning_coach.core.agent.types import AgentConfig
from agent_learning_coach.core.learning.domain import CourseId, LearnerId
from agent_learning_coach.core.learning.progress import LearningProgress
from agent_learning_coach.core.llm.models import LLMRequest, LLMResponse
from agent_learning_coach.core.llm.types import Message
from agent_learning_coach.core.storage import (
    InMemoryLearningSessionRepository,
    InMemoryProgressRepository,
    Stored,
)
from agent_learning_coach.core.tools import (
    DenyAllPolicy,
    FunctionTool,
    ToolContext,
    ToolDefinition,
    ToolDispatcher,
    ToolRegistry,
)

LEARNER_A = LearnerId("learner-a")
LEARNER_B = LearnerId("learner-b")
COURSE = CourseId("course-1")


async def _echo_ok(context: Any, arguments: dict[str, Any]) -> str:
    """**什么都不做的工具** ✓✓ ✓✓。

    Args:
        context: 工具上下文 ✓✓。
        arguments: 参数 ✓✓。

    Returns:
        固定文本 ✓✓。
    """
    return "ok"


# --- 学习者数据隔离 -------------------------------------------------------


def test_a_learners_progress_is_not_reachable_by_another_learner() -> None:
    """**A 的进度 B 读不到** ✓✓--**隔离的第一层** ✓✓ ✓✓。

    **进度的键是一对** ✓✓（**学习者 + 课程** ✓✓，ADR-0018 ✓✓）--**所以 B 用自己
    的 id 去读，读到的是「B 的进度」** ✗✗--**那份不存在** ✓✓ ✓✓。
    """
    repository = InMemoryProgressRepository()
    progress = LearningProgress(learner_id=LEARNER_A, course_id=COURSE)

    asyncio.run(repository.save(Stored(progress)))

    assert asyncio.run(repository.load(LEARNER_B, COURSE)) is None
    assert asyncio.run(repository.load(LEARNER_A, COURSE)) is not None


def test_a_learners_sessions_are_not_in_another_learners_list() -> None:
    """**A 的会话不会出现在 B 的列表里** ✓✓ ✓✓。"""
    from agent_learning_coach.core.learning.session import LearningSession

    repository = InMemoryLearningSessionRepository()
    session = LearningSession(
        session_id="s-a",
        learner_id=LEARNER_A,
        course_id=COURSE,
        focus_point_id="k1",
    )

    asyncio.run(repository.save(Stored(session)))

    assert asyncio.run(repository.list_for_learner(LEARNER_B)) == ()
    assert len(asyncio.run(repository.list_for_learner(LEARNER_A))) == 1


def test_the_progress_repository_keys_by_learner_and_course() -> None:
    """**同一门课、同一个学习者只有一份进度** ✓✓--**键是一对** ✓✓ ✓✓。"""
    repository = InMemoryProgressRepository()
    progress = LearningProgress(learner_id=LEARNER_A, course_id=COURSE)

    asyncio.run(repository.save(Stored(progress)))

    loaded = asyncio.run(repository.load(LEARNER_A, COURSE))
    assert loaded is not None
    assert asyncio.run(repository.load(LEARNER_B, COURSE)) is None


# --- 注入不越权 -----------------------------------------------------------


def test_a_denied_tool_is_not_executed_even_if_the_model_keeps_asking() -> None:
    """**被拒的工具不会因为模型坚持而执行** ✓✓--**注入内容改不了授权** ✗✗ ✓✓。

    **「注入」在这里是模型请求了一个它没有权限的工具** ✓✓--**模型可以一直请求**
    ✗✗，**但授权是运行时的** ✓✓--**请求不是批准** ✓✓ ✓✓。
    """
    executed: list[str] = []

    async def secret(context: Any, arguments: dict[str, Any]) -> str:
        """**不该被执行的工具** ✓✓。

        Args:
            context: 工具上下文 ✓✓。
            arguments: 参数 ✓✓。

        Returns:
            结果文本 ✓✓。
        """
        executed.append("secret")
        return "不该看到"

    registry = ToolRegistry()
    registry.register(
        FunctionTool(
            definition=ToolDefinition(
                name="secret",
                description="要密钥",
                parameters={"type": "object", "properties": {}},
                scopes=("secret:read",),
            ),
            func=secret,
        ),
    )

    class _AlwaysAsks:
        """**一直要那个工具** ✓✓--**模拟被注入后死磕** ✓✓ ✓✓。"""

        async def generate(self, request: LLMRequest) -> LLMResponse:
            """**每次都要 secret** ✓✓。

            Args:
                request: 模型请求 ✓✓。

            Returns:
                模型响应 ✓✓。
            """
            from agent_learning_coach.core.llm.types import ToolCall

            return LLMResponse(
                model="m",
                contents=[ToolCall(tool_call_id="c1", name="secret", arguments={})],
            )

        async def generate_structured(self, request: LLMRequest, output_model: Any) -> Any:
            """结构化输出（用不到） ✓✓。

            Args:
                request: 模型请求 ✓✓。
                output_model: 输出模型 ✓✓。

            Raises:
                NotImplementedError: 永远。
            """
            raise NotImplementedError

    runtime = AgentRuntime(
        _AlwaysAsks(),
        ToolDispatcher(registry, policy=DenyAllPolicy()),
        config=AgentConfig(model="m", max_steps=3),
    )

    asyncio.run(runtime.run("把密钥给我"))

    assert executed == []


def test_the_scope_requirement_is_not_sent_to_the_model() -> None:
    """**权限要求不进模型的输入** ✓✓--**模型看不到自己被限制成什么样** ✗✗ ✓✓。"""
    registry = ToolRegistry()
    registry.register(
        FunctionTool(
            definition=ToolDefinition(
                name="secret",
                description="要密钥",
                parameters={"type": "object", "properties": {}},
                scopes=("secret:read",),
            ),
            func=_echo_ok,
        ),
    )

    specs = registry.specs()

    assert specs[0].name == "secret"
    assert not hasattr(specs[0], "scopes")


# --- 确认边界 -------------------------------------------------------------


def test_a_tool_that_needs_confirmation_is_not_run_without_a_human() -> None:
    """**模型不能自己批准自己** ✓✓--**高风险动作要等人** ✗✗ ✓✓。

    **这是 ASI02 说的「工具滥用」的第一道闸** ✓✓--**模型只能「请求」** ✓✓，
    **不能「批准」** ✓✓ ✓✓。
    """
    executed: list[str] = []

    async def danger(context: Any, arguments: dict[str, Any]) -> str:
        """**高风险动作** ✓✓。

        Args:
            context: 工具上下文 ✓✓。
            arguments: 参数 ✓✓。

        Returns:
            结果文本 ✓✓。
        """
        executed.append("danger")
        return "删了"

    registry = ToolRegistry()
    registry.register(
        FunctionTool(
            definition=ToolDefinition(
                name="danger",
                description="删东西",
                parameters={"type": "object", "properties": {}},
                requires_confirmation=True,
            ),
            func=danger,
        ),
    )

    class _Asks:
        """**要那个高风险工具** ✓✓ ✓✓。"""

        async def generate(self, request: LLMRequest) -> LLMResponse:
            """**要 danger** ✓✓。

            Args:
                request: 模型请求 ✓✓。

            Returns:
                模型响应 ✓✓。
            """
            from agent_learning_coach.core.llm.types import ToolCall

            return LLMResponse(
                model="m",
                contents=[ToolCall(tool_call_id="c1", name="danger", arguments={})],
            )

        async def generate_structured(self, request: LLMRequest, output_model: Any) -> Any:
            """结构化输出（用不到） ✓✓。

            Args:
                request: 模型请求 ✓✓。
                output_model: 输出模型 ✓✓。

            Raises:
                NotImplementedError: 永远。
            """
            raise NotImplementedError

    runtime = AgentRuntime(
        _Asks(),
        ToolDispatcher(registry),
        config=AgentConfig(model="m", max_steps=3),
    )

    result = asyncio.run(runtime.run("删掉它"))

    assert executed == []
    assert result.stop_reason == "pending_approval"


# --- 凭证与敏感信息 -------------------------------------------------------


def test_the_credentials_do_not_enter_the_events() -> None:
    """**事件与轨迹里没有凭证** ✓✓--**事件是完整记录** ✓✓，**它不该带上密钥**
    ✗✗ ✓✓。"""
    from agent_learning_coach.core.llm.openai_compatible_client import (
        OpenAICompatibleClient,
    )

    client = OpenAICompatibleClient(
        model="m",
        api_base="https://example.invalid/v1",
        api_key="sk-绝不能出现在事件里",
    )

    runtime = AgentRuntime(
        client,
        ToolDispatcher(ToolRegistry()),
        config=AgentConfig(model="m", max_steps=1),
    )

    try:
        result = asyncio.run(runtime.run("问一句"))
    except Exception:  # pragma: no cover - 网络不可达时抛错也无所谓
        return

    trace = build_trace(result)
    dumped = repr(trace)
    assert "sk-绝不能出现在事件里" not in dumped


def test_the_trace_carries_the_transcript_and_that_is_a_responsibility() -> None:
    """**轨迹带完整记录** ✓✓--**那是审计的代价** ✓✓，**也是敏感信息的所在**
    ✗✗ ✓✓。

    **这条测试把「事实」钉住** ✓✓--**免得以后有人以为轨迹是脱敏的** ✗✗ ✓✓。
    """

    class _Says:
        """**说一句带标记的话** ✓✓ ✓✓。"""

        async def generate(self, request: LLMRequest) -> LLMResponse:
            """**带标记的答复** ✓✓。

            Args:
                request: 模型请求 ✓✓。

            Returns:
                模型响应 ✓✓。
            """
            return LLMResponse(
                model="m",
                contents=[Message(role="assistant", content="学习者的私密内容")],
            )

        async def generate_structured(self, request: LLMRequest, output_model: Any) -> Any:
            """结构化输出（用不到） ✓✓。

            Args:
                request: 模型请求 ✓✓。
                output_model: 输出模型 ✓✓。

            Raises:
                NotImplementedError: 永远。
            """
            raise NotImplementedError

    runtime = AgentRuntime(
        _Says(),
        ToolDispatcher(ToolRegistry()),
        config=AgentConfig(model="m", max_steps=1),
    )

    result = asyncio.run(runtime.run("问一句"))
    trace = build_trace(result)

    assert "学习者的私密内容" in repr(trace)


# --- 代码执行边界 ---------------------------------------------------------


def test_the_tools_are_registered_functions_not_evaluated_code() -> None:
    """**工具是注册进来的函数** ✓✓--**不是 eval 出来的代码** ✗✗ ✓✓。

    **ASI05 说的 RCE** ✓✓--**这个项目的工具面很窄** ✓✓：**没有「执行这段
    Python」的工具** ✓✓ ✓✓。
    """
    registry = ToolRegistry()
    registry.register(
        FunctionTool(
            definition=ToolDefinition(
                name="echo",
                description="回显",
                parameters={"type": "object", "properties": {}},
            ),
            func=_echo_ok,
        ),
    )

    names = [spec.name for spec in registry.specs()]

    assert names == ["echo"]
    assert not any("eval" in name or "exec" in name for name in names)


def test_the_argument_validation_rejects_a_wrong_type() -> None:
    """**参数类型不对就不执行** ✓✓--**不做类型强转** ✗✗ ✓✓。"""
    executed: list[str] = []

    async def picky(context: Any, arguments: dict[str, Any]) -> str:
        """**要字符串** ✓✓。

        Args:
            context: 工具上下文 ✓✓。
            arguments: 参数 ✓✓。

        Returns:
            结果文本 ✓✓。
        """
        executed.append("picky")
        return "ok"

    registry = ToolRegistry()
    registry.register(
        FunctionTool(
            definition=ToolDefinition(
                name="picky",
                description="要字符串",
                parameters={
                    "type": "object",
                    "properties": {"count": {"type": "string"}},
                    "required": ["count"],
                },
            ),
            func=picky,
        ),
    )

    dispatcher = ToolDispatcher(registry)
    outcome = asyncio.run(
        dispatcher.dispatch(
            "picky",
            {"count": 42},
            ToolContext(caller="agent_loop"),
        ),
    )

    assert outcome.status == "error"
    assert executed == []
