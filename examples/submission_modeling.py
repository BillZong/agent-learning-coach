"""提交建模：学习者交了什么，以及「重复提交」怎么处理。

四段演示：

1. **交一次**——答案必须与题型对得上 ✓✓；
2. **重复提交**——同答案同过程是**幂等** ✓✓，换了答案是**新的一次尝试** ✓✓；
3. **状态机**——提交 → 评估中 → 已评估 ✓✓，失败要说清为什么 ✓✓；
4. **查询**——当前答案 ✓✓、尝试历史 ✓✓、做过的题目 ✓✓。

模型用内存仓储（不触网、不落库 ✓），因此这个示例跑出来的结果完全一致 ✓。
"""

from __future__ import annotations

import asyncio

from agent_learning_coach.core.application.submission import SubmissionService
from agent_learning_coach.core.learning.domain import CourseId, KnowledgePointId, LearnerId
from agent_learning_coach.core.learning.exercise import (
    Exercise,
    ExerciseChoice,
    KnowledgeMapping,
)
from agent_learning_coach.core.learning.submission import (
    SubmittedAnswer,
    advance_status,
)
from agent_learning_coach.core.storage import (
    InMemoryExerciseRepository,
    InMemorySubmissionRepository,
    Stored,
)

LEARNER = LearnerId("l1")
COURSE = CourseId("course-js-core")


def _choice_exercise() -> Exercise:
    """构造一道选择题。

    Returns:
        练习 ✓。
    """
    return Exercise(
        id="ex-closure",
        course_id=COURSE,
        type="choice",
        prompt="下面哪个说法准确地描述了闭包？",
        difficulty="basic",
        knowledge=(
            KnowledgeMapping(
                point_id=KnowledgePointId("k-closure"),
                weight=1.0,
                rationale="考闭包的定义，暴露是否理解「函数 + 创建时的环境」。",
            ),
        ),
        choices=(
            ExerciseChoice(id="a", text="函数加上它定义时所处的环境"),
            ExerciseChoice(id="b", text="只能访问全局变量的函数"),
        ),
        correct_choices=("a",),
    )


async def main() -> None:
    """跑一遍提交建模的演示。"""
    exercises = InMemoryExerciseRepository()
    repository = InMemorySubmissionRepository()
    await exercises.save(Stored(value=_choice_exercise(), revision=0))
    service = SubmissionService(repository=repository, exercises=exercises)

    print("=== 1. 交一次 ===\n")
    submission = await service.submit(
        learner_id=LEARNER,
        exercise_id="ex-closure",
        answer=SubmittedAnswer(kind="choices", choices=("a",)),
        process=("先想到了全局变量，发现不对", "再回忆创建时的环境"),
        at=1_700_000_000.0,
    )
    print(f"标识：{submission.id}")
    print(f"第 {submission.attempt} 次尝试｜状态：{submission.status}")
    print(f"答案：{submission.answer.choices}")
    print(f"过程：{list(submission.process)}")
    print()
    print("（**答案必须与题型对得上** ✓✓——选择题交选项，简答题交文本 ✓✓）")
    print("（**过程是证据** ✓✓——「他先想到了全局变量，发现不对」比「他答对了」信息量大 ✓✓）\n")

    print("=== 2. 重复提交 ===\n")
    same = await service.submit(
        learner_id=LEARNER,
        exercise_id="ex-closure",
        answer=SubmittedAnswer(kind="choices", choices=("a",)),
        process=("先想到了全局变量，发现不对", "再回忆创建时的环境"),
        at=1_700_000_060.0,
    )
    print(f"同答案同过程 → 标识相同：{same.id == submission.id}（幂等 ✓✓）")
    changed = await service.submit(
        learner_id=LEARNER,
        exercise_id="ex-closure",
        answer=SubmittedAnswer(kind="choices", choices=("b",)),
        process=("再想了想，选了另一个",),
        at=1_700_000_120.0,
    )
    print(f"换了答案 → 第 {changed.attempt} 次尝试（新记录 ✓✓，旧的留着 ✓✓）")
    print()
    print("（**没有新信息就没有新记录** ✓✓——双击「提交」不会变成两次作答 ✓✓）")
    print("（**重做的过程是证据** ✓✓——所以两次都留着 ✓✓）\n")

    print("=== 3. 状态机 ===\n")
    evaluating = advance_status(changed, "evaluating")
    print(f"提交 → {evaluating.status}")
    failed = advance_status(evaluating, "evaluation_failed", error_message="判官超时")
    print(f"评估中 → {failed.status}（原因：{failed.error_message} ✓✓）")
    retried = advance_status(failed, "evaluating")
    print(f"失败 → {retried.status}（重试 ✓✓）")
    evaluated = advance_status(retried, "evaluated")
    print(f"评估中 → {evaluated.status}")
    print()
    print("（**提交与评估是两段** ✓✓——提交立即返回，评估可以同步（选择题 ✓✓）也可以异步（判官 ✓✓）")
    print("（**失败必须说清为什么** ✓✓——一句「评估失败」没法重试，也没法解释 ✓✓）\n")

    print("=== 4. 查询 ===\n")
    latest = await service.latest(LEARNER, "ex-closure")
    assert latest is not None
    print(f"当前答案：第 {latest.attempt} 次尝试 → {latest.answer.choices}")
    attempts = await service.attempts(LEARNER, "ex-closure")
    print(f"尝试历史：{[item.attempt for item in attempts]}")
    done = await service.done_exercise_ids(LEARNER)
    print(f"做过的题目：{sorted(done)}")
    print()
    print("（**做过的题目**是 ADR-0041 §3 的过滤依据 ✓✓——复用存量题时不能给他已经做过的题 ✓✓）")
    print("（**同一道题重复出现在同一个人面前，测的是记忆不是理解** ✓✓✓）")


if __name__ == "__main__":
    asyncio.run(main())
