"""认证与凭证签发——**「怎么证明你是你」** ✓✓。

**为什么现在做** ✓✓--**学习者标识是请求参数，不是凭证** ✗✗（安全评审 S-1 ✓✓）--
**知道 id 就能读别人的数据** ✗✗ ✗✗。

**三个决定** ✓✓：

1. **每个学习者一把密钥** ✓✓--**签发时给一次明文** ✗✗，**之后只存哈希** ✗✗ ✓✓；
2. **明文谁都没有** ✗✗--**丢了就重新签发** ✗✗ ✓✓（**明文不可找回** ✗✗ ✓✓）；
3. **哈希带每学习者一个盐** ✗✗--**同一把密钥的哈希不一样** ✗✗ ✓✓。

**令牌长什么样** ✓✓：

```
aglc.<learner_id>.<secret>
```

**为什么令牌里带学习者 id** ✓✓--**它不是秘密** ✗✗（**路径里本来就有** ✗✗），
**但它让「这把钥匙是谁的」不用扫全表** ✓✓ ✓✓。

**它只回答两个问题** ✓✓--**「这把钥匙是谁的」** ✓✓、**「给这个学习者发一把」**
✓✓。**权限判断不在这里** ✗✗--**那是领域层的事** ✗✗ ✓✓ ✓✓。
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
from dataclasses import dataclass, replace

from agent_learning_coach.core.learning.domain import LearnerId
from agent_learning_coach.core.storage import Stored
from agent_learning_coach.core.storage.protocols import LearnerRepository

TOKEN_PREFIX = "aglc"  # noqa: S105 -- 这是前缀不是密码
"""**令牌前缀** ✓✓--**一眼看出是谁家的** ✓✓ ✓✓。"""

_HASH_SCHEME = "pbkdf2_sha256"
"""**哈希方案** ✓✓--**PBKDF2-HMAC-SHA256** ✓✓（**标准库的** ✓✓）✓✓。"""

_ITERATIONS = 200_000
"""**迭代次数** ✓✓--**慢哈希是为了拖慢暴力破解** ✗✗ ✓✓。

**它不是没有依据的阈值** ✗✗--**它不影响任何学习行为** ✗✗--**只影响「猜一把密钥要
多久」** ✓✓ ✓✓。
"""


class UnauthorizedError(Exception):
    """**凭证不对** ✓✓--**HTTP 401** ✓✓。

    **它不带细节** ✗✗--**「密钥错了」与「学习者不存在」不该给调用方区别** ✗✗
    （**那会变成一个枚举口** ✗✗）✓✓ ✓✓。
    """


@dataclass
class AuthenticationService:
    """**凭证的签发与校验** ✓✓。"""

    learners: LearnerRepository
    """学习者仓储 ✓✓--**凭证跟着学习者走** ✓✓ ✓✓。"""

    pepper: str = ""
    """**服务端 pepper** ✓✓--**从环境变量来** ✓✓--**没有也照样工作** ✓✓ ✓✓。"""

    async def issue(self, learner_id: LearnerId) -> str:
        """**给学习者签发一把新密钥** ✓✓--**明文只在这里出现** ✗✗ ✓✓。

        **重签发会让旧密钥立刻失效** ✗✗--**那是「轮换」的语义** ✗✗ ✓✓。

        Args:
            learner_id: 学习者标识 ✓✓。

        Returns:
            **明文令牌** ✓✓--**调用方要自己保存** ✓✓--**我们不留** ✗✗ ✓✓。

        Raises:
            NotFoundError: 学习者不存在 ✓✓。
            ConflictError: 版本冲突 ✓✓。
        """
        from agent_learning_coach.core.application.workflow import NotFoundError

        record = await self.learners.load(learner_id)
        if record is None:
            raise NotFoundError(f"学习者 {learner_id} 不存在")

        secret = secrets.token_urlsafe(32)
        salt = secrets.token_bytes(16)
        digest = self._hash(secret, salt)
        encoded = base64.b64encode(digest).decode("ascii")
        salt_text = base64.b64encode(salt).decode("ascii")
        learner = replace(
            record.value,
            credential_hash=f"{_HASH_SCHEME}${salt_text}${encoded}",
        )
        await self.learners.save(Stored(learner, revision=record.revision))
        return f"{TOKEN_PREFIX}.{learner_id}.{secret}"

    async def authenticate(self, token: str) -> LearnerId:
        """**令牌 → 学习者** ✓✓。

        Args:
            token: **明文令牌** ✓✓。

        Returns:
            学习者标识 ✓✓。

        Raises:
            UnauthorizedError: 令牌不对 ✓✓--**不说是哪一部分不对** ✗✗ ✓✓。
        """
        learner_id, secret = self._parse(token)
        record = await self.learners.load(learner_id)
        if record is None:
            raise UnauthorizedError("凭证无效")
        stored = record.value.credential_hash
        if not stored:
            raise UnauthorizedError("凭证无效")
        try:
            _, salt_text, encoded = stored.split("$", 2)
            salt = base64.b64decode(salt_text)
            expected = base64.b64decode(encoded)
        except (ValueError, TypeError) as exc:
            raise UnauthorizedError("凭证无效") from exc
        actual = self._hash(secret, salt)
        if not hmac.compare_digest(actual, expected):
            raise UnauthorizedError("凭证无效")
        return learner_id

    def _hash(self, secret: str, salt: bytes) -> bytes:
        """**算哈希** ✓✓。

        Args:
            secret: 明文密钥 ✓✓。
            salt: 盐 ✓✓。

        Returns:
            哈希字节 ✓✓。
        """
        material = f"{self.pepper}{secret}".encode()
        return hashlib.pbkdf2_hmac("sha256", material, salt, _ITERATIONS)

    def _parse(self, token: str) -> tuple[LearnerId, str]:
        """**拆令牌** ✓✓。

        Args:
            token: 明文令牌 ✓✓。

        Returns:
            学习者标识与密钥 ✓✓。

        Raises:
            UnauthorizedError: 令牌格式不对 ✓✓。
        """
        parts = token.split(".")
        if len(parts) != 3 or parts[0] != TOKEN_PREFIX or not parts[1] or not parts[2]:
            raise UnauthorizedError("凭证无效")
        return LearnerId(parts[1]), parts[2]


__all__ = [
    "TOKEN_PREFIX",
    "AuthenticationService",
    "UnauthorizedError",
]
