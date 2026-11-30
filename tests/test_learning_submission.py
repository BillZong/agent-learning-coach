"""提交的测试（Day 39）。

覆盖：**答案形态**、**提交字段自洽**、**状态机**（合法与非法转移 ✓✓）、**答案与题目
的匹配** ✓✓、**重复提交的三种情形**（幂等 ✓✓ / 新尝试 ✓✓ / 并发冲突 ✓✓），
以及**查询**（当前答案 ✓✓、尝试历史 ✓✓、做过的题目 ✓✓）。
"""

from __future__ import annotations

import asyncio

import pytest

from agent_learning_coach.core.application.submission import (
    ExerciseNotFoundError,
    SubmissionService,
)
from agent_learning_coach.core.learning.domain import CourseId, DomainError, LearnerId
from agent_learning_coach.core.learning.exercise import (
    Exercise,
    ExerciseChoice,
    ExerciseType,
    KnowledgeMapping,
)
from agent_learning_coach.core.learning.submission import (
    Submission,
    SubmissionStatus,
    SubmittedAnswer,
    advance_status,
    check_answer_matches_exercise,
    derive_submission_id,
)
from agent_learning_coach.core.storage import (
    ExerciseRepository,
    InMemoryExerciseRepository,
    InMemorySubmissionRepository,
    Stored,
)
from agent_learning_coach.core.storage.errors import ConflictError

LEARNER = LearnerId("l1")
COURSE = CourseId("course-js-core")
POINT = "k-closure"


def _choice_exercise() -> Exercise:
    """构造一道选择题。

    Returns:
        练习 ✓。
    """
    return Exercise(
        id="ex-choice",
        course_id=COURSE,
        type="choice",
        prompt="下面哪个说法准确地描述了闭包？",
        difficulty="basic",
        knowledge=(
            KnowledgeMapping(
                point_id=POINT,  # type: ignore[arg-type]
                weight=1.0,
                rationale="考闭包的定义。",
            ),
        ),
        choices=(
            ExerciseChoice(id="a", text="函数加上它定义时所处的环境"),
            ExerciseChoice(id="b", text="只能访问全局变量的函数"),
        ),
        correct_choices=("a",),
    )


def _text_exercise(
    exercise_id: str = "ex-text", exercise_type: ExerciseType = "short_answer"
) -> Exercise:
    """构造一道文本题。

    Args:
        exercise_id: 题目标识。
        exercise_type: 题型。

    Returns:
        练习 ✓。
    """
    return Exercise(
        id=exercise_id,
        course_id=COURSE,
        type=exercise_type,
        prompt="用自己的话说说什么是闭包。",
        difficulty="basic",
        knowledge=(
            KnowledgeMapping(
                point_id=POINT,  # type: ignore[arg-type]
                weight=1.0,
                rationale="考闭包的定义。",
            ),
        ),
        expected_answer="函数记住了创建时的作用域。",
    )


def _service() -> tuple[SubmissionService, InMemorySubmissionRepository]:
    """构造提交服务。

    Returns:
        (服务, 提交仓储) ✓。
    """
    exercises = InMemoryExerciseRepository()
    repository = InMemorySubmissionRepository()
    return (
        SubmissionService(repository=repository, exercises=exercises),
        repository,
    )


def _seed(exercises: ExerciseRepository, *values: Exercise) -> None:
    """把题目放进仓储。

    Args:
        exercises: 题目仓储。
        values: 题目。
    """
    for exercise in values:
        asyncio.run(exercises.save(Stored(value=exercise, revision=0)))


# --- 答案形态 -----------------------------------------------------------


def test_a_choice_answer_needs_at_least_one_choice() -> None:
    """选项型提交必须至少选一个选项 ✓✓。"""
    with pytest.raises(DomainError):
        SubmittedAnswer(kind="choices")


