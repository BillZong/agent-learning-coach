"""LLM 判官：按 rubric 给开放作答打分，并给出**可核对的依据**。

**它补的是规则评分补不了的洞** ✓✓：规则评分只认标记 ✓✓（Day 40 ✓✓），遇到
「说得对但没用那些词」的作答就判不准 ✓✓；判官能读懂 ✓✓——代价是**不可复现**
✓✓。

**判官不可信，所以给它上枷锁** ✓✓：

| 枷锁 | 挡什么 |
| ---- | ------ |
| **档位只能从标准里选** ✓✓ | 模型自己发明分数 ✓✓（分数只有一个来源 ✓✓——rubric ✓✓） |
| **依据必须逐字来自作答** ✓✓ | 编造依据 ✓✓（**说「他没写作用域」，得指出哪句没有** ✓✓） |
| **拿不出依据就不能给分** ✓✓ | 无依据的高分 ✓✓（有分就要有据 ✓✓） |
| **不给自由文本分数** ✓✓ | 打分漂移 ✓✓（分数来自 rubric ✓✓） |
| **不做两两比较** ✓✓ | **位置偏差** ✓✓（逐条打分没有「第一个/第二个」可偏 ✓✓） |
| **判官不是答题者** ✓✓ | **自我偏好** ✓✓ |

**「依据」是这一层的核心产物** ✓✓——它让「为什么给这一档」**可核对** ✓✓：
学习者能看见，老师能复核 ✓✓，评估本身也能被抽查 ✓✓✓。
"""

from __future__ import annotations

from pydantic import BaseModel, Field

from agent_learning_coach.core.learning.domain import DomainError
from agent_learning_coach.core.learning.evaluation import (
    CriterionEvaluation,
    CriterionVerdict,
    RubricEvaluation,
)
from agent_learning_coach.core.learning.rubric import Rubric
from agent_learning_coach.core.learning.submission import Submission
from agent_learning_coach.core.llm.errors import LLMError, LLMParseError
from agent_learning_coach.core.llm.models import LLMRequest
from agent_learning_coach.core.llm.protocol import LLMClient
from agent_learning_coach.core.llm.types import Message
from agent_learning_coach.core.text import normalize_for_match

_INSTRUCTION = """你是评分助手。按给定的评分标准，给学习者的这一份作答打分。

规则：

1. 每个维度都要给一个结论；**档位只能从该维度列出的档位里选**，不许自己发明。
2. **依据必须逐字来自作答**（引用原话片段）；拿不出依据的维度只能给最低档。
3. 只按标准判断这一份作答，不评价学习者，也不补充作答里没有的内容。
4. 不给标准之外的分数，也不要输出总分——总分由系统按权重算。
"""

_EVIDENCE_HINT = "「依据」要引用作答里的原话，不要改写。"
"""依据的额外提示 ✓✓。"""


class JudgeCriterionOutput(BaseModel):
    """一个维度的判官结论 ✓✓。"""

    criterion_id: str = Field(min_length=1)
    """维度标识 ✓✓。"""

    level_id: str = Field(min_length=1)
    """档位标识 ✓✓——**只能从标准里选** ✓✓。"""

    evidence: list[str] = Field(default_factory=list)
    """依据 ✓✓——**逐字来自作答** ✓✓。"""

    rationale: str = ""
    """为什么给这一档 ✓✓（给人看的 ✓✓）。"""


class JudgeSchema(BaseModel):
    """判官的结构化输出 ✓✓。"""

    criteria: list[JudgeCriterionOutput] = Field(default_factory=list)
    """逐维度的结论 ✓✓。"""


class JudgeError(Exception):
    """判官评估失败 ✓✓。

    **摘要给调用方，细节留着查** ✓✓（ADR-0022 ✓✓）。
    """

    def __init__(self, message: str, *, attempts: int = 0, detail: str = "") -> None:
        """初始化。

        Args:
            message: 摘要。
            attempts: 尝试次数。
            detail: 细节。
        """
        super().__init__(message)
        self.attempts = attempts
        self.detail = detail


