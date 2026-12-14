"""AI Tutor 的端到端测试（Day 36）。

**一条完整的教学回合**：学习者提问 → Tutor 装上下文（画像 / 掌握度 / 历史 /
相关记忆 / 材料）→ 教学 → 引用门禁 → 记回会话 → 下一轮装回上下文。

模型用 ``MockLLMClient``（不触网 ✓），检索用哈希嵌入（确定性 ✓）。
"""

from __future__ import annotations

import asyncio
import json

import pytest

from agent_learning_coach.core.application.grounding import GroundingPolicy
from agent_learning_coach.core.application.mastery import ProgressMasterySource
from agent_learning_coach.core.application.memory_retrieval import MemoryRetriever
from agent_learning_coach.core.application.retrieval import MaterialSearch
from agent_learning_coach.core.application.session import LearningSessionService
from agent_learning_coach.core.application.socratic import SocraticTeacher
from agent_learning_coach.core.application.teaching import DIRECT, SOCRATIC, DirectTeacher
from agent_learning_coach.core.application.tutor import (
    TutorRequest,
    TutorService,
)
from agent_learning_coach.core.application.tutor_context import (
    GOAL,
    HISTORY,
    MASTERY,
    MATERIALS,
    NOTES,
    PROFILE,
)
from agent_learning_coach.core.learning.domain import (
    Course,
    CourseId,
    KnowledgePoint,
    KnowledgePointId,
    KnowledgeRelation,
    KnowledgeStructure,
    LearnerId,
)
from agent_learning_coach.core.learning.goal import (
    CapabilityRequirement,
    GoalId,
    LearningGoal,
)
from agent_learning_coach.core.learning.progress import LearningProgress
from agent_learning_coach.core.llm.mock import MockLLMClient
from agent_learning_coach.core.llm.models import LLMRequest, LLMResponse
from agent_learning_coach.core.llm.types import Message
from agent_learning_coach.core.memory.store import InMemoryMemoryStore
from agent_learning_coach.core.memory.types import Memory
from agent_learning_coach.core.rag.embedding import HashingEmbedder
from agent_learning_coach.core.rag.retrieval import VectorRetriever
from agent_learning_coach.core.rag.store import InMemoryVectorStore
from agent_learning_coach.core.rag.types import Chunk
from agent_learning_coach.core.storage import (
    InMemoryCourseRepository,
    InMemoryGoalRepository,
    InMemoryLearningSessionRepository,
    InMemoryProgressRepository,
    Stored,
)

LEARNER = LearnerId("learner-1")
COURSE = CourseId("course-js-core")
SCOPE = KnowledgePointId("k-scope")
CLOSURE = KnowledgePointId("k-closure")
GOAL_ID = GoalId("goal-1")

TEACHING_JSON = json.dumps(
    {
        "explanation": "闭包是函数加上它定义时所处的环境[1]。",
        "examples": [],
        "citations": ["1"],
        "follow_up": "闭包捕获的是变量还是值？",
    },
)


def _course() -> Course:
    """构造课程（两个知识点，闭包以作用域为前置 ✓）。"""
    return Course(
        id=COURSE,
        title="JavaScript 核心",
        structure=KnowledgeStructure(
            points=(
                KnowledgePoint(id=SCOPE, title="作用域", summary="名字指向哪个绑定"),
                KnowledgePoint(id=CLOSURE, title="闭包", summary="函数加上定义时的环境"),
            ),
            relations=(KnowledgeRelation(kind="requires", source=CLOSURE, target=SCOPE),),
        ),
    )


def _goal() -> LearningGoal:
    """构造学习目标。"""
    return LearningGoal(
        id=GOAL_ID,
        learner_id=LEARNER,
        course_id=COURSE,
        statement="三周内掌握闭包与作用域",
        outcomes=("能解释闭包捕获了什么",),
        requirements=(CapabilityRequirement(point_id=CLOSURE, outcome="能解释闭包捕获了什么"),),
    )


def _progress() -> LearningProgress:
    """构造学习进度（作用域已学会，闭包在学 ✓）。"""
    progress = LearningProgress(learner_id=LEARNER, course_id=COURSE)
    progress = progress.start(SCOPE, at=100.0, reason="开始学作用域")
    progress = progress.complete(SCOPE, at=200.0, reason="作用域已掌握")
    return progress.start(CLOSURE, at=300.0, reason="开始学闭包")


