"""掌握度回归的测试（Day 46）。

**锁的是估计规则的形状** ✓✓——**掌握度与置信度一起锁** ✓✓。**漂移要能被测出来**
✓✓ ✓✓。
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from agent_learning_coach.core.learning.mastery_evaluation import (
    evaluate_mastery_cases,
    load_mastery_cases,
)

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "evals" / "mastery.json"


def test_the_dataset_loads() -> None:
    """回归集能加载 ✓✓。"""
    cases = load_mastery_cases(DATASET)

    assert len(cases) >= 4
    assert all(case.name.strip() for case in cases)
    assert all(case.evidence for case in cases)


def test_every_case_declares_both_baselines() -> None:
    """**两个数都要有基线** ✓✓——**只锁一个的话另一个悄悄漂了没人知道** ✓✓ ✓✓。"""
    cases = load_mastery_cases(DATASET)

    for case in cases:
        assert case.expect_mastery > 0.0, f"{case.name} 缺掌握度基线"
        assert case.expect_certainty > 0.0, f"{case.name} 缺置信度基线"


def test_the_estimates_match_the_baseline() -> None:
    """**估计与基线一致** ✓✓——**不符就是规则漂了** ✓✓ ✓✓。"""
    cases = load_mastery_cases(DATASET)
    report = evaluate_mastery_cases(cases)

    assert report.mismatches == (), [item.describe() for item in report.mismatches]


def test_the_summary_reports_the_drift() -> None:
    """**摘要要报漂移数** ✓✓——**漂移要看得见** ✓✓。"""
    cases = load_mastery_cases(DATASET)
    report = evaluate_mastery_cases(cases)

    assert "漂移 0 条" in report.summary()


def test_the_loader_rejects_a_broken_dataset(tmp_path: Path) -> None:
    """结构不对的回归集要报清楚 ✓✓。"""
    path = tmp_path / "broken.json"
    path.write_text("{ not json", encoding="utf-8")

    with pytest.raises(ValueError):
        load_mastery_cases(path)


def test_the_loader_rejects_a_case_without_evidence(tmp_path: Path) -> None:
    """没有证据的用例要报错 ✓✓——**没证据就没有估计** ✓✓。"""
    path = tmp_path / "broken.json"
    path.write_text(json.dumps({"cases": [{"name": "x", "evidence": []}]}), encoding="utf-8")

    with pytest.raises(ValueError):
        load_mastery_cases(path)


def test_the_regression_is_deterministic() -> None:
    """**跑两次得到同样的结果** ✓✓。"""
    cases = load_mastery_cases(DATASET)

    first = evaluate_mastery_cases(cases)
    second = evaluate_mastery_cases(cases)

    assert first.results == second.results


def test_a_changed_baseline_is_detected() -> None:
    """**基线被改了要能被发现** ✓✓——**这才是回归测试的用处** ✓✓ ✓✓。"""
    cases = load_mastery_cases(DATASET)
    tampered = cases[0]
    broken = type(tampered)(
        name=tampered.name,
        evidence=tampered.evidence,
        reliability=tampered.reliability,
        expect_mastery=tampered.expect_mastery + 0.1,
        expect_certainty=tampered.expect_certainty,
        note=tampered.note,
    )

    report = evaluate_mastery_cases((broken,))

    assert len(report.mismatches) == 1
    assert "掌握度" in report.mismatches[0].describe()