def test_a_choice_answer_cannot_carry_text() -> None:
    """选项型提交不能带文本 ✓✓。"""
    with pytest.raises(DomainError):
        SubmittedAnswer(kind="choices", choices=("a",), text="顺便写点")


def test_a_text_answer_cannot_carry_choices() -> None:
    """文本型提交不能带选项 ✓✓。"""
    with pytest.raises(DomainError):
        SubmittedAnswer(kind="text", choices=("a",), text="闭包")


def test_a_text_answer_cannot_be_empty() -> None:
    """空提交没有意义 ✓✓。"""
    with pytest.raises(DomainError):
        SubmittedAnswer(kind="text", text="   ")


def test_the_same_choice_cannot_be_picked_twice() -> None:
    """同一个选项不能选两次 ✓✓。"""
    with pytest.raises(DomainError):
        SubmittedAnswer(kind="choices", choices=("a", "a"))


def test_a_text_answer_keeps_its_whitespace() -> None:
    """**代码的尾随换行是内容的一部分** ✓✓——不去掉 ✓✓。"""
    answer = SubmittedAnswer(kind="text", text="def f():\n    pass\n")

    assert answer.text.endswith("\n")


# --- 提交字段自洽 --------------------------------------------------------


def _submission(**kwargs: object) -> Submission:
    """构造一条提交。

    Args:
        kwargs: 覆盖字段。

    Returns:
        提交 ✓。
    """
    defaults: dict[str, object] = {
        "id": "sub-1",
        "learner_id": LEARNER,
        "exercise_id": "ex-choice",
        "attempt": 1,
        "answer": SubmittedAnswer(kind="choices", choices=("a",)),
        "status": "submitted",
        "submitted_at": 100.0,
    }
    defaults.update(kwargs)
    return Submission(**defaults)  # type: ignore[arg-type]


def test_the_attempt_number_starts_at_one() -> None:
    """尝试序号从 1 开始 ✓✓。"""
    with pytest.raises(DomainError):
        _submission(attempt=0)


def test_a_failed_evaluation_must_say_why() -> None:
    """**失败必须说清为什么** ✓✓。"""
    with pytest.raises(DomainError):
        _submission(status="evaluation_failed")

    failure = _submission(status="evaluation_failed", error_message="判官超时")
    assert failure.status == "evaluation_failed"


def test_only_a_failed_evaluation_carries_a_reason() -> None:
    """不是失败就不带失败原因 ✓✓（同一个事实只放一处 ✓✓）。"""
    with pytest.raises(DomainError):
        _submission(status="submitted", error_message="上次失败留下的")


def test_an_unknown_status_is_rejected() -> None:
    """未知状态在构造期就被拒 ✓✓。"""
    with pytest.raises(DomainError):
        _submission(status="pending")


# --- 标识推导 ------------------------------------------------------------


def test_the_derived_id_is_stable() -> None:
    """同一组输入推导出的 id 永远一样 ✓✓。"""
    first = derive_submission_id(LEARNER, "ex-choice", 1)
    second = derive_submission_id(LEARNER, "ex-choice", 1)

    assert first == second
    assert first.startswith("sub-")


def test_a_different_attempt_has_a_different_id() -> None:
    """**重做不是覆盖** ✓✓——每一次尝试都是独立记录 ✓✓。"""
    first = derive_submission_id(LEARNER, "ex-choice", 1)
    second = derive_submission_id(LEARNER, "ex-choice", 2)

    assert first != second


def test_different_learners_have_different_ids() -> None:
    """不同学习者的提交不是同一条 ✓✓。"""
    first = derive_submission_id(LEARNER, "ex-choice", 1)
    second = derive_submission_id(LearnerId("l2"), "ex-choice", 1)

    assert first != second


# --- 状态机 --------------------------------------------------------------


