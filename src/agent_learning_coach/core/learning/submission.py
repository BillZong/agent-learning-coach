"""提交：学习者的一次作答。

**它是什么**：学习者对**一道题**的一次作答 ✓✓——答案是什么、什么时候交的、评到哪
一步了 ✓✓。

**它不是什么**：

- **不是评估结果** ✓✓——评估结果有**自己的模型**（Day 40+ ✓✓），提交只负责「交
  了什么」 ✓✓；
- **不是练习任务** ✓✓——任务是「安排哪道题」（ADR-0041 ✓✓），提交是「作答」 ✓✓；
- **不是知识点掌握度** ✓✓——那是证据聚合之后的事（Day 43–44 ✓✓）。

**为什么多次提交都留着** ✓✓：学习者重做一次的过程本身就是证据 ✓✓——「他第一次
想错了，改了才对」比「他最后对了」信息量大得多 ✓✓（DeepTutor 对「只追踪粗粒度
技能清单」的批评正是这个 ✓✓）。因此**每一次尝试是一条独立记录** ✓✓，而「当前
答案」取**最新的一次** ✓✓。

**状态是四条** ✓✓，对应「提交 → 排队 → 评估 → 完成」的异步链路 ✓✓：

| 状态 | 含义 |
| ---- | ---- |
| ``submitted`` ✓ | 已提交，尚未评估 ✓✓ |
| ``evaluating`` ✓ | 评估器正在评估 ✓✓ |
| ``evaluated`` ✓ | 评估完成 ✓✓ |
| ``evaluation_failed`` ✓ | 评估失败，**必须带原因** ✓✓ |

**「提交」与「评估」是分开的两段** ✓✓——这是自动评测流水线的形状 ✓✓：提交立即
返回（学习者期待立刻确认 ✓✓），评估可以同步（选择题 ✓✓）也可以异步（判官 ✓✓）。
因此 ``submitted → evaluated`` 与 ``submitted → evaluating → evaluated`` **都
合法** ✓✓。
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Any, Literal, cast

from agent_learning_coach.core.learning.domain import DomainError, LearnerId, require_text
from agent_learning_coach.core.learning.exercise import Exercise

AnswerKind = Literal["choices", "text"]
"""答案的形态。

只有两种 ✓✓：**选中的选项** 与 **文本** ✓✓——简答题、编程题、开放题交的都是文本
✓✓（代码也是文本 ✓✓，语言在题上 ✓✓）。

**为什么不再细分** ✓✓：细分会让「答案的形态」与「判定方式」搅在一起 ✓✗——判定
方式由**题型**决定 ✓✓（ADR-0039 ✓✓），答案形态只回答「交的是什么」 ✓✓。
"""

SubmissionStatus = Literal["submitted", "evaluating", "evaluated", "evaluation_failed"]
"""提交的状态 ✓✓。"""

_STATUSES: tuple[SubmissionStatus, ...] = (
    "submitted",
    "evaluating",
    "evaluated",
    "evaluation_failed",
)
"""合法的状态 ✓✓——枚举只有一份 ✓✓（与难度词表合并同一条理由，ADR-0039 ✓✓）。"""

_TRANSITIONS: dict[SubmissionStatus, tuple[SubmissionStatus, ...]] = {
    "submitted": ("evaluating", "evaluated"),
    "evaluating": ("evaluated", "evaluation_failed"),
    "evaluation_failed": ("evaluating", "evaluated"),
    "evaluated": ("evaluating",),
}
"""合法的状态转移 ✓✓。

- ``submitted → evaluating`` ✓✓：评估器接手（异步评估 ✓✓）；
- ``submitted → evaluated`` ✓✓：**同步判定** ✓✓（选择题不必排队 ✓✓）；
- ``evaluating → evaluated`` ✓✓：评完了 ✓✓；
- ``evaluating → evaluation_failed`` ✓✓：评估器出错 ✓✓；
- ``evaluation_failed → evaluating`` ✓✓：**重试** ✓✓；
- ``evaluated → evaluating`` ✓✓：**重新评估** ✓✓（换更好的判官或更准的 rubric
  ✓✓——评估结论不是圣旨 ✓✓）。
