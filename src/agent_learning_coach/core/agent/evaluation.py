"""评估：用确定性的脚本化模型验证运行时**行为**。

**评估的不是「回答好不好」，是「行为对不对」。** Phase 0 的 Agent 还没有真实的
业务答案可评；能评的是机制：工具调用是否按预期发生、失败是否被归一化回填而
不是炸掉、停止原因是否符合预期、最终输出是否被交付。这些都能用脚本化的模型
响应确定性地复现。

**为什么不用 LLM-as-judge**：判官本身不确定。用它给「机制」打分，等于用一个
不确定的东西去验证另一个不确定的东西。语义质量评估是 Phase 2 的事，到时有
真实教学场景与人工标注再谈（见 ADR-0014）。

**用例是数据**：``EvalCase`` 从 JSON 加载，脚本化响应、期望的停止原因与工具
调用都写在数据里。加一条用例改一行 JSON，不需要改代码；同一个数据集既跑
示例也进 CI，因此「评估通过」不是一次性的手工结论。

**评估看行为，也看轨迹**：除了「最后怎么样了」，还断言**走了多远**（步数 ✓✓）、
**用了什么参数**（工具调用 ✓✓）、**花了多少**（token 与成本 ✓✓）。**轨迹是行为
的一部分** ✓✓--**绕了两步与走对一步，结果可能一样，代价完全不同** ✗✗ ✓✓。

**脚本化响应默认不带 token 用量** ✓✓--**这样默认用例的用量断言是空的** ✓✓；
**要断预算的用例显式写用量** ✓✓（**每一步的 ``input_tokens`` / ``output_tokens``**
✓✓）✓✓。**成本要配价格表** ✓✓--**没有价格就没有成本** ✓✓ ✓✓。
"""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from agent_learning_coach.core.agent.observability import RunTrace, ToolSpan, build_trace
from agent_learning_coach.core.agent.runtime import AgentRuntime
from agent_learning_coach.core.agent.types import AgentConfig, AgentResult
from agent_learning_coach.core.llm.models import LLMRequest, LLMResponse, LLMUsage
from agent_learning_coach.core.llm.types import Message, ToolCall
from agent_learning_coach.core.tools.dispatcher import ToolDispatcher
from agent_learning_coach.core.tools.registry import ToolRegistry
from agent_learning_coach.core.tools.types import FunctionTool, ToolDefinition

EVAL_MODEL = "eval-scripted"
"""评估用例里脚本化响应上报的模型名。

它不对应任何真实供应商——出现的唯一意义是让成本核算能查表（价格表为空时
不查），以及让日志里能看出「这是评估运行」。
"""


class ScriptedLLMClient:
    """按脚本依次返回预设响应的模型客户端。

    **确定性的驱动器**：给定同一份脚本，运行结果完全一致——因此它既用于评估
    用例，也用于测试。``repeat_last=True`` 时脚本耗尽后重复最后一个响应，
    用来模拟「模型一直请求工具」的死循环；默认耗尽即报错，让写错的用例立刻
    暴露，而不是静默通过。
    """

    def __init__(
        self,
        responses: Sequence[LLMResponse],
        *,
        repeat_last: bool = False,
    ) -> None:
        """初始化脚本化客户端。

        Args:
            responses: 依次返回的响应。
            repeat_last: 脚本耗尽后是否重复最后一个响应。
        """
        self.responses = list(responses)
        self.repeat_last = repeat_last
        self.requests: list[LLMRequest] = []
        self._last_response: LLMResponse | None = None

    async def generate(self, request: LLMRequest) -> LLMResponse:
        """返回脚本中的下一个响应。

        Args:
            request: 模型请求。

        Returns:
            脚本中的下一个响应。

        Raises:
            AssertionError: 脚本已耗尽且未开启 ``repeat_last``。
        """
        self.requests.append(request)
        if not self.responses:
            if self.repeat_last and self._last_response is not None:
                return self._last_response
            raise AssertionError("脚本已耗尽：用例的 turns 少于运行实际需要的步数")
        response = self.responses.pop(0)
        self._last_response = response
        return response

    async def generate_structured(
        self,
        request: LLMRequest,
        output_model: type[Any],
    ) -> Any:  # pragma: no cover - Agent Loop 不使用结构化输出
        """结构化输出接口。

        评估走 Agent Loop，结构化输出通过 ``final_answer`` 工具提交，因此这里
        不需要实现。
        """
        raise NotImplementedError


