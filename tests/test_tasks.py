"""异步任务的测试（Day 58）。

覆盖三块 ✓✓：

1. **领域模型与状态机** ✓✓——**事件是唯一权威** ✓✓、**状态由折叠得出** ✓✓、
   **非法迁移被拒** ✓✓、**序号连续** ✓✓；
2. **用例服务** ✓✓——**提交 / 查询 / 取消 / 回答确认** ✓✓、**失败要留下记录**
   ✓✓、**乐观锁冲突要重读重试** ✓✓；
3. **后台执行器** ✓✓——**它是公开注入点** ✓✓，**测试用一个「当场跑完」的** ✓✓
   （**不 monkeypatch** ✓✓）✓✓ ✓✓。
"""

from __future__ import annotations

import asyncio
from collections.abc import Coroutine
from typing import Any

import pytest

from agent_learning_coach.core.application.tasks import (
    APPROVE,
    REJECT,
    ConfirmationDrifted,
    TaskOutcome,
    TaskPreparation,
    TaskService,
    TaskWaiting,
)
from agent_learning_coach.core.application.workflow import NotFoundError, WorkflowError
from agent_learning_coach.core.learning.domain import DomainError, LearnerId
from agent_learning_coach.core.storage import (
    ConflictError,
    InMemoryTaskRepository,
    Stored,
)
from agent_learning_coach.core.tasks import (
    Task,
    TaskConfirmation,
    TaskEvent,
    TaskId,
    TaskResult,
    cancel_task,
    confirm_task,
    create_task,
    derive_task_id,
    is_cancellable,
    report_progress,
    start_task,
    submit_task,
    succeed_task,
    wait_for_confirmation,
)

AT = 1_700_000_000.0
"""固定时刻 ✓✓——**测试不读真实时钟** ✓✓。"""


class _InlineRunner:
    """**当场把排队的活跑完** ✓✓——**测试要确定性** ✓✓。

    **它走的是公开注入点** ✓✓（``TaskService.runner`` ✓✓），
    **不是 monkeypatch** ✓✓ ✓✓。
    """

    def __init__(self) -> None:
        """准备一个空队列 ✓✓。"""
        self.pending: list[Coroutine[Any, Any, None]] = []

    def spawn(self, work: Coroutine[Any, Any, None]) -> None:
        """**把活排进队列** ✓✓——**不立刻跑** ✓✓。

        Args:
            work: 要跑的协程 ✓✓。
        """
        self.pending.append(work)

    async def drain(self) -> None:
        """**把排队的活都跑一遍** ✓✓——**包括跑的过程中新排的** ✓✓。

        Returns:
            无 ✓✓。
        """
        while self.pending:
            work = self.pending.pop(0)
            await work


class _Recorder:
    """**记下处理器被怎么调用的** ✓✓。"""

    async def owner_of(self, subject: str) -> LearnerId:
        """**这条任务归谁** ✓✓--**替身只管记，不解析主体** ✓✓。

        Args:
            subject: 任务对象 ✓✓。

        Returns:
            一个固定的学习者 ✓✓。
        """
        return LearnerId("learner-recorder")

    def __init__(self, *, result: TaskResult | None = None) -> None:
        """准备一个干净的记录器 ✓✓。

        Args:
            result: 完成时要交出去的产出物 ✓✓。
        """
        self.prepared = 0
        self.completed = 0
        self.result = result

    async def prepare(self, task: Task) -> TaskPreparation:
        """**记一次「算」** ✓✓。

        Args:
            task: 任务 ✓✓。

        Returns:
            **要等人确认** ✓✓。
        """
        self.prepared += 1
        return TaskWaiting(
            confirmation=TaskConfirmation(
                id=f"confirm-{task.id}",
                kind="demo",
                summary="要你点个头",
                changes=("插入一个单元",),
                reason="动了承诺",
                fingerprint="abc123",
            ),
        )

    async def complete(
        self,
        task: Task,
        confirmation: TaskConfirmation | None,
    ) -> TaskOutcome:
        """**记一次「做」** ✓✓。

        Args:
            task: 任务 ✓✓。
            confirmation: 人确认的那一版 ✓✓。

        Returns:
            产出 ✓✓。
        """
        self.completed += 1
        return TaskOutcome(message="做完了", result=self.result)


