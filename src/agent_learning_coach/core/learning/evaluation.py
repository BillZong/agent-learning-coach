"""规则评估：按明确的标准判，不靠模型的感觉。

**规则评分与模型评分的区别** ✓✓（Day 40 要研究的就是这个 ✓✓）：

| | 规则评分 ✓✓ | 模型评分 ✓✓（Day 41 ✓✓） |
| - | ----------------- | -------------------- |
| **同一份作答** | **每次同一个结果** ✓✓✓ | 可能不同 ✓✗ |
| **依据** | rubric 里的**标记规则** ✓✓ | 模型对标准的**理解** ✓✓ |
| **能解释吗** | 能：「缺了『捕获环境』这个要点」 ✓✓ | 不一定能 ✓✗ |
| **适合什么** | **有明确要点的作答** ✓✓ | **开放、没有唯一答案的作答** ✓✓ |

**为什么先做规则** ✓✓：**可复现**是评估的第一条底线 ✓✓——同一份作答评两次得出不
同分数，任何「掌握度」结论都站不住 ✓✓。

**「判不了」是一等状态** ✓✓（ADR-0023 ✓✓）：开放题没有参考答案、又没有 rubric
时，结果是 `undecided` ✓✓，**不是**「算错」 ✓✓。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal, cast

from agent_learning_coach.core.learning.diagnosis import Grading
from agent_learning_coach.core.learning.domain import CourseId, DomainError, LearnerId
from agent_learning_coach.core.learning.exercise import Exercise
from agent_learning_coach.core.learning.rubric import PerformanceLevel, Rubric
from agent_learning_coach.core.learning.submission import Submission
from agent_learning_coach.core.text import normalize_for_match

ErrorKind = Literal["missing", "incorrect", "incomplete"]
"""错误的三种形态 ✓✓。

- ``missing`` ✓✓：**该有的没有** ✓✓（漏选 ✓✓；缺了要求的要点 ✓✓）；
- ``incorrect`` ✓✓：**有了不该有的** ✓✓（选了错项 ✓✓；出现了禁用的标记 ✓✓）；
- ``incomplete`` ✓✓：**部分达到** ✓✓（达到了但没到最好一档 ✓✓）。
"""

CriterionVerdict = Literal["met", "partially_met", "not_met"]
"""单个维度的判定 ✓✓。