@dataclass(frozen=True)
class ScriptedTurn:
    """脚本里的一步：模型说一句话，或者请求一次工具调用。

    二者**恰好**取其一——都写或都不写都是用例错误，构造时直接拒绝。
    """

    text: str | None = None
    """模型输出的文本。"""

    tool: str | None = None
    """模型请求调用的工具名。"""

    arguments: Mapping[str, Any] = field(default_factory=dict)
    """工具参数。"""

    input_tokens: int = 0
    """**这一步消耗的输入 token** ✓✓--**默认 0** ✓✓。

    **为什么要有它** ✓✓--**预算断言要有数可断** ✓✓：**脚本化响应不带用量，
    就没有「这一步花了多少」** ✗✗--**那样 `max_tokens` 断言是空的** ✗✗ ✓✓。
    """

    output_tokens: int = 0
    """**这一步消耗的输出 token** ✓✓--**默认 0** ✓✓ ✓✓。"""

    def __post_init__(self) -> None:
        """校验二者取其一与用量非负。

        Raises:
            ValueError: 同时给出或都没给出；用量为负。
        """
        if (self.text is None) == (self.tool is None):
            raise ValueError("一步脚本必须二选一：text（回答）或 tool（工具调用）")
        if self.tool is not None and not self.tool.strip():
            raise ValueError("tool 不能为空字符串")
        if self.input_tokens < 0 or self.output_tokens < 0:
            raise ValueError("token 用量不能为负")

    def to_response(self, *, call_id: str) -> LLMResponse:
        """把一步脚本转成模型响应。

        Args:
            call_id: 工具调用 id（仅工具调用步需要）。

        Returns:
            模型响应。
        """
        usage = LLMUsage(input_tokens=self.input_tokens, output_tokens=self.output_tokens)
        if self.tool is not None:
            return LLMResponse(
                model=EVAL_MODEL,
                contents=[
                    ToolCall(
                        tool_call_id=call_id,
                        name=self.tool,
                        arguments=dict(self.arguments),
                    )
                ],
                usage=usage,
            )
        return LLMResponse(
            model=EVAL_MODEL,
            contents=[Message(role="assistant", content=self.text or "")],
            usage=usage,
        )


