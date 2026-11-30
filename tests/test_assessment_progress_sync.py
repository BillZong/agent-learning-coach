"""评估结果回写进度的测试（Day 46）。

覆盖：**判据是 rubric 的结论** ✓✓（met 才算掌握 ✓✓、「部分满足」不算 ✓✓）、
**处置规则** ✓✓（判定 ✓✓、验证 ✓✓、不动 ✓✓、矛盾要报告 ✓✓）、**接线** ✓✓（服务
把评估回写进进度 ✓✓、幂等 ✓✓）✓✓。
"""

from __future__ import annotations

import asyncio

import pytest

from agent_learning_coach.core.application.assessment import (
    AssessmentService,
    sync_assessment,
)
from agent_learning_coach.core.learning.domain import (
    CourseId,
    KnowledgePointId,
    LearnerId,
)
from agent_learning_coach.core.learning.evaluation import RubricEvaluation, evaluate_rubric
from agent_learning_coach.core.learning.exercise import (
    Exercise,
    KnowledgeMapping,
)
from agent_learning_coach.core.learning.progress import LearningProgress
from agent_learning_coach.core.learning.rubric import (
    PerformanceLevel,
    Rubric,
    RubricCriterion,
    derive_rubric_id,
)
from agent_learning_coach.core.learning.submission import Submission, SubmittedAnswer
from agent_learning_coach.core.storage import (
    InMemoryEvidenceRepository,
    InMemoryProgressRepository,
)

LEARNER = LearnerId("l1")
COURSE = CourseId("course-js-core")
CLOSURE = KnowledgePointId("k-closure")


def _rubric() -> Rubric:
    """构造一份评分标准 ✓✓。

    Returns:
        评分标准 ✓✓。
    """
    return Rubric(
        id=derive_rubric_id(COURSE, "ex-closure"),
        course_id=COURSE,
        exercise_id="ex-closure",
        structure="holistic",
        level="output",
        criteria=(
            RubricCriterion(
                id="c1",
                name="定义",
                description="定义说清没有。",
                weight=1.0,
                levels=(
                    PerformanceLevel(id="none", score=0.0, descriptor="只提到", required=("闭包",)),
                    PerformanceLevel(
                        id="basic",
                        score=0.5,
                        descriptor="说了一半",
                        required=("闭包", "定义"),
                    ),
                    PerformanceLevel(
                        id="full",
                        score=1.0,
                        descriptor="说清了",
                        required=("闭包", "定义", "作用域"),
                    ),
                ),
                point_ids=(CLOSURE,),
            ),
        ),
    )


def _evaluation(text: str) -> RubricEvaluation:
    """构造一次评估 ✓✓。

    Args:
        text: 作答文本。

    Returns:
        评估结果 ✓✓。
    """
    submission = Submission(
        id="sub-1",
        learner_id=LEARNER,
        exercise_id="ex-closure",
        attempt=1,
        answer=SubmittedAnswer(kind="text", text=text),
        status="submitted",
        submitted_at=100.0,
    )
    return evaluate_rubric(_rubric(), submission)


def _progress(state: str = "not_started") -> LearningProgress:
    """构造一份进度 ✓✓。

    Args:
        state: 目标状态。

    Returns:
        进度 ✓✓。
    """
    progress = LearningProgress(learner_id=LEARNER, course_id=COURSE)
    if state == "in_progress":
        return progress.start(CLOSURE, at=50.0, reason="开始学")
    if state == "learned":
        return progress.assess(CLOSURE, at=50.0, reason="诊断判定已掌握")
    return progress


# --- 处置规则 --------------------------------------------------------------


def test_a_met_verdict_marks_the_point_as_learned() -> None:
    """**评估说「达到」→ 判定为已掌握** ✓✓。"""
    progress = _progress("not_started")

    updated, report = sync_assessment(
        _evaluation("闭包的定义是函数加上作用域。"),
        _rubric(),
        progress,
        at=100.0,
    )

    point = updated.point(CLOSURE)
    assert point is not None
    assert point.state == "learned"
    assert report.applied == (CLOSURE,)
    assert not report.conflicts


def test_a_met_verdict_verifies_a_point_in_progress() -> None:
    """**正在学的点，验证通过 → 已学会** ✓✓。"""
    progress = _progress("in_progress")

    updated, report = sync_assessment(
        _evaluation("闭包的定义是函数加上作用域。"),
        _rubric(),
        progress,
        at=100.0,
    )

    point = updated.point(CLOSURE)
    assert point is not None
    assert point.state == "learned"
    assert point.transitions[-1].source_kind == "assessed"
    assert report.applied == (CLOSURE,)


def test_a_learned_point_is_left_alone() -> None:
    """**已经会了就不动** ✓✓——**幂等** ✓✓。"""
    progress = _progress("learned")

    updated, report = sync_assessment(
        _evaluation("闭包的定义是函数加上作用域。"),
        _rubric(),
        progress,
        at=100.0,
    )

    assert updated == progress
    assert report.is_empty


def test_a_failed_assessment_does_not_demote_a_learned_point() -> None:
    """**一次没做好不撤销「已学会」** ✓✓——**保守** ✓✓，「宁严勿松」 ✓✓。"""
    progress = _progress("learned")

    updated, report = sync_assessment(
        _evaluation("闭包？"),
        _rubric(),
        progress,
        at=100.0,
    )

    assert updated == progress
    assert not report.applied
    assert len(report.conflicts) == 1
    assert report.conflicts[0].point_id == CLOSURE
    assert "保留进度" in report.conflicts[0].resolution