class _Failing:
    """**一上来就失败的处理器** ✓✓。"""

    async def prepare(self, task: Task) -> TaskPreparation:
        """**失败** ✓✓。

        Args:
            task: 任务 ✓✓。

        Raises:
            RuntimeError: 总是失败 ✓✓。
        """
        raise RuntimeError("处理器坏了")

    async def complete(self, task: Task, confirmation: TaskConfirmation) -> TaskOutcome:
        """**不该被调到** ✓✓。

        Args:
            task: 任务 ✓✓。
            confirmation: 人确认的那一版 ✓✓。

        Raises:
            AssertionError: 不该被调到 ✓✓。
        """
        raise AssertionError("不该走到这里")


class _Drifting(_Recorder):
    """**提案会变的处理器** ✓✓。"""

    async def complete(
        self,
        task: Task,
        confirmation: TaskConfirmation | None,
    ) -> TaskOutcome:
        """**说提案变了** ✓✓。

        Args:
            task: 任务 ✓✓。
            confirmation: 人确认的那一版 ✓✓。

        Raises:
            ConfirmationDrifted: 总是漂移 ✓✓。
        """
        self.completed += 1
        raise ConfirmationDrifted(
            TaskConfirmation(
                id=f"confirm-{task.id}",
                kind="demo",
                summary="换了别的提案",
                changes=("插入两个单元",),
                reason="动了承诺",
                fingerprint="def456",
            ),
        )


def _service(handler: Any = None, *, runner: _InlineRunner | None = None) -> TaskService:
    """**造一套任务服务** ✓✓。

    Args:
        handler: 处理器 ✓✓。
        runner: 后台执行器 ✓✓。

    Returns:
        服务 ✓✓。
    """
    return TaskService(
        tasks=InMemoryTaskRepository(),
        handlers={"demo": handler if handler is not None else _Recorder()},
        runner=runner if runner is not None else _InlineRunner(),
        clock=lambda: AT,
    )


# --- 领域模型与状态机 -----------------------------------------------------


def test_a_new_task_is_queued() -> None:
    """**新任务停在「已提交」** ✓✓——**只有一条事件** ✓✓ ✓✓。"""
    task = create_task(TaskId("task-1"), "demo", "g1", at=AT)

    assert task.state == "queued"
    assert len(task.events) == 1
    assert task.events[0].sequence == 1


def test_state_comes_from_the_events() -> None:
    """**状态由事件折叠出来** ✓✓——**不另存一个状态字段** ✓✓ ✓✓。"""
    task = create_task(TaskId("task-1"), "demo", "g1", at=AT)
    task = start_task(task, at=AT)
    task = report_progress(task, at=AT, message="算了一半")

    assert task.state == "running"
    assert [event.kind for event in task.events] == ["queued", "started", "progress"]


def test_waiting_for_confirmation_is_not_terminal() -> None:
    """**「等人确认」不是终态** ✓✓——**人一点头它还会继续** ✓✓ ✓✓。"""
    task = create_task(TaskId("task-1"), "demo", "g1", at=AT)
    task = start_task(task, at=AT)
    task = wait_for_confirmation(
        task,
        at=AT,
        confirmation=TaskConfirmation(
            id="c1",
            kind="demo",
            summary="要你点个头",
        ),
    )

    assert task.state == "waiting_confirmation"
    assert not task.is_terminal
    assert task.is_quiescent
    assert task.confirmation is not None
    assert task.confirmation.id == "c1"


def test_confirming_puts_the_task_back_to_running() -> None:
    """**点了头之后是「在跑」，不是「成了」** ✓✓——**活还没干完** ✓✓ ✓✓。"""
    task = create_task(TaskId("task-1"), "demo", "g1", at=AT)
    task = start_task(task, at=AT)
    task = wait_for_confirmation(
        task,
        at=AT,
        confirmation=TaskConfirmation(id="c1", kind="demo", summary="点头"),
    )
    task = confirm_task(task, at=AT)

    assert task.state == "running"
    assert task.confirmation is None