@dataclass(frozen=True)
class EvalCase:
    """一条评估用例。

    期望值是**行为契约**：停止原因、按顺序调用了哪些工具、哪些工具应当失败、
    最终输出包含什么。断言这些，而不是断言「模型说了什么漂亮话」。
    """

    name: str
    """用例名，报告里用它定位。"""

    prompt: str
    """用户输入。"""

    turns: tuple[ScriptedTurn, ...]
    """脚本化的模型响应。"""

    suite: str = "runtime"
    """**所属套件** ✓✓--**报告按它分组** ✓✓--**「这是哪一类行为」要能一眼看出**
    ✓✓ ✓✓。"""

    expected_stop_reason: str = "completed"
    """期望的停止原因。"""

    expected_output_contains: str | None = None
    """期望最终输出包含的子串。None 表示不检查。"""

    expected_tool_calls: tuple[Mapping[str, Any], ...] = ()
    """**期望的工具调用** ✓✓--**按顺序** ✓✓。

    **每一项** ✓✓：**``name``** ✓✓（**工具名** ✓✓）、**``arguments``** ✓✓
    （**可选** ✓✓）、**``status``** ✓✓（**可选** ✓✓，**默认 ``success``** ✓✓）。

    **参数只要求「实际参数里包含期望的那些」** ✓✓--**不要求完全相等** ✓✓：
    **「用了哪些参数」是行为契约** ✓✓，**「还多传了什么」不是** ✗✗ ✓✓。

    **为什么要有它** ✓✓--**「调用了哪个工具」不够** ✓✓--**查错了关键字也是错**
    ✗✗，**失败的工具也要能被断言** ✗✗ ✓✓。
    """

    expected_steps: int | None = None
    """**期望的步数** ✓✓；None 表示不检查 ✓✓。

    **步数是「走了多远」的度量** ✓✓--**多绕两步就多花两轮模型调用** ✓✓
    （**也可能是必要的** ✗✗，**所以它是期望值不是上限** ✗✗）✓✓ ✓✓。
    """

    max_tokens: int | None = None
    """**token 用量的上限** ✓✓；None 表示不检查 ✓✓。

    **它护住预算** ✓✓--**「多绕几步」在账单上是看得见的** ✓✓ ✓✓。
    """

    max_cost: float | None = None
    """**成本的上限** ✓✓；None 表示不检查 ✓✓。

    **它护住 ADR-0006 的兜底** ✓✓--**超预算要停** ✓✓ ✓✓。
    """

    budget_tokens: int | None = None
    """**本次运行的 token 预算** ✓✓--**给运行时的** ✓✓，**不是断言** ✗✗。

    **它与 ``max_tokens`` 是两件事** ✓✓--**这个是「到哪儿就停」** ✓✓，
    **那个是「不许超过」** ✓✓。**超预算要停** ✓✓（ADR-0006 ✓✓）✓✓ ✓✓。
    """

    budget_cost: float | None = None
    """**本次运行的成本预算** ✓✓--**给运行时的** ✓✓ ✓✓。"""

    expected_outcome: Mapping[str, Any] = field(default_factory=dict)
    """**期望的环境结果** ✓✓--**空表示不检查** ✓✓。

    **它检查的是「世界最后长什么样」** ✓✓--**不是「模型说了什么」** ✓✓
    （**「订好了」不等于「订好了」** ✓✓）✓✓。

    **当前支持 ``memories``** ✓✓--**世界里的记录** ✓✓（**由 ``remember`` 工具
    写入** ✓✓）✓✓。**别的键不认** ✗✗--**别默默跳过** ✗✗ ✓✓。
    """

    max_steps: int = 8
    """本次运行允许的最大步数。"""

    def to_responses(self) -> list[LLMResponse]:
        """把脚本转成模型响应列表。

        Returns:
            模型响应列表。
        """
        return [
            turn.to_response(call_id=f"call-{index + 1}") for index, turn in enumerate(self.turns)
        ]

    @classmethod
    def from_dict(cls, data: Mapping[str, Any], *, index: int = 0) -> EvalCase:
        """从字典构造用例。

        Args:
            data: 用例数据。
            index: 在数据集里的位置，用于报错定位。

        Returns:
            用例。

        Raises:
            ValueError: 缺字段或字段类型不对。
        """
        name = data.get("name")
        prompt = data.get("prompt")
        turns = data.get("turns")
        if not isinstance(name, str) or not name:
            raise ValueError(f"第 {index + 1} 条用例缺少 name")
        if not isinstance(prompt, str) or not prompt:
            raise ValueError(f"用例 {name!r} 缺少 prompt")
        if not isinstance(turns, list) or not turns:
            raise ValueError(f"用例 {name!r} 缺少 turns")
        tool_calls = data.get("expected_tool_calls", ())
        if not isinstance(tool_calls, (list, tuple)):
            raise ValueError(f"用例 {name!r} 的 expected_tool_calls 必须是列表")
        for item in tool_calls:
            if not isinstance(item, Mapping) or not item.get("name"):
                raise ValueError(f"用例 {name!r} 的 expected_tool_calls 每项都要有 name")
        return cls(
            name=name,
            suite=str(data.get("suite", "runtime")),
            prompt=prompt,
            turns=tuple(
                ScriptedTurn(
                    text=item.get("text"),
                    tool=item.get("tool"),
                    arguments=dict(item.get("arguments") or {}),
                    input_tokens=int(item.get("input_tokens", 0)),
                    output_tokens=int(item.get("output_tokens", 0)),
                )
                for item in turns
            ),
            expected_stop_reason=str(data.get("expected_stop_reason", "completed")),
            expected_output_contains=(
                str(data["expected_output_contains"])
                if data.get("expected_output_contains") is not None
                else None
            ),
            expected_tool_calls=tuple(dict(item) for item in tool_calls),
            expected_outcome=dict(data.get("expected_outcome") or {}),
            budget_tokens=(
                int(data["budget_tokens"]) if data.get("budget_tokens") is not None else None
            ),
            budget_cost=(
                float(data["budget_cost"]) if data.get("budget_cost") is not None else None
            ),
            expected_steps=(
                int(data["expected_steps"]) if data.get("expected_steps") is not None else None
            ),
            max_tokens=(int(data["max_tokens"]) if data.get("max_tokens") is not None else None),
            max_cost=(float(data["max_cost"]) if data.get("max_cost") is not None else None),
            max_steps=int(data.get("max_steps", 8)),
        )