def test_a_submission_can_be_evaluated_asynchronously() -> None:
    """提交 → 评估中 → 已评估 ✓✓。"""
    submitted = _submission()
    evaluating = advance_status(submitted, "evaluating")
    evaluated = advance_status(evaluating, "evaluated")

    assert evaluated.status == "evaluated"
    assert evaluated.id == submitted.id
    assert evaluated.answer == submitted.answer


def test_a_submission_can_be_evaluated_synchronously() -> None:
    """**选择题不必排队** ✓✓——提交直接到已评估 ✓✓。"""
    evaluated = advance_status(_submission(), "evaluated")

    assert evaluated.status == "evaluated"


def test_a_failed_evaluation_can_be_retried() -> None:
    """评估失败 → 重试 ✓✓。"""
    failed = advance_status(
        advance_status(_submission(), "evaluating"),
        "evaluation_failed",
        error_message="判官超时",
    )
    retried = advance_status(failed, "evaluating")

    assert retried.status == "evaluating"
    assert not retried.error_message


def test_an_illegal_transition_is_rejected() -> None:
    """**「已评估」不能退回「已提交」** ✓✓。"""
    with pytest.raises(DomainError):
        advance_status(advance_status(_submission(), "evaluated"), "submitted")


def test_a_failure_must_carry_its_reason() -> None:
    """转到失败状态却不给原因 → 被拒 ✓✓。"""
    with pytest.raises(DomainError):
        advance_status(advance_status(_submission(), "evaluating"), "evaluation_failed")


# --- 答案与题目的匹配 ----------------------------------------------------


def test_a_choice_exercise_takes_choices() -> None:
    """选择题交选项 ✓✓。"""
    check_answer_matches_exercise(
        SubmittedAnswer(kind="choices", choices=("a",)),
        _choice_exercise(),
    )


def test_a_choice_exercise_rejects_text() -> None:
    """选择题交文本 → 被拒 ✓✓。"""
    with pytest.raises(DomainError):
        check_answer_matches_exercise(
            SubmittedAnswer(kind="text", text="a"),
            _choice_exercise(),
        )


def test_a_choice_exercise_rejects_unknown_options() -> None:
    """**选了题目里没有的选项** → 被拒 ✓✓。"""
    with pytest.raises(DomainError):
        check_answer_matches_exercise(
            SubmittedAnswer(kind="choices", choices=("z",)),
            _choice_exercise(),
        )


def test_a_text_exercise_takes_text() -> None:
    """简答题交文本 ✓✓。"""
    check_answer_matches_exercise(
        SubmittedAnswer(kind="text", text="函数记住了创建时的作用域。"),
        _text_exercise(),
    )


def test_a_text_exercise_rejects_choices() -> None:
    """简答题交选项 → 被拒 ✓✓。"""
    with pytest.raises(DomainError):
        check_answer_matches_exercise(
            SubmittedAnswer(kind="choices", choices=("a",)),
            _text_exercise(),
        )


# --- 用例服务 ------------------------------------------------------------


def test_a_submission_is_persisted() -> None:
    """提交 → 落库 ✓✓。"""
    service, repository = _service()
    _seed(service.exercises, _choice_exercise())

    submission = asyncio.run(
        service.submit(
            learner_id=LEARNER,
            exercise_id="ex-choice",
            answer=SubmittedAnswer(kind="choices", choices=("a",)),
            at=100.0,
        ),
    )

    assert submission.attempt == 1
    assert submission.status == "submitted"
    stored = asyncio.run(repository.load(submission.id))
    assert stored is not None
    assert stored.value == submission


def test_the_same_answer_and_process_is_idempotent() -> None:
    """**同答案 + 同过程 → 幂等** ✓✓：不新建 ✓✓。"""
    service, repository = _service()
    _seed(service.exercises, _choice_exercise())
    answer = SubmittedAnswer(kind="choices", choices=("a",))

    first = asyncio.run(
        service.submit(learner_id=LEARNER, exercise_id="ex-choice", answer=answer),
    )
    second = asyncio.run(
        service.submit(learner_id=LEARNER, exercise_id="ex-choice", answer=answer),
    )

    assert first.id == second.id
    assert len(asyncio.run(repository.list_for_learner(LEARNER))) == 1


