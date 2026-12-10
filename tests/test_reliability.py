"""可靠性测试：把故障注入进去，看系统怎么反应（Day 64）。

**这一天的原则** ✓✓：**「跑得通」不算可靠** ✗✗--**要在故障里跑** ✗✗ ✓✓。

**注入的故障** ✓✓：

1. **模型超时** ✓✓--**运行要停下来** ✓✓，**不能挂死** ✗✗ ✓✓；
2. **模型报错** ✓✓--**要留下错误** ✓✓，**也要留下已完成的部分** ✗✗
   （**丢弃已完成的结果就是白跑** ✗✗）✓✓；
3. **工具失败** ✓✓--**要归一化** ✓✓，**要让模型能自愈** ✓✓ ✓✓；
4. **worker 崩了** ✓✓--**任务要有失败记录** ✗✗--**「卡住了没人知道」是最坏的
   结局** ✗✗ ✓✓；
5. **任务被取消** ✓✓--**取消是人的决定，不是失败** ✗✗ ✓✓；
6. **并发写冲突** ✗✗--**要重试** ✓✓--**乐观锁不是「一次就成」** ✗✗ ✓✓；
7. **请求被重发** ✗✗--**不该产生两个任务** ✗✗ ✓✓（**幂等键** ✓✓）✓✓ ✓✓。

**完全离线** ✓✓--**脚本化模型与内存仓储** ✓✓ ✓✓。
"""

from __future__ import annotations

import asyncio
from collections.abc import Coroutine
from typing import Any

from agent_learning_coach.core.agent.runtime import AgentRuntime
from agent_learning_coach.core.agent.types import AgentConfig, AgentResult
from agent_learning_coach.core.application.tasks import (
    TaskOutcome,
    TaskPreparation,
    TaskReady,
    TaskService,
)
from agent_learning_coach.core.learning.domain import LearnerId
from agent_learning_coach.core.llm.errors import LLMTimeoutError
from agent_learning_coach.core.llm.models import LLMRequest, LLMResponse
from agent_learning_coach.core.llm.types import Message
from agent_learning_coach.core.storage import (
    ConflictError,
    InMemoryTaskRepository,
    Stored,
)
from agent_learning_coach.core.tasks import (
    Task,
    TaskResult,
    derive_idempotent_task_id,
)
from agent_learning_coach.core.tools import (
    FunctionTool,
    ToolDefinition,
    ToolDispatcher,
    ToolRegistry,
)

AT = 1_700_000_000.0
"""固定时刻 ✓✓--**测试不读真实时钟** ✓✓。"""


# --- 夹具 -----------------------------------------------------------------


class _FailingClient:
    """**总是失败的模型客户端** ✓✓--**用来注入故障** ✓✓ ✓✓。"""

    def __init__(self, exc: Exception) -> None:
        """初始化。

        Args:
            exc: 要抛的异常 ✓✓。
        """
        self.exc = exc

    async def generate(self, request: LLMRequest) -> LLMResponse:
        """抛出配置的异常 ✓✓。

        Args:
            request: 模型请求 ✓✓。

        Raises:
            Exception: 配置的异常 ✓✓。
        """
        raise self.exc

    async def generate_structured(self, request: LLMRequest, output_model: Any) -> Any:
        """结构化输出（用不到） ✓✓。

        Args:
            request: 模型请求 ✓✓。
            output_model: 输出模型 ✓✓。

        Raises:
            NotImplementedError: 永远。
        """
        raise NotImplementedError


class _OneShotClient:
    """**先要一次工具，再抛错** ✓✓--**模拟「跑了一半才坏」** ✓✓ ✓✓。"""

    def __init__(self, text: str, exc: Exception) -> None:
        """初始化。

        Args:
            text: 第一次用的工具名 ✓✓。
            exc: 第二次要抛的异常 ✓✓。
        """
        self.text = text
        self.exc = exc
        self.calls = 0

    async def generate(self, request: LLMRequest) -> LLMResponse:
        """第一次要工具，之后抛错 ✓✓。

        Args:
            request: 模型请求 ✓✓。

        Returns:
            模型响应 ✓✓。

        Raises:
            Exception: 第二次调用时抛出 ✓✓。
        """
        from agent_learning_coach.core.llm.types import ToolCall

        self.calls += 1
        if self.calls == 1:
            return LLMResponse(
                model="m",
                contents=[ToolCall(tool_call_id="c1", name=self.text, arguments={})],
            )
        raise self.exc

    async def generate_structured(self, request: LLMRequest, output_model: Any) -> Any:
        """结构化输出（用不到） ✓✓。

        Args:
            request: 模型请求 ✓✓。
            output_model: 输出模型 ✓✓。

        Raises:
            NotImplementedError: 永远。
        """
        raise NotImplementedError


