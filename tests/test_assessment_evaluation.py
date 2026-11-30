"""评估评估的测试（Day 46）。

覆盖：**评估集本身** ✓✓（能加载 ✓✓、覆盖两类偏差 ✓✓、结构不对要报错 ✓✓）、
**规则评分与人工判断的对照** ✓✓（一致率 ✓✓、两个方向的偏差 ✓✓、失败案例能列出来
✓✓）、**基线锁住** ✓✓（**漂移要能被测出来** ✓✓）✓✓。
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from agent_learning_coach.core.learning.assessment_evaluation import (
    evaluate_cases,
    load_assessment_cases,
)

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "evals" / "assessment.json"


# --- 评估集 --------------------------------------------------------------


def test_the_dataset_loads() -> None:
    """评估集能加载 ✓✓。"""
    cases = load_assessment_cases(DATASET)

    assert len(cases) >= 8
    assert all(case.name.strip() for case in cases)
    assert all(case.submission.strip() for case in cases)


def test_the_dataset_covers_both_directions() -> None:
    """**两个方向的偏差都要有** ✓✓——只测「都对」说明不了什么 ✓✓。"""
    cases = load_assessment_cases(DATASET)
    categories = {case.category for case in cases}

    assert "false_positive" in categories
    assert "false_negative" in categories
    assert "normal" in categories


def test_every_case_declares_both_expectations() -> None:
    """**每条用例都要写两套期望** ✓✓——**只写一套就分不清是规则错了还是我错了**
    ✓✓ ✓✓。"""
    cases = load_assessment_cases(DATASET)

    for case in cases:
        assert case.expect_rule, f"{case.name} 缺 expect_rule"
        assert case.expect_human, f"{case.name} 缺 expect_human"


def test_the_loader_rejects_a_broken_dataset(tmp_path: Path) -> None:
    """结构不对的评估集要报清楚 ✓✓。"""
    path = tmp_path / "broken.json"
    path.write_text("{ not json", encoding="utf-8")

    with pytest.raises(ValueError):
        load_assessment_cases(path)


def test_the_loader_rejects_a_case_without_a_name(tmp_path: Path) -> None:
    """缺 name 的条目要报错 ✓✓。"""
    path = tmp_path / "broken.json"
    path.write_text(json.dumps({"cases": [{"submission": "x"}]}), encoding="utf-8")

    with pytest.raises(ValueError):
        load_assessment_cases(path)


def test_the_loader_rejects_a_case_without_a_rubric(tmp_path: Path) -> None:
    """没有评分标准的用例要报错 ✓✓——**不能悄悄用别人的标准** ✓✓。"""
    path = tmp_path / "broken.json"
    path.write_text(json.dumps({"cases": [{"name": "x", "submission": "y"}]}), encoding="utf-8")

    with pytest.raises(ValueError):
        load_assessment_cases(path)


# --- 规则评分与人工判断的对照 ----------------------------------------------


def test_the_rule_evaluator_matches_the_rule_expectation() -> None:
    """**规则评分器与规则期望一致** ✓✓——**不符就是规则改了** ✓✓ ✓✓。"""
    cases = load_assessment_cases(DATASET)
    report = evaluate_cases(cases)

    for result in report.results:
        actual = {item.criterion_id: item.rule_level for item in result.outcomes}
        assert actual == dict(result.case.expect_rule), result.describe()


def test_the_agreement_rate_is_stable() -> None:
    """**一致率是基线** ✓✓——**漂移要看得见** ✓✓。"""
    cases = load_assessment_cases(DATASET)
    report = evaluate_cases(cases)

    assert report.human_agreement == pytest.approx(0.73, abs=0.02)


def test_the_false_positive_rate_is_stable() -> None:
    """**假阳性率是基线** ✓✓——**它更危险** ✓✓（**规则说「对」，掌握度就往上写**
    ✓✓）✓✓。"""
    cases = load_assessment_cases(DATASET)
    report = evaluate_cases(cases)

    assert report.false_positive_rate == pytest.approx(0.20, abs=0.02)


def test_the_false_negative_rate_is_stable() -> None:
    """**假阴性率也是基线** ✓✓。"""
    cases = load_assessment_cases(DATASET)
    report = evaluate_cases(cases)

    assert report.false_negative_rate == pytest.approx(0.07, abs=0.02)


def test_the_two_directions_are_reported_separately() -> None:
    """**两个方向要分开报** ✓✓——**合在一起看不出偏哪边** ✓✓ ✓✓。"""
    cases = load_assessment_cases(DATASET)
    report = evaluate_cases(cases)

    outcomes = report.outcomes
    positives = sum(1 for item in outcomes if item.is_false_positive)
    negatives = sum(1 for item in outcomes if item.is_false_negative)
    agrees = sum(1 for item in outcomes if item.agrees)

    assert positives > 0
    assert negatives > 0
    assert positives + negatives + agrees == len(outcomes)


def test_the_disagreeing_cases_are_the_known_ones() -> None:
    """**不一致的用例就是已知的那几条** ✓✓——**多一条就是新的失败** ✓✓ ✓✓。"""
    cases = load_assessment_cases(DATASET)
    report = evaluate_cases(cases)

    names = {result.case.name for result in report.disagreements}

    assert names == {
        "mixed_levels",
        "mentions_without_substance",
        "keyword_stuffing",
        "wrong_explanation",
        "synonym_paraphrase",
    }


def test_the_keyword_stuffing_case_is_a_false_positive() -> None:
    """**关键词堆砌是假阳性** ✓✓——**最危险的一种** ✓✓（**它会写进掌握度** ✓✓）✓✓。"""
    cases = load_assessment_cases(DATASET)
    report = evaluate_cases(cases)
    stuffing = next(result for result in report.results if result.case.name == "keyword_stuffing")

    assert len(stuffing.false_positives) == 3
    assert not stuffing.false_negatives


def test_the_paraphrase_case_is_a_false_negative() -> None:
    """**同义改写是假阴性** ✓✓——**偏严比偏松安全** ✓✓。"""
    cases = load_assessment_cases(DATASET)
    report = evaluate_cases(cases)
    paraphrase = next(
        result for result in report.results if result.case.name == "synonym_paraphrase"
    )

    assert len(paraphrase.false_negatives) == 2
    assert not paraphrase.false_positives


def test_the_normal_cases_agree_with_the_human() -> None:
    """**正常用例规则与人一致** ✓✓——**不然基准就不代表日常** ✓✓。"""
    cases = load_assessment_cases(DATASET)
    report = evaluate_cases(cases)

    for result in report.results:
        if result.case.category == "normal":
            assert result.agrees, result.describe()


def test_the_summary_mentions_both_directions() -> None:
    """**摘要要把两个方向都说到** ✓✓——少一个就看不见它 ✓✓。"""
    cases = load_assessment_cases(DATASET)
    report = evaluate_cases(cases)
    summary = report.summary()

    assert "一致率" in summary
    assert "假阳性率" in summary
    assert "假阴性率" in summary


def test_a_case_result_describes_itself() -> None:
    """**结果要能一句话说清** ✓✓——失败案例可查 ✓✓。"""
    cases = load_assessment_cases(DATASET)
    report = evaluate_cases(cases)

    assert all(result.describe() for result in report.results)
    for result in report.results:
        text = result.describe()
        assert any(word in text for word in ("假阳性", "假阴性", "一致")), text


def test_the_evaluation_is_deterministic() -> None:
    """**同样的评估集跑两次得到同样的结果** ✓✓。"""
    cases = load_assessment_cases(DATASET)

    first = evaluate_cases(cases)
    second = evaluate_cases(cases)

    assert first.summary() == second.summary()
    assert first.results == second.results
