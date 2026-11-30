"""弱点分析的测试（Day 49）。

覆盖：**前置不足识别** ✓✓（状态判据 ✓✓、**不发明阈值** ✓✓）、**薄弱点关联分析**
✓✓（卡住谁 ✓✓、影响面 ✓✓、排序 ✓✓）、**依据** ✓✓（状态 + 掌握度 + 置信度
✓✓）、**补习任务生成** ✓✓（形状 ✓✓、理由 ✓✓、结果 ✓✓）✓✓。
"""

from __future__ import annotations

import pytest

from agent_learning_coach.core.learning import (
    CapabilityRequirement,
    CourseId,
    DomainError,
    GoalId,
    KnowledgePoint,
    KnowledgePointId,
    KnowledgeRelation,
    KnowledgeStructure,
    LearnerId,
    LearningGoal,
    LearningState,
    UniformEffort,
)
from agent_learning_coach.core.learning.mastery import EstimatedMastery
from agent_learning_coach.core.learning.remediation import (
    analyze_prerequisites,
    remedial_tasks,
)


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
    """构造一个结构。

    **k1 → k2 → k3** 一条链 ✓✓；**k4** 被 k2 依赖 ✓✓（**它也卡着 k2** ✓✓）；
    **k5** 独立 ✓✓。

    Returns:
        知识结构 ✓。
    """
    return KnowledgeStructure(
        points=(
            _point("k1", "作用域"),
            _point("k2", "闭包"),
            _point("k3", "装饰器"),
            _point("k4", "this"),
            _point("k5", "模块"),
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
            KnowledgeRelation(
                kind="requires",
                source=KnowledgePointId("k2"),
                target=KnowledgePointId("k4"),
            ),
        ),
    )


def _estimate(point_id: str, mastery: float, certainty: float) -> EstimatedMastery:
    """构造一个掌握度估计。

    Args:
        point_id: 知识点。
        mastery: 掌握度。
        certainty: 置信度。

    Returns:
        估计 ✓。
    """
    return EstimatedMastery(
        point_id=KnowledgePointId(point_id),
        mastery=mastery,
        evidence_count=1,
        evidence_weight=1.0,
        updated_at=100.0,
        certainty=certainty,
        evidence_ids=(f"ev-{point_id}",),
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
        statement="学会闭包",
        outcomes=("能讲清闭包",),
        requirements=(
            CapabilityRequirement(
                point_id=KnowledgePointId("k2"),
                outcome="能讲清闭包",
            ),
        ),
    )


# --- 前置不足识别 ----------------------------------------------------------


def test_a_point_that_is_not_learned_is_a_gap() -> None:
    """**没学会的前置就是不足** ✓✓。"""
    gaps = analyze_prerequisites(
        {KnowledgePointId("k1"): "not_started"},
        _structure(),
    )

    assert KnowledgePointId("k1") in {gap.point_id for gap in gaps}


def test_a_learned_point_is_not_a_gap() -> None:
    """**已学会的前置不是不足** ✓✓。"""
    gaps = analyze_prerequisites(
        {
            KnowledgePointId("k1"): "learned",
            KnowledgePointId("k2"): "learned",
            KnowledgePointId("k3"): "learned",
            KnowledgePointId("k4"): "learned",
            KnowledgePointId("k5"): "learned",
        },
        _structure(),
    )

    assert gaps == ()


def test_a_point_that_was_never_started_is_a_gap() -> None:
    """**没开始学也算不足** ✓✓——**前置没掌握，后继就学不好** ✓✓ ✓✓。"""
    gaps = analyze_prerequisites({}, _structure())

    assert {gap.point_id for gap in gaps} == {
        KnowledgePointId("k1"),
        KnowledgePointId("k2"),
        KnowledgePointId("k3"),
        KnowledgePointId("k4"),
        KnowledgePointId("k5"),
    }