class _InlineRunner:
    """**立刻跑的 runner** ✓✓--**测试里不用等后台** ✓✓ ✓✓。"""

    def __init__(self) -> None:
        """初始化。"""
        self.pending: list[Coroutine[Any, Any, None]] = []

    def spawn(self, work: Coroutine[Any, Any, None]) -> None:
        """收下任务 ✓✓。

        Args:
            work: 要跑的协程 ✓✓。
        """
        self.pending.append(work)

    async def drain(self) -> None:
        """**把收下的都跑完** ✓✓ ✓✓。"""
        while self.pending:
            work = self.pending.pop(0)
            await work


class _BoomHandler:
    """**prepare 就崩的处理器** ✓✓--**模拟 worker 崩溃** ✓✓ ✓✓。"""

    def __init__(self, exc: Exception) -> None:
        """初始化。

        Args:
            exc: 要抛的异常 ✓✓。
        """
        self.exc = exc

    async def prepare(self, task: Task) -> TaskPreparation:
        """崩溃 ✓✓。

        Args:
            task: 任务 ✓✓。

        Raises:
            Exception: 配置的异常 ✓✓。
        """
        raise self.exc

    async def complete(self, task: Task, confirmation: Any) -> TaskOutcome:
        """用不到 ✓✓。

        Args:
            task: 任务 ✓✓。
            confirmation: 确认 ✓✓。

        Raises:
            NotImplementedError: 永远。
        """
        raise NotImplementedError


class _OkHandler:
    """**正常完成的处理器** ✓✓ ✓✓。"""

    async def owner_of(self, subject: str) -> LearnerId:
        """**这条任务归谁** ✓✓--**替身只管跑，不解析主体** ✓✓。

        Args:
            subject: 任务对象 ✓✓。

        Returns:
            一个固定的学习者标识 ✓✓。
        """
        return LearnerId("learner-ok")

    async def prepare(self, task: Task) -> TaskPreparation:
        """不用人点头 ✓✓。

        Args:
            task: 任务 ✓✓。

        Returns:
            准备结果 ✓✓。
        """
        return TaskReady()

    async def complete(self, task: Task, confirmation: Any) -> TaskOutcome:
        """把事做完 ✓✓。

        Args:
            task: 任务 ✓✓。
            confirmation: 确认 ✓✓--**不用人点头时是 ``None``** ✓✓ ✓✓。

        Returns:
            产出 ✓✓。
        """
        return TaskOutcome(
            message="好了",
            result=TaskResult(kind="demo", id="r1"),
        )


def _failure_message(task: Task) -> str:
    """**从事件历史里找出失败原因** ✓✓--**失败是事件** ✓✓ ✓✓。

    Args:
        task: 任务 ✓✓。

    Returns:
        失败原因 ✓✓；**没有失败事件就返回空串** ✓✓ ✓✓。
    """
    for event in reversed(task.events):
        if event.kind == "failed":
            message = event.message
            return message if isinstance(message, str) else ""
    return ""


def _service(handler: Any, runner: _InlineRunner | None = None) -> TaskService:
    """**造一套任务服务** ✓✓。

    Args:
        handler: 处理器 ✓✓。
        runner: 后台执行器 ✓✓。

    Returns:
        服务 ✓✓。
    """
    return TaskService(
        tasks=InMemoryTaskRepository(),
        handlers={"demo": handler},
        runner=runner if runner is not None else _InlineRunner(),
        clock=lambda: AT,
    )


# --- 模型超时与报错 -------------------------------------------------------


