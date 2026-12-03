"""**异步任务**——「要跑很久的工作」 ✓✓。

**这个包解决什么** ✓✓：**有些活一次请求做不完** ✓✓——**生成诊断题要调模型**
✓✓、**等一个人点头可能要等几天** ✓✓。**HTTP 请求不该挂在那里等** ✗✗，
**客户端该拿到一个任务 id，然后来看它走到哪了** ✓✓ ✓✓。

**为什么不在 ``core.learning`` 里** ✗✗——**任务不是学习领域的事** ✗✗，
**它只是承载学习领域的活** ✓✓。**放进学习领域会把「基础设施」混进「业务规则」
** ✗✗——** ADR-0001 原则 1：**领域优先** ✓✓ ✓✓。

**这个包是纯的** ✓✓——**不碰 IO、不读时钟** ✓✓（ADR-0053 ✓✓）✓✓。
**存与跑在别处** ✓✓：**存储在 ``core.storage``** ✓✓、**编排与执行在
``core.application.tasks``** ✓✓ ✓✓。
"""

from agent_learning_coach.core.tasks.transitions import (
    cancel_task,
    confirm_task,
    create_task,
    fail_task,
    is_cancellable,
    reject_task,
    report_progress,
    start_task,
    submit_task,
    succeed_task,
    wait_for_confirmation,
)
from agent_learning_coach.core.tasks.types import (
    TERMINAL_STATES,
    Task,
    TaskConfirmation,
    TaskEvent,
    TaskEventKind,
    TaskId,
    TaskResult,
    TaskState,
    derive_idempotent_task_id,
    derive_task_id,
)

__all__ = [
    "TERMINAL_STATES",
    "Task",
    "TaskConfirmation",
    "TaskEvent",
    "TaskEventKind",
    "TaskId",
    "TaskResult",
    "TaskState",
    "cancel_task",
    "confirm_task",
    "create_task",
    "derive_idempotent_task_id",
    "derive_task_id",
    "fail_task",
    "is_cancellable",
    "reject_task",
    "report_progress",
    "start_task",
    "submit_task",
    "succeed_task",
    "wait_for_confirmation",
]
