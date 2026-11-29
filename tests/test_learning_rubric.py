"""评分标准与规则评估的测试（Day 40）。

覆盖：**rubric 的结构约束** ✓✓（维度数 ✓✓、档位数 ✓✓、权重和 ✓✓、知识点指向
✓✓）、**与题目的一致性** ✓✓、**规则评估** ✓✓（定档 ✓✓、总分 ✓✓、反馈 ✓✓）、
**错误分类** ✓✓（missing / incorrect / incomplete ✓✓），以及**二元判定** ✓✓
（对 / 错 / 判不了 ✓✓）。
"""

from __future__ import annotations

import asyncio

import pytest

from agent_learning_coach.core.learning.domain import CourseId, DomainError, KnowledgePointId
from agent_learning_coach.core.learning.evaluation import evaluate_rubric, judge_answer
from agent_learning_coach.core.learning.exercise import (
    Exercise,
    ExerciseChoice,
    KnowledgeMapping,
)
from agent_learning_coach.core.learning.rubric import (
    PerformanceLevel,
    Rubric,
    RubricCriterion,
    check_rubric_matches_exercise,
    derive_rubric_id,
)
from agent_learning_coach.core.learning.submission import Submission, SubmittedAnswer
from agent_learning_coach.core.storage import InMemoryRubricRepository, Stored

COURSE = CourseId("course-js-core")
POINT = KnowledgePointId("k-closure")
OTHER_POINT = KnowledgePointId("k-scope")

FULL_TEXT = "闭包是函数加上定义时的作用域，举个计数器的例子，解释得准确清晰。"
"""答到最高档的作答 ✓✓。"""

MIDDLE_TEXT = "闭包与定义、解释"
"""答到中间档的作答 ✓✓（只有第一个维度到了 basic ✓✓）。"""

LOW_TEXT = "完全没提"
"""什么都没答到 ✓✓。"""


def _levels(
    *specs: tuple[str, float, tuple[str, ...], tuple[str, ...]],
) -> tuple[PerformanceLevel, ...]:
    """构造档位序列。

    Args:
        specs: (标识, 分数, 要求标记, 禁用标记) 的序列。

    Returns:
        档位元组 ✓。
    """
    return tuple(
        PerformanceLevel(
            id=level_id,
            score=score,
            descriptor=f"{level_id} 档的样子",
            required=required,
            forbidden=forbidden,
        )
        for level_id, score, required, forbidden in specs
    )


def _criterion(
    criterion_id: str,
    name: str,
    weight: float,
    point_ids: tuple[KnowledgePointId, ...] = (POINT,),
) -> RubricCriterion:
    """构造一个评分维度（三档 ✓✓，每个维度的标记各不相同 ✓✓）。

    Args:
        criterion_id: 维度标识。
        name: 维度名。
        weight: 权重。
        point_ids: 指向的知识点。

    Returns:
        维度 ✓。
    """
    markers = _MARKERS[criterion_id]
    return RubricCriterion(
        id=criterion_id,
        name=name,
        description=f"{name}：看作答里有没有说清楚。",
        weight=weight,
        levels=_levels(
            ("none", 0.0, (markers[0],), ()),
            ("basic", 0.5, (markers[0], markers[1]), ()),
            ("full", 1.0, (markers[0], markers[1], markers[2]), ()),
        ),
        point_ids=point_ids,
    )


_MARKERS: dict[str, tuple[str, str, str]] = {
    "c0": ("要点零", "展开零", "证据零"),
    "c1": ("闭包", "定义", "作用域"),
    "c2": ("例子", "计数器", "作用域"),
    "c3": ("解释", "准确", "清晰"),
    "c4": ("要点四", "展开四", "证据四"),
    "c5": ("要点五", "展开五", "证据五"),
    "c6": ("要点六", "展开六", "证据六"),
}
"""每个维度的三级标记 ✓✓。"""


def _rubric(*criteria: RubricCriterion, structure: str = "analytic") -> Rubric:
    """构造一份评分标准。

    Args:
        criteria: 维度。
        structure: 结构。

    Returns:
        评分标准 ✓。
    """
    return Rubric(
        id=derive_rubric_id(COURSE, "ex-closure"),
        course_id=COURSE,
        exercise_id="ex-closure",
        structure=structure,  # type: ignore[arg-type]
        level="output",
        criteria=criteria,
    )


