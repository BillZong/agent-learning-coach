"""练习的用例服务——生成、落库、按知识点取。

**应用层只做编排** ✓✓：生成怎么生成由 ``PracticeExerciseGenerator`` 管 ✓，
落库由仓储管 ✓，判定与评估不在这儿 ✓✓（那是 Day 39–43 ✓）。

**重复生成是覆盖，不是追加** ✓✓：题目标识由内容推导 ✓✓，因此同样的内容永远是
同一道题 ✓——生成一次之后重跑，得到的是同一条记录 ✓✓（Day 37 的 id 规则在这里
兑现 ✓✓）。

**Day 60 补了一段** ✓✓：**「提交 → 评估 → 证据 → 进度」这条链一直只存在于端到
端测试里** ✗✗——**测试里手写的三步，生产代码里没有** ✗✗。**``PracticeWorkflow``
把它放进应用层** ✓✓——**用例要有一个能被界面直接调的入口** ✓✓ ✓✓。
"""

from __future__ import annotations

from dataclasses import dataclass

from agent_learning_coach.core.application.assessment import AssessmentService
from agent_learning_coach.core.application.submission import (
    ExerciseNotFoundError,
    SubmissionService,
)
from agent_learning_coach.core.learning.domain import (
    KnowledgePointId,
    KnowledgeStructure,
    LearnerId,
)
from agent_learning_coach.core.learning.evaluation import (
    Judgement,
    RubricEvaluation,
    evaluate_rubric,
    judge_answer,
)
from agent_learning_coach.core.learning.evidence import AssessmentEvidence
from agent_learning_coach.core.learning.exercise import Exercise
from agent_learning_coach.core.learning.exercise_generation import (
    ExercisePointBrief,
    PracticeExerciseGenerator,
    PracticeExerciseRequest,
)
from agent_learning_coach.core.learning.rubric import Rubric
from agent_learning_coach.core.learning.submission import Submission, SubmittedAnswer
from agent_learning_coach.core.storage.errors import ConflictError
from agent_learning_coach.core.storage.protocols import (
    ExerciseRepository,
    RubricRepository,
    Stored,
)


@dataclass(frozen=True)
class GeneratedPractice:
    """一次生成的结果 ✓。

    **「是新建的还是已有的」要说清楚** ✓✓——调用方要知道自己拿到的是哪一条
    ✓✓。
    """

    exercise: Exercise
    """生成的练习 ✓。"""

    created: bool
    """True 表示这次新建了记录；False 表示同内容的练习此前已经在库里 ✓✓。"""


@dataclass
class PracticeService:
    """练习的用例服务 ✓。"""

    generator: PracticeExerciseGenerator
    """生成器 ✓。"""

    repository: ExerciseRepository
    """练习仓储 ✓。"""

    async def generate(self, request: PracticeExerciseRequest) -> GeneratedPractice:
        """生成一道练习并落库 ✓。

        **同内容不重复入库** ✓✓：标识由内容推导 ✓✓，重复生成命中已有记录就
        直接返回 ✓✓（重复生成是覆盖，不是追加 ✓✓）。

        Args:
            request: 出题请求。

        Returns:
            生成结果 ✓。
        """
        exercise = await self.generator.generate(request)
        try:
            await self.repository.save(Stored(value=exercise, revision=0))
        except ConflictError:
            existing = await self.repository.load(exercise.id)
            if existing is None:
                raise
            return GeneratedPractice(exercise=existing.value, created=False)
        return GeneratedPractice(exercise=exercise, created=True)

    async def list_for_point(
        self,
        point_id: KnowledgePointId,
    ) -> tuple[Stored[Exercise], ...]:
        """列出考某个知识点的练习 ✓。

        Args:
            point_id: 知识点标识。

        Returns:
            记录元组 ✓。
        """
        return await self.repository.list_for_point(point_id)


def briefs_for(
    structure: KnowledgeStructure,
    point_ids: tuple[KnowledgePointId, ...],
) -> tuple[ExercisePointBrief, ...]:
    """从知识结构取出出题简述 ✓。

    **权重默认均分** ✓✓——题目同等程度地考这几个点 ✓✓；调用方要别的分法可以
    自己构造简述 ✓✓。

    Args:
        structure: 知识结构。
        point_ids: 要考的知识点。

    Returns:
        出题简述 ✓。

    Raises:
        KeyError: 知识点不在课程里 ✓。
    """
    if not point_ids:
        return ()
    weight = 1.0 / len(point_ids)
    briefs: list[ExercisePointBrief] = []
    for point_id in point_ids:
        point = structure.point(point_id)
        briefs.append(
            ExercisePointBrief(
                point_id=point_id,
                title=point.title,
                summary=point.summary,
                weight=weight,
            ),
        )
    return tuple(briefs)


@dataclass(frozen=True)
class PracticeOutcome:
    """**一次练习的完整结果** ✓✓。

    **它把「作答」与「对这份作答的判断」放在一起交付** ✓✓——
    **界面要展示的就是这两样** ✓✓（**提交** ✓✓、**反馈** ✓✓）✓✓。
    """

    submission: Submission
    """提交 ✓✓。"""

    feedback: str
    """**给学习者的反馈** ✓✓——**一句话说清这次怎么样** ✓✓ ✓✓。"""

    evaluation: RubricEvaluation | None = None
    """**逐维度评估** ✓✓——**没有评分标准时为空** ✓✓ ✓✓。"""

    judgement: Judgement | None = None
    """**二元判定** ✓✓——**选择题走这条** ✓✓ ✓✓。"""

    evidences: tuple[AssessmentEvidence, ...] = ()
    """**产生的证据** ✓✓——**掌握度由它现算** ✓✓（ADR-0026 ✓✓）✓✓。"""

    @property
    def score(self) -> float | None:
        """**这次得分** ✓✓——**判不了就是没有分数** ✓✓（不是 0 ✓✓）✓✓。"""
        if self.evaluation is not None:
            return self.evaluation.total_score
        if self.judgement is not None:
            return self.judgement.score
        return None