**为什么不用「对 / 错」** ✓✓：rubric 是**分档**的 ✓✓，中间档就是中间档 ✓✓——
折算成对错会丢掉 rubric 提供的诊断信息 ✓✓。
"""


@dataclass(frozen=True)
class ErrorFinding:
    """一条错误发现 ✓✓。"""

    kind: ErrorKind
    """错误形态 ✓✓。"""

    detail: str
    """说清是什么问题 ✓✓——**能照着改** ✓✓。"""

    missing: tuple[str, ...] = ()
    """缺了什么 ✓✓（``missing`` 形态用 ✓✓）。"""

    forbidden: tuple[str, ...] = ()
    """出现了什么不该出现的 ✓✓（``incorrect`` 形态用 ✓✓）。"""

    def to_dict(self) -> dict[str, object]:
        """序列化成字典。

        Returns:
            字典 ✓。
        """
        return {
            "kind": self.kind,
            "detail": self.detail,
            "missing": list(self.missing),
            "forbidden": list(self.forbidden),
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> ErrorFinding:
        """从字典还原 ✓✓。

        Args:
            payload: 字典。

        Returns:
            错误发现 ✓。

        Raises:
            DomainError: 负载缺字段或内容非法 ✓。
        """
        try:
            return cls(
                kind=cast("ErrorKind", str(payload["kind"])),
                detail=str(payload["detail"]),
                missing=tuple(str(item) for item in payload.get("missing", [])),
                forbidden=tuple(str(item) for item in payload.get("forbidden", [])),
            )
        except KeyError as error:
            raise DomainError(f"错误负载缺少字段：{error}") from error


@dataclass(frozen=True)
class CriterionEvaluation:
    """一个维度的评分结果 ✓✓。"""

    criterion_id: str
    """维度标识 ✓✓。"""

    level_id: str
    """落在了哪一档 ✓✓。"""

    score: float
    """这一档的分数 ✓✓（[0, 1] ✓✓）。"""

    weight: float
    """维度权重 ✓✓——**权重在这里，不在总分里** ✓✓（总分是算出来的 ✓✓）。"""

    verdict: CriterionVerdict
    """判定 ✓✓。"""

    error: ErrorFinding | None = None
    """错误发现 ✓✓——**没有就说明这一维度没问题** ✓✓。"""

    feedback: str = ""
    """给学习者的反馈 ✓✓——**用 rubric 自己的话** ✓✓。"""

    evidence: tuple[str, ...] = ()
    """依据 ✓✓——**逐字来自作答的片段** ✓✓。

    **规则评分没有依据** ✓✓——它靠的是「缺了哪个标记」 ✓✓；**判官有依据** ✓✓——
    它读懂了作答，因此能指出**是哪一句** ✓✓✓。**有依据才能复核** ✓✓。
    """

    def to_dict(self) -> dict[str, Any]:
        """序列化成字典。

        Returns:
            字典 ✓。
        """
        return {
            "criterion_id": self.criterion_id,
            "level_id": self.level_id,
            "score": self.score,
            "weight": self.weight,
            "verdict": self.verdict,
            "error": None if self.error is None else self.error.to_dict(),
            "feedback": self.feedback,
            "evidence": list(self.evidence),
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> CriterionEvaluation:
        """从字典还原 ✓✓。

        Args:
            payload: 字典。

        Returns:
            维度结果 ✓。

        Raises:
            DomainError: 负载缺字段或内容非法 ✓。
        """
        try:
            raw_error = payload.get("error")
            error = None if raw_error is None else ErrorFinding.from_dict(raw_error)
            return cls(
                criterion_id=str(payload["criterion_id"]),
                level_id=str(payload["level_id"]),
                score=float(payload["score"]),
                weight=float(payload["weight"]),
                verdict=cast("CriterionVerdict", str(payload["verdict"])),
                error=error,
                feedback=str(payload.get("feedback", "")),
                evidence=tuple(str(item) for item in payload.get("evidence", [])),
            )
        except KeyError as error:
            raise DomainError(f"维度结果负载缺少字段：{error}") from error


@dataclass(frozen=True)
class RubricEvaluation:
    """一次评估的结果 ✓✓——**事实** ✓✓。

    **它就是「评估结果」这个概念的唯一载体** ✓✓（ADR-0045 ✓✓）：规则评分与判官
    产出**同一种**结果 ✓✓，只是 ``evaluator`` 不同 ✓✓——这样两者才能被放在一起比
    ✓✓（同一个事实两处就会不一致 ✓✓，ADR-0015 ✓✓）。

    **上下文（学习者 / 课程 / 题目 / 时刻）在这里** ✓✓——**评估结果必须能说清
    「谁、什么时候、对哪道题」** ✓✓，否则它只是一堆分数 ✓✓。
    """

    learner_id: LearnerId
    """学习者 ✓✓。"""

    course_id: CourseId
    """课程 ✓✓。"""

    exercise_id: str
    """题目标识 ✓✓。"""

    at: float
    """时刻（epoch 秒） ✓✓——**取自提交时刻** ✓✓（评估紧跟在提交之后 ✓✓；规则评分
    不带时钟 ✓✓，因此时间必须是**给定的** ✓✓）。"""

    submission_id: str
    """被评估的提交 ✓✓。"""

    rubric_id: str
    """用的哪份评分标准 ✓✓。"""

    total_score: float
    """总分 ✓✓（[0, 1] ✓✓）——**按权重合成** ✓✓。"""

    criteria: tuple[CriterionEvaluation, ...]
    """逐维度的结果 ✓✓——**诊断画像** ✓✓。"""

    feedback: tuple[str, ...] = ()
    """给学习者的反馈 ✓✓（逐维度 ✓✓）。"""

    evaluator: str = "rule"
    """谁评的 ✓✓——``rule``（规则评分 ✓✓）或 ``llm``（判官 ✓✓）。

    **要记下来** ✓✓：两种评估器的结论**可以不一样** ✓✓，而**谁给的**是解释分歧
    的前提 ✓✓（ADR-0044 ✓✓）。
    """

    def to_dict(self) -> dict[str, Any]:
        """序列化成字典。

        Returns:
            字典 ✓。
        """
        return {
            "learner_id": str(self.learner_id),
            "course_id": str(self.course_id),
            "exercise_id": self.exercise_id,
            "at": self.at,
            "submission_id": self.submission_id,
            "rubric_id": self.rubric_id,
            "total_score": self.total_score,
            "criteria": [item.to_dict() for item in self.criteria],
            "feedback": list(self.feedback),
            "evaluator": self.evaluator,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> RubricEvaluation:
        """从字典还原 ✓✓。

        Args:
            payload: 字典。

        Returns:
            评估结果 ✓。

        Raises:
            DomainError: 负载缺字段或内容非法 ✓。
        """
        try:
            return cls(
                learner_id=LearnerId(str(payload["learner_id"])),
                course_id=CourseId(str(payload["course_id"])),
                exercise_id=str(payload["exercise_id"]),
                at=float(payload["at"]),
                submission_id=str(payload["submission_id"]),
                rubric_id=str(payload["rubric_id"]),
                total_score=float(payload["total_score"]),
                criteria=tuple(
                    CriterionEvaluation.from_dict(item) for item in payload.get("criteria", [])
                ),
                feedback=tuple(str(item) for item in payload.get("feedback", [])),
                evaluator=str(payload.get("evaluator", "rule")),
            )
        except KeyError as error:
            raise DomainError(f"评估结果负载缺少字段：{error}") from error


@dataclass(frozen=True)
class Judgement:
    """二元判定 ✓✓——**对 / 错 / 判不了** ✓✓。"""

    verdict: Grading
    """判定 ✓✓（``correct`` / ``incorrect`` / ``undecided`` ✓✓）。"""

    score: float | None
    """分数 ✓✓——**判不了时是 ``None``** ✓✓（不是 0 ✓✓：「不知道」与「确定不会」
    是两件事 ✓✓）。"""

    errors: tuple[ErrorFinding, ...] = ()
    """错误发现 ✓✓。"""

    detail: str = ""
    """判定说明 ✓✓。"""


def _contains(text: str, marker: str) -> bool:
    """文本里有没有这个标记 ✓✓。

    **归一化之后做子串比对** ✓✓——与仓库里既有的文本比对方式一致 ✓✓。

    **已知代价** ✓✓：子串匹配会有**假阳性** ✓✓（标记「函数」也会命中「函数式」
    ✓✓）——**这正是要有 LLM 判官的原因之一** ✓✓，也是规则评分只用在「有明确要点
    的作答」上的原因 ✓✓。

    Args:
        text: 归一化后的文本。
        marker: 标记。

    Returns:
        有则 ``True`` ✓。
    """
    return normalize_for_match(marker) in text


def _match_level(
    levels: tuple[PerformanceLevel, ...],
    text: str,
) -> tuple[PerformanceLevel, tuple[str, ...], tuple[str, ...]]:
    """给一个维度定档 ✓✓。

    **规则** ✓✓：从高档往低档找，**要求标记全在、禁用标记全不在** ✓✓ 的第一档
    ✓✓；一档都没匹配上就落**最低档**（0 分 ✓✓）。

    Args:
        levels: 档位（从低到高 ✓✓）。
        text: 归一化后的作答文本 ✓✓。

    Returns:
        (命中的档位, 缺失的标记, 出现的禁用标记) ✓✓。
    """
    fallback_missing: tuple[str, ...] = ()
    for level in reversed(levels):
        missing = tuple(marker for marker in level.required if not _contains(text, marker))
        forbidden = tuple(marker for marker in level.forbidden if _contains(text, marker))
        if not missing and not forbidden:
            return level, (), ()
        if missing and not forbidden and not fallback_missing:
            fallback_missing = missing
    lowest = levels[0]
    missing = tuple(marker for marker in lowest.required if not _contains(text, marker))
    forbidden = tuple(marker for marker in lowest.forbidden if _contains(text, marker))
    if forbidden:
        return lowest, (), forbidden
    return lowest, missing or fallback_missing, ()


def evaluate_rubric(rubric: Rubric, submission: Submission) -> RubricEvaluation:
    """按 rubric 给一份作答打分 ✓✓。

    **完全确定性** ✓✓——同样的 rubric 与同样的作答，**每次同一个结果** ✓✓✓。

    Args:
        rubric: 评分标准。
        submission: 提交。

    Returns:
        打分结果 ✓✓。

    Raises:
        DomainError: 提交不是文本答案（选择题不走 rubric ✓✓）✓。
    """
    if submission.answer.kind != "text":
        raise DomainError("选择题不按 rubric 打分——它要么对要么错")
    text = normalize_for_match(submission.answer.text)

    evaluations: list[CriterionEvaluation] = []
    for criterion in rubric.criteria:
        level, missing, forbidden = _match_level(criterion.levels, text)
        reached_index = criterion.levels.index(level)
        is_top = reached_index == len(criterion.levels) - 1

        error: ErrorFinding | None = None
        if forbidden:
            error = ErrorFinding(
                kind="incorrect",
                detail=f"出现了不该出现的内容：{'、'.join(forbidden)}",
                forbidden=forbidden,
            )
        elif level.score == 0.0 and missing:
            error = ErrorFinding(
                kind="missing",
                detail=f"没有出现这些要点：{'、'.join(missing)}",
                missing=missing,
            )
        elif not is_top:
            next_level = criterion.levels[reached_index + 1]
            gap = tuple(marker for marker in next_level.required if not _contains(text, marker))
            error = ErrorFinding(
                kind="incomplete",
                detail=f"要再上一档（{next_level.id}）还缺：{'、'.join(gap)}",
                missing=gap,
            )

        if level.score >= 1.0:
            verdict: CriterionVerdict = "met"
        elif level.score > 0.0:
            verdict = "partially_met"
        else:
            verdict = "not_met"

        feedback = f"「{criterion.name}」：{level.descriptor}"
        if not is_top:
            next_level = criterion.levels[reached_index + 1]
            feedback = f"{feedback}；要到「{next_level.id}」：{next_level.descriptor}"

        evaluations.append(
            CriterionEvaluation(
                criterion_id=criterion.id,
                level_id=level.id,
                score=level.score,
                weight=criterion.weight,
                verdict=verdict,
                error=error,
                feedback=feedback,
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
    )


def judge_answer(exercise: Exercise, submission: Submission) -> Judgement:
    """不靠 rubric 的**确定性判定** ✓✓。

    **选择题** ✓✓：逐个选项比对 ✓✓——**漏选与多选分开报** ✓✓；
    **文本题** ✓✓：与参考答案**归一化后精确比对** ✓✓（不是模糊匹配 ✓✓——模糊匹配
    是 Day 41 之后的事 ✓✓）；
    **判不了** ✓✓：开放题没有参考答案时结果是 ``undecided`` ✓✓，**不是「算错」**
    ✓✓（ADR-0023 ✓✓）。

    Args:
        exercise: 题目。
        submission: 提交。

    Returns:
        判定 ✓✓。
    """
    if exercise.type == "choice":
        selected = set(submission.answer.choices)
        correct = set(exercise.correct_choices)
        missing = tuple(sorted(correct - selected))
        extra = tuple(sorted(selected - correct))
        if not missing and not extra:
            return Judgement(verdict="correct", score=1.0, detail="选对了。")
        errors: list[ErrorFinding] = []
        if missing:
            errors.append(
                ErrorFinding(
                    kind="missing",
                    detail=f"漏选了：{'、'.join(missing)}",
                    missing=missing,
                ),
            )
        if extra:
            errors.append(
                ErrorFinding(
                    kind="incorrect",
                    detail=f"多选了：{'、'.join(extra)}",
                    forbidden=extra,
                ),
            )
        return Judgement(
            verdict="incorrect",
            score=0.0,
            errors=tuple(errors),
            detail="选择与正确答案不一致。",
        )

    if exercise.expected_answer:
        if normalize_for_match(submission.answer.text) == normalize_for_match(
            exercise.expected_answer,
        ):
            return Judgement(verdict="correct", score=1.0, detail="与参考答案一致。")
        return Judgement(
            verdict="incorrect",
            score=0.0,
            errors=(ErrorFinding(kind="incorrect", detail="与参考答案不一致。"),),
            detail="与参考答案不一致。",
        )

    return Judgement(
        verdict="undecided",
        score=None,
        detail="没有参考答案，也没有评分标准——判不了。",
    )


@dataclass(frozen=True)
class CriterionDivergence:
    """一个维度上的分歧 ✓✓。"""

    criterion_id: str
    """维度标识 ✓✓。"""

    rule_level_id: str
    """规则评分给的档位 ✓✓。"""

    judge_level_id: str
    """判官给的档位 ✓✓。"""

    rule_score: float
    """规则评分给的分数 ✓✓。"""

    judge_score: float
    """判官给的分数 ✓✓。"""


@dataclass(frozen=True)
class EvaluationDivergence:
    """两次评估的分歧 ✓✓。

    **分歧不是 bug** ✓✓——**两种评估器看的是不同的东西** ✓✓：规则看**标记** ✓✓，
    判官看**语义** ✓✓。分歧的大小与方向本身**就是信息** ✓✓：它告诉我们规则评分
    在哪些地方偏了 ✓✓✓。
    """

    submission_id: str
    """被评估的提交 ✓✓。"""

    rubric_id: str
    """用的哪份标准 ✓✓。"""

    rule_total: float
    """规则评分的总分 ✓✓。"""

    judge_total: float
    """判官的总分 ✓✓。"""

    criteria: tuple[CriterionDivergence, ...] = ()
    """逐维度的分歧 ✓✓。"""

    @property
    def agrees(self) -> bool:
        """两次评估是否**逐维度一致** ✓✓。

        Returns:
            一致时为 ``True`` ✓✓。
        """
        return not self.criteria


def compare_evaluations(
    rule_evaluation: RubricEvaluation,
    judge_evaluation: RubricEvaluation,
) -> EvaluationDivergence:
    """比较两次评估 ✓✓。

    **比较的是档位，不是分数** ✓✓——**分数是档位算出来的** ✓✓（同一个 rubric 下
    两者同源 ✓✓）；比较档位才知道「判官是不是判得更宽 / 更严」 ✓✓。

    Args:
        rule_evaluation: 规则评分的結果 ✓✓。
        judge_evaluation: 判官的結果 ✓✓。

    Returns:
        分歧 ✓✓。
    """
    judge_levels = {item.criterion_id: item for item in judge_evaluation.criteria}
    divergences: list[CriterionDivergence] = []
    for item in rule_evaluation.criteria:
        other = judge_levels.get(item.criterion_id)
        if other is None or other.level_id == item.level_id:
            continue
        divergences.append(
            CriterionDivergence(
                criterion_id=item.criterion_id,
                rule_level_id=item.level_id,
                judge_level_id=other.level_id,
                rule_score=item.score,
                judge_score=other.score,
            ),
        )
    return EvaluationDivergence(
        submission_id=rule_evaluation.submission_id,
        rubric_id=rule_evaluation.rubric_id,
        rule_total=rule_evaluation.total_score,
        judge_total=judge_evaluation.total_score,
        criteria=tuple(divergences),
    )


__all__ = [
    "CriterionDivergence",
    "CriterionEvaluation",
    "CriterionVerdict",
    "ErrorFinding",
    "ErrorKind",
    "EvaluationDivergence",
    "Judgement",
    "RubricEvaluation",
    "evaluate_rubric",
    "judge_answer",
]