def test_illegal_transition_is_rejected() -> None:
    """**非法迁移被拒** ✓✓——**迁移表是唯一权威** ✓✓ ✓✓。"""
    task = create_task(TaskId("task-1"), "demo", "g1", at=AT)

    with pytest.raises(DomainError):
        succeed_task(task, at=AT, message="没跑就成功了")


def test_a_finished_task_cannot_be_cancelled() -> None:
    """**到终态的任务不能取消** ✓✓。"""
    task = create_task(TaskId("task-1"), "demo", "g1", at=AT)
    task = start_task(task, at=AT)
    task = succeed_task(task, at=AT, message="做完了")

    assert not is_cancellable(task.state)
    with pytest.raises(DomainError):
        cancel_task(task, at=AT, message="再取消一次")


def test_an_event_needs_a_positive_sequence() -> None:
    """**序号必须是从 1 开始的正整数** ✓✓。"""
    with pytest.raises(DomainError):
        TaskEvent(sequence=0, kind="queued", at=AT, message="提交")


def test_an_unknown_event_kind_is_rejected() -> None:
    """**不认识的事件种类被拒** ✓✓。"""
    with pytest.raises(DomainError):
        TaskEvent(sequence=1, kind="胡说的", at=AT, message="提交")  # type: ignore[arg-type]


def test_a_succeeded_task_without_a_result_has_none() -> None:
    """**没有产出物的成功任务，产出物就是空** ✓✓。"""
    task = create_task(TaskId("task-1"), "demo", "g1", at=AT)
    task = start_task(task, at=AT)
    task = succeed_task(task, at=AT, message="做完了")

    assert task.result is None


def test_a_task_needs_at_least_one_event() -> None:
    """**没有事件的任务不成立** ✓✓——**状态是折叠出来的，没事件就没状态** ✓✓ ✓✓。"""
    with pytest.raises(DomainError):
        Task(
            id=TaskId("task-1"),
            kind="demo",
            subject="g1",
            created_at=AT,
        )


def test_event_sequence_numbers_must_be_continuous() -> None:
    """**序号必须从 1 连续** ✓✓——**它是 SSE 的游标** ✓✓ ✓✓。"""
    with pytest.raises(DomainError):
        Task(
            id=TaskId("task-1"),
            kind="demo",
            subject="g1",
            created_at=AT,
            events=(
                TaskEvent(sequence=1, kind="queued", at=AT, message="提交"),
                TaskEvent(sequence=3, kind="started", at=AT, message="开始"),
            ),
        )


def test_an_illegal_event_chain_is_rejected() -> None:
    """**事件链非法就被拒** ✓✓——**读时重跑领域层不变量** ✓✓（ADR-0026 ✓✓）✓✓。"""
    with pytest.raises(DomainError):
        Task(
            id=TaskId("task-1"),
            kind="demo",
            subject="g1",
            created_at=AT,
            events=(
                TaskEvent(sequence=1, kind="queued", at=AT, message="提交"),
                TaskEvent(sequence=2, kind="succeeded", at=AT, message="没跑就成功了"),
            ),
        )


def test_the_first_event_must_be_queued() -> None:
    """**第一条事件必须是「已提交」** ✓✓。"""
    with pytest.raises(DomainError):
        Task(
            id=TaskId("task-1"),
            kind="demo",
            subject="g1",
            created_at=AT,
            events=(TaskEvent(sequence=1, kind="started", at=AT, message="开始"),),
        )


def test_events_after_returns_only_the_newer_ones() -> None:
    """**取某序号之后的事件** ✓✓——**断线重连靠它** ✓✓ ✓✓。"""
    task = create_task(TaskId("task-1"), "demo", "g1", at=AT)
    task = start_task(task, at=AT)

    assert [event.sequence for event in task.events_after(1)] == [2]
    assert task.events_after(2) == ()


