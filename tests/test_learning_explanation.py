"""可解释性的测试（Day 55）。

覆盖：**三种决策的解释** ✓✓（自适应 ✓✓、薄弱点 ✓✓、计划变更 ✓✓）、**三段结构**
✓✓（结论 / 判断依据 / 证据 ✓✓）、**变更明细** ✓✓、**指纹** ✓✓、**核对与漂移**
✓✓ ✓✓。
"""

from __future__ import annotations

from dataclasses import FrozenInstanceError, replace
from datetime import date

import pytest

from agent_learning_coach.core.learning import (
    CapabilityRequirement,
    CourseId,
    DailyEffort,
    GoalId,
    KnowledgePoint,
    KnowledgePointId,
    KnowledgeRelation,
    KnowledgeStructure,
    LearnerId,
    LearningGoal,
    LearningPlan,
    LearningProgress,
    PlanChange,
    PlanId,
    PlanVersion,
    PlanVersionId,
    TimeWindow,
    Weakness,
    detect_weaknesses,
    generate_plan,
    revise_plan,
    start_plan,
)
from agent_learning_coach.core.learning.adaptation import Adaptation, AdaptationPolicy
from agent_learning_coach.core.learning.explanation import (
    Explanation,
    ExplanationClaim,
    check_adaptation_explanation,
    check_plan_change_explanation,
    check_weakness_explanation,
    explain_adaptation,
    explain_plan_change,
    explain_weakness,
)
from agent_learning_coach.core.learning.mastery import EstimatedMastery
from agent_learning_coach.core.learning.remediation import PrerequisiteGap
from agent_learning_coach.core.learning.versions import plan_change_history


def _point(point_id: str, title: str) -> KnowledgePoint:
    """构造一个知识点。

    Args:
        point_id: 标识。
        title: 标题。

    Returns:
        知识点 ✓。
    """
    return KnowledgePoint(id=KnowledgePointId(point_id), title=title)


def _structure() -> KnowledgeStructure:
    """构造一个结构——**k1 → k2 → k3** 一条链 ✓✓，**k4** 独立 ✓✓。

    Returns:
        知识结构 ✓。
    """
    return KnowledgeStructure(
        points=(
            _point("k1", "作用域"),
            _point("k2", "闭包"),
            _point("k3", "装饰器"),
            _point("k4", "模块"),
            _point("k5", "测试"),
        ),
        relations=(
            KnowledgeRelation(
                kind="requires",
                source=KnowledgePointId("k2"),
                target=KnowledgePointId("k1"),
            ),
            KnowledgeRelation(
                kind="requires",
                source=KnowledgePointId("k3"),
                target=KnowledgePointId("k2"),
            ),
        ),
    )


def _goal() -> LearningGoal:
    """构造一个目标。

    Returns:
        目标 ✓。
    """
    return LearningGoal(
        id=GoalId("goal-1"),
        learner_id=LearnerId("learner-1"),
        course_id=CourseId("course-1"),
        statement="学会装饰器与模块",
        outcomes=("能写出装饰器", "能拆模块"),
        requirements=(
            CapabilityRequirement(
                point_id=KnowledgePointId("k3"),
                outcome="能写出装饰器",
            ),
            CapabilityRequirement(
                point_id=KnowledgePointId("k4"),
                outcome="能拆模块",
            ),
        ),
        daily_effort=DailyEffort(minutes_per_day=60),
        time_window=TimeWindow(start=date(2026, 11, 1), end=date(2026, 11, 10)),
    )


def _progress(*learned: str) -> LearningProgress:
    """构造一份进度——**默认什么都还没学** ✓✓。

    Args:
        learned: 已经学会的知识点 ✓✓。

    Returns:
        进度 ✓。
    """
    progress = LearningProgress(
        learner_id=LearnerId("learner-1"),
        course_id=CourseId("course-1"),
    )
    for point_id in learned:
        progress = progress.start(KnowledgePointId(point_id), at=0.0, reason="开始学")
        progress = progress.complete(KnowledgePointId(point_id), at=1.0, reason="学会了")
    return progress


def _gap(point_id: str) -> PrerequisiteGap:
    """构造一个前置不足 ✓✓。

    Args:
        point_id: 知识点。

    Returns:
        前置不足 ✓。
    """
    return PrerequisiteGap(
        point_id=KnowledgePointId(point_id),
        blocks=(),
        impact=1,
        mastery=0.2,
        certainty=0.8,
        reason=f"前置不足：{point_id} 还没开始学",
    )


