"""异步任务：用例编排——**提交、查询、取消、回答确认**。

**这一层做什么** ✓✓：**把「提交一个任务」翻译成一串状态改动** ✓✓——
**建任务、排队、跑、等人、等人答了继续跑、写成、失败** ✓✓，**每一步都留下
事件** ✓✓ ✓✓。

**它不做什么** ✓✓：**它不判断业务规则** ✓✓——**「这次调整要不要人点头」是领域
层的事** ✓✓（ADR-0057 ✓✓），**这一层只负责「问了没有」「答了没有」「答了就继续」
** ✓✓ ✓✓。

**为什么分两段** ✓✓：**``prepare`` 算清楚要做什么** ✓✓，**``complete`` 在人点头
之后把事做完** ✓✓。**分成两段才能扛住进程重启** ✓✓——**等确认可能要等几天**
✓✓，**那时候进程早就换了** ✗✗——**但「待确认的内容」在任务记录里** ✓✓，
**新的进程接手时读得到** ✓✓ ✓✓。

**「谁在后台跑」是可以换的** ✓✓——``TaskRunner`` 是一个口子 ✓✓：
**默认用 asyncio 的任务** ✓✓，**测试可以换一个** ✓✓（**走公开注入点，不
monkeypatch** ✓✓）✓✓。
"""

from __future__ import annotations

import asyncio
import time
import uuid
from collections.abc import Callable, Coroutine, Mapping
from dataclasses import dataclass, field
from typing import Any, Protocol

from agent_learning_coach.core.application.workflow import NotFoundError, WorkflowError
from agent_learning_coach.core.learning.domain import DomainError, LearnerId
from agent_learning_coach.core.storage import ConflictError, Stored, TaskRepository
from agent_learning_coach.core.tasks.transitions import (
    cancel_task,
    confirm_task,
    fail_task,
    is_cancellable,
    reject_task,
    start_task,
    submit_task,
    succeed_task,
    wait_for_confirmation,
)
from agent_learning_coach.core.tasks.types import (
    Task,
    TaskConfirmation,
    TaskEvent,
    TaskId,
    TaskResult,
    derive_idempotent_task_id,
)

APPROVE = "approve"
"""**人点了头** ✓✓。"""

REJECT = "reject"
"""**人说了不** ✓✓。"""

_MAX_RETRIES = 3
"""**乐观锁冲突时重试几次** ✓✓——**有界** ✓✓，**不是无限重试** ✓✓ ✓✓。"""


@dataclass(frozen=True)
class TaskOutcome:
    """**任务做完了的产出** ✓✓。"""

    message: str = ""
    """一句话说明 ✓✓。"""

    result: TaskResult | None = None
    """**产出物** ✓✓——**没有就为空** ✓✓ ✓✓。"""


@dataclass(frozen=True)
class TaskReady:
    """**不用等人，直接做** ✓✓。

    **它是一个标记，不带产出** ✓✓--**产出在 ``complete`` 之后才有** ✓✓--
    **「准备」阶段不产生副作用** ✓✓--**副作用全在「做」那一段** ✓✓ ✓✓。
    """


@dataclass(frozen=True)
class TaskWaiting:
    """**要等人点头** ✓✓——**带指纹** ✓✓，**确认的是具体的一版** ✓✓ ✓✓。"""

    confirmation: TaskConfirmation
    """**要确认的内容** ✓✓ ✓✓。"""


TaskPreparation = TaskReady | TaskWaiting
"""**准备阶段的产出** ✓✓——**要么成了，要么要等人** ✓✓。

**为什么用两种类型而不是一个带两个可空字段的类** ✓✓：**「既成了又要等人」是
自相矛盾的** ✗✗——**用类型把它写不出来** ✓✓，**而不是靠运行时去查** ✓✓ ✓✓。
"""


class ConfirmationDrifted(Exception):
    """**提案变了** ✓✓——**人确认的不是现在这一版** ✓✓。

    **它带新的提案** ✓✓——**重新问一次就行** ✓✓，**不能拿旧的确认去批准新的
    提案** ✗✗ ✓✓。
    """

    def __init__(self, confirmation: TaskConfirmation) -> None:
        """记住新的提案 ✓✓。

        Args:
            confirmation: 现在的提案 ✓✓。
        """
        super().__init__("提案已变化，需要重新确认")
        self.confirmation = confirmation
        """**现在的提案** ✓✓ ✓✓。"""