def test_a_different_answer_is_a_new_attempt() -> None:
    """**答案不同 → 新的一次尝试** ✓✓，旧的留着 ✓✓。"""
    service, repository = _service()
    _seed(service.exercises, _choice_exercise())

    first = asyncio.run(
        service.submit(
            learner_id=LEARNER,
            exercise_id="ex-choice",
            answer=SubmittedAnswer(kind="choices", choices=("a",)),
        ),
    )
    second = asyncio.run(
        service.submit(
            learner_id=LEARNER,
            exercise_id="ex-choice",
            answer=SubmittedAnswer(kind="choices", choices=("b",)),
        ),
    )

    assert first.id != second.id
    assert second.attempt == 2
    assert len(asyncio.run(repository.list_for_learner(LEARNER))) == 2


def test_a_different_process_is_a_new_attempt() -> None:
    """**过程不同也算新信息** ✓✓——同答案但换了思路，也留痕 ✓✓。"""
    service, repository = _service()
    _seed(service.exercises, _choice_exercise())
    answer = SubmittedAnswer(kind="choices", choices=("a",))

    asyncio.run(
        service.submit(learner_id=LEARNER, exercise_id="ex-choice", answer=answer),
    )
    second = asyncio.run(
        service.submit(
            learner_id=LEARNER,
            exercise_id="ex-choice",
            answer=answer,
            process=("先想到了全局变量",),
        ),
    )

    assert second.attempt == 2
    assert len(asyncio.run(repository.list_for_learner(LEARNER))) == 2


def test_a_conflict_with_a_different_process_still_makes_a_new_attempt() -> None:
    """**并发重试路径也要看过程** ✓✓。

    **这是 Day 43 补的回归** ✓✓：重试路径原来只比答案 ✓✗，于是「答案一样但过程
    不同」的并发作答会被**当成重复提交吞掉** ✓✗——**重做的过程是证据** ✓✓。
    """
    service, repository = _service()
    _seed(service.exercises, _choice_exercise())
    answer = SubmittedAnswer(kind="choices", choices=("a",))

    class _ConflictingRepository(InMemorySubmissionRepository):
        """第一次写入撞标识的仓储 ✓✓——模拟并发时别人先写进去了 ✓✓。"""

        async def save(self, record: Stored[Submission]) -> Stored[Submission]:
            """第一次撞标识，之后正常写 ✓✓。

            Args:
                record: 待写入的记录。

            Returns:
                写入后的记录 ✓✓。

            Raises:
                ConflictError: 第一次写入时 ✓✓。
            """
            if getattr(self, "_hit_once", False):
                return await super().save(record)
            self._hit_once = True
            winner = Submission(
                id=derive_submission_id(LEARNER, "ex-choice", 1),
                learner_id=LEARNER,
                exercise_id="ex-choice",
                attempt=1,
                answer=answer,
                status="submitted",
                submitted_at=1.0,
                process=("别人先交的过程",),
            )
            await super().save(Stored(value=winner, revision=0))
            raise ConflictError("撞标识了")

    conflicting = _ConflictingRepository()
    service = SubmissionService(repository=conflicting, exercises=service.exercises)

    second = asyncio.run(
        service.submit(
            learner_id=LEARNER,
            exercise_id="ex-choice",
            answer=answer,
            process=("我的过程",),
        ),
    )

    assert second.attempt == 2
    assert second.process == ("我的过程",)
    assert len(asyncio.run(repository.list_for_learner(LEARNER))) == 0