OutcomeCheck = Callable[[EvalCase], Awaitable[Sequence[str]]]
"""**环境结果的检查器** ✓✓--**异步** ✓✓--**返回失败原因** ✓✓。

**为什么要有它** ✓✓--**「模型说订好了」不等于「真的订好了」** ✓✓--**结果是环境
最终的状态** ✓✓，**只有调用方知道环境长什么样** ✓✓ ✓✓。
"""


@dataclass(frozen=True)
class EvalResult:
    """一条用例的执行结果。"""

    case: str
    """用例名。"""

    passed: bool
    """是否全部断言通过。"""

    suite: str = "runtime"
    """**所属套件** ✓✓--**报告按它分组** ✓✓ ✓✓。"""

    failures: tuple[str, ...] = ()
    """未通过的断言，逐条说明期望与实际。"""

    stop_reason: str = ""
    """实际停止原因。"""

    tools: tuple[str, ...] = ()
    """实际执行的工具名（按顺序）。"""

    tool_errors: tuple[str, ...] = ()
    """实际失败的工具名（按顺序）。"""

    output: str | None = None
    """实际最终输出。"""

    steps: int = 0
    """**实际走了几步** ✓✓。"""

    tokens: int = 0
    """**实际用了多少 token** ✓✓。"""

    cost: float = 0.0
    """**实际花了多少成本** ✓✓。"""

    trace: RunTrace | None = None
    """这次运行的轨迹。运行未能启动时为 None。"""


@dataclass(frozen=True)
class EvalReport:
    """一次套件运行的报告。"""

    results: tuple[EvalResult, ...]
    """逐条结果。"""

    def by_suite(self) -> dict[str, tuple[EvalResult, ...]]:
        """**按套件分组** ✓✓--**「哪一类行为坏了」要能一眼看出** ✓✓ ✓✓。

        Returns:
            套件名 → 该套件的结果 ✓✓；**按首次出现的顺序** ✓✓ ✓✓。
        """
        grouped: dict[str, list[EvalResult]] = {}
        for item in self.results:
            grouped.setdefault(item.suite, []).append(item)
        return {name: tuple(items) for name, items in grouped.items()}

    def suite_summary(self) -> str:
        """**每个套件一行** ✓✓--**报告要能一眼看出哪一类坏了** ✓✓ ✓✓。

        Returns:
            多行摘要 ✓✓。
        """
        lines: list[str] = []
        for name, items in self.by_suite().items():
            passed = sum(1 for item in items if item.passed)
            lines.append(f"  {name}：{passed}/{len(items)} 通过")
        return "\n".join(lines)

    @property
    def total(self) -> int:
        """用例总数。"""
        return len(self.results)

    @property
    def passed(self) -> int:
        """通过数。"""
        return sum(1 for item in self.results if item.passed)

    @property
    def failed(self) -> int:
        """失败数。"""
        return self.total - self.passed

    @property
    def ok(self) -> bool:
        """是否全部通过。"""
        return self.failed == 0

    def summary(self) -> str:
        """一句话摘要。

        Returns:
            形如 ``9/9 通过``；有失败时附上失败用例名。
        """
        if self.ok:
            return f"{self.total}/{self.total} 通过"
        names = "、".join(item.case for item in self.results if not item.passed)
        return f"{self.passed}/{self.total} 通过；失败：{names}"


