"""学习会话的测试（Day 35）。

覆盖：领域规则、会话持久化、多轮对话、**会话上下文加载**（历史与状态分开装）。
"""

from __future__ import annotations

import asyncio

import pytest

from agent_learning_coach.core.application.session import (
    LearningSessionService,
    SessionTurn,
)
from agent_learning_coach.core.learning.domain import (
    CourseId,
    DomainError,
    KnowledgePointId,
    LearnerId,
)
from agent_learning_coach.core.learning.session import (
    LearningMessage,
    LearningSession,
    session_id,
)
from agent_learning_coach.core.llm.types import Message
from agent_learning_coach.core.memory.types import LearnerProfile
from agent_learning_coach.core.rag.citation import Citation, CitationSet
from agent_learning_coach.core.storage import (
    InMemoryLearningSessionRepository,
    Stored,
)

LEARNER = LearnerId("learner-1")
COURSE = CourseId("course-1")
POINT = KnowledgePointId("k-closure")


def _session() -> LearningSession:
    """构造一个会话。

    Returns:
        会话。
    """
    return LearningSession(
        session_id="session-1",
        learner_id=LEARNER,
        course_id=COURSE,
        focus_point_id=str(POINT),
        created_at=1000.0,
        updated_at=1000.0,
    )


# --- 领域规则 -----------------------------------------------------------


def test_message_rejects_an_empty_content() -> None:
    """空消息没有意义。"""
    with pytest.raises(DomainError):
        LearningMessage(role="learner", content="  ", at=1.0)


def test_message_rejects_an_unknown_role() -> None:
    """角色只能是学习者或教练。"""
    with pytest.raises(DomainError):
        LearningMessage(role="teacher", content="你好", at=1.0)  # type: ignore[arg-type]


def test_session_rejects_an_unknown_mode() -> None:
    """教学模式只能是 direct 或 socratic。"""
    with pytest.raises(DomainError):
        LearningSession(
            session_id="s",
            learner_id=LEARNER,
            course_id=COURSE,
            focus_point_id="k1",
            mode="lecture",  # type: ignore[arg-type]
        )


def test_session_rejects_messages_out_of_order() -> None:
    """时间倒流的对话说明写错了——不能存。"""
    with pytest.raises(DomainError):
        LearningSession(
            session_id="s",
            learner_id=LEARNER,
            course_id=COURSE,
            focus_point_id="k1",
            messages=(
                LearningMessage(role="learner", content="后", at=2000.0),
                LearningMessage(role="coach", content="前", at=1000.0),
            ),
        )


def test_append_returns_a_new_session() -> None:
    """会话不可变——追加产生新对象 ✓。"""
    session = _session()

    updated = session.append(LearningMessage(role="learner", content="闭包是什么？", at=1100.0))

    assert updated is not session
    assert len(session.messages) == 0
    assert len(updated.messages) == 1


def test_history_takes_the_latest_messages() -> None:
    """历史只取最近若干条。"""
    session = _session()
    for index in range(5):
        session = session.append(
            LearningMessage(role="learner", content=f"第 {index} 轮", at=1000.0 + index),
        )

    history = session.history(limit=2)

    assert [message.content for message in history] == ["第 3 轮", "第 4 轮"]


def test_citations_used_are_deduplicated_in_order() -> None:
    """用过的引用去重且保持顺序 ✓。"""
    session = _session()
    session = session.append(
        LearningMessage(role="coach", content="讲义[1]", at=1000.0, citations=("1", "2")),
    )
    session = session.append(
        LearningMessage(role="coach", content="还是[1]", at=1100.0, citations=("1",)),
    )

    assert session.citations_used() == ("1", "2")


def test_session_id_is_reproducible() -> None:
    """同样的输入得到同样的 id ✓。"""
    first = session_id(LEARNER, COURSE, "k1", 1000.0)
    second = session_id(LEARNER, COURSE, "k1", 1000.0)

    assert first == second
    assert first != session_id(LEARNER, COURSE, "k1", 2000.0)