def _memory(kind: str, content: str, *, scope: str = "", memory_type: str = "episodic") -> Memory:
    """构造一条记忆。

    Args:
        kind: 类别。
        content: 内容。
        scope: 作用域。
        memory_type: 类型。

    Returns:
        记忆。
    """
    return Memory(
        id=f"{memory_type}-{kind}-{scope}-{content}",
        memory_type=memory_type,  # type: ignore[arg-type]
        kind=kind,
        subject=str(LEARNER),
        scope=scope,
        content=content,
    )


def _service(
    client: MockLLMClient | None = None,
    *,
    socratic: SocraticTeacher | None = None,
) -> tuple[TutorService, MockLLMClient]:
    """搭一个完整的 Tutor。

    Args:
        client: 模型客户端。
        socratic: 苏格拉底式教练（为 None 时只支持直接教学 ✓）。

    Returns:
        (Tutor 服务, 模型客户端) ✓。
    """
    llm = client if client is not None else MockLLMClient(text=TEACHING_JSON)

    courses = InMemoryCourseRepository()
    goals = InMemoryGoalRepository()
    progresses = InMemoryProgressRepository()
    sessions = InMemoryLearningSessionRepository()
    memories = InMemoryMemoryStore()

    asyncio.run(courses.save(Stored(value=_course(), revision=0)))
    asyncio.run(goals.save(Stored(value=_goal(), revision=0)))
    asyncio.run(progresses.save(Stored(value=_progress(), revision=0)))

    asyncio.run(
        memories.add(_memory("level", "入门", memory_type="semantic")),
    )
    asyncio.run(
        memories.add(_memory("preference", "喜欢先看代码再讲原理", memory_type="semantic")),
    )
    asyncio.run(
        memories.add(_memory("episode", "上周在闭包这里卡住过", scope="k-closure")),
    )

    store = InMemoryVectorStore()
    embedder = HashingEmbedder()
    chunk = Chunk(
        id="chunk-1",
        document_id="doc-1",
        text="闭包是函数加上它定义时所处的环境。",
        index=0,
        source="closures.md",
        metadata={"course_id": str(COURSE), "point_ids": [str(CLOSURE)]},
    )
    asyncio.run(store.add([chunk], asyncio.run(embedder.embed([chunk.text]))))

    retriever = VectorRetriever(store=store, embedder=embedder)
    service = TutorService(
        teacher=DirectTeacher(
            client=llm,
            policy=GroundingPolicy(require_citation=True),
        ),
        sessions=LearningSessionService(repository=sessions),
        memory=MemoryRetriever(store=memories),
        mastery=ProgressMasterySource(progresses=progresses),
        goals=goals,
        courses=courses,
        materials=MaterialSearch(retriever=retriever),
        socratic=socratic,
    )
    return service, llm


def _request(question: str, **kwargs: object) -> TutorRequest:
    """构造教学请求。

    Args:
        question: 问题。
        kwargs: 其余字段。

    Returns:
        请求。
    """
    defaults: dict[str, object] = {
        "learner_id": LEARNER,
        "course_id": COURSE,
        "goal_id": GOAL_ID,
        "focus_point_id": CLOSURE,
        "at": 1000.0,
    }
    defaults.update(kwargs)
    return TutorRequest(question=question, **defaults)  # type: ignore[arg-type]


# --- 苏格拉底式会话（Day 103） -------------------------------------------

SOCRATIC_QUESTION_JSON = {
    "question": "外部变量被谁引用着？",
    "rationale": "先让学习者自己定位卡点。",
    "hint": "看看那个函数体",
    "citations": [],
}
"""**苏格拉底式提问那条路的输出** ✓✓。"""

SOCRATIC_ASSESSMENT_JSON = {
    "understanding": "partial",
    "reasoning": "学习者说对了「函数记住环境」，但没说清捕获的是什么",
    "next_step": "probe",
    "follow_up_question": "那它捕获的是值还是名字？",
}
"""**苏格拉底式评估那条路的输出** ✓✓。"""


def _socratic_client(assessment: dict | None = None) -> MockLLMClient:
    """**按指令分派的客户端** ✓✓--**公开注入点** ✓✓。

    Args:
        assessment: 评估那条路的输出。

    Returns:
        客户端 ✓✓。
    """

    def handler(request: LLMRequest) -> LLMResponse:
        instructions = " ".join(request.instructions)
        if "判断学习者" in instructions:
            payload = assessment if assessment is not None else SOCRATIC_ASSESSMENT_JSON
            model = "mock-assessment"
        elif "提问的方式" in instructions:
            payload = SOCRATIC_QUESTION_JSON
            model = "mock-question"
        else:
            payload = json.loads(TEACHING_JSON)
            model = "mock-teaching"
        return LLMResponse(
            model=model,
            contents=[
                Message(role="assistant", content=json.dumps(payload, ensure_ascii=False)),
            ],
        )

    return MockLLMClient(handler=handler)