def test_a_succeeded_task_exposes_its_result() -> None:
    """**成功的任务能拿到产出物** ✓✓。"""
    task = create_task(TaskId("task-1"), "demo", "g1", at=AT)
    task = start_task(task, at=AT)
    task = succeed_task(
        task,
        at=AT,
        message="做完了",
        result=TaskResult(kind="plan_version", id="v2"),
    )

    assert task.result is not None
    assert task.result.id == "v2"
    assert task.is_terminal


def test_task_ids_differ_between_submissions() -> None:
    """**两次提交是两个任务** ✓✓——**任务是一次活动，不是一个结论** ✓✓ ✓✓。"""
    first = derive_task_id("demo", "g1", at=AT, nonce="a")
    second = derive_task_id("demo", "g1", at=AT, nonce="b")

    assert first != second
    assert str(first).startswith("task-")


def test_create_task_rejects_empty_kind_and_subject() -> None:
    """**种类与对象不能为空** ✓✓。"""
    with pytest.raises(DomainError):
        create_task(TaskId("task-1"), "  ", "g1", at=AT)
    with pytest.raises(DomainError):
        create_task(TaskId("task-1"), "demo", "  ", at=AT)


def test_submit_task_derives_the_id() -> None:
    """**提交时顺手把 id 推导出来** ✓✓。"""
    task = submit_task("demo", "g1", at=AT, nonce="n")

    assert str(task.id).startswith("task-")
    assert task.state == "queued"


# --- 用例服务 -------------------------------------------------------------


def test_submit_queues_the_task() -> None:
    """**见同名协程** ✓✓。"""
    asyncio.run(_test_submit_queues_the_task())


async def _test_submit_queues_the_task() -> None:
    """**提交任务立刻返回「已提交」** ✓✓——**不等它做完** ✓✓ ✓✓。"""
    runner = _InlineRunner()
    service = _service(runner=runner)

    task = await service.submit("demo", "g1", payload={"reason": "补薄弱点"})
    await runner.drain()

    assert task.state == "queued"
    assert task.payload["reason"] == "补薄弱点"


def test_submitting_an_unknown_kind_is_rejected() -> None:
    """**见同名协程** ✓✓。"""
    asyncio.run(_test_submitting_an_unknown_kind_is_rejected())


async def _test_submitting_an_unknown_kind_is_rejected() -> None:
    """**没人接的种类被拒** ✓✓。"""
    service = _service()

    with pytest.raises(DomainError):
        await service.submit("没人接", "g1")


def test_reading_an_unknown_task_raises_not_found() -> None:
    """**见同名协程** ✓✓。"""
    asyncio.run(_test_reading_an_unknown_task_raises_not_found())


async def _test_reading_an_unknown_task_raises_not_found() -> None:
    """**读不存在的任务报 404** ✓✓。"""
    service = _service()

    with pytest.raises(NotFoundError):
        await service.load(TaskId("task-nobody"))


def test_the_task_runs_in_the_background() -> None:
    """**见同名协程** ✓✓。"""
    asyncio.run(_test_the_task_runs_in_the_background())


async def _test_the_task_runs_in_the_background() -> None:
    """**后台任务跑起来并停在等人确认** ✓✓——**这是它该停的地方** ✓✓ ✓✓。"""
    runner = _InlineRunner()
    recorder = _Recorder()
    service = _service(recorder, runner=runner)

    task = await service.submit("demo", "g1")
    await runner.drain()

    current = await service.load(task.id)
    assert current.value.state == "waiting_confirmation"
    assert recorder.prepared == 1
    assert recorder.completed == 0


def test_approving_lets_the_task_finish() -> None:
    """**见同名协程** ✓✓。"""
    asyncio.run(_test_approving_lets_the_task_finish())


async def _test_approving_lets_the_task_finish() -> None:
    """**点头之后任务继续跑并完成** ✓✓ ✓✓。"""
    runner = _InlineRunner()
    recorder = _Recorder(result=TaskResult(kind="plan_version", id="v2"))
    service = _service(recorder, runner=runner)
    task = await service.submit("demo", "g1")
    await runner.drain()

    await service.answer(
        task.id,
        decision=APPROVE,
        reason="可以",
        fingerprint="abc123",
    )
    await runner.drain()

    current = await service.load(task.id)
    assert current.value.state == "succeeded"
    assert current.value.result is not None
    assert current.value.result.id == "v2"


