"""学习者上下文接入的测试（Day 36）。

覆盖：**掌握度接口**（从进度推导）、**记忆召回的相关性规则**（带什么 / 丢什么 /
为什么）、以及**上下文新增的三段**（掌握度、历史学习记录、相关记忆）。
"""

from __future__ import annotations

import asyncio

import pytest

from agent_learning_coach.core.application.mastery import (
    MasteryRecord,
    MasteryView,
    ProgressMasterySource,
)
from agent_learning_coach.core.application.memory_retrieval import (
    MemoryRetriever,
    MemoryView,
)
from agent_learning_coach.core.application.tutor_context import (
    HISTORY,
    MASTERY,
    NOTES,
    TutorContextBuilder,
    TutorContextRequest,
)
from agent_learning_coach.core.learning.domain import (
    CourseId,
    DomainError,
    KnowledgePointId,
    LearnerId,
)
from agent_learning_coach.core.learning.progress import LearningProgress
from agent_learning_coach.core.learning.session import LearningSession
from agent_learning_coach.core.memory.store import InMemoryMemoryStore
from agent_learning_coach.core.memory.types import LearnerProfile, Memory
from agent_learning_coach.core.storage import InMemoryProgressRepository, Stored

LEARNER = LearnerId("learner-1")
COURSE = CourseId("course-1")
SCOPE = KnowledgePointId("k-scope")
CLOSURE = KnowledgePointId("k-closure")


# --- 掌握度接口 ---------------------------------------------------------


def test_mastery_is_derived_from_progress() -> None:
    """掌握记录从进度推导 ✓。"""
    repository = InMemoryProgressRepository()
    progress = LearningProgress(learner_id=LEARNER, course_id=COURSE)
    progress = progress.start(SCOPE, at=100.0, reason="开始学作用域")
    progress = progress.complete(SCOPE, at=200.0, reason="作用域已掌握")
    progress = progress.start(CLOSURE, at=300.0, reason="开始学闭包")
    asyncio.run(repository.save(Stored(value=progress, revision=0)))

    source = ProgressMasterySource(progresses=repository)
    records = asyncio.run(
        source.mastery(learner_id=LEARNER, course_id=COURSE, points=(SCOPE, CLOSURE)),
    )

    assert [record.state for record in records] == ["learned", "in_progress"]
    assert records[0].evidence == ("开始学作用域", "作用域已掌握")


def test_mastery_of_an_unlearned_point_is_not_started() -> None:
    """没迁移过的点就是「未开始」——不是「缺记录」✓。"""
    repository = InMemoryProgressRepository()
    source = ProgressMasterySource(progresses=repository)

    records = asyncio.run(
        source.mastery(learner_id=LEARNER, course_id=COURSE, points=(CLOSURE,)),
    )

    assert records[0].state == "not_started"
    assert records[0].evidence == ()
    assert records[0].certainty is None


def test_mastery_without_progress_is_all_not_started() -> None:
    """没有进度时全部「未开始」✓。"""
    source = ProgressMasterySource(progresses=InMemoryProgressRepository())

    records = asyncio.run(
        source.mastery(learner_id=LEARNER, course_id=COURSE, points=(CLOSURE,)),
    )

    assert len(records) == 1
    assert records[0].state == "not_started"


def test_mastery_rejects_an_impossible_certainty() -> None:
    """确信度必须在 0 到 1 之间 ✓。"""
    with pytest.raises(DomainError):
        MasteryRecord(point_id=CLOSURE, certainty=1.5)


def test_mastery_view_lists_the_unlearned_prerequisites() -> None:
    """视图能回答「该从哪儿补起」✓。"""
    view = MasteryView(
        records=(
            MasteryRecord(point_id=SCOPE, state="not_started"),
            MasteryRecord(point_id=CLOSURE, state="in_progress"),
        ),
        focus_point_id=CLOSURE,
    )

    assert view.prerequisites_not_learned == (SCOPE,)
    assert view.learned == ()


def test_mastery_view_renders_the_records() -> None:
    """渲染成上下文段落 ✓。"""
    view = MasteryView(records=(MasteryRecord(point_id=CLOSURE, state="learned"),))

    rendered = view.render()

    assert "知识点掌握情况" in rendered
    assert "k-closure" in rendered


