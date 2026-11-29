"""学习会话的用例服务：开始一场会话、追加一轮对话、把上下文装回来。

**这个模块是「会话」与「教学」之间的接缝**：

- **会话侧**（``core.learning.session``）：这次对话的记录 ✓；
- **教学侧**（``core.application.teaching``）：这一轮怎么教 ✓；
- **运行时**（``core.agent.runtime``）：一次 Agent 运行的状态 ✓。

**「会话上下文加载」要回答的是**：新的一轮开始时，模型该看到什么？答案是三样：

1. **会话历史**（最近几轮对话）——它进运行时转录 ✓；
2. **学习者的状态**（画像 / 目标 / 进度）——它进上下文的教学状态段 ✓（Day 32 ✓）；
3. **材料**（检索到的、带引用的）——它进上下文的依据段 ✓（Day 31 ✓）。

**为什么历史与状态分开**：历史是**对话**，状态是**背景**。Day 32 的上下文构建明确
把两者分开（对话历史不进教学上下文）✓——本模块负责把两者**分别**送到该去的地方
✓✓。混在一起就会出现「教学上下文里塞了十轮闲聊」（预算被吃掉 ✓）。

**长期学习上下文**（跨会话的画像与进度）由 Day 36 接入 ✓——本模块只负责**会话内**
的装载 ✓。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from agent_learning_coach.core.application.tutor_context import (
    TutorContextBuilder,
    TutorContextRequest,
)
from agent_learning_coach.core.learning.domain import CourseId, KnowledgePointId, LearnerId
from agent_learning_coach.core.learning.goal import LearningGoal
from agent_learning_coach.core.learning.progress import LearningProgress
from agent_learning_coach.core.learning.session import (
    LearningMessage,
    LearningSession,
    SessionMode,
    session_id,
)
from agent_learning_coach.core.llm.types import ContentItem, Message
from agent_learning_coach.core.memory.types import LearnerProfile
from agent_learning_coach.core.rag.citation import CitationSet
from agent_learning_coach.core.storage import LearningSessionRepository, Stored


@dataclass(frozen=True)
class SessionTurn:
    """一轮对话的输入。"""

    learner_message: str
    """学习者说的话。"""

    citations: CitationSet = field(default_factory=CitationSet)
    """本轮要给的材料（标记已分配 ✓）。"""

    mode: SessionMode | None = None
    """覆盖会话的默认教学模式；为 None 时用会话的模式 ✓。"""


@dataclass(frozen=True)
class SessionLoad:
    """一次「把上下文装回来」的结果。

    **历史与状态分开装**——它们去的地方不同 ✓。
    """

    session: LearningSession
    """会话本身。"""

    contents: tuple[ContentItem, ...]
    """进运行时转录的对话历史 ✓。"""

    context_request: TutorContextRequest
    """进教学上下文的请求（状态 + 依据 + 本轮问题）✓。"""

    def summary(self) -> str:
        """一句话摘要。

        Returns:
            摘要文本。
        """
        return (
            f"会话 {self.session.session_id}："
            f"{len(self.session.messages)} 条消息、"
            f"装回 {len(self.contents)} 条转录、"
            f"焦点 {self.session.focus_point_id}"
        )


@dataclass
class LearningSessionService:
    """学习会话的用例服务。

    **持久化在仓储里**，领域规则在 ``core.learning.session`` ✓——这里只做编排
    （顺序、落库、装载）✓。
    """

    repository: LearningSessionRepository
    """会话仓储。"""

    context_builder: TutorContextBuilder = field(default_factory=TutorContextBuilder)
    """上下文构建器（Day 32 ✓）。"""

    history_limit: int = 20
    """装回运行时时最多带多少条历史消息。"""

    async def start(
        self,
        *,
        learner_id: LearnerId,
        course_id: CourseId,
        focus_point_id: KnowledgePointId,
        mode: SessionMode = "direct",
        at: float = 0.0,
    ) -> LearningSession:
        """开始一场会话。

        **id 由输入推导**（学习者 + 课程 + 焦点 + 时刻），因此同样的输入重复开始
        是覆盖而不是追加 ✓。

        Args:
            learner_id: 学习者。
            course_id: 课程。
            focus_point_id: 这次会话围绕的知识点。
            mode: 教学模式。
            at: 开始时刻。

        Returns:
            新建的会话。
        """
        return LearningSession(
            session_id=session_id(learner_id, course_id, str(focus_point_id), at),
            learner_id=learner_id,
            course_id=course_id,
            focus_point_id=str(focus_point_id),
            mode=mode,
            created_at=at,
            updated_at=at,
        )

    async def append_turn(
        self,
        session: LearningSession,
        turn: SessionTurn,
        *,
        coach_message: str,
        coach_citations: tuple[str, ...] = (),
        at: float = 0.0,
    ) -> LearningSession:
        """追加一轮对话并落库。

        **一轮 = 学习者一条 + 教练一条** ✓。

        Args:
            session: 当前会话。
            turn: 本轮输入。
            coach_message: 教练的回复。
            coach_citations: 教练回复里引用了哪些标记。
            at: 发生时刻。

        Returns:
            更新后的会话。
        """
        mode = turn.mode or session.mode
        updated = session.append(
            LearningMessage(
                role="learner",
                content=turn.learner_message,
                at=at,
                mode=mode,
            ),
            at=at,
        )
        updated = updated.append(
            LearningMessage(
                role="coach",
                content=coach_message,
                at=at,
                citations=coach_citations,
                mode=mode,
            ),
            at=at,
        )
        await self.save(updated)
        return updated

    async def save(self, session: LearningSession) -> Stored[LearningSession]:
        """落库（乐观锁）。

        Args:
            session: 会话。

        Returns:
            写入后的记录。
        """
        existing = await self.repository.load(session.session_id)
        revision = existing.revision if existing is not None else 0
        return await self.repository.save(Stored(value=session, revision=revision))

    async def load(
        self,
        session_id_value: str,
        *,
        question: str,
        profile: LearnerProfile | None = None,
        goal: LearningGoal | None = None,
        progress: LearningProgress | None = None,
        citations: CitationSet | None = None,
    ) -> SessionLoad | None:
        """把会话上下文装回来。

        **历史进转录，状态进教学上下文**——两者去的地方不同 ✓。

        Args:
            session_id_value: 会话标识。
            question: 本轮的问题（进教学上下文 ✓）。
            profile: 学习者画像。
            goal: 学习目标。
            progress: 学习进度。
            citations: 本轮要给的材料。为 None 时不带。

        Returns:
            装载结果；会话不存在时为 ``None``。
        """
        record = await self.repository.load(session_id_value)
        if record is None:
            return None
        session = record.value
        history = session.history(limit=self.history_limit)
        contents = tuple(_to_content(message) for message in history)
        context_request = TutorContextRequest(
            question=question,
            profile=profile,
            goal=goal,
            progress=progress,
            citations=citations if citations is not None else CitationSet(),
        )
        return SessionLoad(
            session=session,
            contents=contents,
            context_request=context_request,
        )

    async def get(self, session_id_value: str) -> LearningSession | None:
        """取一场会话。

        Args:
            session_id_value: 会话标识。

        Returns:
            会话；不存在时返回 ``None`` ✓。
        """
        record = await self.repository.load(session_id_value)
        return record.value if record is not None else None

    async def transcript(self, session_id_value: str) -> tuple[ContentItem, ...]:
        """取一段会话的对话历史——**进运行时转录** ✓。

        **会话内的对话不进教学上下文**（那是 Day 35 定下的分工 ✓）：对话是对话，
        状态是状态 ✓✓。

        Args:
            session_id_value: 会话标识。

        Returns:
            转录条目；会话不存在时为空 ✓。
        """
        record = await self.repository.load(session_id_value)
        if record is None:
            return ()
        history = record.value.history(limit=self.history_limit)
        return tuple(_to_content(message) for message in history)

    async def list_for_learner(
        self,
        learner_id: LearnerId,
    ) -> tuple[Stored[LearningSession], ...]:
        """列出某个学习者的全部会话（最近更新的在前）。

        Args:
            learner_id: 学习者标识。

        Returns:
            记录元组。
        """
        return await self.repository.list_for_learner(learner_id)


def _to_content(message: LearningMessage) -> ContentItem:
    """把会话消息转成转录条目。

    **教练的消息带引用标记**——标记必须留在正文里，校验器才查得到 ✓。

    Args:
        message: 会话消息。

    Returns:
        转录条目。
    """
    role = "user" if message.role == "learner" else "assistant"
    content = message.content
    if message.citations:
        content = f"{content}（引用 {', '.join(message.citations)}）"
    return Message(role=role, content=content)


__all__ = [
    "LearningSessionService",
    "SessionLoad",
    "SessionTurn",
]