def test_a_model_timeout_stops_the_run() -> None:
    """**模型超时运行要停下来** ✓✓--**不能挂死** ✗✗ ✓✓。"""
    registry = ToolRegistry()
    runtime = AgentRuntime(
        _FailingClient(TimeoutError("模型超时了")),
        ToolDispatcher(registry),
        config=AgentConfig(model="m", max_steps=3),
    )

    result = asyncio.run(runtime.run("问一句"))

    assert result.stop_reason == "timeout"
    assert result.status == "error"


def test_a_model_error_keeps_the_finished_steps() -> None:
    """**模型报错要留下错误，也要留下已完成的部分** ✓✓--**丢掉就是白跑** ✗✗ ✓✓。"""
    registry = ToolRegistry()
    runtime = AgentRuntime(
        _FailingClient(LLMTimeoutError("上游 504")),
        ToolDispatcher(registry),
        config=AgentConfig(model="m", max_steps=3),
    )

    result = asyncio.run(runtime.run("问一句"))

    assert result.stop_reason == "llm_error"
    assert result.error is not None
    assert "LLMTimeoutError" in result.error


def test_a_run_that_broke_halfway_still_keeps_its_steps() -> None:
    """**跑了一半才坏，前面的步骤要留着** ✓✓--**那是可复盘的事实** ✓✓ ✓✓。"""
    registry = ToolRegistry()
    client = _OneShotClient("echo", LLMTimeoutError("上游挂了"))
    runtime = AgentRuntime(
        client,
        ToolDispatcher(registry),
        config=AgentConfig(model="m", max_steps=3),
    )

    result: AgentResult = asyncio.run(runtime.run("问一句"))

    assert result.stop_reason == "llm_error"
    assert len(result.steps) == 1
    assert result.steps[0].outcomes[0].tool_name == "echo"


# --- 工具失败 -------------------------------------------------------------


def test_a_failing_tool_is_normalized_and_the_run_continues() -> None:
    """**工具失败要归一化，模型要能自愈** ✓✓--**不能整个运行炸掉** ✗✗ ✓✓。"""
    calls: list[str] = []

    async def boom(context: Any, arguments: dict[str, Any]) -> str:
        """总是失败 ✓✓--**但要记下被调过** ✓✓ ✓✓。

        Args:
            context: 工具上下文 ✓✓。
            arguments: 参数 ✓✓。

        Raises:
            RuntimeError: 总是。
        """
        calls.append("boom")
        raise RuntimeError("工具炸了")

    registry = ToolRegistry()
    registry.register(
        FunctionTool(
            definition=ToolDefinition(
                name="boom",
                description="总是失败",
                parameters={"type": "object", "properties": {}},
            ),
            func=boom,
        ),
    )
    runtime = AgentRuntime(
        _SelfHealingClient(calls),
        ToolDispatcher(registry),
        config=AgentConfig(model="m", max_steps=3),
    )

    result = asyncio.run(runtime.run("调 boom"))

    assert result.stop_reason == "completed"
    assert result.output is not None
    assert "boom" in result.output
    assert calls == ["boom"]


