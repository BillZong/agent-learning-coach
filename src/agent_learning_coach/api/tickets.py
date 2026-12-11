"""事件流的一次性票据——**给 ``EventSource`` 用的** ✓✓（ADR-0095 ✓✓）。

**为什么需要票据** ✓✓：**``EventSource`` 带不了 ``Authorization`` 头** ✗✗——
**而密钥不能进查询串** ✗✗（会进日志、进历史、进 Referer，ADR-0070 ✓✓）✓✓。

**所以分两步** ✓✓：

1. **用凭证换一张票** ✓✓（``POST /tasks/{task_id}/events/ticket`` ✓✓）——
   这一步带 ``Authorization`` 头 ✓✓，也照样验归属 ✓✓（ADR-0093 ✓✓）；
2. **用票开流** ✓✓（``GET /tasks/{task_id}/events?ticket=...`` ✓✓）——
   ``EventSource`` 能发这个 URL ✓✓。

**票不是密钥** ✓✓：**只能用一次** ✓✓、**几十秒就过期** ✓✓、**只换一条任务的事件流**
✓✓——**漏进日志也换不出别的东西** ✓✓ ✓✓。

**票存在进程内** ✓✓——**没有跨进程共享** ✗✗：多个 worker 时，一张票只有在签发它的
那个进程里能用 ✗✗（**部署是一个进程** ✓✓，见 ADR-0095 §单进程假设 ✓✓）✓✓。
"""

from __future__ import annotations

import secrets
import time
from collections.abc import Callable
from dataclasses import dataclass

from agent_learning_coach.core.application.authentication import UnauthorizedError
from agent_learning_coach.core.learning.domain import LearnerId

_DEFAULT_TTL_SECONDS = 60.0
"""**票据活多久** ✓✓——**换完马上就用** ✓✓，60 秒是给慢网络留的余量 ✓✓ ✓✓。"""


@dataclass(frozen=True)
class TicketGrant:
    """**一张刚发出去的票** ✓✓。

    **``expires_at`` 是绝对时刻** ✓✓（epoch 秒 ✓✓）——**客户端可以据此知道还剩多久**
    ✓✓ ✓✓。
    """

    ticket: str
    """票面 ✓✓——**不透明字符串** ✓✓，**不含任何信息** ✓✓。"""

    expires_at: float
    """什么时候过期（epoch 秒）✓✓。"""


@dataclass(frozen=True)
class _Grant:
    """**票背后的记录** ✓✓——**它在内存里，不在库里** ✓✓。"""

    task_id: str
    """这张票换哪条任务的事件流 ✓✓。"""

    learner_id: LearnerId
    """**谁换的票** ✓✓——**签发时已经验过一次归属** ✓✓ ✓✓。"""

    expires_at: float
    """过期时刻 ✓✓。"""


class TicketStore:
    """**进程内的一次性票据** ✓✓。

    **为什么不做成签名的无状态票** ✗✗：**一次性要状态** ✗✗——**无状态票能被重放**
    ✗✗；**一张几十秒的票存内存里，比引入签名密钥与密钥轮换便宜得多** ✓✓ ✓✓。

    **为什么要清过期票** ✓✓：**不清就是内存泄漏** ✗✗——**签发时顺手清一遍** ✓✓
    （**票的量很小，O(n) 扫一遍够用** ✓✓）✓✓。
    """

    def __init__(
        self,
        *,
        ttl_seconds: float = _DEFAULT_TTL_SECONDS,
        clock: Callable[[], float] = time.time,
    ) -> None:
        """初始化票据夹 ✓✓。

        Args:
            ttl_seconds: 票据活多久 ✓✓。
            clock: **读时钟** ✓✓——**测试可以给假时钟** ✓✓（**领域层不读时钟的
                约定在这里不适用：票据是传输层的东西** ✓✓）✓✓。
        """
        self._ttl = ttl_seconds
        self._clock = clock
        self._grants: dict[str, _Grant] = {}

    def issue(self, *, task_id: str, learner_id: LearnerId) -> TicketGrant:
        """**签发一张票** ✓✓——**调用方必须已经验过归属** ✓✓。

        Args:
            task_id: 这张票换哪条任务的事件流 ✓✓。
            learner_id: 换票的人 ✓✓。

        Returns:
            票面与过期时刻 ✓✓。
        """
        now = self._clock()
        self._prune(now)
        ticket = secrets.token_urlsafe(32)
        expires_at = now + self._ttl
        self._grants[ticket] = _Grant(
            task_id=task_id,
            learner_id=learner_id,
            expires_at=expires_at,
        )
        return TicketGrant(ticket=ticket, expires_at=expires_at)

    def redeem(self, *, ticket: str, task_id: str) -> LearnerId:
        """**用掉一张票** ✓✓——**无论成不成，这张票都作废** ✓✓。

        **先取出来再从字典里删** ✓✓：**重复提交同一张票一定是 401** ✓✓（**一次性**
        ✓✓）；**过期也是 401** ✓✓；**票是给别的任务的也是 401** ✓✓——**三种情况
        同一个答案，不分开** ✓✓（**分开就是枚举口** ✗✗，ADR-0070 §3 ✓✓）✓✓。

        Args:
            ticket: 票面 ✓✓。
            task_id: 路径里的任务标识 ✓✓。

        Returns:
            换票的人 ✓✓。

        Raises:
            UnauthorizedError: **票无效、过期、已用过，或不是给这条任务的** ✓✓。
        """
        grant = self._grants.pop(ticket, None)
        if grant is None or grant.expires_at <= self._clock():
            raise UnauthorizedError("票据无效或已过期")
        if grant.task_id != task_id:
            raise UnauthorizedError("票据不是给这条任务的")
        return grant.learner_id

    def _prune(self, now: float) -> None:
        """**清掉过期票** ✓✓。

        Args:
            now: 现在的时刻 ✓✓。
        """
        expired = [key for key, grant in self._grants.items() if grant.expires_at <= now]
        for key in expired:
            del self._grants[key]