class TaskHandler(Protocol):
    """**任务处理器** ✓✓——**「这种任务要做什么」** ✓✓。

    **两段式** ✓✓：**``prepare`` 算** ✓✓、**``complete`` 做** ✓✓——
    **中间隔着一个人的点头** ✓✓ ✓✓。

    **「不用人点头」也是一条路** ✓✓--**``prepare`` 说「不用等」** ✓✓，
    **``complete`` 照样把事做完** ✓✓--**没有点头不等于不做** ✗✗--**不做就是
    「悄悄丢掉」** ✗✗ ✓✓ ✓✓。
    """

    async def owner_of(self, subject: str) -> LearnerId:
        """**这条任务的主体归哪个学习者** ✓✓。

        **只有处理器知道自己主体的形状** ✓✓--**API 不认识 payload 的形状**
        ✓✓（ADR-0060 ✓✓），**也不该认识 subject 的形状** ✓✓ ✓✓。

        **归属规则住在处理器里** ✓✓--**任务归它的主体的主人** ✓✓ ✓✓。

        Args:
            subject: 任务对象 ✓✓。

        Returns:
            这条任务的主人的学习者标识 ✓✓。

        Raises:
            NotFoundError: 主体不存在 ✓✓。
        """
        ...

    async def prepare(self, task: Task) -> TaskPreparation:
        """**算清楚要做什么，要不要人点头** ✓✓。

        **它没有副作用** ✓✓--**落库在 ``complete`` 里** ✓✓ ✓✓。

        Args:
            task: 任务 ✓✓。

        Returns:
            准备阶段的产出 ✓✓。
        """
        ...

    async def complete(
        self,
        task: Task,
        confirmation: TaskConfirmation | None,
    ) -> TaskOutcome:
        """**把事做完** ✓✓。

        Args:
            task: 任务 ✓✓。
            confirmation: **人确认的那一版提案** ✓✓--**不用人点头时是 ``None``**
                ✓✓--**那表示「直接做」** ✓✓--**不是「不用做」** ✓✓ ✓✓。

        Returns:
            产出 ✓✓。

        Raises:
            ConfirmationDrifted: 提案变了 ✓✓——**要重新问** ✓✓。
        """
        ...


class TaskRunner(Protocol):
    """**把活放到后台跑** ✓✓。"""

    def spawn(self, work: Coroutine[Any, Any, None]) -> None:
        """**启动一个后台任务** ✓✓。

        Args:
            work: 要跑的协程 ✓✓。
        """
        ...


class AsyncioTaskRunner:
    """**默认的后台执行器** ✓✓——**用 asyncio 的任务** ✓✓。

    **它不保证任务跑完** ✗✗——**进程退出时后台任务就没了** ✗✗。
    **「等确认」的任务不受影响** ✓✓——**它停在等人那一步** ✓✓，
    **下一步由确认请求触发** ✓✓ ✓✓。
    """

    def spawn(self, work: Coroutine[Any, Any, None]) -> None:
        """**启动一个后台任务** ✓✓。

        Args:
            work: 要跑的协程 ✓✓。
        """
        asyncio.get_running_loop().create_task(work)


