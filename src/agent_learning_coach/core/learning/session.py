"""学习会话：一次学习者与教练的对话。

**它与 ``core.agent.session`` 的会话不是一回事**：

- **运行会话**（``core.agent.session``）：一次 Agent 运行的**状态快照**——事件、
  草稿本、用量、步数。目的是**恢复那个运行**（ADR-0009）✓；
- **学习会话**（这里）：学习者与教练**跨多个回合的对话**。目的是**让下一轮知道
  上一轮聊了什么**，并把这次交互留成可回溯的证据 ✓。

**为什么要有两个**：运行会话是**机器的状态**，学习会话是**人与人对话的记录**。
混在一起会让「恢复一次运行」这件事依赖于「学习者说过什么」——而运行恢复是必须在
学习者不在场时也能做的 ✓✓。

**记的是细粒度的对话，不是「会话摘要」**。DeepTutor（arXiv:2604.26962）对现有
系统的批评正是这一点：它们「只追踪粗粒度的技能清单，而不是揭示学习者怎么想错的
推理轨迹」✓✓。因此这里逐条记录**谁说了什么、什么时候、引用了哪些材料** ✓。

**会话是有界的**：一次会话围绕一个主题（``focus_point_id``），跨主题就该开新会话
——这样「这次会话学了什么」才有意义 ✓。
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Literal

from agent_learning_coach.core.learning.domain import (
    CourseId,
    DomainError,
    LearnerId,
    require_text,
)

MessageRole = Literal["learner", "coach"]
"""消息的说话方。

