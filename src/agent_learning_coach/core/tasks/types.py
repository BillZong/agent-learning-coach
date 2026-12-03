"""异步任务的值对象。

**为什么要有这一层** ✓✓：**有些事不是「一次请求就做完」** ✓✓——生成一道诊断题
要调模型、算一份计划要重排一周的内容、**等一个人点头更是可能要等上几分钟甚至
几天** ✓✓。**HTTP 请求不该挂在那里等** ✗✗——**客户端该拿到一个任务 id，然后
去看它走到哪了** ✓✓ ✓✓。

**任务是什么** ✓✓：**一次要跑很久、并且要把进展告诉外界的工作** ✓✓。

**它不是「计划里的一个步骤」** ✗✗——``core.agent.planning`` 里的 ``PlanTask``
是**模型自己拆出来的待办** ✓✓，**它活在一次 run 里面** ✓✓；**任务是跨请求的**
✓✓——**提交之后客户端可以断开，几天之后再回来问结果** ✓✓ ✓✓。**两套「task」
各管各的，不要混** ✗✗ ✓✓。

**事件是唯一权威** ✓✓——**状态由事件折叠出来** ✓✓，**不另外存一个「当前状态」
字段** ✓✓（ADR-0026：**只存历史不存派生值** ✓✓）。**同一个事实放两处就会漂**
✗✗ ✓✓。

**为什么事件要有序号** ✓✓：**它是 SSE 的游标** ✓✓——**客户端断开重连时带着
``Last-Event-ID`` 回来，服务端就知道该从哪一条接着发** ✓✓；**没有序号就只能说
「从头再发一遍」** ✗✗ ✓✓。
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Literal

from agent_learning_coach.core.learning.domain import DomainError, require_text

TaskState = Literal[
    "queued",
    "running",
    "waiting_confirmation",
    "succeeded",
    "failed",
    "cancelled",
    "rejected",
]
"""任务的状态 ✓✓——**七个，每一个都要能回答一个不同的问题** ✓✓：

| 状态 | 回答的问题 |
| ---- | ---------- |
| ``queued`` | **收到了吗** ✓✓ |
| ``running`` | **在跑吗** ✓✓ |
| ``waiting_confirmation`` | **在等人吗** ✓✓ |
| ``succeeded`` | **成了吗** ✓✓ |
| ``failed`` | **坏了吗** ✓✓ |
| ``cancelled`` | **被叫停了吗** ✓✓ |
| ``rejected`` | **人说了不吗** ✓✓ |

**为什么「等人」与「人说不」是两个状态** ✓✓——**「没答」与「明确拒绝」不是
一回事** ✓✓（ADR-0009：**区分「人没答」与「人说不」** ✓✓）。**合成一个布尔值
就把这两件事混了** ✗✗ ✓✓。
"""

TaskEventKind = Literal[
    "queued",
    "started",
    "progress",
    "waiting_confirmation",
    "confirmed",
    "rejected",
    "cancelled",
    "succeeded",
    "failed",
]
"""任务的**事件种类** ✓✓——**发生了什么** ✓✓。

**它与状态不是一一对应** ✓✓：**``confirmed`` 之后的���态是「在跑」** ✓✓
（**人点头了，但活还没干完** ✓✓），**``progress`` 不改状态** ✓✓ ✓✓。
"""

TERMINAL_STATES: frozenset[TaskState] = frozenset(
    {"succeeded", "failed", "cancelled", "rejected"},
)
"""**终态** ✓✓——**到了这儿就不会再变了** ✓✓。