class LLMRubricJudge:
    """按 rubric 打分的 LLM 判官 ✓✓。"""

    def __init__(
        self,
        client: LLMClient,
        model: str | None = None,
        max_attempts: int = 2,
    ) -> None:
        """初始化。

        Args:
            client: 模型客户端 ✓✓。
            model: 模型名 ✓✓。
            max_attempts: 最大尝试次数 ✓✓。

        Raises:
            ValueError: 尝试次数小于 1 ✓。
        """
        if max_attempts < 1:
            raise ValueError("max_attempts 至少为 1")
        self.client = client
        self.model = model
        self.max_attempts = max_attempts

    async def judge(self, rubric: Rubric, submission: Submission) -> RubricEvaluation:
        """给一份作答按 rubric 打分 ✓✓。

        **与规则评分产出同一种结果** ✓✓——这样两者才能被放在一起比 ✓✓。

        Args:
            rubric: 评分标准。
            submission: 提交。

        Returns:
            评估结果 ✓✓。

        Raises:
            JudgeError: 重试耗尽仍没拿到合格的评估 ✓✓。
        """
        if submission.answer.kind != "text":
            raise JudgeError("选择题不走判官——它要么对要么错")
        feedback = ""
        last_error = ""
        last_detail = ""
        for _ in range(self.max_attempts):
            llm_request = self._build_request(rubric, submission, feedback)
            try:
                result = await self.client.generate_structured(llm_request, JudgeSchema)
            except LLMParseError as exc:
                last_error = f"输出不符合要求的结构：{exc.summary}"
                last_detail = exc.detail
                feedback = f"上一次输出不合格：{last_error}。请按要求重新输出。"
                continue
            except LLMError as exc:
                raise JudgeError(
                    f"调用模型失败：{exc}",
                    attempts=self.max_attempts,
                    detail=str(exc),
                ) from exc
            try:
                return self._to_evaluation(rubric, submission, result)
            except DomainError as exc:
                last_error = str(exc)
                last_detail = str(exc)
                feedback = f"上一次输出不合格：{last_error}。请按要求重新输出。"

        raise JudgeError(
            last_error or "模型未能给出合格的评估",
            attempts=self.max_attempts,
            detail=last_detail,
        )

    def _build_request(
        self,
        rubric: Rubric,
        submission: Submission,
        feedback: str,
    ) -> LLMRequest:
        """构造模型请求 ✓✓。

        Args:
            rubric: 评分标准。
            submission: 提交。
            feedback: 上一次失败的原因；首次为空 ✓✓。

        Returns:
            模型请求 ✓✓。
        """
        instructions = [_INSTRUCTION, _EVIDENCE_HINT]
        if feedback:
            instructions.append(feedback)
        return LLMRequest(
            model=self.model,
            instructions=instructions,
            contents=[Message(role="user", content=_render(rubric, submission))],
        )

    def _to_evaluation(
        self,
        rubric: Rubric,
        submission: Submission,
        result: JudgeSchema,
    ) -> RubricEvaluation:
        """把判官输出转成评估结果 ✓✓——**这里就是那道门** ✓✓。

        Args:
            rubric: 评分标准。
            submission: 提交。
            result: 判官输出。

        Returns:
            评估结果 ✓✓。

        Raises:
            DomainError: 输出不合格 ✓✓。
        """
        judged: dict[str, JudgeCriterionOutput] = {}
        for item in result.criteria:
            if item.criterion_id in judged:
                raise DomainError(f"维度「{item.criterion_id}」给了多个结论")
            judged[item.criterion_id] = item
        expected = {criterion.id for criterion in rubric.criteria}
        if set(judged) != expected:
            missing = "、".join(sorted(expected - set(judged)))
            unknown = "、".join(sorted(set(judged) - expected))
            raise DomainError(f"维度没有全部评分（缺：{missing}；多：{unknown}）")

        answer = normalize_for_match(submission.answer.text)
        evaluations: list[CriterionEvaluation] = []
        for criterion in rubric.criteria:
            output = judged[criterion.id]
            level = next(
                (item for item in criterion.levels if item.id == output.level_id),
                None,
            )
            if level is None:
                available = "、".join(item.id for item in criterion.levels)
                raise DomainError(
                    f"维度「{criterion.id}」的档位「{output.level_id}」不在标准里"
                    f"（可选：{available}）",
                )
            for quote in output.evidence:
                if not quote.strip():
                    raise DomainError(f"维度「{criterion.id}」给了一条空依据")
                if normalize_for_match(quote) not in answer:
                    raise DomainError(
                        f"维度「{criterion.id}」的依据不是作答里的原话：{quote!r}",
                    )
            if level.score > 0.0 and not output.evidence:
                raise DomainError(f"维度「{criterion.id}」给了分却拿不出依据")

            verdict: CriterionVerdict
            if level.score >= 1.0:
                verdict = "met"
            elif level.score > 0.0:
                verdict = "partially_met"
            else:
                verdict = "not_met"

            feedback = f"「{criterion.name}」：{level.descriptor}"
            evaluations.append(
                CriterionEvaluation(
                    criterion_id=criterion.id,
                    level_id=level.id,
                    score=level.score,
                    weight=criterion.weight,
                    verdict=verdict,
                    error=None,
                    feedback=feedback,
                    evidence=tuple(output.evidence),
                ),
            )

        total = sum(item.weight * item.score for item in evaluations)
        return RubricEvaluation(
            learner_id=submission.learner_id,
            course_id=rubric.course_id,
            exercise_id=submission.exercise_id,
            at=submission.submitted_at,
            submission_id=submission.id,
            rubric_id=rubric.id,
            total_score=total,
            criteria=tuple(evaluations),
            feedback=tuple(item.feedback for item in evaluations),
            evaluator="llm",
        )


def _render(rubric: Rubric, submission: Submission) -> str:
    """渲染评分标准与作答 ✓✓。

    **标准要完整给出来** ✓✓——档位、描述、权重全给 ✓✓，判官才不用猜 ✓✓。

    Args:
        rubric: 评分标准。
        submission: 提交。

    Returns:
        渲染文本 ✓✓。
    """
    lines = ["【评分标准】"]
    for criterion in rubric.criteria:
        lines.append(f"维度 {criterion.id}「{criterion.name}」（权重 {criterion.weight}）")
        lines.append(f"  看什么：{criterion.description}")
        lines.extend(
            f"  - {level.id}（{level.score} 分）：{level.descriptor}" for level in criterion.levels
        )
    lines.append("")
    lines.append("【学习者的作答】")
    lines.append(submission.answer.text)
    return "\n".join(lines)


__all__ = [
    "JudgeCriterionOutput",
    "JudgeError",
    "JudgeSchema",
    "LLMRubricJudge",
]