def test_the_socratic_session_assesses_the_answer() -> None:
    """**问 → 答 → 评估 → 按评估调整** ✓✓--**没有评估，生产里就只是每轮问一句**
    ✗✗ ✓✓。
    """
    client = _socratic_client()
    service, _ = _service(client, socratic=SocraticTeacher(client=client))

    first = asyncio.run(service.teach(_request("闭包是什么？", mode=SOCRATIC)))

    assert first.mode == SOCRATIC
    assert first.reply == "外部变量被谁引用着？"
    assert not any("判断学习者" in " ".join(item.instructions) for item in client.requests)

    second = asyncio.run(
        service.teach(
            _request(
                "闭包就是函数记住了外面的变量",
                mode=SOCRATIC,
                session_id=first.session.session_id,
                at=1001.0,
            ),
        ),
    )

    assert any("判断学习者" in " ".join(item.instructions) for item in client.requests)
    assert second.reply == "外部变量被谁引用着？"
    assert second.mode == SOCRATIC


def test_the_socratic_session_switches_to_direct_when_the_learner_is_stuck() -> None:
    """**问不动了就直说** ✓✓--**这一轮的模式如实报 direct** ✓✓--**会话因此切
    换** ✓✓--**问不动了还问，是在消耗耐心** ✓✓。
    """
    client = _socratic_client(
        {
            "understanding": "confused",
            "reasoning": "追问两轮还是没动",
            "next_step": "reveal",
            "follow_up_question": "",
        },
    )
    service, _ = _service(client, socratic=SocraticTeacher(client=client))

    first = asyncio.run(service.teach(_request("闭包是什么？", mode=SOCRATIC)))
    second = asyncio.run(
        service.teach(
            _request(
                "我不太懂",
                mode=SOCRATIC,
                session_id=first.session.session_id,
                at=1001.0,
            ),
        ),
    )

    assert second.mode == DIRECT
    assert "你问不动了，我直说" in second.reply
    assert "闭包是函数加上它定义时所处的环境" in second.reply
    # **会话切回直接教学** ✓✓--**不再绕着问** ✓✓。
    assert second.session.mode == DIRECT
    # **焦点不变** ✓✓--**「进入下一个」是学习闭环的事** ✗✗ ✓✓。
    assert second.session.focus_point_id == str(CLOSURE)


# --- 一轮教学 -----------------------------------------------------------


def test_a_turn_teaches_and_records_the_exchange() -> None:
    """一轮 = 学习者一条 + 教练一条，并落库 ✓。"""
    service, _ = _service()

    turn = asyncio.run(service.teach(_request("闭包是什么？")))

    assert "闭包" in turn.reply
    assert len(turn.session.messages) == 2
    assert turn.session.messages[0].role == "learner"
    assert turn.session.messages[1].role == "coach"


def test_the_turn_carries_the_learner_context() -> None:
    """**上下文里带上了学习者状态** ✓——画像、掌握度、目标、材料、相关记忆 ✓。"""
    service, _ = _service()

    turn = asyncio.run(service.teach(_request("闭包是什么？")))

    assert turn.context is not None
    names = [section.name for section in turn.context.sections]
    assert QUESTION_SECTION in names
    assert MATERIALS in names
    assert GOAL in names
    assert MASTERY in names
    assert PROFILE in names
    assert NOTES in names


QUESTION_SECTION = "question"


def test_the_mastery_section_covers_the_focus_and_its_prerequisites() -> None:
    """掌握度只取**焦点 + 前置** ✓——不是全表 ✓。"""
    service, _ = _service()

    turn = asyncio.run(service.teach(_request("闭包是什么？")))

    points = [str(record.point_id) for record in turn.mastery.records]
    assert points == ["k-closure", "k-scope"]
    assert turn.mastery.records[0].state == "in_progress"
    assert turn.mastery.records[1].state == "learned"


def test_the_materials_are_cited_and_supported() -> None:
    """材料进了上下文，答复带引用，门禁放行 ✓。"""
    service, _ = _service()

    turn = asyncio.run(service.teach(_request("闭包是什么？")))

    assert len(turn.citations) == 1
    assert turn.grounding is not None
    assert turn.grounding.deliver
    assert "[1]" in turn.reply


