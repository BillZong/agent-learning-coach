"""Agent 评估：按套件跑行为验收，并输出报告。

这是 Day 62 的**可运行交付物**——把「这个 Agent 行为对不对」变成一条可以反复
执行的命令::

    uv run python examples/agent_evaluation.py

**它评行为，不评答案好不好** ✓✓——**答案质量是 Day 63 的事** ✓✓（**语义质量要
人标注** ✓✓）✓✓。

**四类断言** ✓✓：

1. **结果层** ✓✓--**停止原因** ✓✓、**最终输出** ✓✓；
2. **轨迹层** ✓✓--**调了哪些工具、用了什么参数、走了几步** ✓✓、
   **token 与成本的上限** ✓✓；
3. **环境层** ✓✓--**「模型说记住了」不等于「真的记住了」** ✓✓--**要看世界里
   有没有那条记录** ✓✓ ✓✓。

**完全离线** ✓✓：脚本化模型 + 哈希嵌入 + 内存向量库 ✓✓，**不联网、不连数据库、
不消耗额度** ✓✓ ✓✓。

**套件要跑在不同的工具集上** ✓✓--**运行时的用例用 echo/boom** ✓✓，
**检索的用例用检索工具** ✓✓（**真的去查测试语料** ✓✓）✓✓。
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from agent_learning_coach.core.agent import (  # noqa: E402
    AgentConfig,
    EvalCase,
    EvalHarness,
    EvalWorld,
    TokenPrice,
    build_eval_tools,
    load_suites,
)
from agent_learning_coach.core.agent.evaluation import EVAL_MODEL, OutcomeCheck  # noqa: E402
from agent_learning_coach.core.rag import (  # noqa: E402
    HashingEmbedder,
    InMemoryVectorStore,
    RetrieveKnowledgeTool,
    SearchCourseMaterialTool,
    VectorRetriever,
    ingest_directory,
)
from agent_learning_coach.core.tools import ToolRegistry  # noqa: E402

DATASET = ROOT / "evals" / "agent.json"
MATERIALS = ROOT / "tests" / "data" / "materials"

PRICES = {EVAL_MODEL: TokenPrice(input_per_1k=0.01, output_per_1k=0.02)}
"""**脚本化模型的价格表** ✓✓--**没有价格就没有成本** ✓✓，**而成本要断上限**
✓✓ ✓✓。"""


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
    """**造结果检查器** ✓✓--**看世界最后长什么样** ✓✓。

    **当前只认 ``memories``** ✓✓--**别的键报错** ✗✗--**别默默跳过** ✗✗
    （**默默跳过等于没检查** ✗✗）✓✓ ✓✓。

    Args:
        world: 世界 ✓✓。

    Returns:
        异步检查器 ✓✓。
    """

    async def check(case: EvalCase) -> tuple[str, ...]:
        """检查一条用例期望的环境结果 ✓✓。

        Args:
            case: 用例 ✓✓。

        Returns:
            失败原因 ✓✓；通过时为空元组 ✓✓。
        """
        failures: list[str] = []
        for key, expected in case.expected_outcome.items():
            if key == "memories":
                if list(world.memories) != list(expected):
                    failures.append(f"世界里的记录：期望 {list(expected)}，实际 {world.memories}")
            else:
                failures.append(f"不认识的果断言：{key}")
        return tuple(failures)

    return check


async def run_suite(
    name: str,
    cases: list[EvalCase],
    registry: ToolRegistry,
    world: EvalWorld,
) -> tuple[int, int]:
    """跑一个套件 ✓✓--**每条用例前清空世界** ✓✓。

    Args:
        name: 套件名 ✓✓。
        cases: 用例 ✓✓。
        registry: 工具集 ✓✓。
        world: 世界 ✓✓。

    Returns:
        通过数与总数 ✓✓。
    """
    harness = EvalHarness(
        registry,
        config=AgentConfig(model=EVAL_MODEL, prices=PRICES),
        name=f"eval-{name}",
        outcome_check=_outcome_check(world),
        reset=world.reset,
    )
    print(f"\n[{name}]")
    passed = 0
    for case in cases:
        result = await harness.run(case)
        if result.passed:
            passed += 1
        mark = "✓" if result.passed else "✗"
        print(
            f"  {mark} {result.case}"
            f"（停止 {result.stop_reason}，工具 {list(result.tools)}，"
            f"{result.steps} 步，{result.tokens} token，成本 {result.cost:.5f}）"
        )
        for failure in result.failures:
            print(f"      {failure}")
    return passed, len(cases)


async def main() -> int:
    """跑完整评估集并输出报告 ✓✓。

    Returns:
        退出码 ✓✓--**全部通过为 0** ✓✓。
    """
    suites = load_suites(DATASET)
    print(f"评估集：{DATASET}")
    print(f"套件：{'、'.join(suites)}")

    total_passed = 0
    total = 0
    for name, cases in suites.items():
        world = EvalWorld()
        registry = await _rag_registry() if name == "rag" else build_eval_tools(world)
        passed, count = await run_suite(name, cases, registry, world)
        total_passed += passed
        total += count

    print(f"\n评估套件：{total_passed}/{total} 通过")
    return 0 if total_passed == total else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