def _stale_plan() -> LearningPlan:
    """构造一份**比目标旧**的计划 ✓✓——**目标要的点它没有** ✓✓。

    **为什么要有它** ✓✓：**范围外的点不进计划** ✓✓（ADR-0024 ✓✓），**真正缺的
    是「计划生成之后目标又要求了新东西」** ✓✓ ✓✓。

    Returns:
        一份只含 k4 的旧计划 ✓✓。
    """
    narrow_goal = LearningGoal(
        id=GoalId("goal-1"),
        learner_id=LearnerId("learner-1"),
        course_id=CourseId("course-1"),
        statement="只会拆模块",
        outcomes=("能拆模块",),
        requirements=(
            CapabilityRequirement(
                point_id=KnowledgePointId("k4"),
                outcome="能拆模块",
            ),
        ),
        daily_effort=DailyEffort(minutes_per_day=60),
        time_window=TimeWindow(start=date(2026, 11, 1), end=date(2026, 11, 10)),
    )
    return generate_plan(narrow_goal, _structure(), _progress())


def _adaptation() -> tuple[LearningPlan, Adaptation]:
    """跑一次自适应——**插入了 k1** ✓✓。

    Returns:
        (调整前的计划, 自适应结果) ✓✓。
    """
    plan = _stale_plan()
    adaptation = AdaptationPolicy().decide(
        plan,
        _structure(),
        _goal(),
        gaps=(_gap("k1"),),
    )
    return plan, adaptation


def _weakness() -> Weakness:
    """构造一个薄弱点 ✓✓。

    Returns:
        薄弱点 ✓。
    """
    estimates = (
        EstimatedMastery(
            point_id=KnowledgePointId("k2"),
            mastery=0.3,
            certainty=0.9,
            evidence_count=2,
            evidence_weight=2.0,
            updated_at=0.0,
            evidence_ids=("ev-1",),
        ),
    )
    return detect_weaknesses(estimates, _structure())[0]


def _plan_change() -> tuple[PlanChange, PlanVersion, LearningPlan]:
    """构造一次计划变更 ✓✓。

    Returns:
        (变更记录, 版本) ✓✓。
    """
    first = start_plan(
        _goal(),
        _structure(),
        _progress(),
        plan_id=PlanId("plan-1"),
        version_id=PlanVersionId("pv-1"),
        at=1.0,
        reason="第一版",
    )
    second = revise_plan(
        (first,),
        _goal(),
        _structure(),
        _progress("k1"),
        version_id=PlanVersionId("pv-2"),
        at=2.0,
        reason="学习者掌握了 k1",
    )
    changes = plan_change_history((first, second))
    return changes[-1], second, second.plan


# --- 自适应的解释 ----------------------------------------------------------


def test_the_adaptation_explanation_has_the_three_parts() -> None:
    """**三段结构** ✓✓——**结论 / 判断依据 / 证据** ✓✓（ADR-0013 ✓✓）✓✓。"""
    _, adaptation = _adaptation()

    explanation = explain_adaptation(adaptation)

    assert explanation.subject == "计划自适应"
    assert explanation.conclusion
    assert explanation.basis
    assert explanation.evidence


def test_the_adaptation_explanation_lists_the_inserted_units() -> None:
    """**变更明细要逐条说得清** ✓✓。"""
    _, adaptation = _adaptation()

    explanation = explain_adaptation(adaptation)

    kinds = {claim.kind for claim in explanation.claims}
    assert "inserted" in kinds
    assert any(claim.point_id == KnowledgePointId("k1") for claim in explanation.claims)


def test_the_adaptation_explanation_says_the_before_and_after_difference() -> None:
    """**给了之前的计划，就能说清前后差在哪** ✓✓。"""
    previous, adaptation = _adaptation()

    explanation = explain_adaptation(adaptation, previous)

    assert any(claim.kind == "inserted" for claim in explanation.claims)


def test_the_adaptation_explanation_carries_the_triggers_as_the_basis() -> None:
    """**判断依据就是触发** ✓✓——**事实，不是说辞** ✓✓。"""
    previous, _ = _adaptation()
    adaptation = AdaptationPolicy().decide(
        previous,
        _structure(),
        _goal(),
        gaps=(_gap("k1"),),
        due_reviews=(KnowledgePointId("k4"),),
    )

    explanation = explain_adaptation(adaptation)

    assert any("review" in item for item in explanation.basis)


def test_the_adaptation_explanation_renders_readable_text() -> None:
    """**要能给人看** ✓✓。"""
    previous, adaptation = _adaptation()

    text = explain_adaptation(adaptation, previous).render()

    assert "计划自适应" in text
    assert "判断依据" in text


# --- 薄弱点的解释 ----------------------------------------------------------


def test_the_weakness_explanation_carries_the_evidence_ids() -> None:
    """**证据要能一路查回去** ✓✓。"""
    weakness = _weakness()

    explanation = explain_weakness(weakness)

    assert explanation.subject == "薄弱点判断"
    assert explanation.evidence == ("ev-1",)
    assert explanation.claims[0].point_id == KnowledgePointId("k2")


def test_the_weakness_explanation_says_the_numbers() -> None:
    """**判断依据要带数字** ✓✓——**凭什么说他弱** ✓✓ ✓✓。"""
    weakness = _weakness()

    explanation = explain_weakness(weakness)

    assert "0.30" in explanation.conclusion
    assert "0.90" in explanation.conclusion