def test_session_round_trips_through_dict() -> None:
    """会话能还原 ✓。"""
    session = _session().append(
        LearningMessage(
            role="coach",
            content="闭包是函数加上它定义时的环境[1]",
            at=1100.0,
            citations=("1",),
        ),
    )

    restored = LearningSession.from_dict(session.to_dict())

    assert restored.session_id == session.session_id
    assert len(restored.messages) == 1
    assert restored.messages[0].citations == ("1",)


# --- 持久化 -------------------------------------------------------------


def test_session_is_persisted_and_loaded() -> None:
    """会话能存能取 ✓。"""
    repository = InMemoryLearningSessionRepository()
    service = LearningSessionService(repository=repository)

    session = asyncio.run(
        service.start(
            learner_id=LEARNER,
            course_id=COURSE,
            focus_point_id=POINT,
            at=1000.0,
        ),
    )
    asyncio.run(service.save(session))

    loaded = asyncio.run(repository.load(session.session_id))

    assert loaded is not None
    assert loaded.value.session_id == session.session_id


def test_saving_twice_bumps_the_revision() -> None:
    """重复保存要递增版本 ✓（乐观锁）。"""
    repository = InMemoryLearningSessionRepository()
    service = LearningSessionService(repository=repository)
    session = _session()

    first = asyncio.run(service.save(session))
    second = asyncio.run(
        service.save(
            session.append(
                LearningMessage(role="learner", content="你好", at=1100.0),
            )
        )
    )

    assert second.revision == first.revision + 1


def test_sessions_are_listed_by_learner_newest_first() -> None:
    """「上次学到哪儿」——按最近更新排序 ✓。"""
    repository = InMemoryLearningSessionRepository()
    service = LearningSessionService(repository=repository)

    older = asyncio.run(
        service.start(learner_id=LEARNER, course_id=COURSE, focus_point_id=POINT, at=1000.0),
    )
    newer = asyncio.run(
        service.start(learner_id=LEARNER, course_id=COURSE, focus_point_id=POINT, at=2000.0),
    )
    asyncio.run(service.save(older))
    asyncio.run(service.save(newer))

    listed = asyncio.run(service.list_for_learner(LEARNER))

    assert [record.value.session_id for record in listed] == [newer.session_id, older.session_id]


def test_sessions_of_other_learners_are_not_listed() -> None:
    """学习者只看得到自己的会话 ✓。"""
    repository = InMemoryLearningSessionRepository()
    service = LearningSessionService(repository=repository)
    mine = asyncio.run(
        service.start(learner_id=LEARNER, course_id=COURSE, focus_point_id=POINT, at=1000.0),
    )
    asyncio.run(service.save(mine))

    listed = asyncio.run(service.list_for_learner(LearnerId("someone-else")))

    assert listed == ()


# --- 多轮对话 -----------------------------------------------------------


def test_a_turn_records_both_sides() -> None:
    """一轮 = 学习者一条 + 教练一条 ✓。"""
    service = LearningSessionService(repository=InMemoryLearningSessionRepository())
    session = asyncio.run(
        service.start(learner_id=LEARNER, course_id=COURSE, focus_point_id=POINT, at=1000.0),
    )

    updated = asyncio.run(
        service.append_turn(
            session,
            SessionTurn(learner_message="闭包是什么？"),
            coach_message="闭包是函数加上它定义时的环境[1]。",
            coach_citations=("1",),
            at=1100.0,
        ),
    )

    assert [message.role for message in updated.messages] == ["learner", "coach"]
    assert updated.messages[1].citations == ("1",)
    assert updated.updated_at == 1100.0