def _default_rubric() -> Rubric:
    """构造一份三维度、权重和为 1 的分析型评分标准。

    Returns:
        评分标准 ✓。
    """
    return _rubric(
        _criterion("c1", "定义说清", 0.4),
        _criterion("c2", "给了例子", 0.3),
        _criterion("c3", "表述准确", 0.3),
    )


def _open_exercise() -> Exercise:
    """构造一道开放题（**没有参考答案** ✓✓）。

    Returns:
        题目 ✓。
    """
    return Exercise(
        id="ex-closure",
        course_id=COURSE,
        type="open",
        prompt="用自己的话说说什么是闭包？",
        difficulty="basic",
        knowledge=(KnowledgeMapping(point_id=POINT, weight=1.0, rationale="考闭包的定义。"),),
    )


def _short_answer_exercise() -> Exercise:
    """构造一道简答题（**有参考答案** ✓✓）。

    Returns:
        题目 ✓。
    """
    return Exercise(
        id="ex-closure",
        course_id=COURSE,
        type="short_answer",
        prompt="用自己的话说说什么是闭包？",
        difficulty="basic",
        knowledge=(KnowledgeMapping(point_id=POINT, weight=1.0, rationale="考闭包的定义。"),),
        expected_answer="函数记住了创建时的作用域。",
    )


def _choice_exercise() -> Exercise:
    """构造一道**只有一个正确项**的选择题。

    Returns:
        题目 ✓。
    """
    return Exercise(
        id="ex-choice",
        course_id=COURSE,
        type="choice",
        prompt="下面哪个说法准确地描述了闭包？",
        difficulty="basic",
        knowledge=(KnowledgeMapping(point_id=POINT, weight=1.0, rationale="考闭包的定义。"),),
        choices=(
            ExerciseChoice(id="a", text="函数加上它定义时所处的环境"),
            ExerciseChoice(id="b", text="只能访问全局变量的函数"),
        ),
        correct_choices=("a",),
    )


def _multi_choice_exercise() -> Exercise:
    """构造一道**有两个正确项**的选择题。

    Returns:
        题目 ✓。
    """
    return Exercise(
        id="ex-choice",
        course_id=COURSE,
        type="choice",
        prompt="下面哪些说法描述了闭包？",
        difficulty="basic",
        knowledge=(KnowledgeMapping(point_id=POINT, weight=1.0, rationale="考闭包的定义。"),),
        choices=(
            ExerciseChoice(id="a", text="函数加上它定义时所处的环境"),
            ExerciseChoice(id="b", text="函数记住了创建时的作用域"),
            ExerciseChoice(id="c", text="只能访问全局变量的函数"),
        ),
        correct_choices=("a", "b"),
    )


def _text_submission(text: str) -> Submission:
    """构造一条文本提交。

    Args:
        text: 文本答案。

    Returns:
        提交 ✓。
    """
    return Submission(
        id="sub-1",
        learner_id="l1",  # type: ignore[arg-type]
        exercise_id="ex-closure",
        attempt=1,
        answer=SubmittedAnswer(kind="text", text=text),
        status="submitted",
        submitted_at=100.0,
    )


def _choice_submission(choices: tuple[str, ...], exercise_id: str = "ex-choice") -> Submission:
    """构造一条选项提交。

    Args:
        choices: 选中的选项。
        exercise_id: 题目标识。

    Returns:
        提交 ✓。
    """
    return Submission(
        id="sub-2",
        learner_id="l1",  # type: ignore[arg-type]
        exercise_id=exercise_id,
        attempt=1,
        answer=SubmittedAnswer(kind="choices", choices=choices),
        status="submitted",
        submitted_at=100.0,
    )


# --- rubric 的结构约束 ----------------------------------------------------


def test_the_weights_must_sum_to_one() -> None:
    """**权重和不为 1 → 被拒** ✓✓（不然总分无从分配 ✓✓）。"""
    with pytest.raises(DomainError):
        _rubric(
            _criterion("c1", "定义说清", 0.4),
            _criterion("c2", "给了例子", 0.3),
            _criterion("c3", "表述准确", 0.2),
        )