# --- 记忆召回的相关性 ---------------------------------------------------


def _memory(
    *,
    kind: str,
    content: str,
    scope: str = "",
    memory_type: str = "episodic",
) -> Memory:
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
        id=f"{memory_type}-{kind}-{scope or 'all'}-{content}",
        memory_type=memory_type,  # type: ignore[arg-type]
        kind=kind,
        subject=str(LEARNER),
        scope=scope,
        content=content,
    )


def _store_with(*memories: Memory) -> InMemoryMemoryStore:
    """建一个装了这些记忆的存储。

    Args:
        memories: 记忆。

    Returns:
        存储。
    """
    store = InMemoryMemoryStore()
    for memory in memories:
        asyncio.run(store.add(memory))
    return store


def test_semantic_memories_become_the_profile() -> None:
    """语义记忆聚合成画像 ✓——不是散落的笔记 ✓。"""
    store = _store_with(
        _memory(kind="level", content="入门", memory_type="semantic"),
        _memory(kind="preference", content="喜欢先看代码", memory_type="semantic"),
        _memory(kind="episode", content="上周学了闭包"),
    )

    view = asyncio.run(MemoryRetriever(store=store).recall(subject=str(LEARNER)))

    assert view.profile.level == "入门"
    assert view.profile.preferences == ("喜欢先看代码",)
    assert [memory.content for memory in view.notes] == ["上周学了闭包"]


def test_a_scoped_memory_of_the_focus_point_is_relevant() -> None:
    """作用域命中本轮相关的知识点 → 带 ✓。"""
    store = _store_with(_memory(kind="episode", content="闭包这里卡住过", scope="k-closure"))

    view = asyncio.run(
        MemoryRetriever(store=store).recall(
            subject=str(LEARNER),
            points=(SCOPE, CLOSURE),
        ),
    )

    assert len(view.notes) == 1
    assert view.notes_reasons == ("作用域是本轮相关的知识点",)


def test_a_scoped_memory_of_another_point_is_dropped() -> None:
    """作用域不相关 → 丢，并说清为什么 ✓。"""
    store = _store_with(_memory(kind="episode", content="递归这里卡住过", scope="k-recursion"))

    view = asyncio.run(
        MemoryRetriever(store=store).recall(
            subject=str(LEARNER),
            points=(SCOPE, CLOSURE),
        ),
    )

    assert view.notes == ()
    assert view.dropped[0].reason == "作用域不是本轮相关的知识点"


def test_a_weakness_of_a_learned_point_is_expired() -> None:
    """**已经学会的知识点，它的「弱点」解读过期了** ✓✓。

    RegulaTutor 的提醒：过去的错误仍是有效观察，但学习者已经克服之后还去补这个
    错误就不合适了——**记录的生命周期与解读的生命周期分开管** ✓。
    """
    store = _store_with(_memory(kind="weakness", content="闭包是弱点", scope="k-closure"))

    view = asyncio.run(
        MemoryRetriever(store=store).recall(
            subject=str(LEARNER),
            points=(SCOPE, CLOSURE),
            mastery=(MasteryRecord(point_id=CLOSURE, state="learned"),),
        ),
    )

    assert view.notes == ()
    assert "已过期" in view.dropped[0].reason


def test_an_episode_of_a_learned_point_stays_relevant() -> None:
    """**经历**不是负面判断——学会了它仍是发生过的事 ✓✓。"""
    store = _store_with(_memory(kind="episode", content="上周在闭包这里卡住", scope="k-closure"))

    view = asyncio.run(
        MemoryRetriever(store=store).recall(
            subject=str(LEARNER),
            points=(SCOPE, CLOSURE),
            mastery=(MasteryRecord(point_id=CLOSURE, state="learned"),),
        ),
    )

    assert len(view.notes) == 1


def test_a_memory_without_scope_is_always_relevant() -> None:
    """通用规则不限知识点 → 带 ✓。"""
    store = _store_with(_memory(kind="rule", content="先看代码再讲原理", memory_type="procedural"))

    view = asyncio.run(MemoryRetriever(store=store).recall(subject=str(LEARNER)))

    assert len(view.notes) == 1
    assert view.notes_reasons == ("通用规则，不限知识点",)