def test_a_failed_assessment_does_not_start_a_point() -> None:
    """**没做好也不把点变成「学习中」** ✓✓——**「开始学」是学习的动作** ✓✓。"""
    progress = _progress("not_started")

    updated, report = sync_assessment(
        _evaluation("闭包？"),
        _rubric(),
        progress,
        at=100.0,
    )

    assert updated == progress
    assert report.is_empty


def test_a_partial_verdict_is_not_mastery() -> None:
    """**「部分满足」不算掌握** ✓✓——**判据是 rubric 的结论** ✓✓。"""
    progress = _progress("not_started")

    updated, report = sync_assessment(
        _evaluation("闭包的定义我只知道一点。"),
        _rubric(),
        progress,
        at=100.0,
    )

    assert updated == progress
    assert report.is_empty


def test_the_sync_is_a_pure_function() -> None:
    """**同步不改传入的对象** ✓✓——**返回新的进度** ✓✓。"""
    progress = _progress("not_started")

    updated, _report = sync_assessment(
        _evaluation("闭包的定义是函数加上作用域。"),
        _rubric(),
        progress,
        at=100.0,
    )

    assert updated is not progress
    assert progress.point(CLOSURE) is None


# --- 接线 ------------------------------------------------------------------


def _service() -> tuple[AssessmentService, InMemoryProgressRepository]:
    """构造一个带进度仓储的评估服务 ✓✓。

    Returns:
        (服务, 进度仓储) ✓✓。
    """
    progress_repository = InMemoryProgressRepository()
    service = AssessmentService(
        repository=InMemoryEvidenceRepository(),
        progresses=progress_repository,
    )
    return service, progress_repository


def test_the_service_writes_the_assessment_back_to_the_progress() -> None:
    """**评估结果回写进度** ✓✓——**闭环的回头路** ✓✓ ✓✓。"""
    service, progress_repository = _service()

    asyncio.run(
        service.record_evaluation(
            _evaluation("闭包的定义是函数加上作用域。"),
            _rubric(),
            source="practice",
        ),
    )

    record = asyncio.run(progress_repository.load(LEARNER, COURSE))
    assert record is not None
    point = record.value.point(CLOSURE)
    assert point is not None
    assert point.state == "learned"


def test_the_service_does_not_write_without_a_progress_repository() -> None:
    """**没给进度仓储就只记证据** ✓✓——**证据才是掌握度的输入** ✓✓ ✓✓。"""
    service = AssessmentService(repository=InMemoryEvidenceRepository())

    evidences = asyncio.run(
        service.record_evaluation(
            _evaluation("闭包的定义是函数加上作用域。"),
            _rubric(),
            source="practice",
        ),
    )

    assert len(evidences) == 1


def test_the_write_back_is_idempotent() -> None:
    """**重复记录不改第二次** ✓✓——**同一条证据覆盖** ✓✓，**进度也不重复迁移**
    ✓✓ ✓✓。"""
    service, progress_repository = _service()

    for _ in range(2):
        asyncio.run(
            service.record_evaluation(
                _evaluation("闭包的定义是函数加上作用域。"),
                _rubric(),
                source="practice",
            ),
        )

    record = asyncio.run(progress_repository.load(LEARNER, COURSE))
    assert record is not None
    point = record.value.point(CLOSURE)
    assert point is not None
    assert len(point.transitions) == 1


def test_a_weak_answer_leaves_the_progress_untouched() -> None:
    """**答得不好 → 进度不动** ✓✓——**评估结果不会把没学的点变成学了** ✓✓ ✓✓。"""
    service, progress_repository = _service()

    asyncio.run(
        service.record_evaluation(
            _evaluation("闭包？"),
            _rubric(),
            source="practice",
        ),
    )

    record = asyncio.run(progress_repository.load(LEARNER, COURSE))
    assert record is None


@pytest.mark.parametrize(
    ("text", "expected_state"),
    [
        ("闭包的定义是函数加上作用域。", "learned"),
        ("闭包？", "not_started"),
    ],
)
def test_the_write_back_follows_the_rubric(text: str, expected_state: str) -> None:
    """**回写跟着 rubric 的结论走** ✓✓——**不是跟着分数走** ✓✓ ✓✓。"""
    service, progress_repository = _service()

    asyncio.run(
        service.record_evaluation(
            _evaluation(text),
            _rubric(),
            source="practice",
        ),
    )

    record = asyncio.run(progress_repository.load(LEARNER, COURSE))
    if expected_state == "not_started":
        assert record is None
        return
    assert record is not None
    point = record.value.point(CLOSURE)
    assert point is not None
    assert point.state == expected_state


def test_the_exercise_still_matches_the_rubric() -> None:
    """**评分标准与题目对得上** ✓✓——**回写的前提是标准没写歪** ✓✓ ✓✓。"""
    from agent_learning_coach.core.learning.rubric import check_rubric_matches_exercise

    exercise = Exercise(
        id="ex-closure",
        course_id=COURSE,
        type="short_answer",
        prompt="什么是闭包？",
        difficulty="basic",
        knowledge=(KnowledgeMapping(point_id=CLOSURE, weight=1.0, rationale="考闭包的定义。"),),
        expected_answer="闭包是函数加上它定义时的作用域。",
    )

    check_rubric_matches_exercise(_rubric(), exercise)