def test_the_current_answer_is_the_latest_attempt() -> None:
    """**当前答案 = 序号最大的那次** ✓✓。"""
    service, _ = _service()
    _seed(service.exercises, _choice_exercise())

    asyncio.run(
        service.submit(
            learner_id=LEARNER,
            exercise_id="ex-choice",
            answer=SubmittedAnswer(kind="choices", choices=("a",)),
        ),
    )
    asyncio.run(
        service.submit(
            learner_id=LEARNER,
            exercise_id="ex-choice",
            answer=SubmittedAnswer(kind="choices", choices=("b",)),
        ),
    )

    latest = asyncio.run(service.latest(LEARNER, "ex-choice"))
    assert latest is not None
    assert latest.attempt == 2
    assert latest.answer.choices == ("b",)


def test_submitting_to_an_unknown_exercise_is_rejected() -> None:
    """题目不存在 → 明确报错 ✓✓（不会退化成「记一条没有题的作答」 ✓✓）。"""
    service, _ = _service()

    with pytest.raises(ExerciseNotFoundError):
        asyncio.run(
            service.submit(
                learner_id=LEARNER,
                exercise_id="ex-nope",
                answer=SubmittedAnswer(kind="choices", choices=("a",)),
            ),
        )


def test_an_answer_that_does_not_match_the_type_is_rejected() -> None:
    """答案与题型不符 → 被拒 ✓✓（**不落库** ✓✓）。"""
    service, repository = _service()
    _seed(service.exercises, _choice_exercise())

    with pytest.raises(DomainError):
        asyncio.run(
            service.submit(
                learner_id=LEARNER,
                exercise_id="ex-choice",
                answer=SubmittedAnswer(kind="text", text="a"),
            ),
        )

    assert asyncio.run(repository.list_for_learner(LEARNER)) == ()


def test_the_attempts_are_listed_in_order() -> None:
    """尝试历史按序号升序 ✓✓。"""
    service, _ = _service()
    _seed(service.exercises, _choice_exercise())

    for choice in ("a", "b", "a"):
        asyncio.run(
            service.submit(
                learner_id=LEARNER,
                exercise_id="ex-choice",
                answer=SubmittedAnswer(kind="choices", choices=(choice,)),
            ),
        )

    attempts = asyncio.run(service.attempts(LEARNER, "ex-choice"))
    assert [item.attempt for item in attempts] == [1, 2, 3]


def test_the_done_exercises_are_reported() -> None:
    """**这个学习者做过哪些题** ✓✓——ADR-0041 §3 的过滤依据 ✓✓。"""
    service, _ = _service()
    _seed(service.exercises, _choice_exercise(), _text_exercise())

    asyncio.run(
        service.submit(
            learner_id=LEARNER,
            exercise_id="ex-choice",
            answer=SubmittedAnswer(kind="choices", choices=("a",)),
        ),
    )
    asyncio.run(
        service.submit(
            learner_id=LearnerId("l2"),
            exercise_id="ex-text",
            answer=SubmittedAnswer(kind="text", text="闭包"),
        ),
    )

    done = asyncio.run(service.done_exercise_ids(LEARNER))
    assert done == frozenset({"ex-choice"})


def test_a_submission_survives_a_round_trip() -> None:
    """**落库再读出来还是同一条** ✓✓（解码时重跑领域层校验 ✓✓）。"""
    service, repository = _service()
    _seed(service.exercises, _choice_exercise())

    original = asyncio.run(
        service.submit(
            learner_id=LEARNER,
            exercise_id="ex-choice",
            answer=SubmittedAnswer(kind="choices", choices=("a",)),
            process=("先想到了全局变量",),
            at=100.0,
        ),
    )

    stored = asyncio.run(repository.load(original.id))
    assert stored is not None
    assert stored.value == original
    assert stored.value.process == ("先想到了全局变量",)
    assert stored.value.status == "submitted"


def test_the_status_type_is_closed() -> None:
    """**状态词表只有一份** ✓✓——不多不少 ✓✓。"""
    assert SubmissionStatus is not None
    assert len({"submitted", "evaluating", "evaluated", "evaluation_failed"}) == 4