**``waiting_confirmation`` 不是终态** ✓✓——**它只是在等一个人** ✓✓，
**人一点头它还会继续** ✓✓ ✓✓。
"""


@dataclass(frozen=True)
class TaskId:
    """任务标识。"""

    value: str

    def __post_init__(self) -> None:
        """校验标识非空 ✓✓。

        Raises:
            DomainError: 标识为空或带首尾空白 ✓✓。
        """
        require_text("标识", self.value)

    def __str__(self) -> str:
        """返回标识文本 ✓✓。

        Returns:
            标识 ✓✓。
        """
        return self.value


def derive_task_id(kind: str, subject: str, *, at: float, nonce: str) -> TaskId:
    """推导任务标识 ✓✓。

    **任务 id 不由内容决定** ✓✓——**同一个请求提交两次是两个不同的任务** ✓✓
    （**任务是一次活动，不是一个结论** ✓✓——**这与 ``DiagnosisId`` 是同一条
    线索** ✓✓）。**因此推导里带一个唯一因子** ✓✓ ✓✓。

    Args:
        kind: 任务种类 ✓✓。
        subject: 任务对象 ✓✓。
        at: 提交时刻 ✓✓。
        nonce: 唯一因子 ✓✓。

    Returns:
        任务标识 ✓✓。
    """
    raw = "|".join((kind, subject, f"{at:.6f}", nonce))
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    return TaskId(f"task-{digest[:16]}")


def derive_idempotent_task_id(kind: str, subject: str, key: str) -> TaskId:
    """**按幂等键推导任务标识** ✓✓--**同一个键永远是同一个任务** ✓✓ ✓✓。

    **它与 ``derive_task_id`` 是两件事** ✓✓--**那边是「一次活动」** ✓✓
    （**每次提交都是新任务** ✗✗），**这边是「同一个请求」** ✓✓
    （**客户端说这是重发** ✓✓）✓✓。

    **为什么需要它** ✓✓--**网络会重发** ✗✗：**客户端没收到响应就再发一次** ✗✗
    --> **不该产生两个任务** ✗✗ ✓✓。**「这是重发」只有客户端知道** ✗✗
    --> **所以键由客户端给** ✓✓ ✓✓。

    Args:
        kind: 任务种类 ✓✓。
        subject: 任务对象 ✓✓。
        key: **客户端给的幂等键** ✓✓。

    Returns:
        任务标识 ✓✓。
    """
    raw = "|".join(("idempotent", kind, subject, key))
    digest = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    return TaskId(f"task-{digest[:16]}")


@dataclass(frozen=True)
class TaskResult:
    """任务产出的东西 ✓✓。

    **它只说「产出了什么」** ✓✓——**内容去别处查** ✓✓（**同一个事实不存两
    处** ✓✓，ADR-0015 ✓✓）✓✓。
    """

    kind: str
    """产出的种类 ✓✓——**比如 ``plan_version``** ✓✓。"""

    id: str
    """产出的标识 ✓✓。"""

    summary: str = ""
    """一句话说明 ✓✓。"""


@dataclass(frozen=True)
class TaskConfirmation:
    """等待人确认的内容 ✓✓。

    **「确认」必须有对象** ✓✓——**不是笼统地点一下「好」** ✗✗，**而是「同意
    这一版提案」** ✓✓。**所以它带指纹** ✓✓——**提案变了，指纹就变** ✓✓，
    **确认的是具体的一版，不是「以后都这样」** ✓✓ ✓✓。
    """

    id: str
    """确认凭证的标识 ✓✓——**客户端拿着它回话** ✓✓。"""

    kind: str
    """要确认的东西是什么 ✓✓——**比如 ``adaptation``** ✓✓。"""

    summary: str
    """一句话说清要确认什么 ✓✓。"""

    changes: tuple[str, ...] = ()
    """逐条列出这次要改什么 ✓✓——**让人能看懂** ✓✓。"""

    reason: str = ""
    """**为什么需要确认** ✓✓——**要能回答** ✓✓ ✓✓。"""

    fingerprint: str = ""
    """**提案内容的指纹** ✓✓——**确认的是这一版** ✓✓ ✓✓。"""


@dataclass(frozen=True)
class TaskEvent:
    """任务历史上的一件事 ✓✓。

    **它是追加的** ✓✓——**只往后加，不改前面的** ✓✓（**同一个事实不存两处**
    ✓✓，ADR-0026 ✓✓）✓✓。
    """

    sequence: int
    """**第几条** ✓✓——**从 1 开始，连续** ✓✓——**它是 SSE 的游标** ✓✓ ✓✓。"""

    kind: TaskEventKind
    """发生了什么 ✓✓。"""

    at: float
    """**什么时候发生的** ✓✓——**调用方给的时间戳** ✓✓（**领域层不读时钟**
    ✓✓，ADR-0053 ✓✓）✓✓。"""

    message: str
    """**一句话说清** ✓✓——**人能读的** ✓✓。"""

    confirmation: TaskConfirmation | None = None
    """**要人确认的内容** ✓✓——**只有 ``waiting_confirmation`` 事件带它** ✓✓。"""

    result: TaskResult | None = None
    """**产出物** ✓✓——**只有 ``succeeded`` 事件带它** ✓✓。"""

    def __post_init__(self) -> None:
        """校验事件自洽 ✓✓。

        Raises:
            DomainError: 序号不是正整数，或事件种类不认识 ✓✓。
        """
        if self.sequence < 1:
            raise DomainError(f"事件序号必须是正整数，实际是 {self.sequence}")
        if self.kind not in _EVENT_KINDS:
            raise DomainError(f"不认识的事件种类：{self.kind!r}")


_EVENT_KINDS: frozenset[str] = frozenset(
    {
        "queued",
        "started",
        "progress",
        "waiting_confirmation",
        "confirmed",
        "rejected",
        "cancelled",
        "succeeded",
        "failed",
    },
)


@dataclass(frozen=True)
class Task:
    """一个异步任务 ✓✓——**它是事件的集合，不是状态的快照** ✓✓。

    **状态是折叠出来的** ✓✓——**``task.state`` 读事件历史算出来** ✓✓，
    **不单独存** ✓✓ ✓✓。
    """

    id: TaskId
    """任务标识 ✓✓。"""

    kind: str
    """**任务种类** ✓✓——**决定谁处理它** ✓✓。"""

    subject: str
    """**任务的对象** ✓✓——**这件事是关于什么的** ✓✓。"""

    created_at: float
    """**什么时候提交的** ✓✓。"""

    payload: Mapping[str, Any] = field(default_factory=dict)
    """**处理器自己解释的数据** ✓✓。

    **API 层不认识它的形状** ✓✓——**那是处理器的事** ✓✓（**API 层是薄翻译层**
    ✓✓，ADR-0060 ✓✓）✓✓。
    """

    events: tuple[TaskEvent, ...] = ()
    """**事件历史** ✓✓——**唯一权威** ✓✓。"""

    def __post_init__(self) -> None:
        """校验事件历史自洽 ✓✓。

        **这一步是「读时重跑领域层不变量」** ✓✓——**从存储读回一份被篡改的
        负载，会在这里被拒绝** ✓✓（ADR-0026 ✓✓）✓✓。

        Raises:
            DomainError: 历史为空、序号不连续，或某一步迁移不合法 ✓✓。
        """
        if not self.events:
            raise DomainError("任务至少要有一个事件")
        for index, event in enumerate(self.events, start=1):
            if event.sequence != index:
                raise DomainError(
                    f"事件序号必须从 1 连续，第 {index} 条的序号是 {event.sequence}",
                )
        _validate_chain(self.events)

    @property
    def state(self) -> TaskState:
        """**当前状态** ✓✓——**由事件折叠出来** ✓✓。

        Returns:
            状态 ✓✓。
        """
        return _fold(self.events)

    @property
    def is_terminal(self) -> bool:
        """**到终态了吗** ✓✓。"""
        return self.state in TERMINAL_STATES

    @property
    def is_quiescent(self) -> bool:
        """**还会不会再有事件** ✓✓。

        **终态** ✓✓——**完了** ✓✓；**``waiting_confirmation``** ✓✓——
        **在等人，不会有新事件直到人出手** ✓✓ ✓✓。

        **SSE 靠它决定何时收尾** ✓✓——**流不能一直挂着等一个可能几小时后才来
        的人** ✗✗，**它只该挂到「没有外部输入就不会再变」为止** ✓✓ ✓✓。
        """
        return self.state in TERMINAL_STATES or self.state == "waiting_confirmation"

    @property
    def confirmation(self) -> TaskConfirmation | None:
        """**当前待确认的内容** ✓✓——**没有待确认就是 ``None``** ✓✓。"""
        if self.state != "waiting_confirmation":
            return None
        for event in reversed(self.events):
            if event.kind == "waiting_confirmation":
                return event.confirmation
        return None

    @property
    def result(self) -> TaskResult | None:
        """**产出物** ✓✓——**没成就没有** ✓✓。"""
        if self.state != "succeeded":
            return None
        for event in reversed(self.events):
            if event.kind == "succeeded":
                return event.result
        return None

    def events_after(self, sequence: int) -> tuple[TaskEvent, ...]:
        """**取某序号之后的事件** ✓✓——**SSE 断线重连靠它** ✓✓。

        Args:
            sequence: 客户端已经收到的最后一条序号 ✓✓。

        Returns:
            之后的事件 ✓✓。
        """
        return tuple(event for event in self.events if event.sequence > sequence)


_STATE_BY_EVENT: dict[str, TaskState] = {
    "queued": "queued",
    "started": "running",
    "progress": "running",
    "waiting_confirmation": "waiting_confirmation",
    "confirmed": "running",
    "rejected": "rejected",
    "cancelled": "cancelled",
    "succeeded": "succeeded",
    "failed": "failed",
}
"""**事件种类 → 事件发生后的状态** ✓✓。