def test_a_point_in_progress_is_a_gap() -> None:
    """**学过但没验证也算不足** ✓✓。"""
    gaps = analyze_prerequisites({KnowledgePointId("k1"): "in_progress"}, _structure())

    assert KnowledgePointId("k1") in {gap.point_id for gap in gaps}


def test_the_mastery_estimate_does_not_change_the_judgment() -> None:
    """**判断靠状态，不靠掌握度阈值** ✓✓——**不发明阈值** ✓✓。

    **状态说「已学会」就算学会了** ✓✓，**哪怕掌握度估计很低** ✓✓——**状态是记录下来
    的判断** ✓✓（**把它压成阈值要发明数字** ✓✓，**而阈值没有实证** ✓✓）✓✓。
    """
    gaps = analyze_prerequisites(
        {KnowledgePointId("k1"): "learned"},
        _structure(),
        estimates={
            KnowledgePointId("k1"): _estimate("k1", 0.1, 0.9),
        },
    )

    assert KnowledgePointId("k1") not in {gap.point_id for gap in gaps}


# --- 关联分析 --------------------------------------------------------------


def test_a_gap_says_which_points_it_blocks() -> None:
    """**它卡住了谁** ✓✓——**直接卡住** ✓✓。"""
    gaps = analyze_prerequisites(
        {KnowledgePointId("k2"): "learned", KnowledgePointId("k3"): "learned"},
        _structure(),
    )
    by_point = {gap.point_id: gap for gap in gaps}

    assert by_point[KnowledgePointId("k1")].blocks == (KnowledgePointId("k2"),)


def test_a_gap_says_how_much_it_affects() -> None:
    """**传递影响多少个点** ✓✓——**修地基比修末端值** ✓✓ ✓✓。"""
    gaps = analyze_prerequisites(
        {KnowledgePointId("k2"): "learned", KnowledgePointId("k3"): "learned"},
        _structure(),
    )
    by_point = {gap.point_id: gap for gap in gaps}

    assert by_point[KnowledgePointId("k1")].impact == 2
    assert by_point[KnowledgePointId("k4")].impact == 2
    assert by_point[KnowledgePointId("k5")].impact == 0


def test_the_gaps_are_sorted_by_impact() -> None:
    """**影响面大的在前** ✓✓——**先补地基** ✓✓ ✓✓。"""
    gaps = analyze_prerequisites(
        {KnowledgePointId("k2"): "learned", KnowledgePointId("k3"): "learned"},
        _structure(),
    )

    assert gaps[0].point_id == KnowledgePointId("k1")
    assert [gap.impact for gap in gaps] == sorted(
        (gap.impact for gap in gaps),
        reverse=True,
    )


def test_the_reason_says_the_state_and_the_numbers() -> None:
    """**依据要能回答** ✓✓——**状态 + 掌握度 + 置信度 + 卡住了谁** ✓✓ ✓✓。"""
    gaps = analyze_prerequisites(
        {KnowledgePointId("k1"): "not_started"},
        _structure(),
        estimates={KnowledgePointId("k1"): _estimate("k1", 0.33, 0.62)},
    )
    gap = next(item for item in gaps if item.point_id == KnowledgePointId("k1"))

    assert "前置不足" in gap.reason
    assert "还没开始学" in gap.reason
    assert "掌握度 0.33" in gap.reason
    assert "置信度 0.62" in gap.reason
    assert "卡住" in gap.reason


def test_a_gap_describes_itself() -> None:
    """**一句话说清** ✓✓。"""
    gaps = analyze_prerequisites(
        {KnowledgePointId("k1"): "not_started"},
        _structure(),
    )
    gap = next(item for item in gaps if item.point_id == KnowledgePointId("k1"))

    assert "掌握度" in gap.describe() or "卡住" in gap.describe()


# --- 补习任务 --------------------------------------------------------------


