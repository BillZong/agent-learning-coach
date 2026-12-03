"""任务状态机——**纯函数** ✓✓。

**这一层不碰 IO** ✓✓——**它只回答「这一步能不能走」** ✓✓，**不回答「现在
几点」** ✓✓（**领域层不读时钟** ✓✓，ADR-0053 ✓✓）、**不回答「东西存在吗」**
✓✓ ✓✓。

**为什么状态机要单列一个模块** ✓✓：**迁移规则只写一处** ✓✓——**应用层、
API 层、存储层都调同一批函数** ✓✓，**谁也不自己判「能不能取消」** ✗✗ ✓✓。
**规则散开就会漂** ✗✗ ✓✓。
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from typing import Any

from agent_learning_coach.core.learning.domain import DomainError
from agent_learning_coach.core.tasks.types import (
    Task,
    TaskConfirmation,
    TaskEvent,
    TaskEventKind,
    TaskId,
    TaskResult,
    TaskState,
    derive_task_id,
)


def create_task(
    task_id: TaskId,
    kind: str,
    subject: str,
    *,
    at: float,
    payload: Mapping[str, Any] | None = None,
    message: str = "任务已提交",
) -> Task:
    """**建一个新任务** ✓✓。

    Args:
        task_id: 任务标识 ✓✓。
        kind: 任务种类 ✓✓。
        subject: 任务对象 ✓✓。
        at: 提交时刻 ✓✓。
        payload: 处理器自己解释的数据 ✓✓。
        message: 事件说明 ✓✓。

    Returns:
        处于「已提交」状态的任务 ✓✓。

    Raises:
        DomainError: 种类或对象为空 ✓✓。
    """
    if not kind.strip():
        raise DomainError("任务种类不能为空")
    if not subject.strip():
        raise DomainError("任务对象不能为空")
    event = TaskEvent(
        sequence=1,
        kind="queued",
        at=at,
        message=message,
    )
    return Task(
        id=task_id,
        kind=kind,
        subject=subject,
        created_at=at,
        payload=dict(payload or {}),
        events=(event,),
    )


def submit_task(
    kind: str,
    subject: str,
    *,
    at: float,
    nonce: str,
    payload: Mapping[str, Any] | None = None,
    task_id: TaskId | None = None,
) -> Task:
    """**提交一个新任务** ✓✓--**顺带把标识推导出来** ✓✓。

    Args:
        kind: 任务种类 ✓✓。
        subject: 任务对象 ✓✓。
        at: 提交时刻 ✓✓。
        nonce: 唯一因子 ✓✓。
        payload: 处理器自己解释的数据 ✓✓。
        task_id: **指定标识** ✓✓--**幂等提交时用** ✓✓（**同一个键同一个任务**
            ✓✓）；**不给就按内容推导** ✓✓ ✓✓。

    Returns:
        处于「已提交」状态的任务 ✓✓。
    """
    return create_task(
        task_id if task_id is not None else derive_task_id(kind, subject, at=at, nonce=nonce),
        kind,
        subject,
        at=at,
        payload=payload,
    )


def _append(
    task: Task,
    kind: TaskEventKind,
    *,
    at: float,
    message: str,
    confirmation: TaskConfirmation | None = None,
    result: TaskResult | None = None,
) -> Task:
    """**在任务上追加一个事件** ✓✓。

    **非法迁移在这里被拒绝** ✓✓——**迁移表是唯一权威** ✓✓ ✓✓。

    Args:
        task: 当前任务 ✓✓。
        kind: 事件种类 ✓✓。
        at: 发生时刻 ✓✓。
        message: 事件说明 ✓✓。
        confirmation: 待确认内容 ✓✓。
        result: 产出物 ✓✓。

    Returns:
        追加后的任务 ✓✓。

    Raises:
        DomainError: 这一步迁移不合法 ✓✓。
    """
    event = TaskEvent(
        sequence=len(task.events) + 1,
        kind=kind,
        at=at,
        message=message,
        confirmation=confirmation,
        result=result,
    )
    # 先让构造期校验挑非法迁移——错误信息由它统一给出。
    return replace(task, events=(*task.events, event))


def start_task(task: Task, *, at: float, message: str = "开始执行") -> Task:
    """**任务开始跑** ✓✓。

    Args:
        task: 当前任务 ✓✓。
        at: 开始时刻 ✓✓。
        message: 事件说明 ✓✓。

    Returns:
        处于「在跑」状态的任务 ✓✓。
    """
    return _append(task, "started", at=at, message=message)


def report_progress(task: Task, *, at: float, message: str) -> Task:
    """**报告进展** ✓✓——**不改状态** ✓✓。

    Args:
        task: 当前任务 ✓✓。
        at: 发生时刻 ✓✓。
        message: 进展说明 ✓✓。

    Returns:
        追加了进展事件的任务 ✓✓。
    """
    return _append(task, "progress", at=at, message=message)


def wait_for_confirmation(
    task: Task,
    *,
    at: float,
    confirmation: TaskConfirmation,
    message: str | None = None,
) -> Task:
    """**任务停下来等人确认** ✓✓。

    Args:
        task: 当前任务 ✓✓。
        at: 停下时刻 ✓✓。
        confirmation: 待确认内容 ✓✓。
        message: 事件说明 ✓✓。

    Returns:
        处于「等人确认」状态的任务 ✓✓。
    """
    return _append(
        task,
        "waiting_confirmation",
        at=at,
        message=message or confirmation.summary,
        confirmation=confirmation,
    )


def confirm_task(task: Task, *, at: float, message: str = "已确认") -> Task:
    """**人点了头** ✓✓——**任务回到「在跑」** ✓✓。

    **为什么不是直接成功** ✓✓——**点头只是「可以干了」，活还没干完** ✓✓，
    **干完才是成功** ✓✓ ✓✓。

    Args:
        task: 当前任务 ✓✓。
        at: 确认时刻 ✓✓。
        message: 事件说明 ✓✓。

    Returns:
        处于「在跑」状态的任务 ✓✓。
    """
    return _append(task, "confirmed", at=at, message=message)


def reject_task(task: Task, *, at: float, message: str) -> Task:
    """**人说了不** ✓✓。

    Args:
        task: 当前任务 ✓✓。
        at: 拒绝时刻 ✓✓。
        message: 拒绝说明 ✓✓——**要保留理由** ✓✓（ADR-0009：**拒绝理由要回填**
        ✓✓）✓✓。

    Returns:
        处于「被拒绝」状态的任务 ✓✓。
    """
    return _append(task, "rejected", at=at, message=message)


def cancel_task(task: Task, *, at: float, message: str) -> Task:
    """**任务被叫停** ✓✓。

    Args:
        task: 当前任务 ✓✓。
        at: 叫停时刻 ✓✓。
        message: 叫停说明 ✓✓。

    Returns:
        处于「已取消」状态的任务 ✓✓。
    """
    return _append(task, "cancelled", at=at, message=message)


def succeed_task(
    task: Task,
    *,
    at: float,
    message: str,
    result: TaskResult | None = None,
) -> Task:
    """**任务做成了** ✓✓。

    Args:
        task: 当前任务 ✓✓。
        at: 完成时刻 ✓✓。
        message: 事件说明 ✓✓。
        result: 产出物 ✓✓。

    Returns:
        处于「成功」状态的任务 ✓✓。
    """
    return _append(task, "succeeded", at=at, message=message, result=result)


def fail_task(task: Task, *, at: float, message: str) -> Task:
    """**任务坏了** ✓✓。

    Args:
        task: 当前任务 ✓✓。
        at: 失败时刻 ✓✓。
        message: 失败说明 ✓✓——**保留原始错误的事实** ✓✓（ADR-0022 ✓✓）✓✓。

    Returns:
        处于「失败」状态的任务 ✓✓。
    """
    return _append(task, "failed", at=at, message=message)


def is_cancellable(state: TaskState) -> bool:
    """**这个状态能叫停吗** ✓✓。

    Args:
        state: 状态 ✓✓。

    Returns:
        能叫停就是 ``True`` ✓✓。
    """
    return state in {"queued", "running", "waiting_confirmation"}


__all__ = [
    "cancel_task",
    "confirm_task",
    "create_task",
    "fail_task",
    "is_cancellable",
    "reject_task",
    "report_progress",
    "start_task",
    "submit_task",
    "succeed_task",
    "wait_for_confirmation",
]
