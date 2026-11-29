"""AI Tutor：一条完整的教学回合长什么样。

四段演示：

1. **装配**——这一轮带上了什么（画像 / 掌握度 / 目标 / 材料 / 相关记忆）；
2. **取舍**——带什么、丢什么、为什么（**记忆的取舍要看得见**）；
3. **教学**——模型给的答复与引用支撑的判定；
4. **续接**——下一轮怎么把上一轮装回来（**历史进转录，状态进上下文**）。

模型用 Mock 客户端（不触网 ✓），嵌入用哈希嵌入（确定性 ✓）——因此这个示例
在离线环境里跑出来的结果完全一致 ✓。
"""

from __future__ import annotations

import asyncio
import json

from agent_learning_coach.core.application.grounding import GroundingPolicy
from agent_learning_coach.core.application.mastery import ProgressMasterySource
from agent_learning_coach.core.application.memory_retrieval import MemoryRetriever
from agent_learning_coach.core.application.retrieval import MaterialSearch
from agent_learning_coach.core.application.session import LearningSessionService
from agent_learning_coach.core.application.teaching import DirectTeacher
from agent_learning_coach.core.application.tutor import TutorRequest, TutorService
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
        "examples": [
            {
                "title": "一个最小的闭包",
                "steps": ["定义计数器函数", "返回内部函数", "外部调用时变量还在"],
                "code": "function makeCounter() { let n = 0; return () => ++n; }",
                "question": "这里返回的函数记住了什么？",
            },
        ],
        "citations": ["1"],
        "follow_up": "闭包捕获的是变量还是值？",
    },
)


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


async def _build_tutor() -> TutorService:
    """搭一个完整的 Tutor。

    Returns:
        Tutor 服务 ✓。
    """
    courses = InMemoryCourseRepository()
    goals = InMemoryGoalRepository()
    progresses = InMemoryProgressRepository()
    sessions = InMemoryLearningSessionRepository()
    memories = InMemoryMemoryStore()

    await courses.save(
        Stored(
            value=Course(
                id=COURSE,
                title="JavaScript 核心",
                structure=KnowledgeStructure(
                    points=(
                        KnowledgePoint(id=SCOPE, title="作用域", summary="名字指向哪个绑定"),
                        KnowledgePoint(id=CLOSURE, title="闭包", summary="函数加上定义时的环境"),
                    ),
                    relations=(KnowledgeRelation(kind="requires", source=CLOSURE, target=SCOPE),),
                ),
            ),
            revision=0,
        ),
    )
    await goals.save(
        Stored(
            value=LearningGoal(
                id=GOAL_ID,
                learner_id=LEARNER,
                course_id=COURSE,
                statement="三周内掌握闭包与作用域",
                outcomes=("能解释闭包捕获了什么",),
                requirements=(
                    CapabilityRequirement(
                        point_id=CLOSURE,
                        outcome="能解释闭包捕获了什么",
                    ),
                ),
            ),
            revision=0,
        ),
    )

    progress = LearningProgress(learner_id=LEARNER, course_id=COURSE)
    progress = progress.start(SCOPE, at=100.0, reason="开始学作用域")
    progress = progress.complete(SCOPE, at=200.0, reason="作用域已掌握")
    progress = progress.start(CLOSURE, at=300.0, reason="开始学闭包")
    await progresses.save(Stored(value=progress, revision=0))

    await memories.add(_memory("level", "入门", memory_type="semantic"))
    await memories.add(_memory("preference", "喜欢先看代码再讲原理", memory_type="semantic"))
    await memories.add(_memory("episode", "上周在闭包这里卡住过", scope="k-closure"))
    await memories.add(_memory("episode", "递归那章还没开始", scope="k-recursion"))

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
    await store.add([chunk], await embedder.embed([chunk.text]))
    retriever = VectorRetriever(store=store, embedder=embedder)

    return TutorService(
        teacher=DirectTeacher(
            client=MockLLMClient(text=TEACHING_JSON),
            policy=GroundingPolicy(require_citation=True),
        ),
        sessions=LearningSessionService(repository=sessions),
        memory=MemoryRetriever(store=memories),
        mastery=ProgressMasterySource(progresses=progresses),
        goals=goals,
        courses=courses,
        materials=MaterialSearch(retriever=retriever),
    )


async def main() -> None:
    """跑一遍 AI Tutor 演示。"""
    tutor = await _build_tutor()

    # --- 1. 装配 --------------------------------------------------------
    turn = await tutor.teach(
        TutorRequest(
            learner_id=LEARNER,
            course_id=COURSE,
            goal_id=GOAL_ID,
            focus_point_id=CLOSURE,
            question="闭包是什么？",
            at=1000.0,
        ),
    )

    print("=== 1. 这一轮带上了什么 ===\n")
    assert turn.context is not None
    for section in turn.context.sections:
        print(f"--- {section.name}（优先级 {section.priority}，{section.tokens} tokens）")
        print(section.content)
        print()

    print(f"上下文共 {turn.context.total_tokens} tokens\n")

    # --- 2. 取舍 --------------------------------------------------------
    print("=== 2. 记忆的取舍 ===\n")
    print(turn.memory.report())
    print()
    print("（**带什么、丢什么、为什么**——取舍要看得见，否则「为什么这次上下文变短了」没有答案）")
    print("（「递归那章还没开始」被丢：作用域不是本轮相关的知识点）\n")

    # --- 3. 教学 --------------------------------------------------------
    print("=== 3. 教学 ===\n")
    print(turn.reply)
    print()
    if turn.grounding is not None:
        print(f"引用支撑：{'放行' if turn.grounding.deliver else '拦截'}")
        print(f"引用到的标记：{list(turn.citations.markers())}")
    print()
    print("（**材料与标记来自同一个登记簿**——模型引用的 [1] 与校验器查的 [1] 是同一段文字）\n")

    # --- 4. 续接 --------------------------------------------------------
    follow_up = await tutor.teach(
        TutorRequest(
            learner_id=LEARNER,
            course_id=COURSE,
            goal_id=GOAL_ID,
            focus_point_id=CLOSURE,
            session_id=turn.session.session_id,
            question="那它捕获的是变量还是值？",
            at=1100.0,
        ),
    )

    print("=== 4. 续接下一轮 ===\n")
    print(f"会话里的消息数：{len(follow_up.session.messages)}")
    for message in follow_up.session.messages:
        who = "学习者" if message.role == "learner" else "教练  "
        print(f"  {who}：{message.content}")
    print()
    assert follow_up.context is not None
    names = [section.name for section in follow_up.context.sections]
    print(f"第二轮的上下文段：{names}")
    print()
    print("（**会话内的对话进运行时转录，不进教学上下文**——对话是对话，状态是状态）")
    print("（**当前会话不进历史段**：历史段说的是「跨会话的痕迹」）\n")


if __name__ == "__main__":
    asyncio.run(main())
