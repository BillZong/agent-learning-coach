"""AI Tutor——把学习者上下文接进教学的用例服务。

Day 33 / 34 造好了「**怎么教**」（两种模式 + 引用门禁），Day 32 造好了「**这一轮
把哪些教学状态送进模型**」，Day 35 造好了「**对话记在哪**」。本模块把三样接
起来，**并补上学习者上下文里还缺的那几块**：

- **画像**（长期记忆聚合出来的视图 ✓），
- **掌握度**（当前焦点 + 其前置 ✓），
- **历史学习记录**（跨会话 ✓），
- **相关记忆**（有界检索视图 + 取舍报告 ✓）。

**一轮教学的顺序**（顺序有讲究）：

1. **先定焦点**——这一轮讲哪个知识点（显式指定 > 会话的焦点 > 目标的第一项）✓；
2. **再取上下文**——画像、掌握度、历史、相关记忆 ✓；
3. **再检索材料**——标记由**同一个登记簿**分配，模型引用的 ``[1]`` 与校验器查的
   ``[1]`` 永远是同一段文字 ✓；
4. **装配上下文**——按优先级取舍，丢了什么如实报告 ✓；
5. **教学**--两种模式共用装配与门禁 ✓；**苏格拉底式那一轮会「听」再答** ✓✓--**
   听完学习者的回答才决定下一步** ✓✓（ADR-0105 ✓✓）；
6. **记回会话**——一轮 = 学习者一条 + 教练一条 ✓。

**画像是「召回」出来的，不是「存着的」**：它是长期记忆的一种**视图**，随时可以
从记忆重新算出来 ✓。另存一份就又有了两份真相 ✓✓（ADR-0015 的同一条理由）。
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import cast

from agent_learning_coach.core.application.grounding import GroundingPolicy, GroundingResult
from agent_learning_coach.core.application.mastery import MasterySource, MasteryView
from agent_learning_coach.core.application.memory_retrieval import MemoryRetriever, MemoryView
from agent_learning_coach.core.application.retrieval import MaterialQuery, MaterialSearch
from agent_learning_coach.core.application.session import LearningSessionService, SessionTurn
from agent_learning_coach.core.application.socratic import SocraticTeacher, respond_socratically
from agent_learning_coach.core.application.teaching import (
    DIRECT,
    SOCRATIC,
    DirectTeacher,
    TeachingRequest,
)
from agent_learning_coach.core.application.tutor_context import (
    TutorContext,
    TutorContextRequest,
)
from agent_learning_coach.core.learning.domain import (
    CourseId,
    DomainError,
    KnowledgePointId,
    KnowledgeStructure,
    LearnerId,
)
from agent_learning_coach.core.learning.goal import GoalId, LearningGoal
from agent_learning_coach.core.learning.session import LearningSession, SessionMode
from agent_learning_coach.core.rag.citation import MARKER_PATTERN, CitationRegistry, CitationSet
from agent_learning_coach.core.storage.protocols import CourseRepository, GoalRepository


@dataclass(frozen=True)
class TutorRequest:
    """一次教学请求。"""

    learner_id: LearnerId
    """学习者标识。"""

    course_id: CourseId
    """课程标识。"""

    question: str
    """学习者这一轮问的问题。"""

    session_id: str | None = None
    """会话标识。为 None 时开一场新会话 ✓。"""

    goal_id: GoalId | None = None
    """学习目标。为 None 时不带目标段 ✓。"""

    focus_point_id: KnowledgePointId | None = None
    """当前焦点知识点。为 None 时按「会话的焦点 → 目标的第一项」取 ✓。"""

    mode: str = DIRECT
    """教学模式（``direct`` / ``socratic``）✓。"""

    model: str | None = None
    """模型名。为 None 时用客户端的默认 ✓。"""

    at: float = 0.0
    """发生时刻（epoch 秒），由调用方提供 ✓。"""

    top_k: int = 3
    """检索几条材料。**这是业务判断** ✓（Day 29 的同一条理由）。"""

    min_score: float | None = None
    """材料相关度下限。为 None 表示不卡 ✓。"""


@dataclass(frozen=True)
class TutorTurn:
    """一次教学的结果。

    **内容与依据一起交付** ✓——学习者看到答复，调用方看到依据、上下文与取舍
    报告 ✓。
    """

    session: LearningSession
    """更新后的会话 ✓。"""

    reply: str
    """给学习者的答复 ✓。"""

    mode: str
    """这一轮用的教学模式 ✓。"""

    grounding: GroundingResult | None
    """引用支撑的判定。苏格拉底式不跑门禁，因此可能为 ``None`` ✓。"""

    citations: CitationSet
    """本次用的材料 ✓。"""

    context: TutorContext | None
    """装配好的上下文（用于日志与调试 ✓）。"""

    memory: MemoryView
    """记忆视图——带上了什么、丢掉了什么 ✓。"""

    mastery: MasteryView
    """掌握情况 ✓。"""

    def report(self) -> str:
        """渲染取舍报告——**这一轮为什么长这样** ✓。

        Returns:
            多行文本。
        """
        lines = [
            f"教学回合：模式 {self.mode}，材料 {len(self.citations)} 条",
            self.memory.report(),
        ]
        dropped = self.context.dropped_names if self.context is not None else ()
        if dropped:
            lines.append(f"上下文丢弃的段：{'、'.join(dropped)}")
        return "\n".join(lines)


def _markers_used(text: str) -> tuple[str, ...]:
    """取出正文里真正用到的引用标记。

    **只记用过的** ✓——把「给过的材料」当成「引用的材料」会把无关材料记成依据
    ✓✓。

    Args:
        text: 正文。

    Returns:
        标记元组，按出现顺序去重 ✓。
    """
    return tuple(dict.fromkeys(MARKER_PATTERN.findall(text)))


@dataclass(frozen=True)
class _Taught:
    """一次教学的结果（内部用 ✓）。"""

    reply: str
    """答复 ✓。"""

    grounding: GroundingResult | None = None
    """引用支撑的判定。苏格拉底式不跑门禁，因此为 ``None`` ✓。"""

    context: TutorContext | None = None
    """装配好的上下文 ✓。"""

    mode: str = DIRECT
    """这一轮实际用的模式 ✓✓--**揭示答案那轮是 ``direct``** ✓✓--**模式不撒谎**
    ✗✗ ✓✓。"""

    session_mode: str = DIRECT
    """这场会话接下来用什么模式 ✓✓--**问不动了还问，是在消耗耐心** ✓✓--**切回
    直接教学之后，这场会话就一直是直接教学** ✓✓。"""


@dataclass
class TutorService:
    """AI Tutor 的用例服务。

    **它只做编排**：教学怎么教由 ``teacher`` 决定（Day 33 / 34 ✓），上下文怎么
    装由 ``TutorContextBuilder`` 决定（Day 32 ✓），会话怎么记由
    ``LearningSessionService`` 决定（Day 35 ✓），记忆怎么取舍由
    ``MemoryRetriever`` 决定 ✓。这里只负责**顺序**与**选谁** ✓。
    """

    teacher: DirectTeacher
    """直接教学（Day 33 ✓）。"""

    sessions: LearningSessionService
    """会话服务（Day 35 ✓）。"""

    memory: MemoryRetriever
    """记忆召回器 ✓。"""

    mastery: MasterySource
    """掌握度来源（接口 ✓——量化模型落地后换实现即可）。"""

    goals: GoalRepository | None = None
    """目标仓储。为 None 时不带目标段 ✓。"""

    courses: CourseRepository | None = None
    """课程仓储。为 None 时算不出前置闭包，掌握度只取焦点知识点 ✓。"""

    materials: MaterialSearch | None = None
    """材料检索。为 None 时不带材料段 ✓。"""

    socratic: SocraticTeacher | None = None
    """苏格拉底式教学（Day 34 ✓）。为 None 时只支持直接教学 ✓。"""

    registry: CitationRegistry = field(default_factory=CitationRegistry)
    """引用标记登记簿。**必须与检索工具共用同一个** ✓✓。"""

    policy: GroundingPolicy = field(default_factory=lambda: GroundingPolicy(require_citation=True))
    """引用支撑的处置策略。

    **默认要求引用** ✓✓——Tutor 总是带着材料教，材料给了却不引用等于白给 ✓。
    **没有材料时自动放宽** ✓——没材料可引时按通用知识讲，不该把答复拦下来 ✓✓。
    """

    history_limit: int = 3
    """历史学习记录带几条 ✓。"""

    async def teach(self, request: TutorRequest) -> TutorTurn:
        """教一轮。

        Args:
            request: 教学请求。

        Returns:
            教学结果（含会话、上下文与取舍报告 ✓）。

        Raises:
            ValueError: 教学模式不认识。
        """
        if request.mode not in (DIRECT, SOCRATIC):
            raise ValueError(f"未知的教学模式：{request.mode}")
        goal = await self._load_goal(request.goal_id)
        structure = await self._load_structure(request.course_id)
        existing = await self._session_for(request)
        focus = self._focus_point(request, existing, goal)
        if focus is None:
            raise ValueError(
                "无法确定这一轮的焦点知识点：请显式指定、续上已有会话，或给出学习目标",
            )
        session = existing or await self.sessions.start(
            learner_id=request.learner_id,
            course_id=request.course_id,
            focus_point_id=focus,
            mode=cast("SessionMode", request.mode),
            at=request.at,
        )
        points = self._relevant_points(focus, structure)

        records = await self.mastery.mastery(
            learner_id=request.learner_id,
            course_id=request.course_id,
            points=points,
        )
        mastery_view = MasteryView(records=records, focus_point_id=focus)
        memory_view = await self.memory.recall(
            subject=str(request.learner_id),
            points=points,
            focus_title=self._focus_title(focus, structure),
            mastery=records,
        )
        history = await self._history(request, session)
        citations = await self._materials(request, focus)

        context_request = TutorContextRequest(
            question=request.question,
            profile=memory_view.profile,
            goal=goal,
            mastery=mastery_view,
            history=history,
            notes=memory_view.notes,
            citations=citations,
        )
        teaching_request = TeachingRequest(
            question=request.question,
            context=context_request,
            mode=request.mode,
            model=request.model,
            transcript=await self.sessions.transcript(session.session_id),
            policy=self._policy(citations),
        )

        taught = await self._teach(teaching_request)
        reply, grounding = taught.reply, taught.grounding
        if taught.session_mode != session.mode:
            # **问不动了还问，是在消耗耐心** ✓✓--**切回直接教学之后，这场会话就
            # 一直是直接教学** ✓✓--**会话的模式因此如实反映「现在怎么教」** ✓✓。
            session = replace(session, mode=cast("SessionMode", taught.session_mode))
        updated = await self.sessions.append_turn(
            session,
            SessionTurn(
                learner_message=request.question,
                mode=cast("SessionMode", taught.mode),
            ),
            coach_message=reply,
            coach_citations=_markers_used(reply),
            at=request.at,
        )

        return TutorTurn(
            session=updated,
            reply=reply,
            mode=taught.mode,
            grounding=grounding,
            citations=citations,
            context=taught.context,
            memory=memory_view,
            mastery=mastery_view,
        )

    def _policy(self, citations: CitationSet) -> GroundingPolicy:
        """算这一轮生效的引用策略。

        **有材料就要求引用，没材料就放宽** ✓✓——没材料可引时把答复拦下来是在为难
        学习者 ✓。

        Args:
            citations: 本次可用的材料。

        Returns:
            策略 ✓。
        """
        if citations:
            return self.policy
        return replace(self.policy, require_citation=False)

    async def _teach(self, request: TeachingRequest) -> _Taught:
        """按模式教学。

        Args:
            request: 教学请求。

        Returns:
            教学结果 ✓。

        Raises:
            ValueError: 教学模式不认识，或没配置苏格拉底式教学。
        """
        if request.mode == SOCRATIC:
            if self.socratic is None:
                raise ValueError("未配置苏格拉底式教学")
            outcome = await respond_socratically(
                self.socratic,
                request,
                transcript=request.transcript,
                direct=self.teacher,
            )
            return _Taught(
                reply=outcome.reply,
                grounding=outcome.grounding,
                context=outcome.context,
                mode=outcome.mode,
                session_mode=outcome.session_mode,
            )
        if request.mode == DIRECT:
            direct_turn = await self.teacher.teach(request)
            return _Taught(
                reply=direct_turn.render(),
                grounding=direct_turn.grounding,
                context=direct_turn.context,
                mode=DIRECT,
                session_mode=DIRECT,
            )
        raise ValueError(f"未知的教学模式：{request.mode}")

    async def _load_goal(self, goal_id: GoalId | None) -> LearningGoal | None:
        """取学习目标。

        Args:
            goal_id: 目标标识。

        Returns:
            目标；没有则返回 ``None`` ✓。
        """
        if goal_id is None or self.goals is None:
            return None
        record = await self.goals.load(goal_id)
        return record.value if record is not None else None

    async def _load_structure(self, course_id: CourseId) -> KnowledgeStructure | None:
        """取课程的知识结构。

        Args:
            course_id: 课程标识。

        Returns:
            知识结构；没有课程时返回 ``None`` ✓。
        """
        if self.courses is None:
            return None
        record = await self.courses.load(course_id)
        if record is None:
            return None
        return record.value.structure

    async def _session_for(self, request: TutorRequest) -> LearningSession | None:
        """取本场已有会话。

        Args:
            request: 教学请求。

        Returns:
            会话；没有指定或不存在时为 ``None`` ✓。
        """
        if request.session_id is None:
            return None
        return await self.sessions.get(request.session_id)

    def _focus_point(
        self,
        request: TutorRequest,
        session: LearningSession | None,
        goal: LearningGoal | None,
    ) -> KnowledgePointId | None:
        """定这一轮的焦点知识点。

        **优先级：显式指定 > 会话的焦点 > 目标的第一项** ✓。

        Args:
            request: 教学请求。
            session: 会话。
            goal: 学习目标。

        Returns:
            焦点知识点；都没有则为 ``None`` ✓。
        """
        if request.focus_point_id is not None:
            return request.focus_point_id
        if session is not None and session.focus_point_id:
            return KnowledgePointId(session.focus_point_id)
        if goal is not None and goal.requirements:
            return goal.requirements[0].point_id
        return None

    def _relevant_points(
        self,
        focus: KnowledgePointId | None,
        structure: KnowledgeStructure | None,
    ) -> tuple[KnowledgePointId, ...]:
        """算这一轮相关的知识点——**焦点 + 前置闭包** ✓。

        **只看前置，不看后继**：后继是「接下来学什么」，不是「这一轮要用的背景」
        ✓✓。

        Args:
            focus: 焦点知识点。
            structure: 知识结构。

        Returns:
            知识点元组。没有焦点时为空 ✓。
        """
        if focus is None:
            return ()
        if structure is None:
            return (focus,)
        try:
            closure = structure.prerequisite_closure(focus)
        except DomainError:
            # 焦点不在课程里：按「只有它自己」处理，不猜 ✓
            return (focus,)
        points = [point.id for point in closure]
        if focus not in points:
            points.insert(0, focus)
        return tuple(points)

    def _focus_title(
        self,
        focus: KnowledgePointId | None,
        structure: KnowledgeStructure | None,
    ) -> str:
        """取焦点知识点的标题。

        Args:
            focus: 焦点知识点。
            structure: 知识结构。

        Returns:
            标题；取不到时返回空字符串 ✓。
        """
        if focus is None or structure is None:
            return ""
        try:
            point = structure.point(focus)
        except DomainError:
            return ""
        return point.title

    async def _history(
        self,
        request: TutorRequest,
        current: LearningSession,
    ) -> tuple[LearningSession, ...]:
        """取历史学习记录——**跨会话**的痕迹 ✓。

        **当前会话不在里面**：它走运行时转录（Day 35 的分工 ✓）✓。

        Args:
            request: 教学请求。
            current: 当前会话。

        Returns:
            历史会话，最近更新的在前 ✓。
        """
        records = await self.sessions.list_for_learner(request.learner_id)
        history = [
            record.value for record in records if record.value.session_id != current.session_id
        ]
        return tuple(history[: self.history_limit])

    async def _materials(
        self,
        request: TutorRequest,
        focus: KnowledgePointId | None,
    ) -> CitationSet:
        """检索本轮要用的材料。

        **标记由同一个登记簿分配** ✓——模型引用的 ``[1]`` 与校验器查的 ``[1]``
        是同一段文字 ✓✓。

        Args:
            request: 教学请求。
            focus: 焦点知识点。

        Returns:
            引用集合；没有检索器时为空 ✓。
        """
        if self.materials is None:
            return CitationSet()
        hits = await self.materials.search(
            MaterialQuery(
                query=request.question,
                point_ids=(focus,) if focus is not None else (),
                course_id=request.course_id,
                top_k=request.top_k,
                min_score=request.min_score,
            ),
        )
        citations = CitationSet()
        for hit in hits:
            citations = citations.with_citation(
                self.registry.build(hit.chunk, score=hit.score),
            )
        return citations


__all__ = [
    "TutorRequest",
    "TutorService",
    "TutorTurn",
]
