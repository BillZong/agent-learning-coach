"""提交的用例服务——提交、查当前答案、查这个学习者做过哪些题。

**这个模块是「学习者的作答」与「题库」之间的接缝** ✓✓：

- **题目侧**（``core.learning.exercise``）：这道题是什么 ✓；
- **提交侧**（``core.learning.submission``）：学习者交了什么 ✓；
- **存储侧**（``core.storage``）：怎么存 ✓。

**答案与题目的匹配在这里做** ✓✓——提交自己不知道自己是哪种题型的答案 ✓✓，所以
这条校验需要装载题目之后才做得到 ✓✓（它是领域规则 ``check_answer_matches_exercise``
✓✓，但**触发**它的位置在应用层 ✓✓）。

**重复提交怎么处理** ✓✓（这是本模块最容易做错的地方 ✓✓）：

- **同答案 + 同过程 → 幂等** ✓✓：返回已有记录，不新建 ✓✓。**没有新信息就没有新
  记录** ✓✓（ADR-0028 的同一条理由 ✓✓）；双击「提交」不会变成两次作答 ✓✓；
- **答案或过程不同 → 新的一次尝试** ✓✓（序号 +1 ✓✓），旧的留着 ✓✓——**重做的
  过程是证据** ✓✓（DeepTutor 批评的「推理轨迹」 ✓✓）；
- **并发提交同一次尝试 → 重读后重算** ✓✓（有界重试 ✓✓）——撞标识就是撞标识 ✓✓，
  **冲突不是错误，是事实** ✓✓。

**「当前答案」取最新的一次** ✓✓——不是取「最后交的那次」✓✓，而是取**序号最大**
的那次 ✓✓（序号由服务分配 ✓✓，因此是确定的 ✓✓；时钟会回拨 ✓✓）。
"""

from __future__ import annotations

from dataclasses import dataclass

from agent_learning_coach.core.learning.domain import LearnerId
from agent_learning_coach.core.learning.submission import (
    Submission,
    SubmittedAnswer,
    check_answer_matches_exercise,
    derive_submission_id,
)
from agent_learning_coach.core.storage import (
    ExerciseRepository,
    Stored,
    SubmissionRepository,
)
from agent_learning_coach.core.storage.errors import ConflictError

_MAX_SAVE_ATTEMPTS = 3
"""落库时的最大重试次数 ✓✓。

**只重试「撞标识」这一种失败** ✓✓——那是并发 ✓✓，重读重算就能解决 ✓✓；别的失败
（答案不合法 ✓✓、题目不存在 ✓✓）重试多少次都一样 ✓✓。
"""


class ExerciseNotFoundError(Exception):
    """题目不存在 ✓✓。

    **提交是针对一道具体的题子的** ✓✓——题目没了，提交就没有意义 ✓✓（不会退化成
    「记一条没有题的作答」 ✓✓）。
    """


def _is_same_attempt(
    latest_answer: SubmittedAnswer,
    latest_process: tuple[str, ...],
    answer: SubmittedAnswer,
    process: tuple[str, ...],
) -> bool:
    """两次作答**是不是同一次** ✓✓。

    **规则只写在这里** ✓✓——主路径与并发重试路径必须用同一条判据 ✓✓，否则
    「同答案同过程是幂等的」这条承诺在重试路径上就破了 ✓✗（**重试路径漏看过程**，
    会把「答案一样但过程不同」的作答当成重复提交吞掉 ✓✗——**重做的过程是证据**
    ✓✓）。

    Args:
        latest_answer: 已有的最新答案。
        latest_process: 已有的最新作答过程。
        answer: 新答案。
        process: 新作答过程。

    Returns:
        同一次作答时为 ``True`` ✓✓。
    """
    return latest_answer == answer and latest_process == process