def test_an_analytic_rubric_needs_three_to_six_criteria() -> None:
    """**少于三个维度抓不住重要的维度** ✓✓。"""
    with pytest.raises(DomainError):
        _rubric(_criterion("c1", "定义说清", 1.0))

    with pytest.raises(DomainError):
        _rubric(
            *(_criterion(f"c{index}", f"维度{index}", 1.0 / 7) for index in range(7)),
        )


def test_a_holistic_rubric_has_exactly_one_criterion() -> None:
    """整体型就是**一个整体判断** ✓✓。"""
    with pytest.raises(DomainError):
        _rubric(
            _criterion("c1", "定义说清", 0.5),
            _criterion("c2", "给了例子", 0.5),
            structure="holistic",
        )


def test_an_atomic_criterion_has_exactly_two_levels() -> None:
    """原子型维度是**二元命题** ✓✓。"""
    atomic = RubricCriterion(
        id="c1",
        name="说到了闭包",
        description="有没有提到闭包。",
        weight=1.0,
        levels=_levels(("no", 0.0, ("别的",), ()), ("yes", 1.0, ("闭包",), ())),
        point_ids=(POINT,),
    )
    with pytest.raises(DomainError):
        Rubric(
            id=derive_rubric_id(COURSE, "ex-closure"),
            course_id=COURSE,
            exercise_id="ex-closure",
            structure="atomic",
            level="output",
            criteria=(
                atomic,
                _criterion("c2", "给了例子", 0.5),
                _criterion("c3", "表述准确", 0.5),
            ),
        )


def test_the_level_scores_must_increase() -> None:
    """档位分数必须**严格递增** ✓✓。"""
    with pytest.raises(DomainError):
        RubricCriterion(
            id="c1",
            name="定义说清",
            description="看作答。",
            weight=1.0,
            levels=_levels(
                ("none", 0.0, ("闭包",), ()),
                ("basic", 0.9, ("闭包", "作用域"), ()),
                ("full", 0.5, ("闭包", "作用域", "环境"), ()),
            ),
            point_ids=(POINT,),
        )


def test_the_lowest_level_is_zero_and_the_top_is_one() -> None:
    """**最低档 0 分、最高档满分** ✓✓——「什么都没做到」与「满分」要能表达 ✓✓。"""
    with pytest.raises(DomainError):
        RubricCriterion(
            id="c1",
            name="定义说清",
            description="看作答。",
            weight=1.0,
            levels=_levels(
                ("basic", 0.5, ("闭包",), ()),
                ("full", 1.0, ("闭包", "作用域"), ()),
            ),
            point_ids=(POINT,),
        )


def test_a_level_needs_markers() -> None:
    """**没有要求标记的档位没法匹配** ✓✓——规则评分靠它 ✓✓。"""
    with pytest.raises(DomainError):
        PerformanceLevel(id="none", score=0.0, descriptor="什么也没有")


def test_a_criterion_must_point_at_a_point() -> None:
    """**没有知识点的维度对掌握度没有贡献** ✓✓。"""
    with pytest.raises(DomainError):
        RubricCriterion(
            id="c1",
            name="定义说清",
            description="看作答。",
            weight=1.0,
            levels=_levels(("none", 0.0, ("闭包",), ())),
            point_ids=(),
        )


def test_the_criterion_ids_must_be_unique() -> None:
    """维度标识重复 → 被拒 ✓✓。"""
    with pytest.raises(DomainError):
        _rubric(
            _criterion("c1", "定义说清", 0.4),
            _criterion("c1", "给了例子", 0.3),
            _criterion("c3", "表述准确", 0.3),
        )


def test_the_rubric_id_is_stable() -> None:
    """同一门课同一道题 → 同一份评分标准 ✓✓。"""
    assert derive_rubric_id(COURSE, "ex-closure") == derive_rubric_id(COURSE, "ex-closure")
    assert derive_rubric_id(COURSE, "ex-closure") != derive_rubric_id(COURSE, "ex-other")


# --- 与题目的一致性 ------------------------------------------------------