**为什么不是一一对应** ✓✓：**``confirmed`` 之后是「在跑」** ✓✓——**人点头了，
但活还没干完** ✓✓；**``progress`` 不改状态** ✓✓ ✓✓。
"""

_ALLOWED_EVENTS: dict[str, frozenset[str]] = {
    "queued": frozenset({"started", "cancelled"}),
    "running": frozenset(
        {"progress", "waiting_confirmation", "succeeded", "failed", "cancelled"},
    ),
    "waiting_confirmation": frozenset(
        {"confirmed", "rejected", "cancelled", "waiting_confirmation"},
    ),
    "succeeded": frozenset(),
    "failed": frozenset(),
    "cancelled": frozenset(),
    "rejected": frozenset(),
}
"""**状态 → 允许发生的事件** ✓✓——**迁移表** ✓✓。

**为什么显式写出来** ✓✓：**非法迁移要在发生前被拒绝** ✓✓，**不能等到跑起来
才崩** ✓✓。**这与学习领域的目标迁移表是同一条规矩** ✓✓ ✓✓。

**``waiting_confirmation → waiting_confirmation``** ✓✓——**提案变了，要重新
确认** ✓✓（**确认的是具体的一版** ✓✓）✓✓。
"""


def _fold(events: tuple[TaskEvent, ...]) -> TaskState:
    """**把事件折叠成状态** ✓✓。

    Args:
        events: 事件历史 ✓✓。

    Returns:
        状态 ✓✓。

    Raises:
        DomainError: 历史为空 ✓✓。
    """
    if not events:
        raise DomainError("任务至少要有一个事件")
    return _STATE_BY_EVENT[events[-1].kind]


def _validate_chain(events: tuple[TaskEvent, ...]) -> None:
    """**校验整条事件链合法** ✓✓。

    Args:
        events: 事件历史 ✓✓。

    Raises:
        DomainError: 第一条不是「已提交」，或某一步迁移不合法 ✓✓。
    """
    if events[0].kind != "queued":
        raise DomainError(f"任务的第一条事件必须是「已提交」，实际是 {events[0].kind!r}")
    state: TaskState = "queued"
    for event in events[1:]:
        allowed = _ALLOWED_EVENTS[state]
        if event.kind not in allowed:
            raise DomainError(
                f"任务不能从「{state}」进入「{event.kind}」",
            )
        state = _STATE_BY_EVENT[event.kind]


__all__ = [
    "TERMINAL_STATES",
    "Task",
    "TaskConfirmation",
    "TaskEvent",
    "TaskEventKind",
    "TaskId",
    "TaskResult",
    "TaskState",
    "derive_task_id",
]
