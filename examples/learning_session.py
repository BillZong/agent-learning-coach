"""学习会话：一场跨多轮对话的会话，怎么存、怎么装回来。

四段演示：

1. **开始一场会话**——id 由输入推导（同样的输入重复开始是覆盖，不是追加）；
2. **多轮对话**——一轮 = 学习者一条 + 教练一条，逐条记录；
3. **持久化**——存进仓储，按学习者列出来（最近更新的在前）；
4. **装回上下文**——**历史进转录、状态进教学上下文**，两者分开。

**为什么要分开**：历史是**对话**，状态是**背景**。混在一起就会「教学上下文里塞了
十轮闲聊」，预算被聊天吃光、真正要讲的知识点反而被裁掉（ADR-0034 的取舍就白做了）。
"""

from __future__ import annotations

import asyncio

from agent_learning_coach.core.application.session import (
    LearningSessionService,
    SessionTurn,
)
from agent_learning_coach.core.learning.domain import CourseId, KnowledgePointId, LearnerId
from agent_learning_coach.core.llm.types import Message
from agent_learning_coach.core.memory.types import LearnerProfile
from agent_learning_coach.core.rag.citation import Citation, CitationSet
from agent_learning_coach.core.storage import InMemoryLearningSessionRepository

LEARNER = LearnerId("learner-1")
COURSE = CourseId("course-js-core")
POINT = KnowledgePointId("k-closure")


async def main() -> None:
    """跑一遍学习会话演示。"""
    repository = InMemoryLearningSessionRepository()
    service = LearningSessionService(repository=repository, history_limit=4)

    # --- 1. 开始会话 ----------------------------------------------------
    session = await service.start(
        learner_id=LEARNER,
        course_id=COURSE,
        focus_point_id=POINT,
        mode="direct",
        at=1000.0,
    )
    print("=== 1. 开始会话 ===\n")
    print(f"会话 id：{session.session_id}")
    print(f"学习者：{session.learner_id}｜课程：{session.course_id}")
    print(f"焦点知识点：{session.focus_point_id}｜模式：{session.mode}")
    print()
    print("（**id 由输入推导**——同样的输入重复开始是覆盖，不是追加）\n")

    # --- 2. 多轮对话 ----------------------------------------------------
    turns = [
        ("闭包是什么？", "闭包是函数加上它定义时所处的环境[1]。", ("1",)),
        ("那它和作用域什么关系？", "闭包读的是**创建时**的绑定[1]。", ("1",)),
        ("我还是不太懂……", "想一想：函数返回之后，那个变量还被谁引用着？", ()),
    ]
    for index, (question, answer, citations) in enumerate(turns):
        session = await service.append_turn(
            session,
            SessionTurn(learner_message=question),
            coach_message=answer,
            coach_citations=citations,
            at=1100.0 + index,
        )

    print("=== 2. 多轮对话 ===\n")
    for message in session.messages:
        who = "学习者" if message.role == "learner" else "教练  "
        marks = f"  引用 {list(message.citations)}" if message.citations else ""
        print(f"[{message.at:.0f}] {who}：{message.content}{marks}")
    print()
    print(f"这次会话用过的引用：{list(session.citations_used())}")
    print("（**逐条记录**，不是会话摘要——摘要会让「学习者怎么想错的」这条证据消失）")
    print("（教练的引用标记留在正文里，校验器才查得到）\n")

    # --- 3. 持久化 ------------------------------------------------------
    listed = await service.list_for_learner(LEARNER)
    print("=== 3. 持久化 ===\n")
    print(f"学习者的会话数：{len(listed)}")
    for record in listed:
        count = len(record.value.messages)
        print(f"  {record.value.session_id}｜{count} 条消息｜版本 {record.revision}")
    print()
    print("（**按最近更新排序**——「上次学到哪儿」是最常问的问题）\n")

    # --- 4. 装回上下文 --------------------------------------------------
    loaded = await service.load(
        session.session_id,
        question="那全局变量呢？",
        profile=LearnerProfile(subject="learner-1", level="入门", weaknesses=("作用域",)),
        citations=CitationSet(
            citations=(
                Citation(
                    marker="1",
                    chunk_id="c1",
                    document_id="d1",
                    source="closures.md",
                    index=0,
                    text="闭包是函数加上它定义时所处的环境。",
                ),
            ),
        ),
    )
    assert loaded is not None

    print("=== 4. 装回上下文 ===\n")
    print(f"{loaded.summary()}")
    print()
    print("进运行时转录的历史：")
    for item in loaded.contents:
        if isinstance(item, Message):
            print(f"  [{item.role}] {item.content}")
    print()
    print("进教学上下文的状态与依据：")
    print(f"  问题：{loaded.context_request.question}")
    print(f"  画像：{loaded.context_request.profile}")
    print(f"  材料标记：{list(loaded.context_request.citations.markers())}")
    print()
    print("（**历史与状态分开装**——它们去的地方不同：历史是对话，状态是背景）")
    print("（历史有上限 `history_limit`：预算不能被十轮闲聊吃光）\n")


if __name__ == "__main__":
    asyncio.run(main())