def test_the_turn_is_persisted() -> None:
    """会话落库 ✓——学习者下次回来能接着聊 ✓。"""
    service, _ = _service()

    turn = asyncio.run(service.teach(_request("闭包是什么？")))

    stored = asyncio.run(service.sessions.get(turn.session.session_id))
    assert stored is not None
    assert len(stored.messages) == 2


def test_the_report_says_what_was_kept_and_dropped() -> None:
    """取舍报告带得上、丢得下 ✓。"""
    service, _ = _service()

    turn = asyncio.run(service.teach(_request("闭包是什么？")))

    report = turn.report()
    assert "[带] 上周在闭包这里卡住过" in report


# --- 多轮 ---------------------------------------------------------------


def test_the_second_turn_carries_the_first_one_as_transcript() -> None:
    """**第二轮能看到第一轮** ✓——历史进运行时转录，不进教学上下文 ✓✓。"""
    service, llm = _service()

    first = asyncio.run(service.teach(_request("闭包是什么？")))
    asyncio.run(service.teach(_request("那它捕获的是什么？", session_id=first.session.session_id)))

    second_request = llm.requests[-1]
    contents = [item for item in second_request.contents if hasattr(item, "content")]
    texts = [item.content for item in contents]
    assert any("闭包是什么？" in text for text in texts)
    assert any("那它捕获的是什么？" in text for text in texts)


def test_the_current_session_is_not_in_the_history_section() -> None:
    """**当前会话不进历史段** ✓——它走转录 ✓（Day 35 的分工 ✓）。"""
    service, _ = _service()

    first = asyncio.run(service.teach(_request("闭包是什么？")))
    turn = asyncio.run(
        service.teach(_request("那它捕获的是什么？", session_id=first.session.session_id)),
    )

    assert turn.context is not None
    assert HISTORY not in [section.name for section in turn.context.sections]


def test_the_earlier_sessions_appear_in_the_history_section() -> None:
    """**跨会话的痕迹进历史段** ✓。"""
    service, _ = _service()

    asyncio.run(service.teach(_request("闭包是什么？", at=1000.0)))
    # **另开一场会话**——上一场才成为「历史」✓
    turn = asyncio.run(service.teach(_request("作用域呢？", at=2000.0)))

    assert turn.context is not None
    assert HISTORY in [section.name for section in turn.context.sections]
    history = next(section for section in turn.context.sections if section.name == HISTORY)
    assert "k-closure" in history.content
    assert "1 轮对话" in history.content


# --- 边界 ---------------------------------------------------------------


def test_a_turn_without_a_focus_point_is_rejected() -> None:
    """定不出焦点知识点就明说，而不是拿一个空焦点凑合 ✓。"""
    service, _ = _service()

    with pytest.raises(ValueError, match="焦点知识点"):
        asyncio.run(
            service.teach(
                TutorRequest(
                    learner_id=LEARNER,
                    course_id=COURSE,
                    question="闭包是什么？",
                ),
            ),
        )


def test_a_missing_session_starts_a_new_one() -> None:
    """给了不存在的会话标识就开一场新的 ✓——不静默失败 ✓。"""
    service, _ = _service()

    turn = asyncio.run(service.teach(_request("闭包是什么？", session_id="不存在的会话")))

    assert turn.session.messages[0].content == "闭包是什么？"


def test_the_tutor_requires_citations_when_materials_exist() -> None:
    """**有材料就要求引用** ✓✓——材料给了却不引用等于白给 ✓。"""
    service, _ = _service(client=MockLLMClient(text=json.dumps({"explanation": "闭包就是函数。"})))

    turn = asyncio.run(service.teach(_request("闭包是什么？")))

    assert turn.grounding is not None
    assert not turn.grounding.deliver
    assert "引用" in turn.grounding.note


def test_the_tutor_relaxes_the_policy_without_materials() -> None:
    """**没材料就放宽** ✓——没材料可引时把答复拦下来是在为难学习者 ✓✓。"""
    service, _ = _service(client=MockLLMClient(text=json.dumps({"explanation": "闭包就是函数。"})))
    service.materials = None

    turn = asyncio.run(service.teach(_request("闭包是什么？")))

    assert len(turn.citations) == 0
    assert turn.grounding is not None
    assert turn.grounding.deliver


def test_an_unknown_mode_is_rejected() -> None:
    """教学模式不认识就报错 ✓。"""
    service, _ = _service()

    with pytest.raises(ValueError, match="教学模式"):
        asyncio.run(service.teach(_request("闭包是什么？", mode="lecture")))
