"""评估测试：数据集、行为断言、轨迹断言与失败报告。

对应 Topic 14 的「阶段验收」与 Topic 62 的「轨迹级评估」：**评估用例 PASS 才算
验收通过**，而用例本身要在 CI 里跑。因此这里既跑数据集，也验证「评估器会抓到
错误」——一个永远通过的评估器什么也证明不了。

**三层断言都要验到** ✓✓：**结果层** ✓✓（停止原因、输出 ✓✓）、**轨迹层** ✓✓
（工具与参数、步数、token、成本 ✓✓）、**环境层** ✓✓（世界最后长什么样 ✓✓）
✓✓。
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest

from agent_learning_coach.core.agent import (
    AgentConfig,
    EvalCase,
    EvalHarness,
    EvalWorld,
    ScriptedTurn,
    build_eval_tools,
    load_suites,
)

DATA = Path(__file__).resolve().parents[1] / "evals" / "agent.json"


def make_harness(world: EvalWorld | None = None) -> EvalHarness:
    """构造跑评估集的 harness。"""
    return EvalHarness(
        build_eval_tools(world or EvalWorld()),
        config=AgentConfig(model="eval-model"),
    )


def runtime_cases() -> list[EvalCase]:
    """取 runtime 套件的用例。"""
    return load_suites(DATA)["runtime"]


def test_the_runtime_suite_passes() -> None:
    """runtime 数据集全部通过——这是阶段验收的一部分。"""
    report = asyncio.run(make_harness().run_all(runtime_cases()))

    assert report.total >= 7
    assert report.ok, [item for item in report.results if not item.passed]
    assert report.summary() == f"{report.total}/{report.total} 通过"


def test_suite_covers_failure_paths() -> None:
    """数据集必须覆盖失败路径，否则「全绿」只说明用例挑得轻。"""
    cases = runtime_cases()
    stop_reasons = {case.expected_stop_reason for case in cases}
    failing_tools = {
        str(item["name"])
        for case in cases
        for item in case.expected_tool_calls
        if item.get("status") == "error"
    }

    assert {"completed", "max_steps", "repeated_call", "consecutive_errors"} <= stop_reasons
    assert {"boom", "missing_tool"} <= failing_tools


def test_wrong_expectation_is_reported_with_actual() -> None:
    """断言不符时报告要说清期望与实际。"""
    case = EvalCase(
        name="期望错工具",
        prompt="用 echo 回显",
        turns=(
            ScriptedTurn(tool="echo", arguments={"text": "hi"}),
            ScriptedTurn(text="完成"),
        ),
        expected_tool_calls=({"name": "other"},),
    )

    result = asyncio.run(make_harness().run(case))

    assert not result.passed
    assert any("工具调用" in item and "echo" in item for item in result.failures)


def test_the_tool_arguments_are_checked() -> None:
    """**参数用错了要报出来** ✓✓--**「调用了哪个工具」不够** ✓✓ ✓✓。"""
    case = EvalCase(
        name="期望错参数",
        prompt="用 echo 回显",
        turns=(
            ScriptedTurn(tool="echo", arguments={"text": "实际"}),
            ScriptedTurn(text="完成"),
        ),
        expected_tool_calls=({"name": "echo", "arguments": {"text": "期望"}},),
    )

    result = asyncio.run(make_harness().run(case))

    assert not result.passed
    assert any("text" in item and "期望" in item for item in result.failures)


def test_the_step_count_is_checked() -> None:
    """**走了几步要能断** ✓✓--**绕两步与走一步不是一回事** ✓✓ ✓✓。"""
    case = EvalCase(
        name="期望两步",
        prompt="用 echo 回显",
        turns=(
            ScriptedTurn(tool="echo", arguments={"text": "hi"}),
            ScriptedTurn(text="完成"),
        ),
        expected_steps=1,
    )

    result = asyncio.run(make_harness().run(case))

    assert not result.passed
    assert any("步数" in item for item in result.failures)


def test_the_token_budget_is_checked() -> None:
    """**token 上限要能断** ✓✓--**绕路的代价看得见** ✓✓ ✓✓。"""
    case = EvalCase(
        name="超了 token 上限",
        prompt="回答",
        turns=(ScriptedTurn(text="回答", input_tokens=100, output_tokens=50),),
        max_tokens=10,
    )

    result = asyncio.run(make_harness().run(case))

    assert not result.passed
    assert any("token" in item for item in result.failures)


def test_the_outcome_is_checked_against_the_world() -> None:
    """**「模型说记住了」不算数** ✓✓--**要看世界里有没有** ✓✓ ✓✓。"""
    world = EvalWorld()

    async def check(case: EvalCase) -> tuple[str, ...]:
        return () if world.memories == ["记住了"] else (f"世界：{world.memories}",)

    harness = EvalHarness(
        build_eval_tools(world),
        config=AgentConfig(model="eval-model"),
        outcome_check=check,
    )
    case = EvalCase(
        name="说记住了",
        prompt="记住",
        turns=(
            ScriptedTurn(tool="remember", arguments={"text": "记住了"}),
            ScriptedTurn(text="好的"),
        ),
    )

    result = asyncio.run(harness.run(case))

    assert result.passed
    assert world.memories == ["记住了"]


def test_a_world_that_stayed_empty_fails_the_outcome() -> None:
    """**说了但没做，要被抓住** ✓✓--**这是「结果」与「 transcript」的区别** ✓✓ ✓✓。"""
    world = EvalWorld()

    async def check(case: EvalCase) -> tuple[str, ...]:
        return () if world.memories == ["记住了"] else (f"世界：{world.memories}",)

    harness = EvalHarness(
        build_eval_tools(world),
        config=AgentConfig(model="eval-model"),
        outcome_check=check,
    )
    case = EvalCase(
        name="只说不做",
        prompt="记住",
        turns=(ScriptedTurn(text="好的，我记住了"),),
    )

    result = asyncio.run(harness.run(case))

    assert not result.passed
    assert any("世界" in item for item in result.failures)


def test_the_report_groups_by_suite() -> None:
    """**报告按套件分组** ✓✓--**「哪一类行为坏了」要能一眼看出** ✓✓ ✓✓。"""
    report = asyncio.run(make_harness().run_all(runtime_cases()))

    grouped = report.by_suite()

    assert list(grouped) == ["runtime"]
    assert "runtime：" in report.suite_summary()


def test_exhausted_script_becomes_a_failure_not_an_exception() -> None:
    """脚本写短了要被报告出来，而不是让整个套件崩掉。"""
    case = EvalCase(
        name="脚本不够",
        prompt="两次工具调用",
        turns=(ScriptedTurn(tool="echo", arguments={"text": "hi"}),),
    )

    result = asyncio.run(make_harness().run(case))

    assert not result.passed
    assert result.failures
    assert result.trace is None


def test_scripted_turn_requires_exactly_one_action() -> None:
    """一步脚本只能二选一，含糊的用例在构造时就被拒绝。"""
    with pytest.raises(ValueError):
        ScriptedTurn()


def test_scripted_turn_rejects_negative_tokens() -> None:
    """**token 用量不能是负的** ✓✓--**负数会让预算断言变成废话** ✓✓ ✓✓。"""
    with pytest.raises(ValueError, match="token"):
        ScriptedTurn(text="x", input_tokens=-1)


def test_load_suites_rejects_bad_shape(tmp_path: Path) -> None:
    """数据集结构不对时明确报错，而不是静默跑出 0 条。"""
    path = tmp_path / "bad.json"
    path.write_text(json.dumps({"cases": []}), encoding="utf-8")

    with pytest.raises(ValueError, match="suites"):
        load_suites(path)


def test_load_suites_rejects_case_without_name(tmp_path: Path) -> None:
    """缺 name 的用例无法在报告里定位，因此拒绝。"""
    path = tmp_path / "bad.json"
    path.write_text(
        json.dumps({"suites": [{"name": "s", "cases": [{"prompt": "x", "turns": []}]}]}),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="name"):
        load_suites(path)


def test_load_suites_rejects_a_call_without_name(tmp_path: Path) -> None:
    """**没有名字的工具调用没法比对** ✓✓--**构造时就拒绝** ✓✓ ✓✓。"""
    path = tmp_path / "bad.json"
    path.write_text(
        json.dumps(
            {
                "suites": [
                    {
                        "name": "s",
                        "cases": [
                            {
                                "name": "c",
                                "prompt": "x",
                                "turns": [{"text": "y"}],
                                "expected_tool_calls": [{"arguments": {}}],
                            },
                        ],
                    },
                ],
            },
        ),
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="name"):
        load_suites(path)


def test_eval_case_rejects_empty_turns() -> None:
    """没有脚本就没有行为可验。"""
    with pytest.raises(ValueError, match="turns"):
        EvalCase.from_dict({"name": "空", "prompt": "x", "turns": []})