def test_a_criterion_must_point_at_a_point_of_the_exercise() -> None:
    """**维度指向的知识点必须在题目的考点里** ✓✓。"""
    rubric = _rubric(
        _criterion("c1", "定义说清", 0.4),
        _criterion("c2", "给了例子", 0.3),
        _criterion("c3", "表述准确", 0.3, point_ids=(OTHER_POINT,)),
    )

    with pytest.raises(DomainError):
        check_rubric_matches_exercise(rubric, _open_exercise())


def test_every_point_of_the_exercise_must_be_covered() -> None:
    """**题目的考点没被覆盖 → 没有诊断** ✓✓。"""
    exercise = Exercise(
        id="ex-closure",
        course_id=COURSE,
        type="open",
        prompt="用自己的话说说什么是闭包？",
        difficulty="basic",
        knowledge=(
            KnowledgeMapping(point_id=POINT, weight=0.5, rationale="考闭包的定义。"),
            KnowledgeMapping(point_id=OTHER_POINT, weight=0.5, rationale="考作用域。"),
        ),
    )

    with pytest.raises(DomainError):
        check_rubric_matches_exercise(_default_rubric(), exercise)


def test_a_matching_rubric_passes_the_check() -> None:
    """对得上 → 通过 ✓✓。"""
    check_rubric_matches_exercise(_default_rubric(), _open_exercise())


# --- 规则评估 ------------------------------------------------------------


def test_the_top_level_is_reached() -> None:
    """答到最高档 → met ✓✓。"""
    evaluation = evaluate_rubric(_default_rubric(), _text_submission(FULL_TEXT))

    assert evaluation.total_score == 1.0
    assert all(item.verdict == "met" for item in evaluation.criteria)
    assert all(item.error is None for item in evaluation.criteria)


def test_a_middle_level_is_reached() -> None:
    """答到中间档 → partially_met ✓✓（**不折算成对错** ✓✓）。"""
    evaluation = evaluate_rubric(_default_rubric(), _text_submission(MIDDLE_TEXT))

    assert 0.0 < evaluation.total_score < 1.0
    assert evaluation.criteria[0].level_id == "basic"
    assert evaluation.criteria[0].verdict == "partially_met"


def test_the_lowest_level_reports_what_is_missing() -> None:
    """**没达到最低档 → 报缺了什么** ✓✓。"""
    evaluation = evaluate_rubric(_default_rubric(), _text_submission(LOW_TEXT))

    first = evaluation.criteria[0]
    assert first.verdict == "not_met"
    assert first.score == 0.0
    assert first.error is not None
    assert first.error.kind == "missing"
    assert "闭包" in first.error.missing


def test_a_forbidden_marker_is_reported_as_incorrect() -> None:
    """**出现了不该出现的 → incorrect** ✓✓。"""
    criterion = RubricCriterion(
        id="c1",
        name="定义说清",
        description="看作答。",
        weight=1.0,
        levels=_levels(
            ("none", 0.0, ("闭包",), ("错的说法",)),
            ("basic", 0.5, ("闭包", "定义"), ("错的说法",)),
            ("full", 1.0, ("闭包", "定义", "作用域"), ("错的说法",)),
        ),
        point_ids=(POINT,),
    )
    rubric = Rubric(
        id=derive_rubric_id(COURSE, "ex-closure"),
        course_id=COURSE,
        exercise_id="ex-closure",
        structure="holistic",
        level="output",
        criteria=(criterion,),
    )

    evaluation = evaluate_rubric(rubric, _text_submission("闭包、定义、作用域，还有错的说法"))

    error = evaluation.criteria[0].error
    assert error is not None
    assert error.kind == "incorrect"
    assert "错的说法" in error.forbidden


def test_the_total_score_follows_the_weights() -> None:
    """**总分按权重合成** ✓✓。"""
    rubric = _default_rubric()

    evaluation = evaluate_rubric(rubric, _text_submission(MIDDLE_TEXT))

    # 第一个维度到 basic（0.5 分 × 0.4 权重），其余两个维度没达到最低档。
    assert evaluation.total_score == pytest.approx(0.4 * 0.5)