# --- 计划变更的解释 --------------------------------------------------------


def test_the_plan_change_explanation_lists_the_delta() -> None:
    """**变更明细要说清增删改** ✓✓。"""
    change, _, _ = _plan_change()

    explanation = explain_plan_change(change)

    assert explanation.subject == "计划版本变更"
    assert explanation.basis == (change.version.reason,)
    assert explanation.claims


def test_the_plan_change_explanation_mentions_the_version() -> None:
    """**解释要指明是哪一版** ✓✓。"""
    change, _, _ = _plan_change()

    explanation = explain_plan_change(change)

    assert str(change.version.id) in explanation.evidence


# --- 核对 ------------------------------------------------------------------


def test_a_fresh_explanation_is_consistent() -> None:
    """**刚生成的解释当然对得上** ✓✓。"""
    previous, adaptation = _adaptation()

    explanation = explain_adaptation(adaptation, previous)
    issues = check_adaptation_explanation(explanation, adaptation, previous)

    assert issues == ()


def test_a_stale_explanation_is_reported() -> None:
    """**漂了的解释要能报出来** ✓✓——**而不是等人发现** ✓✓ ✓✓。"""
    previous, adaptation = _adaptation()
    explanation = explain_adaptation(adaptation, previous)

    stale = replace(explanation, conclusion="因为我们想让他早点搞定")
    issues = check_adaptation_explanation(stale, adaptation, previous)

    assert issues
    assert any("结论" in item for item in issues)


def test_a_changed_fingerprint_is_reported() -> None:
    """**决策内容变了，指纹就变** ✓✓——**旧解释对不上** ✓✓ ✓✓。"""
    previous, adaptation = _adaptation()
    explanation = explain_adaptation(adaptation, previous)

    stale = replace(explanation, fingerprint="deadbeefdeadbeef")
    issues = check_adaptation_explanation(stale, adaptation, previous)

    assert any("指纹" in item for item in issues)


def test_a_changed_claim_is_reported() -> None:
    """**明细改了也要报出来** ✓✓。"""
    previous, adaptation = _adaptation()
    explanation = explain_adaptation(adaptation, previous)

    stale = replace(
        explanation,
        claims=(
            ExplanationClaim(kind="inserted", point_id=KnowledgePointId("k9"), detail="插入了 k9"),
        ),
    )
    issues = check_adaptation_explanation(stale, adaptation, previous)

    assert any("变更明细" in item for item in issues)


def test_the_weakness_explanation_can_be_checked() -> None:
    """**薄弱点的解释也能核对** ✓✓。"""
    weakness = _weakness()
    explanation = explain_weakness(weakness)

    assert check_weakness_explanation(explanation, weakness) == ()
    stale = replace(explanation, evidence=("ev-9",))
    assert check_weakness_explanation(stale, weakness)


def test_the_plan_change_explanation_can_be_checked() -> None:
    """**计划变更的解释也能核对** ✓✓。"""
    change, _, _ = _plan_change()
    explanation = explain_plan_change(change)

    assert check_plan_change_explanation(explanation, change) == ()
    stale = replace(explanation, basis=("因为我们想让他早点搞定",))
    assert check_plan_change_explanation(stale, change)


def test_the_same_decision_always_gives_the_same_fingerprint() -> None:
    """**同样的决策给出同样的指纹** ✓✓——**确定性** ✓✓ ✓✓。"""
    previous, adaptation = _adaptation()

    first = explain_adaptation(adaptation, previous)
    second = explain_adaptation(adaptation, previous)

    assert first.fingerprint == second.fingerprint
    assert first.fingerprint


def test_a_different_decision_gives_a_different_fingerprint() -> None:
    """**不同的决策不该撞指纹** ✓✓。"""
    previous, adaptation = _adaptation()
    other = AdaptationPolicy().decide(
        previous,
        _structure(),
        _goal(),
        gaps=(_gap("k1"),),
        due_reviews=(KnowledgePointId("k4"),),
    )

    first = explain_adaptation(adaptation, previous)
    second = explain_adaptation(other, previous)

    assert first.fingerprint != second.fingerprint


def test_an_explanation_without_a_subject_is_not_consistent() -> None:
    """**主题对不上也要报** ✓✓。"""
    _, adaptation = _adaptation()
    explanation = explain_adaptation(adaptation)

    stale = replace(explanation, subject="随便什么")
    issues = check_adaptation_explanation(stale, adaptation)

    assert any("主题" in item for item in issues)


def test_the_explanation_is_a_frozen_value_object() -> None:
    """**解释是不可变的值对象** ✓✓。"""
    _, adaptation = _adaptation()

    explanation = explain_adaptation(adaptation)

    assert isinstance(explanation, Explanation)
    with pytest.raises(FrozenInstanceError):
        explanation.conclusion = "改了"  # type: ignore[misc]