def test_a_turn_is_persisted() -> None:
    """追加的一轮要落库 ✓。"""
    repository = InMemoryLearningSessionRepository()
    service = LearningSessionService(repository=repository)
    session = asyncio.run(
        service.start(learner_id=LEARNER, course_id=COURSE, focus_point_id=POINT, at=1000.0),
    )
    asyncio.run(service.save(session))

    asyncio.run(
        service.append_turn(
            session,
            SessionTurn(learner_message="闭包是什么？"),
            coach_message="闭包是函数加上它定义时的环境[1]。",
            coach_citations=("1",),
            at=1100.0,
        ),
    )

    stored = asyncio.run(repository.load(session.session_id))
    assert stored is not None
    assert len(stored.value.messages) == 2


def test_multi_turn_conversation_accumulates() -> None:
    """多轮对话累积 ✓。"""
    service = LearningSessionService(repository=InMemoryLearningSessionRepository())
    session = asyncio.run(
        service.start(learner_id=LEARNER, course_id=COURSE, focus_point_id=POINT, at=1000.0),
    )

    for index in range(3):
        session = asyncio.run(
            service.append_turn(
                session,
                SessionTurn(learner_message=f"第 {index} 个问题"),
                coach_message=f"第 {index} 个回答",
                at=1000.0 + index,
            ),
        )

    assert len(session.messages) == 6
    assert session.history(limit=2)[-1].content == "第 2 个回答"


# --- 会话上下文加载 -----------------------------------------------------


def test_loading_returns_history_and_context() -> None:
    """历史进转录、状态进教学上下文——两者分开装 ✓。"""
    repository = InMemoryLearningSessionRepository()
    service = LearningSessionService(repository=repository)
    session = asyncio.run(
        service.start(learner_id=LEARNER, course_id=COURSE, focus_point_id=POINT, at=1000.0),
    )
    session = asyncio.run(
        service.append_turn(
            session,
            SessionTurn(learner_message="闭包是什么？"),
            coach_message="闭包是函数加上它定义时的环境[1]。",
            coach_citations=("1",),
            at=1100.0,
        ),
    )
    asyncio.run(service.save(session))

    loaded = asyncio.run(
        service.load(
            session.session_id,
            question="那作用域呢？",
            profile=LearnerProfile(subject="learner-1", level="入门"),
            citations=CitationSet(
                citations=(
                    Citation(
                        marker="1",
                        chunk_id="c1",
                        document_id="d1",
                        source="scopes.md",
                        index=0,
                        text="作用域决定一个名字指向哪个绑定。",
                    ),
                ),
            ),
        ),
    )

    assert loaded is not None
    assert len(loaded.contents) == 2
    roles = [item.role for item in loaded.contents if isinstance(item, Message)]
    assert roles == ["user", "assistant"]
    assert loaded.context_request.question == "那作用域呢？"
    assert loaded.context_request.profile is not None
    assert len(loaded.context_request.citations) == 1


def test_loading_a_missing_session_returns_none() -> None:
    """会话不存在时返回 None ✓。"""
    service = LearningSessionService(repository=InMemoryLearningSessionRepository())

    loaded = asyncio.run(service.load("不存在的会话", question="闭包是什么？"))

    assert loaded is None


def test_history_is_capped_by_the_limit() -> None:
    """装回的历史有上限 ✓——预算不能被十轮闲聊吃光。"""
    repository = InMemoryLearningSessionRepository()
    service = LearningSessionService(repository=repository, history_limit=2)
    session = asyncio.run(
        service.start(learner_id=LEARNER, course_id=COURSE, focus_point_id=POINT, at=1000.0),
    )
    for index in range(3):
        session = asyncio.run(
            service.append_turn(
                session,
                SessionTurn(learner_message=f"问题 {index}"),
                coach_message=f"回答 {index}",
                at=1000.0 + index,
            ),
        )

    loaded = asyncio.run(service.load(session.session_id, question="继续"))

    assert loaded is not None
    assert len(loaded.contents) == 2


def test_stored_session_is_returned_as_a_record() -> None:
    """仓储返回带版本的记录 ✓。"""
    repository = InMemoryLearningSessionRepository()

    record = asyncio.run(repository.save(Stored(value=_session(), revision=0)))

    assert isinstance(record, Stored)
    assert record.revision == 1