@dataclass(frozen=True)
class TaskService:
    """**异步任务的用例服务** ✓✓。

    **它管的是「状态怎么走」** ✓✓——**不碰业务规则** ✓✓ ✓✓。
    """

    tasks: TaskRepository
    """**任务仓储** ✓✓。"""

    handlers: Mapping[str, TaskHandler]
    """**处理器登记表** ✓✓——**按任务种类找** ✓✓。"""

    runner: TaskRunner = field(default_factory=AsyncioTaskRunner)
    """**后台执行器** ✓✓——**默认用 asyncio** ✓✓。

    **它是无状态的** ✓✓——**要事件循环的是 ``spawn`` 那一刻** ✓✓，
    **不是构造那一刻** ✓✓ ✓✓。
    """

    clock: Callable[[], float] = time.time
    """**时钟** ✓✓——**调用方给时间戳** ✓✓（**领域层不读时钟** ✓✓，
    ADR-0053 ✓✓）✓✓。"""

    # --- 客户端能做的事 ---------------------------------------------------

    async def submit(
        self,
        kind: str,
        subject: str,
        *,
        payload: Mapping[str, Any] | None = None,
        idempotency_key: str | None = None,
    ) -> Task:
        """**提交一个任务** ✓✓--**立刻返回，不等它做完** ✓✓。

        **``idempotency_key`` 让「重发」不产生第二个任务** ✓✓--**网络会重发**
        ✗✗：**客户端没收到响应就再发一次** ✗✗ --> **不该变成两件事** ✗✗ ✓✓。
        **「这是重发」只有客户端知道** ✗✗--> **键由客户端给** ✓✓ ✓✓。

        **不给键就是新任务** ✓✓--**任务是一次活动，不是一个结论** ✓✓ ✓✓。

        Args:
            kind: 任务种类 ✓✓。
            subject: 任务对象 ✓✓。
            payload: 处理器自己解释的数据 ✓✓。
            idempotency_key: **幂等键** ✓✓；不给就每次都是新任务 ✓✓ ✓✓。

        Returns:
            处于「已提交」状态的任务 ✓✓--**带键时可能是已经存在的那个** ✓✓ ✓✓。

        Raises:
            DomainError: 没人接这种任务 ✓✓。
        """
        handler = self.handlers.get(kind)
        if handler is None:
            raise DomainError(f"没有能处理 {kind!r} 的处理器")
        if idempotency_key is not None:
            existing = await self._existing_idempotent(kind, subject, idempotency_key)
            if existing is not None:
                return existing
        task = submit_task(
            kind,
            subject,
            at=self.clock(),
            nonce=uuid.uuid4().hex,
            payload=payload,
            task_id=(
                derive_idempotent_task_id(kind, subject, idempotency_key)
                if idempotency_key is not None
                else None
            ),
        )
        try:
            record = await self.tasks.save(Stored(task))
        except ConflictError:
            # **并发提交时只有一个赢** ✓✓--**输的那个读赢家那个** ✓✓
            # （**而不是再创建一个** ✗✗）✓✓ ✓✓。
            if idempotency_key is None:
                raise
            existing = await self._existing_idempotent(kind, subject, idempotency_key)
            if existing is None:
                raise
            return existing
        self.runner.spawn(self._run(record, handler))
        return record.value

    async def _existing_idempotent(
        self,
        kind: str,
        subject: str,
        key: str,
    ) -> Task | None:
        """**按幂等键找已经存在的任务** ✓✓--**有就返回它** ✓✓ ✓✓。

        Args:
            kind: 任务种类 ✓✓。
            subject: 任务对象 ✓✓。
            key: **幂等键** ✓✓。

        Returns:
            已存在的任务 ✓✓；**没有就返回 ``None``** ✓✓ ✓✓。
        """
        task_id = derive_idempotent_task_id(kind, subject, key)
        existing = await self.tasks.load(task_id)
        return existing.value if existing is not None else None

    async def owner_of(self, kind: str, subject: str) -> LearnerId:
        """**这条任务归谁** ✓✓--**问处理器** ✓✓。

        **主体怎么解析主人，由处理器说** ✓✓--**API 不认识主体的形状** ✓✓
        （ADR-0060 ✓✓）--**这里只做委派** ✓✓ ✓✓。

        Args:
            kind: 任务种类 ✓✓。
            subject: 任务对象 ✓✓。

        Returns:
            这条任务的主人的学习者标识 ✓✓。

        Raises:
            DomainError: 没人接这种任务 ✓✓。
            NotFoundError: 主体不存在 ✓✓。
        """
        handler = self.handlers.get(kind)
        if handler is None:
            raise DomainError(f"没有能处理 {kind!r} 的处理器")
        return await handler.owner_of(subject)

    async def load(self, task_id: TaskId) -> Stored[Task]:
        """**读一个任务** ✓✓——**带存储版本号** ✓✓。

        **为什么返回整条记录** ✓✓——**客户端下次写要带上 ``revision``** ✓✓，
        **不然并发写就是静默覆盖** ✗✗（ADR-0060 ✓✓）✓✓。

        Args:
            task_id: 任务标识 ✓✓。

        Returns:
            记录 ✓✓。

        Raises:
            NotFoundError: 没有这个任务 ✓✓。
        """
        return await self._load(task_id)

    async def events(self, task_id: TaskId, *, after: int = 0) -> tuple[TaskEvent, ...]:
        """**读某序号之后的事件** ✓✓——**SSE 靠它** ✓✓。

        Args:
            task_id: 任务标识 ✓✓。
            after: 客户端已经收到的最后一条序号 ✓✓。

        Returns:
            事件元组 ✓✓。

        Raises:
            NotFoundError: 没有这个任务 ✓✓。
        """
        record = await self._load(task_id)
        return record.value.events_after(after)

    async def cancel(self, task_id: TaskId, *, reason: str) -> Task:
        """**叫停一个任务** ✓✓。

        **取消是「不再往下走」，不是「杀掉进程」** ✓✓——**已经在跑的那一步跑完
        就算了，但结果不会再被记下来** ✓✓ ✓✓。

        Args:
            task_id: 任务标识 ✓✓。
            reason: 叫停的理由 ✓✓。

        Returns:
            处于「已取消」状态的任务 ✓✓。

        Raises:
            NotFoundError: 没有这个任务 ✓✓。
            DomainError: 任务已经到终态了 ✓✓。
        """
        record = await self._load(task_id)
        if not is_cancellable(record.value.state):
            raise DomainError(f"任务已经是「{record.value.state}」，不能取消")
        updated = await self._append(record, cancel_task, message=reason)
        return updated.value

    async def answer(
        self,
        task_id: TaskId,
        *,
        decision: str,
        reason: str = "",
        fingerprint: str = "",
    ) -> Task:
        """**回答一次等待中的确认** ✓✓——**「P4-3 学习者侧确认入口」** ✓✓。

        **「没答」与「说不」是两回事** ✓✓——**这里只有两种答法：点头与拒绝**
        ✓✓，**没答就是没答** ✓✓（**任务还停在「等人确认」** ✓✓）✓✓。

        Args:
            task_id: 任务标识 ✓✓。
            decision: ``approve`` 或 ``reject`` ✓✓。
            reason: 理由 ✓✓——**拒绝时必填** ✓✓（**理由要回填** ✓✓，
                ADR-0009 ✓✓）✓✓。
            fingerprint: **你看到的那一版的指纹** ✓✓——**点头时必填** ✓✓（**提案
                变了，指纹就变** ✓✓--**不能拿旧提案换新批准** ✗✗，ADR-0058 ✓✓）；
                **拒绝时不用给** ✓✓（**「说不」不需要核对版本** ✓✓）✓✓。

        Returns:
            回答之后的任务 ✓✓。

        Raises:
            NotFoundError: 没有这个任务 ✓✓。
            DomainError: 决定不认识，或任务不在等人确认 ✓✓。
        """
        if decision not in {APPROVE, REJECT}:
            raise DomainError(f"不认识的决定：{decision!r}")
        if decision == REJECT and not reason.strip():
            raise DomainError("拒绝要说理由")
        record = await self._load(task_id)
        if record.value.state != "waiting_confirmation":
            raise DomainError(f"任务当前是「{record.value.state}」，不在等人确认")
        confirmation = record.value.confirmation
        if confirmation is None:
            raise WorkflowError("任务等着确认，但找不到待确认的内容")
        if decision == REJECT:
            updated = await self._append(record, reject_task, message=reason)
            return updated.value
        # **点头要对上指纹** ✓✓--**「确认的是具体的一版」** ✓✓（ADR-0058 ✓✓）。
        # **提案没有指纹就不核对** ✓✓--**没得核对** ✗✗ ✓✓。
        expected = confirmation.fingerprint
        if expected and fingerprint != expected:
            raise DomainError("提案变了——你看到的不是这一版，请重新看一眼再确认")
        updated = await self._append(record, confirm_task, message=reason or "已确认")
        handler = self.handlers.get(record.value.kind)
        if handler is None:
            raise DomainError(f"没有能处理 {record.value.kind!r} 的处理器")
        self.runner.spawn(self._complete(updated, handler, confirmation))
        return updated.value

    # --- 内部 -------------------------------------------------------------

    async def _load(self, task_id: TaskId) -> Stored[Task]:
        """**读一条任务记录** ✓✓。

        Args:
            task_id: 任务标识 ✓✓。

        Returns:
            记录 ✓✓。

        Raises:
            NotFoundError: 没有这个任务 ✓✓。
        """
        record = await self.tasks.load(task_id)
        if record is None:
            raise NotFoundError(f"任务 {task_id} 不存在")
        return record

    async def _append(
        self,
        record: Stored[Task],
        transition: Callable[..., Task],
        **kwargs: Any,
    ) -> Stored[Task]:
        """**追加一个事件并落库** ✓✓——**冲突就重读重算** ✓✓。

        **重试是有界的** ✓✓——**冲突一直不停就报冲突** ✗✗，**不无限重试** ✓✓
        （**Day 26 的规矩** ✓✓）✓✓。

        Args:
            record: 当前记录 ✓✓。
            transition: 迁移函数 ✓✓。
            **kwargs: 传给迁移函数的参数 ✓✓——**``at`` 不给就用服务自己的时钟**
                ✓✓ ✓✓。

        Returns:
            追加后的记录 ✓✓。

        Raises:
            WorkflowError: 连续重试仍写不进 ✓✓。
        """
        kwargs.setdefault("at", self.clock())
        current = record
        for _ in range(_MAX_RETRIES):
            updated = transition(current.value, **kwargs)
            try:
                return await self.tasks.save(Stored(updated, revision=current.revision))
            except ConflictError:
                current = await self._load(current.value.id)
        raise WorkflowError(f"任务 {current.value.id} 状态改动太频繁，请重试")

    async def _run(self, record: Stored[Task], handler: TaskHandler) -> None:
        """**跑一个任务** ✓✓——**出错也要留下记录** ✓✓。

        **失败了任务要有记录** ✓✓——**「任务卡住了没人知道」是最坏的结局** ✗✗
        ✓✓。

        Args:
            record: 任务记录 ✓✓。
            handler: 处理器 ✓✓。
        """
        try:
            started = await self._append(record, start_task)
            preparation = await handler.prepare(started.value)
            if isinstance(preparation, TaskWaiting):
                await self._append(
                    started,
                    wait_for_confirmation,
                    confirmation=preparation.confirmation,
                )
                return
            # **不用人点头也要做** ✓✓--**「不需要确认」不等于「不需要做」** ✗✗--
            # **在 ``prepare`` 里悄悄丢掉就是「任务说完成了，其实什么也没发生」**
            # ✗✗ ✓✓。
            outcome = await handler.complete(started.value, None)
            await self._append(
                started,
                succeed_task,
                message=outcome.message or "完成",
                result=outcome.result,
            )
        except Exception as exc:
            await self._record_failure(record.value.id, exc)

    async def _complete(
        self,
        record: Stored[Task],
        handler: TaskHandler,
        confirmation: TaskConfirmation,
    ) -> None:
        """**人点头之后把事做完** ✓✓。

        **提案变了就重新问** ✓✓——**拿旧的确认去批准新的提案是不行的** ✗✗
        ✓✓。

        Args:
            record: 任务记录 ✓✓。
            handler: 处理器 ✓✓。
            confirmation: 人确认的那一版 ✓✓。
        """
        try:
            outcome = await handler.complete(record.value, confirmation)
        except ConfirmationDrifted as drift:
            await self._append(
                record,
                wait_for_confirmation,
                confirmation=drift.confirmation,
                message="提案已变化，请重新确认",
            )
            return
        except Exception as exc:
            await self._record_failure(record.value.id, exc)
            return
        await self._append(
            record,
            succeed_task,
            message=outcome.message or "完成",
            result=outcome.result,
        )

    async def _record_failure(self, task_id: TaskId, exc: Exception) -> None:
        """**把失败记进任务历史** ✓✓。

        **已经被取消的任务不再记失败** ✓✓——**取消是人的决定，不是失败** ✓✓
        ✓✓。

        Args:
            task_id: 任务标识 ✓✓。
            exc: 出错的异常 ✓✓——**原始错误是事实依据** ✓✓（ADR-0022 ✓✓）✓✓。
        """
        try:
            record = await self._load(task_id)
        except NotFoundError:
            return
        if record.value.is_terminal:
            return
        try:
            await self._append(record, fail_task, message=str(exc))
        except (DomainError, WorkflowError):
            return


__all__ = [
    "APPROVE",
    "REJECT",
    "AsyncioTaskRunner",
    "ConfirmationDrifted",
    "TaskHandler",
    "TaskOutcome",
    "TaskPreparation",
    "TaskReady",
    "TaskRunner",
    "TaskService",
    "TaskWaiting",
]