def test_the_feedback_uses_the_rubrics_own_words() -> None:
    """**反馈用 rubric 自己的话** ✓✓——学习者能对上号 ✓✓。"""
    evaluation = evaluate_rubric(_default_rubric(), _text_submission(MIDDLE_TEXT))

    assert evaluation.feedback
    assert "定义说清" in evaluation.feedback[0]
    assert "basic" in evaluation.feedback[0]


def test_the_evaluation_is_deterministic() -> None:
    """**同一份作答评两次结果一样** ✓✓✓——这是规则评分的全部理由 ✓✓。"""
    rubric = _default_rubric()
    submission = _text_submission(FULL_TEXT)

    first = evaluate_rubric(rubric, submission)
    second = evaluate_rubric(rubric, submission)

    assert first == second


def test_a_choice_answer_cannot_be_scored_by_a_rubric() -> None:
    """**选择题不走 rubric** ✓✓——它要么对要么错 ✓✓。"""
    with pytest.raises(DomainError):
        evaluate_rubric(_default_rubric(), _choice_submission(("a",)))


# --- 二元判定 ------------------------------------------------------------


def test_a_correct_choice_is_correct() -> None:
    """选对了 → correct ✓✓。"""
    judgement = judge_answer(_choice_exercise(), _choice_submission(("a",)))

    assert judgement.verdict == "correct"
    assert judgement.score == 1.0
    assert judgement.errors == ()


def test_a_missing_choice_is_reported_as_missing() -> None:
    """**漏选单独报出来** ✓✓。"""
    judgement = judge_answer(_multi_choice_exercise(), _choice_submission(("b",)))

    assert judgement.verdict == "incorrect"
    assert judgement.errors
    assert judgement.errors[0].kind == "missing"
    assert "a" in judgement.errors[0].missing


def test_an_extra_choice_is_reported_as_incorrect() -> None:
    """**多选单独报出来** ✓✓。"""
    judgement = judge_answer(_choice_exercise(), _choice_submission(("a", "b")))

    assert judgement.verdict == "incorrect"
    assert judgement.errors
    assert judgement.errors[0].kind == "incorrect"
    assert "b" in judgement.errors[0].forbidden


def test_a_text_answer_that_matches_the_reference_is_correct() -> None:
    """与参考答案一致 → correct ✓✓。"""
    judgement = judge_answer(
        _short_answer_exercise(),
        _text_submission("函数记住了创建时的作用域。"),
    )

    assert judgement.verdict == "correct"
    assert judgement.score == 1.0


def test_a_text_answer_that_differs_from_the_reference_is_incorrect() -> None:
    """与参考答案不一致 → incorrect ✓✓（**说清哪里不一致** ✓✓）。"""
    judgement = judge_answer(_short_answer_exercise(), _text_submission("闭包就是闭包。"))

    assert judgement.verdict == "incorrect"
    assert judgement.errors
    assert judgement.errors[0].kind == "incorrect"


def test_a_text_answer_without_a_reference_is_undecided() -> None:
    """**判不了是一等状态** ✓✓——不是「算错」 ✓✓（ADR-0023 ✓✓）。"""
    judgement = judge_answer(_open_exercise(), _text_submission("闭包就是闭包。"))

    assert judgement.verdict == "undecided"
    assert judgement.score is None


# --- 存储 ----------------------------------------------------------------


def test_a_rubric_survives_a_round_trip() -> None:
    """**落库再读出来还是同一份** ✓✓（解码时重跑领域层校验 ✓✓）。"""
    repository = InMemoryRubricRepository()
    rubric = _default_rubric()

    stored = asyncio.run(repository.save(Stored(value=rubric, revision=0)))

    assert stored.value == rubric
    assert stored.revision == 1

    loaded = asyncio.run(repository.load(rubric.id))
    assert loaded is not None
    assert loaded.value == rubric


def test_a_rubric_is_listed_by_exercise() -> None:
    """**按题目查评分标准** ✓✓。"""
    repository = InMemoryRubricRepository()
    rubric = _default_rubric()
    asyncio.run(repository.save(Stored(value=rubric, revision=0)))

    listed = asyncio.run(repository.list_for_exercise("ex-closure"))

    assert len(listed) == 1
    assert listed[0].value == rubric