def test_approving_with_the_wrong_fingerprint_is_refused() -> None:
    """**点头要对上指纹** ✓✓--**确认的是具体的一版** ✓✓。

    **拿旧提案换新批准是不行的** ✗✗--**对不上就拒** ✓✓（ADR-0058 ✓✓）✓✓。
    """
    asyncio.run(_test_approving_with_the_wrong_fingerprint_is_refused())


async def _test_approving_with_the_wrong_fingerprint_is_refused() -> None:
    """**指纹对不上，服务层就拒绝** ✓✓。"""
    runner = _InlineRunner()
    service = _service(_Recorder(), runner=runner)
    task = await service.submit("demo", "g1")
    await runner.drain()

    with pytest.raises(DomainError, match="提案变了"):
        await service.answer(
            task.id,
            decision=APPROVE,
            reason="可以",
            fingerprint="不是这一版",
        )


def test_rejecting_ends_the_task_as_rejected() -> None:
    """**见同名协程** ✓✓。"""
    asyncio.run(_test_rejecting_ends_the_task_as_rejected())


async def _test_rejecting_ends_the_task_as_rejected() -> None:
    """**说「不」之后任务停在「被拒绝」** ✓✓——**不是「失败」** ✗✗ ✓✓。"""
    runner = _InlineRunner()
    service = _service(runner=runner)
    task = await service.submit("demo", "g1")
    await runner.drain()

    await service.answer(task.id, decision=REJECT, reason="这周没时间")

    current = await service.load(task.id)
    assert current.value.state == "rejected"
    assert current.value.events[-1].message == "这周没时间"


def test_rejecting_without_a_reason_is_rejected() -> None:
    """**见同名协程** ✓✓。"""
    asyncio.run(_test_rejecting_without_a_reason_is_rejected())


async def _test_rejecting_without_a_reason_is_rejected() -> None:
    """**拒绝要说理由** ✓✓。"""
    runner = _InlineRunner()
    service = _service(runner=runner)
    task = await service.submit("demo", "g1")
    await runner.drain()

    with pytest.raises(DomainError):
        await service.answer(task.id, decision=REJECT, reason="   ")


def test_an_unknown_decision_is_rejected() -> None:
    """**见同名协程** ✓✓。"""
    asyncio.run(_test_an_unknown_decision_is_rejected())


async def _test_an_unknown_decision_is_rejected() -> None:
    """**不认识的决定被拒** ✓✓。"""
    service = _service()

    with pytest.raises(DomainError):
        await service.answer(TaskId("task-1"), decision="也许")


def test_answering_a_task_that_is_not_waiting_is_rejected() -> None:
    """**见同名协程** ✓✓。"""
    asyncio.run(_test_answering_a_task_that_is_not_waiting_is_rejected())


async def _test_answering_a_task_that_is_not_waiting_is_rejected() -> None:
    """**不在等人确认的任务不接受回答** ✓✓。"""
    runner = _InlineRunner()
    service = _service(runner=runner)
    task = await service.submit("demo", "g1")
    await runner.drain()
    await service.cancel(task.id, reason="先取消")

    with pytest.raises(DomainError):
        await service.answer(task.id, decision=APPROVE)


def test_cancelling_a_task_works() -> None:
    """**见同名协程** ✓✓。"""
    asyncio.run(_test_cancelling_a_task_works())


async def _test_cancelling_a_task_works() -> None:
    """**叫停一个任务** ✓✓。"""
    runner = _InlineRunner()
    service = _service(runner=runner)
    task = await service.submit("demo", "g1")
    await runner.drain()

    await service.cancel(task.id, reason="不需要了")

    current = await service.load(task.id)
    assert current.value.state == "cancelled"


def test_cancelling_a_finished_task_is_rejected() -> None:
    """**见同名协程** ✓✓。"""
    asyncio.run(_test_cancelling_a_finished_task_is_rejected())