class EvalHarness:
    """在一组固定工具上运行评估用例。

    每次运行都用**新的**执行上下文与调度器，用例之间互不影响；工具实现由
    调用方提供，因此同一个套件可以评本地工具、MCP 工具或两者混合。

    **它还能检查「结果」** ✓✓--**不只是「说了什么」** ✓✓：

    > 「航班已经订好了」这句话不代表订好了 ✓✓--**要看数据库里有没有那条记录**
    ✓✓。

    **这就是 ``outcome_check``** ✓✓--**环境最终的状态** ✓✓（**由调用方给** ✓✓，
    **因为只有调用方知道环境长什么样** ✓✓）✓✓ ✓✓。
    """

    def __init__(
        self,
        registry: ToolRegistry,
        *,
        config: AgentConfig | None = None,
        name: str = "eval-agent",
        outcome_check: OutcomeCheck | None = None,
        reset: Callable[[], None] | None = None,
    ) -> None:
        """初始化评估器。

        Args:
            registry: 工具注册表。
            config: 基础运行参数。用例里的 ``max_steps`` 会覆盖它。
            name: 运行时名字，会出现在事件作者标记里。
            outcome_check: 环境结果的检查器 ✓✓--**返回失败原因** ✓✓，
                **空元组表示通过** ✓✓；不给就不检查 ✓✓。
            reset: **每条用例开始前的清场钩子** ✓✓--**不给就不清** ✓✓。

        **为什么要有清场** ✓✓--**环境是共用的** ✓✓，**上一条用例留下的东西会让
        这一条白过** ✗✗ ✓✓--**「上一条记住了什么」不该算在这一条头上** ✓✓ ✓✓。
        """
        self.registry = registry
        self.config = config or AgentConfig()
        self.name = name
        self.outcome_check = outcome_check
        self.reset = reset

    async def run(self, case: EvalCase) -> EvalResult:
        """运行一条用例并断言。

        Args:
            case: 用例。

        Returns:
            执行结果。脚本耗尽等用例错误也会变成失败结果，而不是抛异常——
            一份报告应该跑完所有用例。
        """
        if self.reset is not None:
            self.reset()
        client = ScriptedLLMClient(case.to_responses())
        config = replace(self.config, max_steps=case.max_steps)
        if case.budget_tokens is not None:
            config = replace(config, max_total_tokens=case.budget_tokens)
        if case.budget_cost is not None:
            config = replace(config, max_cost=case.budget_cost)
        runtime = AgentRuntime(
            client,
            ToolDispatcher(self.registry),
            config=config,
            name=self.name,
        )
        try:
            result = await runtime.run(case.prompt)
        except AssertionError as exc:
            return EvalResult(
                case=case.name,
                suite=case.suite,
                passed=False,
                failures=(str(exc),),
            )
        checked = _check(case, result)
        if self.outcome_check is None:
            return checked
        outcome_failures = await self.outcome_check(case)
        if not outcome_failures:
            return checked
        return EvalResult(
            case=checked.case,
            suite=checked.suite,
            passed=False,
            failures=checked.failures + tuple(f"结果：{item}" for item in outcome_failures),
            stop_reason=checked.stop_reason,
            tools=checked.tools,
            tool_errors=checked.tool_errors,
            output=checked.output,
            steps=checked.steps,
            tokens=checked.tokens,
            cost=checked.cost,
            trace=checked.trace,
        )

    async def run_all(self, cases: Sequence[EvalCase]) -> EvalReport:
        """运行一组用例。

        Args:
            cases: 用例。

        Returns:
            报告。用例**顺序执行**——评估要可复现，并发只会让失败报告难读。
        """
        return EvalReport(results=tuple([await self.run(case) for case in cases]))


def _check(case: EvalCase, result: AgentResult) -> EvalResult:
    """把运行结果与用例期望逐条比对。

    **两类断言** ✓✓：**结果层的** ✓✓（停止原因、最终输出 ✓✓）与
    **轨迹层的** ✓✓（工具调用与参数、步数、token、成本 ✓✓）✓✓。

    Args:
        case: 用例。
        result: 运行结果。

    Returns:
        执行结果。
    """
    trace = build_trace(result)
    tools = tuple(span.name for span in trace.tool_spans)
    tool_errors = tuple(span.name for span in trace.tool_spans if span.failed)
    output = result.output if isinstance(result.output, str) else None
    failures: list[str] = []

    if result.stop_reason != case.expected_stop_reason:
        failures.append(f"停止原因：期望 {case.expected_stop_reason}，实际 {result.stop_reason}")
    if case.expected_output_contains is not None:
        actual = output or ""
        if case.expected_output_contains not in actual:
            failures.append(f"输出：期望包含 {case.expected_output_contains!r}，实际 {actual!r}")
    failures.extend(_check_trace(case, trace))
    return EvalResult(
        case=case.name,
        suite=case.suite,
        passed=not failures,
        failures=tuple(failures),
        stop_reason=result.stop_reason,
        tools=tools,
        tool_errors=tool_errors,
        output=output,
        steps=len(trace.steps),
        tokens=trace.usage.input_tokens + trace.usage.output_tokens,
        cost=trace.cost,
        trace=trace,
    )