@dataclass
class PracticeWorkflow:
    """**「提交 → 评估 → 证据 → 进度」这一整段** ✓✓。

    **它只做编排** ✓✓——**判定与评分怎么算是领域层的纯函数** ✓✓，
    **证据怎么落、进度怎么回写是 ``AssessmentService`` 的事** ✓✓ ✓✓。

    **两条评估路径** ✓✓——**按题目类型选** ✓✓：

    - **选择题** ✓✓——**要么对要么错** ✓✓，**走 ``judge_answer``** ✓✓；
    - **文本题** ✓✓——**有评分标准就走 ``evaluate_rubric``** ✓✓
      （**逐维度评分** ✓✓），**没有就退回二元判定** ✓✓ ✓✓。
    """

    submissions: SubmissionService
    """**提交服务** ✓✓。"""

    assessment: AssessmentService
    """**评估服务** ✓✓——**证据与进度回写都归它** ✓✓ ✓✓。"""

    exercises: ExerciseRepository
    """**练习仓储** ✓✓——**判定要用题目** ✓✓ ✓✓。"""

    rubrics: RubricRepository | None = None
    """**评分标准仓储** ✓✓——**没有它就只有二元判定** ✓✓ ✓✓。"""

    async def submit_and_evaluate(
        self,
        *,
        learner_id: LearnerId,
        exercise_id: str,
        answer: SubmittedAnswer,
        process: tuple[str, ...] = (),
        at: float = 0.0,
    ) -> PracticeOutcome:
        """**提交一次作答，并给出反馈** ✓✓。

        **四步** ✓✓：**提交** ✓✓ → **判定或评分** ✓✓ → **记证据** ✓✓ →
        **回写进度** ✓✓（**最后一步在 ``AssessmentService`` 里** ✓✓）✓✓。

        Args:
            learner_id: 学习者标识 ✓✓。
            exercise_id: 题目标识 ✓✓。
            answer: 答案 ✓✓。
            process: 作答过程 ✓✓。
            at: 提交时刻（epoch 秒）✓✓。

        Returns:
            完整结果 ✓✓。

        Raises:
            ExerciseNotFoundError: 题目不存在 ✓✓。
            DomainError: 答案与题型不符 ✓✓。
        """
        submission = await self.submissions.submit(
            learner_id=learner_id,
            exercise_id=exercise_id,
            answer=answer,
            process=process,
            at=at,
        )
        exercise_record = await self.exercises.load(exercise_id)
        if exercise_record is None:
            raise ExerciseNotFoundError(f"题目不存在：{exercise_id}")
        exercise = exercise_record.value

        rubric = await self._rubric_for(exercise_id)
        if rubric is not None and submission.answer.kind == "text":
            evaluation = evaluate_rubric(rubric, submission)
            evidences = await self.assessment.record_evaluation(
                evaluation,
                rubric,
                source="practice",
            )
            return PracticeOutcome(
                submission=submission,
                feedback=_rubric_feedback(evaluation),
                evaluation=evaluation,
                evidences=evidences,
            )

        judgement = judge_answer(exercise, submission)
        evidences = await self.assessment.record_judgement(
            judgement,
            exercise,
            submission,
            source="practice",
        )
        return PracticeOutcome(
            submission=submission,
            feedback=_judgement_feedback(judgement),
            judgement=judgement,
            evidences=evidences,
        )

    async def _rubric_for(self, exercise_id: str) -> Rubric | None:
        """**取这道题的评分标准** ✓✓——**没有就没有** ✓✓ ✓✓。

        Args:
            exercise_id: 题目标识 ✓✓。

        Returns:
            评分标准 ✓✓——**没有就返回 ``None``** ✓✓ ✓✓。
        """
        if self.rubrics is None:
            return None
        records = await self.rubrics.list_for_exercise(exercise_id)
        if not records:
            return None
        return records[0].value


def _judgement_feedback(judgement: Judgement) -> str:
    """**二元判定的反馈** ✓✓。

    **「判不了」不是「错」** ✓✓——**两者的反馈不一样** ✓✓ ✓✓。

    Args:
        judgement: 判定 ✓✓。

    Returns:
        一句话反馈 ✓✓。
    """
    if judgement.verdict == "correct":
        return judgement.detail or "对了。"
    if judgement.verdict == "incorrect":
        return judgement.detail or "不对——再想想。"
    return judgement.detail or "判不了——这道题需要人来定夺。"


def _rubric_feedback(evaluation: RubricEvaluation) -> str:
    """**逐维度评分的反馈** ✓✓。

    **用评分标准自己的话** ✓✓——**不是另编一套说法** ✓✓（ADR-0058 ✓✓）✓✓。

    Args:
        evaluation: 评估结果 ✓✓。

    Returns:
        一句话反馈 ✓✓。
    """
    parts = [
        f"{criterion.feedback}（{criterion.score:.0%}）"
        for criterion in evaluation.criteria
        if criterion.feedback
    ]
    if parts:
        return "；".join(parts)
    return f"总分 {evaluation.total_score:.0%}。"


__all__ = [
    "GeneratedPractice",
    "PracticeOutcome",
    "PracticeService",
    "PracticeWorkflow",
    "briefs_for",
]