async def _test_cancelling_a_finished_task_is_rejected() -> None:
    """**叫停一个到终态的任务被拒** ✓✓。"""
    runner = _InlineRunner()
    service = _service(runner=runner)
    task = await service.submit("demo", "g1")
    await runner.drain()
    await service.answer(task.id, decision=REJECT, reason="不")

    with pytest.raises(DomainError):
        await service.cancel(task.id, reason="再叫停")


def test_a_failing_handler_leaves_a_record() -> None:
    """**见同名协程** ✓✓。"""
    asyncio.run(_test_a_failing_handler_leaves_a_record())


async def _test_a_failing_handler_leaves_a_record() -> None:
    """**处理器坏了，任务也要留下记录** ✓✓——**「卡住了没人知道」是最坏的结局**
    ✗✗ ✓✓。"""
    runner = _InlineRunner()
    service = _service(_Failing(), runner=runner)
    task = await service.submit("demo", "g1")

    await runner.drain()

    current = await service.load(task.id)
    assert current.value.state == "failed"
    assert "处理器坏了" in current.value.events[-1].message


def test_a_cancelled_task_is_not_marked_failed() -> None:
    """**见同名协程** ✓✓。"""
    asyncio.run(_test_a_cancelled_task_is_not_marked_failed())


async def _test_a_cancelled_task_is_not_marked_failed() -> None:
    """**被取消的任务不记失败** ✓✓——**取消是人的决定，不是失败** ✓✓ ✓✓。"""
    runner = _InlineRunner()
    service = _service(_Failing(), runner=runner)
    task = await service.submit("demo", "g1")
    await service.cancel(task.id, reason="不要了")

    await runner.drain()

    current = await service.load(task.id)
    assert current.value.state == "cancelled"


def test_a_drifted_proposal_asks_again() -> None:
    """**见同名协程** ✓✓。"""
    asyncio.run(_test_a_drifted_proposal_asks_again())


async def _test_a_drifted_proposal_asks_again() -> None:
    """**提案变了就重新问** ✓✓——**拿旧的确认去批准新的提案是不行的** ✗✗ ✓✓。"""
    runner = _InlineRunner()
    service = _service(_Drifting(), runner=runner)
    task = await service.submit("demo", "g1")
    await runner.drain()

    await service.answer(
        task.id,
        decision=APPROVE,
        reason="可以",
        fingerprint="abc123",
    )
    await runner.drain()

    current = await service.load(task.id)
    assert current.value.state == "waiting_confirmation"
    assert current.value.confirmation is not None
    assert current.value.confirmation.fingerprint == "def456"


def test_events_are_readable_after_a_sequence_number() -> None:
    """**见同名协程** ✓✓。"""
    asyncio.run(_test_events_are_readable_after_a_sequence_number())


async def _test_events_are_readable_after_a_sequence_number() -> None:
    """**按序号读事件** ✓✓。"""
    runner = _InlineRunner()
    service = _service(runner=runner)
    task = await service.submit("demo", "g1")
    await runner.drain()

    events = await service.events(task.id, after=1)

    assert [event.sequence for event in events] == [2, 3]


def test_a_handler_that_fails_during_completion_leaves_a_record() -> None:
    """**见同名协程** ✓✓。"""
    asyncio.run(_test_a_handler_that_fails_during_completion_leaves_a_record())


async def _test_a_handler_that_fails_during_completion_leaves_a_record() -> None:
    """**人点头之后活干砸了，也要留下记录** ✓✓。"""

    class _BadComplete:
        """**一上来就失败的处理器** ✓✓。"""

        async def prepare(self, task: Task) -> TaskPreparation:
            """**要等人确认** ✓✓。

            Args:
                task: 任务 ✓✓。

            Returns:
                等人确认 ✓✓。
            """
            return TaskWaiting(
                confirmation=TaskConfirmation(id="c1", kind="demo", summary="点头"),
            )

        async def complete(self, task: Task, confirmation: TaskConfirmation) -> TaskOutcome:
            """**失败** ✓✓。

            Args:
                task: 任务 ✓✓。
                confirmation: 人确认的那一版 ✓✓。

            Raises:
                RuntimeError: 总是失败 ✓✓。
            """
            raise RuntimeError("写到一半断了")

    runner = _InlineRunner()
    service = _service(_BadComplete(), runner=runner)
    task = await service.submit("demo", "g1")
    await runner.drain()
    await service.answer(task.id, decision=APPROVE, reason="可以")
    await runner.drain()

    current = await service.load(task.id)
    assert current.value.state == "failed"
    assert "写到一半断了" in current.value.events[-1].message