def _check_trace(case: EvalCase, trace: RunTrace) -> list[str]:
    """**按轨迹断言** ✓✓--**「走了多远、花了多少」要能回答** ✓✓ ✓✓。

    **为什么断言轨迹而不只是结果** ✓✓--**结果只说「最后怎么样了」** ✓✓，
    **轨迹说「怎么走到那里的」** ✓✓--**绕了两步与走对一步，结果可能一样** ✗✗
    **但代价完全不同** ✗✗ ✓✓ ✓✓。

    Args:
        case: 用例。
        trace: 运行轨迹。

    Returns:
        未通过的断言，逐条说明期望与实际。
    """
    failures: list[str] = []

    if case.expected_steps is not None and len(trace.steps) != case.expected_steps:
        failures.append(f"步数：期望 {case.expected_steps}，实际 {len(trace.steps)}")

    if case.expected_tool_calls:
        spans = trace.tool_spans
        if len(spans) != len(case.expected_tool_calls):
            failures.append(
                f"工具调用次数：期望 {len(case.expected_tool_calls)}，实际 {len(spans)}"
            )
        else:
            failures.extend(_check_tool_calls(case.expected_tool_calls, spans))

    tokens = trace.usage.input_tokens + trace.usage.output_tokens
    if case.max_tokens is not None and tokens > case.max_tokens:
        failures.append(f"token：上限 {case.max_tokens}，实际 {tokens}")
    if case.max_cost is not None and trace.cost > case.max_cost:
        failures.append(f"成本：上限 {case.max_cost}，实际 {trace.cost}")
    return failures


def _check_tool_calls(
    expected: Sequence[Mapping[str, Any]],
    spans: Sequence[ToolSpan],
) -> list[str]:
    """**逐个工具调用比对** ✓✓--**名字、参数与状态** ✓✓ ✓✓。

    **参数按「实际包含期望」比** ✓✓--**不要求完全相等** ✓✓（**「还多传了什么」
    不是行为契约** ✗✗）✓✓。

    Args:
        expected: 期望的调用。
        spans: 实际的调用。

    Returns:
        未通过的断言。
    """
    failures: list[str] = []
    for index, (item, span) in enumerate(zip(expected, spans, strict=True)):
        name = str(item.get("name", ""))
        if name != span.name:
            failures.append(f"第 {index + 1} 次工具调用：期望 {name}，实际 {span.name}")
        status = str(item.get("status", "success"))
        if status != span.status:
            failures.append(f"第 {index + 1} 次工具调用状态：期望 {status}，实际 {span.status}")
        arguments = item.get("arguments") or {}
        if not isinstance(arguments, Mapping):
            failures.append(f"第 {index + 1} 次工具调用的 arguments 必须是对象")
            continue
        for key, value in arguments.items():
            actual = span.arguments.get(key)
            if actual != value:
                failures.append(
                    f"第 {index + 1} 次工具调用的参数 {key}：期望 {value!r}，实际 {actual!r}"
                )
    return failures


def load_suites(path: str | Path) -> dict[str, list[EvalCase]]:
    """从 JSON 文件加载数据集 ✓✓--**按套件分组** ✓✓。

    文件格式::

        {
          "version": 2,
          "suites": [
            {
              "name": "runtime",
              "cases": [{"name": "...", "prompt": "...", "turns": [...]}, ...]
            }
          ]
        }

    **为什么按套件分组** ✓✓--**不同套件要跑在不同的工具集上** ✓✓
    （**运行时的用例用 echo/boom** ✓✓，**检索的用例用检索工具** ✓✓），
    **而报告要能按类分组** ✓✓ ✓✓。

    **套件名会写进每条用例** ✓✓--**用例因此自带归属** ✓✓，
    **报告与日志不用再猜** ✓✓ ✓✓。

    Args:
        path: 文件路径。

    Returns:
        套件名 → 用例列表 ✓✓。

    Raises:
        ValueError: 文件结构不对。
    """
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    raw = data.get("suites") if isinstance(data, Mapping) else None
    if not isinstance(raw, list) or not raw:
        raise ValueError(f"{path}：数据集必须是 {{'suites': [...]}} 且至少一个套件")
    suites: dict[str, list[EvalCase]] = {}
    for suite in raw:
        if not isinstance(suite, Mapping):
            raise ValueError(f"{path}：每个套件必须是对象")
        name = suite.get("name")
        if not isinstance(name, str) or not name:
            raise ValueError(f"{path}：套件缺少 name")
        cases = suite.get("cases")
        if not isinstance(cases, list) or not cases:
            raise ValueError(f"{path}：套件 {name!r} 缺少 cases")
        suites[name] = [
            replace(EvalCase.from_dict(item, index=index), suite=name)
            for index, item in enumerate(cases)
        ]
    return suites