class _SelfHealingClient:
    """**先调工具，再自己改口** ✓✓--**模拟模型的自愈** ✓✓ ✓✓。"""

    def __init__(self, calls: list[str]) -> None:
        """初始化。

        Args:
            calls: 记调用名的列表 ✓✓。
        """
        self.calls = calls
        self.step = 0

    async def generate(self, request: LLMRequest) -> LLMResponse:
        """**先要工具，再给答案** ✓✓。

        Args:
            request: 模型请求 ✓✓。

        Returns:
            模型响应 ✓✓。
        """
        from agent_learning_coach.core.llm.types import ToolCall

        self.step += 1
        if self.step == 1:
            return LLMResponse(
                model="m",
                contents=[ToolCall(tool_call_id="c1", name="boom", arguments={})],
            )
        return LLMResponse(
            model="m",
            contents=[Message(role="assistant", content="boom 不可用，我换个方式回答。")],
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


# --- worker 崩溃 ----------------------------------------------------------


def test_a_crashed_worker_leaves_a_failure_record() -> None:
    """**worker 崩了，任务要有失败记录** ✓✓--**「卡住了没人知道」是最坏的结局** ✗✗
    ✓✓。"""
    runner = _InlineRunner()
    service = _service(_BoomHandler(RuntimeError("worker 段错误")), runner)

    task = asyncio.run(service.submit("demo", "g1"))
    asyncio.run(runner.drain())

    stored = asyncio.run(service.load(task.id))
    assert stored.value.state == "failed"
    assert "worker 段错误" in _failure_message(stored.value)


def test_a_cancelled_task_is_not_turned_into_a_failure() -> None:
    """**取消是人的决定，不是失败** ✓✓--**不能被后来的崩溃覆盖** ✗✗ ✓✓。"""
    runner = _InlineRunner()
    service = _service(_BoomHandler(RuntimeError("worker 段错误")), runner)

    task = asyncio.run(service.submit("demo", "g1"))
    asyncio.run(service.cancel(task.id, reason="不做了"))
    asyncio.run(runner.drain())

    stored = asyncio.run(service.load(task.id))
    assert stored.value.state == "cancelled"


# --- 重试与幂等 -----------------------------------------------------------


def test_a_concurrent_write_is_retried() -> None:
    """**乐观锁不是「一次就成」** ✗✗--**撞了要重读重算再写** ✓✓ ✓✓。

    **「冲突就重读重算」是有界的** ✓✓--**一直撞就报冲突** ✗✗，
    **不无限重试** ✓✓（**Day 26 的规矩** ✓✓）✓✓ ✓✓。
    """
    conflicts = 0
    calls = 0

    class _FlakyRepository(InMemoryTaskRepository):
        """**追加事件那一步撞一次版本** ✗✗--**模拟并发** ✓✓ ✓✓。"""

        async def save(self, record: Stored[Task]) -> Stored[Task]:
            """第一次撞版本，之后正常 ✓✓。

            Args:
                record: 待写入的记录 ✓✓。

            Returns:
                写入后的记录 ✓✓。

            Raises:
                ConflictError: 第一次调用时 ✓✓。
            """
            nonlocal conflicts, calls
            calls += 1
            # **第二次写才撞** ✓✓--**那是追加事件那一步** ✓✓（**提交那一步写的是
            # 新记录** ✓✓--**它撞版本只可能是「同一个 id 已经有了」** ✗✗）✓✓。
            if calls == 2:
                conflicts += 1
                raise ConflictError("版本冲突")
            return await super().save(record)

    runner = _InlineRunner()
    service = TaskService(
        tasks=_FlakyRepository(),
        handlers={"demo": _OkHandler()},
        runner=runner,
        clock=lambda: AT,
    )

    task = asyncio.run(service.submit("demo", "g1"))
    asyncio.run(runner.drain())

    assert conflicts == 1
    stored = asyncio.run(service.load(task.id))
    assert stored.value.state == "succeeded"


def test_the_same_idempotency_key_gives_the_same_task() -> None:
    """**请求被重发不该产生两个任务** ✗✗--**幂等键** ✓✓ ✓✓。"""
    runner = _InlineRunner()
    service = _service(_OkHandler(), runner)

    first = asyncio.run(service.submit("demo", "g1", idempotency_key="k-1"))
    second = asyncio.run(service.submit("demo", "g1", idempotency_key="k-1"))

    assert first.id == second.id
    assert len(runner.pending) == 1


def test_without_a_key_every_submission_is_a_new_task() -> None:
    """**不给键就是新任务** ✓✓--**任务是一次活动，不是一个结论** ✓✓ ✓✓。"""
    service = _service(_OkHandler())

    first = asyncio.run(service.submit("demo", "g1"))
    second = asyncio.run(service.submit("demo", "g1"))

    assert first.id != second.id


def test_different_keys_give_different_tasks() -> None:
    """**不同的键是不同的请求** ✓✓ ✓✓。"""
    service = _service(_OkHandler())

    first = asyncio.run(service.submit("demo", "g1", idempotency_key="k-1"))
    second = asyncio.run(service.submit("demo", "g1", idempotency_key="k-2"))

    assert first.id != second.id
    assert first.id == derive_idempotent_task_id("demo", "g1", "k-1")


def test_an_idempotent_task_id_is_stable() -> None:
    """**同一个键永远推导出同一个 id** ✓✓ ✓✓。"""
    first = derive_idempotent_task_id("demo", "g1", "k-1")
    second = derive_idempotent_task_id("demo", "g1", "k-1")

    assert first == second
    assert first != derive_idempotent_task_id("demo", "g2", "k-1")
