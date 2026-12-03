"""Agent 评估集的测试：整套跑一遍，套件与断言都要守住。

**为什么要有这个文件** ✓✓--**评估集本身是数据** ✓✓，**数据也会过期** ✓✓：
**代码改了而用例没改，评估就是自欺欺人** ✗✗ ✓✓。

**跑的是全部套件** ✓✓--**运行时、工具调用、检索、预算、记忆** ✓✓--**而不只是
那个最老的 runtime 套件** ✓✓ ✓✓。

**完全离线** ✓✓--**哈希嵌入 + 内存向量库** ✓✓，**不联网、不连数据库** ✓✓ ✓✓。
"""

from __future__ import annotations

import asyncio
from pathlib import Path

from agent_learning_coach.core.agent import (
    AgentConfig,
    EvalCase,
    EvalHarness,
    EvalWorld,
    TokenPrice,
    build_eval_tools,
    load_suites,
)
from agent_learning_coach.core.agent.evaluation import EVAL_MODEL, OutcomeCheck
from agent_learning_coach.core.rag import (
    HashingEmbedder,
    InMemoryVectorStore,
    RetrieveKnowledgeTool,
    SearchCourseMaterialTool,
    VectorRetriever,
    ingest_directory,
)
from agent_learning_coach.core.tools import ToolRegistry

DATA = Path(__file__).resolve().parents[1] / "evals" / "agent.json"
MATERIALS = Path(__file__).resolve().parents[1] / "tests" / "data" / "materials"

PRICES = {EVAL_MODEL: TokenPrice(input_per_1k=0.01, output_per_1k=0.02)}
"""**价格表** ✓✓--**没有价格就没有成本** ✓✓，**而预算套件要断成本** ✓✓ ✓✓。"""


async def _rag_registry() -> ToolRegistry:
    """**造检索工具集** ✓✓--**真的去查测试语料** ✓✓。

    Returns:
        注册表 ✓✓。
    """
    store = InMemoryVectorStore()
    embedder = HashingEmbedder(dimension=256)
    await ingest_directory(MATERIALS, store, embedder)
    retriever = VectorRetriever(store, embedder, top_k=3)
    registry = ToolRegistry()
    registry.register(SearchCourseMaterialTool(retriever))
    registry.register(RetrieveKnowledgeTool(store))
    return registry


def _outcome_check(world: EvalWorld) -> OutcomeCheck:
    """**结果检查器** ✓✓--**看世界最后长什么样** ✓✓。"""

    async def check(case: EvalCase) -> tuple[str, ...]:
        failures: list[str] = []
        for key, expected in case.expected_outcome.items():
            if key == "memories":
                if list(world.memories) != list(expected):
                    failures.append(f"世界里的记录：期望 {list(expected)}，实际 {world.memories}")
            else:
                failures.append(f"不认识的果断言：{key}")
        return tuple(failures)

    return check


async def _run_suite(name: str, cases: list[EvalCase]) -> EvalHarness:
    """**跑一个套件** ✓✓--**每条用例前清空世界** ✓✓。

    Args:
        name: 套件名 ✓✓。
        cases: 用例 ✓✓。

    Returns:
        跑完的 harness ✓✓。
    """
    world = EvalWorld()
    registry = await _rag_registry() if name == "rag" else build_eval_tools(world)
    return EvalHarness(
        registry,
        config=AgentConfig(model=EVAL_MODEL, prices=PRICES),
        name=f"eval-{name}",
        outcome_check=_outcome_check(world),
        reset=world.reset,
    )


def test_every_suite_passes() -> None:
    """**整套评估集全部通过** ✓✓--**这是 Day 62 的门禁** ✓✓ ✓✓。"""
    suites = load_suites(DATA)

    for name, cases in suites.items():
        harness = asyncio.run(_run_suite(name, cases))
        report = asyncio.run(harness.run_all(cases))
        assert report.ok, (name, [item for item in report.results if not item.passed])


def test_the_dataset_covers_every_area() -> None:
    """**评估集要覆盖每一类行为** ✓✓--**少一类就少一块盲区** ✗✗ ✓✓。"""
    suites = load_suites(DATA)

    assert set(suites) >= {
        "runtime",
        "tool-calling",
        "rag",
        "budget",
        "memory",
    }
    for name, cases in suites.items():
        assert cases, name


def test_the_budget_suite_actually_stops_on_budget() -> None:
    """**超预算要停** ✓✓--**这是 ADR-0006 的兜底** ✓✓，**要断得住** ✓✓ ✓✓。"""
    suites = load_suites(DATA)
    case = next(item for item in suites["budget"] if item.name == "超预算要停")

    assert case.budget_tokens == 1000
    assert case.expected_stop_reason == "max_tokens"


def test_the_memory_suite_checks_the_world() -> None:
    """**记忆套件要断「世界里真的有」** ✓✓--**说了不等于做了** ✓✓ ✓✓。"""
    suites = load_suites(DATA)
    cases = suites["memory"]

    assert any(case.expected_outcome for case in cases)
    assert any(
        case.expected_tool_calls and "remember" in str(case.expected_tool_calls[0])
        for case in cases
    )
