"""薄弱点识别：**从证据一路走到「该补哪儿」**。

四段演示：

1. **从证据到薄弱点** ✓✓——走的是同一条链 ✓✓（证据 → 掌握度 → 置信度 → 薄弱点）
   ✓✓；
2. **排序：紧急度** ✓✓——**「又不会」与「我们又确信」要同时成立** ✓✓；
3. **根因优先** ✓✓——**前置也弱的点，它的弱是症状** ✓✓，**先补前置** ✓✓；
4. **每条判断都能解释** ✓✓——**「为什么说他弱」要能回答** ✓✓。
"""

from __future__ import annotations

import asyncio

from agent_learning_coach.core.application.mastery import EvidenceMasterySource
from agent_learning_coach.core.application.weakness import WeaknessService
from agent_learning_coach.core.learning.domain import (
    Course,
    CourseId,
    KnowledgePoint,
    KnowledgePointId,
    KnowledgeRelation,
    KnowledgeStructure,
    LearnerId,
)
from agent_learning_coach.core.learning.evidence import AssessmentEvidence
from agent_learning_coach.core.learning.mastery import estimate_mastery
from agent_learning_coach.core.learning.weakness import detect_weaknesses
from agent_learning_coach.core.storage import (
    InMemoryCourseRepository,
    InMemoryEvidenceRepository,
    InMemoryProgressRepository,
    Stored,
)

LEARNER = LearnerId("l1")
COURSE = CourseId("course-js-core")
CLOSURE = KnowledgePointId("k-closure")
SCOPE = KnowledgePointId("k-scope")


def _evidence(point_id: KnowledgePointId, score: float, evidence_id: str) -> AssessmentEvidence:
    """构造一条证据。

    Args:
        point_id: 知识点。
        score: 分数。
        evidence_id: 标识。

    Returns:
        证据 ✓。
    """
    return AssessmentEvidence(
        id=evidence_id,
        learner_id=LEARNER,
        course_id=COURSE,
        point_id=point_id,
        source="practice",
        score=score,
        weight=1.0,
        at=100.0,
        submission_id=f"sub-{evidence_id}",
        exercise_id="ex-closure",
    )


def _structure() -> KnowledgeStructure:
    """构造知识结构——**「作用域」是「闭包」的前置** ✓✓。

    Returns:
        知识结构 ✓。
    """
    return KnowledgeStructure(
        points=(
            KnowledgePoint(id=CLOSURE, title="闭包", summary="函数加作用域。"),
            KnowledgePoint(id=SCOPE, title="作用域", summary="变量可见的范围。"),
        ),
        relations=(KnowledgeRelation(kind="requires", source=CLOSURE, target=SCOPE),),
    )


async def main() -> None:
    """跑一遍薄弱点识别的演示。"""
    evidence_repository = InMemoryEvidenceRepository()
    course_repository = InMemoryCourseRepository()
    await course_repository.save(
        Stored(value=Course(id=COURSE, title="JS 核心", structure=_structure()), revision=0),
    )

    print("=== 1. 从证据到薄弱点 ===\n")
    evidences = (
        _evidence(CLOSURE, 0.0, "ev-1"),
        _evidence(SCOPE, 0.2, "ev-2"),
    )
    for item in evidences:
        await evidence_repository.save(Stored(value=item, revision=0))

    service = WeaknessService(
        estimates=EvidenceMasterySource(
            evidence=evidence_repository,
            progresses=InMemoryProgressRepository(),
        ),
        courses=course_repository,
    )
    weaknesses = await service.detect(learner_id=LEARNER, course_id=COURSE)
    for weakness in weaknesses:
        print(f"  · {weakness.point_id}｜{weakness.explain()}")
    print()
    print("（**走的是同一条链** ✓✓：证据 → 掌握度 → 置信度 → 薄弱点 ✓✓）")
    print("（**「弱」的线是模型自己的中点 0.5** ✓✓——**不是产品阈值** ✓✓）\n")

    print("=== 2. 排序：两级 ===\n")
    print("  第一级：根因优先（**前置也弱的点是症状** ✓✓）")
    print("  第二级：紧急度 = (1 − 掌握度) × 置信度")
    for weakness in weaknesses:
        print(f"  · {weakness.point_id}：紧急度 {weakness.urgency:.2f}")
    print()
    print("（**闭包的紧急度更高** ✓✓——但它是**症状** ✓✓，**所以排在后面** ✓✓）")
    print("（**「又不会」与「我们又确信」要同时成立** ✓✓）")
    print("（**同样不会，但我们没把握 → 排后面** ✓✓——**证据不足就先别动** ✓✓）\n")

    print("=== 3. 根因优先 ===\n")
    closure = next(item for item in weaknesses if item.point_id == CLOSURE)
    scope = next(item for item in weaknesses if item.point_id == SCOPE)
    blocked = "、".join(str(item) for item in closure.blocked_by)
    print(f"  · 闭包：前置也弱 {blocked} → 它是**症状** ✓✓")
    print("  · 作用域：它自己是缺口 ✓✓ → **先补它** ✓✓")
    unlocking = "、".join(str(item) for item in scope.blocking)
    print(f"  · 补好作用域能解锁：{unlocking} ✓✓")
    print()
    print("（**前置也弱的点，它的弱是症状** ✓✓——**先补前置，否则补了也不稳** ✓✓）")
    print("（**不知道的前置不算阻塞** ✓✓——**我们不知道，不等于它有问题** ✓✓）\n")

    print("=== 4. 每条判断都能解释 ===\n")
    print(await service.explain(learner_id=LEARNER, course_id=COURSE))
    print()
    print("（**依据是证据标识** ✓✓——**能一路查回去** ✓✓）")
    print("（**这是第三层解读** ✓✓：证据是事实 ✓✓，掌握度是解读 ✓✓，**薄弱点是判断**")
    print("  ✓✓——**判断必须能解释** ✓✓）")

    # 领域层的纯函数也在这儿 ✓✓
    plain = detect_weaknesses(tuple(estimate_mastery((item,)) for item in evidences))
    print()
    print(f"（**领域规则是纯函数** ✓✓——同样两条估计，得出 {len(plain)} 个薄弱点 ✓✓）")


if __name__ == "__main__":
    asyncio.run(main())