"""


@dataclass(frozen=True)
class SubmittedAnswer:
    """提交的答案 ✓✓。"""

    kind: AnswerKind
    """答案形态 ✓✓。"""

    choices: tuple[str, ...] = ()
    """选中的选项标识 ✓✓——**选项型提交才有** ✓✓。"""

    text: str = ""
    """文本内容 ✓✓——**文本型提交才有** ✓✓。

    **不做首尾去空白** ✓✓：代码与多行文本的尾随换行是内容的一部分 ✓✓，去掉它
    就改动了学习者写的东西 ✓✗。
    """

    def __post_init__(self) -> None:
        """校验答案形态自洽 ✓✓。

        Raises:
            DomainError: 形态与内容矛盾，或内容为空 ✓。
        """
        if self.kind == "choices":
            if not self.choices:
                raise DomainError("选项型提交必须至少选一个选项")
            if self.text:
                raise DomainError("选项型提交不能带文本内容")
            if len(set(self.choices)) != len(self.choices):
                raise DomainError("同一个选项不能选两次")
            for choice in self.choices:
                require_text("选中的选项标识", choice)
            return
        if self.choices:
            raise DomainError("文本型提交不能带选项")
        if not self.text.strip():
            raise DomainError("提交内容不能为空")

    def to_dict(self) -> dict[str, Any]:
        """序列化成字典。

        Returns:
            字典 ✓。
        """
        return {
            "kind": self.kind,
            "choices": list(self.choices),
            "text": self.text,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> SubmittedAnswer:
        """从字典还原 ✓✓。

        **还原时重跑构造期校验** ✓✓（ADR-0026 的硬要求 ✓✓）。

        Args:
            payload: 字典。

        Returns:
            答案 ✓。

        Raises:
            DomainError: 负载缺字段或内容非法 ✓。
        """
        try:
            return cls(
                kind=cast("AnswerKind", str(payload["kind"])),
                choices=tuple(str(item) for item in payload.get("choices", [])),
                text=str(payload.get("text", "")),
            )
        except KeyError as error:
            raise DomainError(f"答案负载缺少字段：{error}") from error


@dataclass(frozen=True)
class Submission:
    """一次提交 ✓✓——**学习者对一道题的一次作答** ✓✓。"""

    id: str
    """提交标识 ✓✓——由（学习者 + 题目 + 尝试序号）推导 ✓✓。"""

    learner_id: LearnerId
    """学习者 ✓✓。"""

    exercise_id: str
    """题目标识 ✓✓——跨聚合引用 ✓✓（题目是课程内容 ✓，提交是学习者证据 ✓）。"""

    attempt: int
    """第几次尝试 ✓✓——从 1 开始 ✓✓。

    **为什么显式记着** ✓✓：它是「这道题上这个学习者做过几次」的答案 ✓✓，也是
    标识推导的一部分 ✓✓（重做不是覆盖 ✓✓——每次尝试都是独立记录 ✓✓）。
    """

    answer: SubmittedAnswer
    """答案 ✓✓。"""

    status: SubmissionStatus
    """状态 ✓✓。"""

    submitted_at: float
    """提交时刻（epoch 秒） ✓✓——与学习会话同一套时间表示 ✓✓。"""

    process: tuple[str, ...] = ()
    """作答过程 ✓✓——可选 ✓✓。

    **粗粒度的第一步** ✓✓：每一步一行说明 ✓✓。它为什么重要：DeepTutor 批评现有
    系统「只追踪粗粒度的技能清单，而不是学习者**怎么想错的推理轨迹**」 ✓✓——过程
    就是那条轨迹 ✓✓（更细的形状留给 Day 43 的证据模型 ✓✓）。
    """

    error_message: str = ""
    """评估失败的原因 ✓✓——**只有失败时才有** ✓✓。

    **失败必须说清为什么** ✓✓：一句「评估失败」没法重试，也没法给学习者解释 ✓✓。
    """

    def __post_init__(self) -> None:
        """校验提交自洽 ✓✓。

        Raises:
            DomainError: 字段非法 ✓。
        """
        require_text("提交标识", self.id)
        require_text("题目标识", self.exercise_id)
        if self.attempt < 1:
            raise DomainError("尝试序号从 1 开始")
        if self.submitted_at < 0:
            raise DomainError("提交时刻不能为负")
        if self.status not in _STATUSES:
            raise DomainError(f"未知的提交状态：{self.status}")
        if self.status == "evaluation_failed":
            if not self.error_message.strip():
                raise DomainError("评估失败必须带原因")
        elif self.error_message:
            raise DomainError("只有评估失败的提交才带失败原因")

    def to_dict(self) -> dict[str, Any]:
        """序列化成字典。

        Returns:
            字典 ✓。
        """
        return {
            "id": self.id,
            "learner_id": str(self.learner_id),
            "exercise_id": self.exercise_id,
            "attempt": self.attempt,
            "answer": self.answer.to_dict(),
            "status": self.status,
            "submitted_at": self.submitted_at,
            "process": list(self.process),
            "error_message": self.error_message,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> Submission:
        """从字典还原 ✓✓。

        **还原时重跑领域层不变量** ✓✓（ADR-0026 的硬要求 ✓✓）。

        Args:
            payload: 字典。

        Returns:
            提交 ✓。

        Raises:
            DomainError: 负载缺字段或内容非法 ✓。
        """
        try:
            raw_answer = payload["answer"]
            if not isinstance(raw_answer, dict):
                raise DomainError("答案负载必须是对象")
            return cls(
                id=str(payload["id"]),
                learner_id=LearnerId(str(payload["learner_id"])),
                exercise_id=str(payload["exercise_id"]),
                attempt=int(payload["attempt"]),
                answer=SubmittedAnswer.from_dict(raw_answer),
                status=cast("SubmissionStatus", str(payload["status"])),
                submitted_at=float(payload["submitted_at"]),
                process=tuple(str(item) for item in payload.get("process", [])),
                error_message=str(payload.get("error_message", "")),
            )
        except KeyError as error:
            raise DomainError(f"提交负载缺少字段：{error}") from error


def derive_submission_id(learner_id: LearnerId, exercise_id: str, attempt: int) -> str:
    """由（学习者 + 题目 + 尝试序号）推导提交标识 ✓✓。

    **哈希用 SHA-256** ✓✓——内置 ``hash()`` 的进程种子不同，会让「同样的输入得到
    同样的 id」失效 ✓✓。

    **为什么不带时刻** ✓✓：时刻由调用方给，重试一次提交会得到**新的** id ✓✓；
    而标识要表达的是「**第几次尝试**」 ✓✓——它是**序号**，不是时间 ✓✓。

    Args:
        learner_id: 学习者标识。
        exercise_id: 题目标识。
        attempt: 尝试序号。

    Returns:
        提交标识 ✓。
    """
    parts = [str(learner_id), exercise_id, str(attempt)]
    digest = hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()
    return f"sub-{digest[:12]}"


def check_answer_matches_exercise(answer: SubmittedAnswer, exercise: Exercise) -> None:
    """校验答案与题目**对得上** ✓✓。

    **这条校验需要题目** ✓✓——提交自己不知道自己是哪种题型的答案 ✓✓，因此它不能
    靠构造期自查 ✓✓；它是**应用层**在装载题目之后调的领域规则 ✓✓。

    Args:
        answer: 答案。
        exercise: 题目。

    Raises:
        DomainError: 答案与题型不符，或选了题目里没有的选项 ✓。
    """
    if exercise.type == "choice":
        if answer.kind != "choices":
            raise DomainError("选择题要交选项，不能交文本")
        known = {choice.id for choice in exercise.choices}
        unknown = [choice for choice in answer.choices if choice not in known]
        if unknown:
            raise DomainError(f"提交选了题目里没有的选项：{'、'.join(unknown)}")
        return
    if answer.kind != "text":
        raise DomainError(f"{exercise.type} 题要交文本，不能交选项")


def advance_status(
    submission: Submission,
    status: SubmissionStatus,
    *,
    error_message: str = "",
    at: float | None = None,
) -> Submission:
    """推进提交的状态 ✓✓——**返回新对象，不改旧对象** ✓✓。

    **非法转移在构造期就被拒** ✓✓（ADR-0023 的同一条：判断与依据必须自洽 ✓✓）——
    「已评估」不能退回「已提交」 ✓✓。

    Args:
        submission: 当前提交。
        status: 目标状态。
        error_message: 失败原因（转到失败状态时必填 ✓✓）。
        at: 状态变更时刻（epoch 秒）；默认沿用提交时刻 ✓✓。

    Returns:
        新提交 ✓✓。

    Raises:
        DomainError: 转移不合法 ✓。
    """
    allowed = _TRANSITIONS.get(submission.status, ())
    if status not in allowed:
        raise DomainError(
            f"提交不能从「{submission.status}」转到「{status}」"
            f"（可以转到：{'、'.join(allowed) or '无'}）",
        )
    return Submission(
        id=submission.id,
        learner_id=submission.learner_id,
        exercise_id=submission.exercise_id,
        attempt=submission.attempt,
        answer=submission.answer,
        status=status,
        submitted_at=submission.submitted_at if at is None else at,
        process=submission.process,
        error_message=error_message,
    )


__all__ = [
    "AnswerKind",
    "Submission",
    "SubmissionStatus",
    "SubmittedAnswer",
    "advance_status",
    "check_answer_matches_exercise",
    "derive_submission_id",
]