def test_the_remedial_tasks_are_learning_units() -> None:
    """**补习任务就是学习单元** ✓✓——**粒度对齐到知识点** ✓✓ ✓✓。"""
    gaps = analyze_prerequisites(
        {KnowledgePointId("k2"): "learned", KnowledgePointId("k3"): "learned"},
        _structure(),
    )

    tasks = remedial_tasks(gaps[:1], _structure())

    assert len(tasks) == 1
    task = tasks[0]
    assert task.point_id == KnowledgePointId("k1")
    assert task.title == "作用域"
    assert "前置不足" in task.reason
    assert task.depends_on == ()
    assert task.estimated_minutes == 30


def test_the_remedial_task_carries_its_own_prerequisites() -> None:
    """**补习任务也要说清它依赖谁** ✓✓。"""
    gaps = analyze_prerequisites(
        {KnowledgePointId("k1"): "learned", KnowledgePointId("k3"): "learned"},
        _structure(),
    )

    tasks = remedial_tasks(gaps, _structure())
    task = next(item for item in tasks if item.point_id == KnowledgePointId("k2"))

    assert task.depends_on == (KnowledgePointId("k1"), KnowledgePointId("k4"))


def test_the_remedial_task_takes_the_outcomes_from_the_goal() -> None:
    """**目标要求的点带学习结果** ✓✓——**补习也要指向目标** ✓✓ ✓✓。"""
    gaps = analyze_prerequisites(
        {KnowledgePointId("k1"): "learned", KnowledgePointId("k3"): "learned"},
        _structure(),
    )

    tasks = remedial_tasks(gaps, _structure(), goal=_goal())
    task = next(item for item in tasks if item.point_id == KnowledgePointId("k2"))

    assert task.outcomes == ("能讲清闭包",)


def test_the_remedial_task_uses_the_given_estimator() -> None:
    """**估时器由调用方给** ✓✓。"""
    gaps = analyze_prerequisites(
        {KnowledgePointId("k1"): "not_started"},
        _structure(),
    )

    tasks = remedial_tasks(gaps, _structure(), estimator=UniformEffort(minutes=45))

    assert tasks[0].estimated_minutes == 45


def test_the_remedial_tasks_keep_the_gap_order() -> None:
    """**补习任务按影响面排** ✓✓——**先补地基** ✓✓ ✓✓。"""
    gaps = analyze_prerequisites(
        {KnowledgePointId("k2"): "learned", KnowledgePointId("k3"): "learned"},
        _structure(),
    )

    tasks = remedial_tasks(gaps, _structure())

    assert [task.point_id for task in tasks] == [gap.point_id for gap in gaps]


def test_an_empty_gap_list_gives_no_tasks() -> None:
    """**没有不足就没有任务** ✓✓。"""
    assert remedial_tasks((), _structure()) == ()


@pytest.mark.parametrize("state", ["not_started", "in_progress"])
def test_both_unlearned_states_are_gaps(state: LearningState) -> None:
    """**两种没学会的状态都算不足** ✓✓。"""
    gaps = analyze_prerequisites({KnowledgePointId("k1"): state}, _structure())

    assert KnowledgePointId("k1") in {gap.point_id for gap in gaps}


def test_an_unknown_point_in_the_states_is_ignored() -> None:
    """**结构外的状态不影响分析** ✓✓——**不报错** ✓✓。"""
    gaps = analyze_prerequisites(
        {KnowledgePointId("nope"): "not_started"},
        _structure(),
    )

    assert all(gap.point_id != KnowledgePointId("nope") for gap in gaps)


def test_a_task_for_an_unknown_point_is_rejected() -> None:
    """**结构里没有的点做不出任务** ✓✓。"""
    gaps = analyze_prerequisites(
        {KnowledgePointId("k1"): "not_started"},
        _structure(),
    )
    broken = type(gaps[0])(
        point_id=KnowledgePointId("nope"),
        blocks=(),
        impact=0,
        mastery=None,
        certainty=None,
        reason="编出来的",
    )

    with pytest.raises(DomainError):
        remedial_tasks((broken,), _structure())