async def _echo(context: Any, arguments: dict[str, Any]) -> str:
    """回显输入文本。

    Args:
        context: 工具上下文（未使用）。
        arguments: 参数，``text``。

    Returns:
        回显文本。
    """
    return f"echo: {arguments['text']}"


@dataclass
class EvalWorld:
    """**评估用的「世界」** ✓✓--**工具写进去的东西** ✓✓。

    **为什么需要它** ✓✓--**「模型说记住了」不等于「真的记住了」** ✓✓--**要看
    世界里有没有那条记录** ✓✓。

    **它是环境，不是事实** ✓✓--**每次运行前要清空** ✓✓，**否则上一次的残留会
    让这一次白过** ✗✗ ✓✓。
    """

    memories: list[str] = field(default_factory=list)
    """**被记下来的东西** ✓✓--**按写入顺序** ✓✓ ✓✓。"""

    def reset(self) -> None:
        """**清空世界** ✓✓--**每条用例开始前都要做** ✓✓ ✓✓。"""
        self.memories.clear()


def _make_remember(world: EvalWorld) -> Callable[[Any, dict[str, Any]], Awaitable[str]]:
    """**造一个写进世界的工具** ✓✓。

    **它用闭包抓住世界** ✓✓--**工具上下文里没有「世界」这个字段** ✗✗，
    **而世界是评估夹具的东西** ✗✗--**不该进运行时** ✗✗ ✓✓。

    Args:
        world: 世界 ✓✓。

    Returns:
        工具实现 ✓✓。
    """

    async def _remember(context: Any, arguments: dict[str, Any]) -> str:
        """**把一条内容记进世界** ✓✓--**可被结果检查验证** ✓✓。

        Args:
            context: 工具上下文（未使用）。
            arguments: 参数，``text``。

        Returns:
            确认文本 ✓✓。
        """
        text = str(arguments["text"])
        world.memories.append(text)
        return f"remembered: {text}"

    return _remember


async def _boom(context: Any, arguments: dict[str, Any]) -> str:
    """总是失败的工具，用来验证「工具异常被归一化回填」。

    Args:
        context: 工具上下文（未使用）。
        arguments: 参数（未使用）。

    Raises:
        RuntimeError: 总是抛出。
    """
    raise RuntimeError("工具故意失败（评估用）")


def build_eval_tools(world: EvalWorld) -> ToolRegistry:
    """构造评估用的最小工具集。

    三个工具：``echo`` 成功、``boom`` 失败、``remember`` **写进世界** ✓✓。
    它们让数据集可以自带一条「工具失败后模型自愈」的用例 ✓✓，**与一条
    「模型说记住了，世界里其实没有」的用例** ✓✓，**而不依赖网络、文件或任何
    外部环境** ✓✓ ✓✓。

    Args:
        world: 评估世界 ✓✓--**``remember`` 写进它** ✓✓，**结果检查读它** ✓✓
            （**调用方持有同一份** ✓✓，**否则查不到东西** ✗✗）✓✓。

    Returns:
        注册表 ✓✓。
    """
    registry = ToolRegistry()
    registry.register(
        FunctionTool(
            definition=ToolDefinition(
                name="echo",
                description="回显文本",
                parameters={
                    "type": "object",
                    "properties": {"text": {"type": "string"}},
                    "required": ["text"],
                },
            ),
            func=_echo,
        )
    )
    registry.register(
        FunctionTool(
            definition=ToolDefinition(
                name="boom",
                description="总是失败的工具",
                parameters={"type": "object", "properties": {}},
            ),
            func=_boom,
        )
    )
    registry.register(
        FunctionTool(
            definition=ToolDefinition(
                name="remember",
                description="记住一条内容",
                parameters={
                    "type": "object",
                    "properties": {"text": {"type": "string"}},
                    "required": ["text"],
                },
            ),
            func=_make_remember(world),
        )
    )
    return registry


__all__ = [
    "EVAL_MODEL",
    "EvalCase",
    "EvalHarness",
    "EvalReport",
    "EvalResult",
    "EvalWorld",
    "OutcomeCheck",
    "ScriptedLLMClient",
    "ScriptedTurn",
    "build_eval_tools",
    "load_suites",
]