- ``learner``：学习者说的话。
- ``coach``：教练说的话（含材料引用）。
"""

SessionMode = Literal["direct", "socratic"]
"""会话用的教学模式。"""

_MODES: tuple[SessionMode, ...] = ("direct", "socratic")
"""合法的教学模式。"""


def session_id(learner_id: LearnerId, course_id: CourseId, focus_point_id: str, at: float) -> str:
    """由学习者、课程、焦点知识点与开始时刻推导会话标识。

    **同样的输入得到同样的 id**——因此重复开始同一场会话是**覆盖**而不是追加
    （与课程文档的 id 推导同一套理由，ADR-0028）✓。

    Args:
        learner_id: 学习者标识。
        course_id: 课程标识。
        focus_point_id: 焦点知识点标识。
        at: 开始时刻（epoch 秒）。

    Returns:
        会话标识。
    """
    raw = f"{learner_id}|{course_id}|{focus_point_id}|{at:.3f}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


@dataclass(frozen=True)
class LearningMessage:
    """会话里的一条消息。

    **教练的消息带引用标记**——``citations`` 记的是**标记**（``"1"``、``"2"``），
    也就是答案正文里写的那些 ✓。标记指向哪段材料由引用集合负责，这里只记
    「这条消息引用了什么」✓。
    """

    role: MessageRole
    """说话方。"""

    content: str
    """内容。"""

    at: float
    """发生时刻（epoch 秒）。"""

    message_id: str = ""
    """消息标识。为空时由内容与时刻推导 ✓。"""

    citations: tuple[str, ...] = ()
    """引用的材料标记（教练的消息才有）。"""

    mode: SessionMode = "direct"
    """这条消息用哪种教学模式产出。"""

    def __post_init__(self) -> None:
        """校验消息内容。

        Raises:
            DomainError: 角色不合法、内容为空，或引用了不存在的标记形式。
        """
        if self.role not in ("learner", "coach"):
            raise DomainError(f"消息角色不合法：{self.role!r}")
        require_text("消息内容", self.content)
        for marker in self.citations:
            if not marker.strip():
                raise DomainError("引用标记不能为空")

    @property
    def identifier(self) -> str:
        """消息标识——没给就按内容与时刻推导 ✓。"""
        if self.message_id:
            return self.message_id
        raw = f"{self.role}|{self.at:.3f}|{self.content}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]

    def to_dict(self) -> dict[str, object]:
        """转成可序列化字典。

        Returns:
            字典形式。
        """
        return {
            "message_id": self.identifier,
            "role": self.role,
            "content": self.content,
            "at": self.at,
            "citations": list(self.citations),
            "mode": self.mode,
        }


@dataclass(frozen=True)
class LearningSession:
    """一次学习会话。

    **不可变**：追加消息产生**新的会话对象**（与领域层「更新是整体替换」的规矩
    一致，ADR-0016）✓。
    """

    session_id: str
    """会话标识。"""

    learner_id: LearnerId
    """学习者。"""

    course_id: CourseId
    """课程。"""

    focus_point_id: str
    """这次会话围绕的知识点。**会话是有界的**——换主题就开新会话 ✓。"""

    mode: SessionMode = "direct"
    """教学模式。"""

    messages: tuple[LearningMessage, ...] = ()
    """对话记录，按时间顺序。"""

    created_at: float = 0.0
    """开始时刻。"""

    updated_at: float = 0.0
    """最近更新时刻。"""

    def __post_init__(self) -> None:
        """校验会话。

        Raises:
            DomainError: 模式不合法、消息时间倒流，或焦点知识点为空。
        """
        if self.mode not in _MODES:
            raise DomainError(f"教学模式不合法：{self.mode!r}")
        require_text("焦点知识点", self.focus_point_id)
        previous = None
        for message in self.messages:
            if previous is not None and message.at < previous:
                raise DomainError("消息的时间不能倒流")
            previous = message.at

    def append(self, message: LearningMessage, *, at: float | None = None) -> LearningSession:
        """追加一条消息。

        Args:
            message: 消息。
            at: 更新时刻。为 None 时用消息的时刻 ✓。

        Returns:
            新的会话对象。
        """
        updated = self.updated_at if at is None else at
        return LearningSession(
            session_id=self.session_id,
            learner_id=self.learner_id,
            course_id=self.course_id,
            focus_point_id=self.focus_point_id,
            mode=self.mode,
            messages=(*self.messages, message),
            created_at=self.created_at,
            updated_at=updated,
        )

    def history(self, *, limit: int | None = None) -> tuple[LearningMessage, ...]:
        """会话历史。

        Args:
            limit: 只取最近多少条。为 None 时全部返回。

        Returns:
            消息元组，按时间顺序。
        """
        if limit is None or limit >= len(self.messages):
            return self.messages
        return self.messages[-limit:]

    def citations_used(self) -> tuple[str, ...]:
        """这次会话用过的全部引用标记。

        **去重且保持出现顺序**——同一个标记在不同回合反复出现只算一次 ✓。

        Returns:
            标记元组。
        """
        seen: dict[str, None] = {}
        for message in self.messages:
            for marker in message.citations:
                seen.setdefault(marker, None)
        return tuple(seen)

    def to_dict(self) -> dict[str, object]:
        """转成可序列化字典。

        Returns:
            字典形式。
        """
        return {
            "session_id": self.session_id,
            "learner_id": str(self.learner_id),
            "course_id": str(self.course_id),
            "focus_point_id": self.focus_point_id,
            "mode": self.mode,
            "messages": [message.to_dict() for message in self.messages],
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> LearningSession:
        """从字典还原。

        Args:
            payload: 字典形式。

        Returns:
            会话。
        """
        raw_messages = payload.get("messages", [])
        messages = tuple(
            LearningMessage(
                role=str(item.get("role", "learner")),  # type: ignore[arg-type]
                content=str(item.get("content", "")),
                at=float(item.get("at", 0.0)),
                message_id=str(item.get("message_id", "")),
                citations=tuple(str(marker) for marker in item.get("citations", [])),
                mode=str(item.get("mode", "direct")),  # type: ignore[arg-type]
            )
            for item in raw_messages
            if isinstance(item, dict)
        )
        return cls(
            session_id=str(payload.get("session_id", "")),
            learner_id=LearnerId(str(payload.get("learner_id", ""))),
            course_id=CourseId(str(payload.get("course_id", ""))),
            focus_point_id=str(payload.get("focus_point_id", "")),
            mode=str(payload.get("mode", "direct")),  # type: ignore[arg-type]
            messages=messages,
            created_at=float(payload.get("created_at", 0.0)),
            updated_at=float(payload.get("updated_at", 0.0)),
        )


__all__ = [
    "LearningMessage",
    "LearningSession",
    "MessageRole",
    "SessionMode",
    "session_id",
]