@dataclass
class SubmissionService:
    """提交的用例服务 ✓✓。"""

    repository: SubmissionRepository
    """提交仓储 ✓✓。"""

    exercises: ExerciseRepository
    """题目仓储 ✓✓——**要装载题目才能校验答案** ✓✓。"""

    async def submit(
        self,
        *,
        learner_id: LearnerId,
        exercise_id: str,
        answer: SubmittedAnswer,
        process: tuple[str, ...] = (),
        at: float = 0.0,
    ) -> Submission:
        """提交一次作答 ✓✓。

        **同答案同过程是幂等的** ✓✓：返回已有记录，不新建 ✓✓。

        Args:
            learner_id: 学习者标识。
            exercise_id: 题目标识。
            answer: 答案。
            process: 作答过程 ✓✓（可选 ✓✓）。
            at: 提交时刻（epoch 秒） ✓✓。

        Returns:
            提交 ✓✓。

        Raises:
            ExerciseNotFoundError: 题目不存在 ✓✓。
            DomainError: 答案与题型不符，或选了题目里没有的选项 ✓✓。
        """
        exercise = await self.exercises.load(exercise_id)
        if exercise is None:
            raise ExerciseNotFoundError(f"题目不存在：{exercise_id}")
        check_answer_matches_exercise(answer, exercise.value)

        existing = await self.attempts(learner_id, exercise_id)
        latest = existing[-1] if existing else None
        if latest is not None and _is_same_attempt(latest.answer, latest.process, answer, process):
            return latest

        attempt = (latest.attempt + 1) if latest is not None else 1
        submission = Submission(
            id=derive_submission_id(learner_id, exercise_id, attempt),
            learner_id=learner_id,
            exercise_id=exercise_id,
            attempt=attempt,
            answer=answer,
            status="submitted",
            submitted_at=at,
            process=process,
        )
        return await self._save_with_retry(submission)

    async def latest(
        self,
        learner_id: LearnerId,
        exercise_id: str,
    ) -> Submission | None:
        """当前答案 ✓✓——**最新的一次尝试** ✓✓。

        Args:
            learner_id: 学习者标识。
            exercise_id: 题目标识。

        Returns:
            最新的一次提交；没有交过时为 ``None`` ✓✓。
        """
        existing = await self.attempts(learner_id, exercise_id)
        return existing[-1] if existing else None

    async def attempts(
        self,
        learner_id: LearnerId,
        exercise_id: str,
    ) -> tuple[Submission, ...]:
        """某个学习者对某道题的**全部尝试** ✓✓，按尝试序号升序 ✓✓。

        Args:
            learner_id: 学习者标识。
            exercise_id: 题目标识。

        Returns:
            提交元组 ✓✓。
        """
        records = await self.repository.list_for_learner_exercise(learner_id, exercise_id)
        return tuple(
            sorted((record.value for record in records), key=lambda item: item.attempt),
        )

    async def done_exercise_ids(self, learner_id: LearnerId) -> frozenset[str]:
        """这个学习者**做过的题目** ✓✓。

        **这是 ADR-0041 §3 的过滤依据** ✓✓——复用存量题时不能给他已经做过的题
        ✓✓（同一道题重复出现在同一个人面前，测的是记忆不是理解 ✓✓✓）。

        Args:
            learner_id: 学习者标识。

        Returns:
            题目标识集合 ✓✓。
        """
        records = await self.repository.list_for_learner(learner_id)
        return frozenset(record.value.exercise_id for record in records)

    async def _save_with_retry(self, submission: Submission) -> Submission:
        """落库，撞标识就重读重算 ✓✓。

        **只重试冲突** ✓✓——别的失败重试也没用 ✓✓。

        Args:
            submission: 待写入的提交。

        Returns:
            写入后的提交 ✓✓。

        Raises:
            ConflictError: 连续撞标识仍写不进去 ✓✓。
        """
        for _ in range(_MAX_SAVE_ATTEMPTS):
            try:
                stored = await self.repository.save(Stored(value=submission, revision=0))
            except ConflictError:
                existing = await self.attempts(submission.learner_id, submission.exercise_id)
                latest = existing[-1] if existing else None
                if latest is not None and _is_same_attempt(
                    latest.answer,
                    latest.process,
                    submission.answer,
                    submission.process,
                ):
                    return latest
                attempt = (latest.attempt + 1) if latest is not None else 1
                submission = Submission(
                    id=derive_submission_id(
                        submission.learner_id,
                        submission.exercise_id,
                        attempt,
                    ),
                    learner_id=submission.learner_id,
                    exercise_id=submission.exercise_id,
                    attempt=attempt,
                    answer=submission.answer,
                    status=submission.status,
                    submitted_at=submission.submitted_at,
                    process=submission.process,
                )
                continue
            return stored.value
        raise ConflictError(f"提交连续 {_MAX_SAVE_ATTEMPTS} 次撞标识：{submission.id}")


__all__ = [
    "ExerciseNotFoundError",
    "SubmissionService",
]