def test_the_note_view_is_bounded() -> None:
    """笔记有上限——有界的检索视图 ✓✓。"""
    store = _store_with(
        *[
            _memory(kind=f"note-{index}", content=f"第 {index} 件事", scope="k-closure")
            for index in range(5)
        ],
    )

    view = asyncio.run(
        MemoryRetriever(store=store, limit=2).recall(
            subject=str(LEARNER),
            points=(CLOSURE,),
        ),
    )

    assert len(view.notes) == 2
    assert any("超出笔记上限" in item.reason for item in view.dropped)


def test_the_takeaway_report_says_what_was_kept_and_dropped() -> None:
    """取舍报告要说清带什么、丢什么 ✓。"""
    store = _store_with(
        _memory(kind="episode", content="闭包这里卡住过", scope="k-closure"),
        _memory(kind="episode", content="递归这里卡住过", scope="k-recursion"),
    )

    view = asyncio.run(
        MemoryRetriever(store=store).recall(subject=str(LEARNER), points=(CLOSURE,)),
    )

    report = view.report()
    assert "[带] 闭包这里卡住过" in report
    assert "[丢] 递归这里卡住过" in report


# --- 上下文新增的三段 ---------------------------------------------------


def _session(focus: str = "k-closure") -> LearningSession:
    """构造一场会话。

    Args:
        focus: 焦点知识点。

    Returns:
        会话。
    """
    return LearningSession(
        session_id="session-1",
        learner_id=LEARNER,
        course_id=COURSE,
        focus_point_id=focus,
        created_at=1000.0,
        updated_at=1000.0,
    )


def test_the_mastery_section_is_rendered() -> None:
    """掌握度进上下文 ✓。"""
    request = TutorContextRequest(
        question="闭包是什么？",
        mastery=MasteryView(records=(MasteryRecord(point_id=CLOSURE, state="in_progress"),)),
    )

    context = TutorContextBuilder().build(request)

    assert MASTERY in [section.name for section in context.sections]
    assert "k-closure" in context.render()


def test_the_history_section_is_rendered() -> None:
    """历史学习记录进上下文 ✓。"""
    request = TutorContextRequest(question="闭包是什么？", history=(_session(),))

    context = TutorContextBuilder().build(request)

    assert HISTORY in [section.name for section in context.sections]
    assert "历史学习记录" in context.render()


def test_the_notes_section_is_rendered() -> None:
    """相关记忆进上下文 ✓。"""
    request = TutorContextRequest(
        question="闭包是什么？",
        notes=(_memory(kind="preference", content="喜欢先看代码"),),
    )

    context = TutorContextBuilder().build(request)

    assert NOTES in [section.name for section in context.sections]
    assert "喜欢先看代码" in context.render()


def test_empty_sections_are_not_added() -> None:
    """没有内容就不占位置 ✓——不用占位文字填满 ✓。"""
    request = TutorContextRequest(question="闭包是什么？")

    context = TutorContextBuilder().build(request)

    assert [section.name for section in context.sections] == ["question"]


def test_the_transcript_goes_between_the_state_and_the_question() -> None:
    """**对话历史在状态之后、问题之前** ✓✓。

    历史放在问题之后，模型容易把旧对话当成这一轮的诉求 ✓。
    """
    from agent_learning_coach.core.llm.types import Message

    request = TutorContextRequest(
        question="闭包是什么？",
        mastery=MasteryView(records=(MasteryRecord(point_id=CLOSURE, state="learned"),)),
    )
    context = TutorContextBuilder().build(request)

    contents = context.with_transcript((Message(role="user", content="上一轮的问题"),))
    messages = [item for item in contents if isinstance(item, Message)]

    assert messages[0].role == "system"
    assert messages[-1].role == "user"
    assert messages[-1].content == "闭包是什么？"
    assert any(message.content == "上一轮的问题" for message in messages)


def test_the_memory_view_can_be_rendered() -> None:
    """记忆视图能渲染 ✓。"""
    view = MemoryView(profile=LearnerProfile(subject="learner-1"))

    assert view.render() == ""
    assert "记忆取舍" in view.report()