def test_a_persistent_conflict_gives_up() -> None:
    """**见同名协程** ✓✓。"""
    asyncio.run(_test_a_persistent_conflict_gives_up())


async def _test_a_persistent_conflict_gives_up() -> None:
    """**冲突一直不停就报冲突** ✓✓——**不无限重试** ✓✓ ✓✓。"""

    class _AlwaysConflicting:
        """**除了新建，每次写都冲突的仓储** ✓✓。"""

        def __init__(self) -> None:
            """准备一个干净的仓储 ✓✓。"""
            self.inner = InMemoryTaskRepository()
            self.saves = 0

        async def load(self, task_id: TaskId) -> Stored[Task] | None:
            """**读** ✓✓。

            Args:
                task_id: 任务标识 ✓✓。

            Returns:
                记录 ✓✓。
            """
            return await self.inner.load(task_id)

        async def save(self, record: Stored[Task]) -> Stored[Task]:
            """**新建放行，之后总是冲突** ✓✓。

            Args:
                record: 待写入的记录 ✓✓。

            Returns:
                新建时的写入结果 ✓✓。

            Raises:
                ConflictError: 第二次之后 ✓✓。
            """
            self.saves += 1
            if self.saves >= 2:
                raise ConflictError("有人先写了")
            return await self.inner.save(record)

    repository = _AlwaysConflicting()
    runner = _InlineRunner()
    service = TaskService(
        tasks=repository,
        handlers={"demo": _Recorder()},
        runner=runner,
        clock=lambda: AT,
    )
    task = await service.submit("demo", "g1")
    await runner.drain()

    with pytest.raises(WorkflowError):
        await service.cancel(task.id, reason="叫停")


def test_an_optimistic_lock_conflict_is_retried() -> None:
    """**见同名协程** ✓✓。"""
    asyncio.run(_test_an_optimistic_lock_conflict_is_retried())


async def _test_an_optimistic_lock_conflict_is_retried() -> None:
    """**乐观锁冲突要重读重试** ✓✓——**不是把冲突当错误甩出去** ✗✗ ✓✓。"""

    class _Conflicting:
        """**第一次写就冲突的仓储** ✓✓。"""

        def __init__(self) -> None:
            """准备一个干净的仓储 ✓✓。"""
            self.inner = InMemoryTaskRepository()
            self.saves = 0

        async def load(self, task_id: TaskId) -> Stored[Task] | None:
            """**读** ✓✓。

            Args:
                task_id: 任务标识 ✓✓。

            Returns:
                记录 ✓✓。
            """
            return await self.inner.load(task_id)

        async def save(self, record: Stored[Task]) -> Stored[Task]:
            """**第二次写冲突，其余照常** ✓✓。

            **第一次是「新建」** ✓✓——**新建不会冲突** ✓✓（**``revision == 0``**
            ✓✓）；**第二次是「改」** ✓✓——**那才可能撞上别人** ✓✓ ✓✓。

            Args:
                record: 待写入的记录 ✓✓。

            Returns:
                写入后的记录 ✓✓。

            Raises:
                ConflictError: 第二次 ✓✓。
            """
            self.saves += 1
            if self.saves == 2:
                raise ConflictError("有人先写了")
            return await self.inner.save(record)

    repository = _Conflicting()
    runner = _InlineRunner()
    service = TaskService(
        tasks=repository,
        handlers={"demo": _Recorder()},
        runner=runner,
        clock=lambda: AT,
    )

    task = await service.submit("demo", "g1")
    await runner.drain()

    current = await service.load(task.id)
    assert current.value.state == "waiting_confirmation"
    assert repository.saves > 2
