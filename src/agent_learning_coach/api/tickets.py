"""事件流的**无状态签名票**——**多 worker 也能用** ✓✓（ADR-0096 ✓✓）。

**为什么改成无状态** ✓✓：**有状态的票只在签发它的那个进程里能用** ✗✗——
**多个 worker 时，一张票开到另一个 worker 就是 401** ✗✗（ADR-0095 §单进程假设
✗✗）✓✓。**无状态的票自己带着证据** ✓✓--**哪个 worker 都能验** ✓✓ ✓✓。

**票长什么样** ✓✓：

    <载荷的 base64url>.<签名的 base64url>

**载荷**是 JSON ✓✓--**任务标识、换票的人、过期时刻、一段随机数** ✓✓；
**签名是 HMAC-SHA256** ✓✓--**密钥不进票** ✗✗--**只有共享密钥能签** ✓✓ ✓✓。

**验票只看四件事** ✓✓：**签名对不对** ✓✓、**过没过期** ✓✓、**是不是给这条任务的**
✓✓、**格式对不对** ✓✓--**四件事错了一样都是同一个 401** ✓✓（**不建枚举口** ✗✗，
ADR-0070 §3 ✓✓）✓✓。

**代价**：**无状态就防不住重放** ✗✗——**同一张票在过期前可以再用** ✗✗。
**换来的**是**多 worker 不用共享存储** ✓✓、**进程重启也不失效** ✓✓（**密钥还在就
还能验** ✓✓）✓✓。**窗口压到 60 秒、权限收窄到一条任务的事件流** ✓✓ ✓✓。

**密钥从哪来** ✓✓：环境变量 ``AGLC_TICKET_SECRET`` ✓✓--**所有 worker 用同一个**
✓✓；**不给就每个进程自己随机一把** ✗✗（**单进程开发与演示够用** ✓✓，**多 worker
就不行** ✗✗--**`/health` 会说清是哪种** ✓✓，见 ADR-0096 ✓✓）✓✓。

**轮换** ✓✓（ADR-0097 ✓✓、ADR-0098 ✓✓）：**新票永远用当前密钥签** ✓✓，**验票时当前
密钥与「正在退役的旧密钥」都认** ✓✓--**在途的票（最多 60 秒）不会因为换密钥而
作废** ✓✓ ✓✓。

**旧密钥的死期是绝对时刻** ✓✓（ADR-0098 ✓✓）--**写在配置里** ✓✓--**所以它到点就死，
**重启也复活不了** ✓✓✓✓--**「记得把旧密钥从环境里删掉」那一步不再是安全步骤**
✗✗--**那是清理** ✓✓ ✓✓。**过了死期，进程顺手把旧密钥从内存里忘掉** ✓✓ ✓✓。
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import hmac
import json
import secrets
import time
from collections.abc import Callable
from dataclasses import dataclass

from agent_learning_coach.core.application.authentication import UnauthorizedError
from agent_learning_coach.core.learning.domain import LearnerId

_DEFAULT_TTL_SECONDS = 60.0
"""**票据活多久** ✓✓——**换完马上就用** ✓✓，60 秒是给慢网络留的余量 ✓✓ ✓✓。"""

_MIN_SECRET_BYTES = 16
"""**密钥至少要这么长** ✓✓--**太短的密钥等于没有密钥** ✗✗ ✓✓。"""


@dataclass(frozen=True)
class TicketGrant:
    """**一张刚签出去的票** ✓✓。

    **``expires_at`` 是绝对时刻** ✓✓（epoch 秒 ✓✓）——**客户端可以据此知道还剩多久**
    ✓✓ ✓✓。
    """

    ticket: str
    """票面 ✓✓--**载荷 + 签名** ✓✓，**不含密钥** ✗✗ ✓✓。"""

    expires_at: float
    """什么时候过期（epoch 秒）✓✓。"""


class TicketSigner:
    """**用共享密钥签名的票据** ✓✓--**无状态** ✓✓，**哪个 worker 都能验** ✓✓ ✓✓。

    **它不存任何东西** ✓✓--**签发不写、验票不删** ✓✓--**所以它不需要共享存储**
    ✓✓，**进程重启也不影响** ✓✓ ✓✓。

    **签名用 HMAC-SHA256** ✓✓--**比较用 ``compare_digest``** ✓✓--**不比较就是给
    计时侧信道开门** ✗✗ ✓✓。

    Args:
        secret: **共享密钥** ✓✓--**所有 worker 必须是同一把** ✓✓ ✓✓。
        ttl_seconds: 票据活多久 ✓✓。
        clock: **读时钟** ✓✓--**测试可以给假时钟** ✓✓（**票据是传输层的东西，
            领域层不读时钟的约定在这里不适用** ✓✓）✓✓。

    Raises:
        ValueError: **密钥太短** ✓✓--**开工就报错，别等到线上** ✗✗ ✓✓。
    """

    def __init__(
        self,
        *,
        secret: bytes,
        previous_secret: bytes | None = None,
        previous_expires_at: float | None = None,
        ttl_seconds: float = _DEFAULT_TTL_SECONDS,
        clock: Callable[[], float] = time.time,
    ) -> None:
        if len(secret) < _MIN_SECRET_BYTES:
            raise ValueError(f"票据密钥太短——至少 {_MIN_SECRET_BYTES} 个字节")
        if previous_secret is not None and len(previous_secret) < _MIN_SECRET_BYTES:
            raise ValueError(f"旧票据密钥太短——至少 {_MIN_SECRET_BYTES} 个字节")
        if previous_secret is not None and previous_expires_at is None:
            # **给了旧密钥却不说它什么时候死** ✗✗--**那它就一直有效** ✗✗--
            # **开工就报错** ✗✗ ✓✓（ADR-0098 ✓✓）✓✓。
            raise ValueError("给了旧密钥就得说它什么时候作废--否则它永远有效")
        self._secret = secret
        self._ttl = ttl_seconds
        self._clock = clock
        self._previous = previous_secret
        # **死期是绝对时刻** ✓✓--**写在配置里** ✓✓--**每个 worker 都按同一个时刻
        # 收手** ✓✓--**重启也不会让它复活** ✓✓ ✓✓（ADR-0098 ✓✓）✓✓。
        self._previous_expires_at = previous_expires_at

    def issue(self, *, task_id: str, learner_id: LearnerId) -> TicketGrant:
        """**签一张票** ✓✓--**调用方必须已经验过归属** ✓✓。

        Args:
            task_id: 这张票换哪条任务的事件流 ✓✓。
            learner_id: 换票的人 ✓✓。

        Returns:
            票面与过期时刻 ✓✓。
        """
        now = self._clock()
        expires_at = now + self._ttl
        payload = {
            "t": task_id,
            "l": str(learner_id),
            "e": int(expires_at),
            "n": secrets.token_urlsafe(8),
        }
        body = _encode(json.dumps(payload, separators=(",", ":"), sort_keys=True).encode())
        signature = _encode(_sign(self._secret, body))
        return TicketGrant(ticket=f"{body}.{signature}", expires_at=expires_at)

    def redeem(self, *, ticket: str, task_id: str) -> LearnerId:
        """**验一张票** ✓✓--**验不过就是 401** ✓✓。

        **四件事错了一样都是同一个答案** ✓✓--**签名不对、过期了、格式坏了、
        不是给这条任务的** ✓✓--**分开就是枚举口** ✗✗（ADR-0070 §3 ✓✓）✓✓。

        **验过的票仍然能用** ✗✗--**无状态就防不住重放** ✗✗--**窗口是 60 秒，
        权限只有一条任务的事件流** ✓✓（ADR-0096 ✓✓）✓✓。

        Args:
            ticket: 票面 ✓✓。
            task_id: 路径里的任务标识 ✓✓。

        Returns:
            换票的人 ✓✓。

        Raises:
            UnauthorizedError: **票无效、过期，或不是给这条任务的** ✓✓。
        """
        body, _, signature = ticket.partition(".")
        if not body or not signature:
            raise UnauthorizedError("票据无效")
        if not self._matches(signature, body):
            raise UnauthorizedError("票据无效")
        payload = _read_payload(body)
        expires_at = payload.get("e")
        if not isinstance(expires_at, (int, float)) or expires_at <= self._clock():
            raise UnauthorizedError("票据无效或已过期")
        if payload.get("t") != task_id:
            raise UnauthorizedError("票据不是给这条任务的")
        return LearnerId(str(payload.get("l")))

    def _matches(self, signature: str, body: str) -> bool:
        """**这个签名对不对** ✓✓--**当前密钥先试，再试正在退役的旧密钥** ✓✓。

        **新票永远用当前密钥签** ✓✓--**所以验票时当前密钥命中最多** ✓✓ ✓✓。

        Args:
            signature: 票上的签名 ✓✓。
            body: 票上的载荷 ✓✓。

        Returns:
            对上了就是真票 ✓✓。
        """
        if hmac.compare_digest(signature, _encode(_sign(self._secret, body))):
            return True
        if self._previous is None or self._previous_expires_at is None:
            return False
        if self._clock() >= self._previous_expires_at:
            # **到点了** ✓✓--**顺手把旧密钥从内存里忘掉** ✓✓--**它再也不会被认**
            # ✓✓--**这就是「自动删掉」** ✓✓ ✓✓。
            self._previous = None
            return False
        return hmac.compare_digest(signature, _encode(_sign(self._previous, body)))

    def rotation_state(self) -> str:
        """**轮换现在是什么状态** ✓✓--**给 `/health` 看的** ✓✓ ✓✓。

        Returns:
            ``none``（没在轮换）✓✓、``previous-active``（旧密钥还在它的死期之前）
            ✓✓、``previous-expired``（**已经死了**--**它不会再被认，重启也不行**
            ✓✓--**环境变量里那一份是清理，不是安全步骤** ✓✓）✓✓ ✓✓。
        """
        if self._previous_expires_at is None:
            return "none"
        return (
            "previous-active" if self._clock() < self._previous_expires_at else "previous-expired"
        )


def _sign(secret: bytes, body: str) -> bytes:
    """**给载荷签名** ✓✓。

    Args:
        secret: 共享密钥 ✓✓。
        body: 载荷的 base64url ✓✓。

    Returns:
        签名 ✓✓。
    """
    return hmac.new(secret, body.encode("ascii"), hashlib.sha256).digest()


def _encode(raw: bytes) -> str:
    """**base64url 且去掉补位** ✓✓--**URL 里不用转义** ✓✓ ✓✓。

    Args:
        raw: 原始字节 ✓✓。

    Returns:
        base64url 文本 ✓✓。
    """
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def _decode(text: str) -> bytes:
    """**把 base64url 还原成字节** ✓✓。

    Args:
        text: base64url 文本 ✓✓。

    Returns:
        原始字节 ✓✓。

    Raises:
        binascii.Error: **不是合法的 base64url** ✗✗ ✓✓。
    """
    padding = "=" * (-len(text) % 4)
    return base64.urlsafe_b64decode(text + padding)


def _read_payload(body: str) -> dict[str, object]:
    """**读出载荷** ✓✓--**读不出来就是无效票** ✗✗ ✓✓。

    Args:
        body: 载荷的 base64url ✓✓。

    Returns:
        载荷 ✓✓。

    Raises:
        UnauthorizedError: **载荷坏了** ✗✗ ✓✓。
    """
    try:
        payload = json.loads(_decode(body))
    except (binascii.Error, ValueError, UnicodeDecodeError):
        raise UnauthorizedError("票据无效") from None
    if not isinstance(payload, dict):
        raise UnauthorizedError("票据无效")
    return payload
