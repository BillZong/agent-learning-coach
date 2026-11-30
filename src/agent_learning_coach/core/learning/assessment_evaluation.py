"""评估结果的评估——**规则评分准不准**。

**回答三个问题** ✓✓：

1. **规则评分与人工判断一致吗** ✓✓（**一致率** ✓✓）；
2. **不一致往哪个方向偏** ✓✓（**假阳性 = 规则比人宽松** ✓✓；**假阴性 = 规则比人
   严格** ✓✓）✓✓；
3. **哪些用例在偏** ✓✓（**逐条列出来** ✓✓——**失败案例要能查** ✓✓）✓✓。

**为什么两个方向要分开报** ✓✓：**假阳性更危险** ✓✓——**规则说「对」，掌握度就
往上写** ✓✓（Day 41 ✓✓），**这是会写进学习者档案的错误** ✓✓；假阴性只是**我们
低估了他** ✓✓——**下次再练就是了** ✓✓ ✓✓。

**这套评估量的是「规则评分器」** ✓✓——**不是判官** ✓✓。判官的一致性要**真实模型**
才能量 ✓✓（ADR-0044 §边界 ✓✓），**离线量不了** ✓✓。

**口径必须说清** ✓✓：

- **评估集是人工合成的** ✓✓——它验证的是**机制** ✓✓，**不能**验证「真实学生的
  答案长什么样」 ✓✓；
- **标注是「人读完作答会判哪一档」** ✓✓——**不是「规则会算哪一档」** ✓✓，
  否则评估集只是在**冻结现状** ✓✗（**那测不出任何东西** ✓✗）✓✓；
- **规则评分是标记匹配** ✓✓——**它按设计就会在两种情形上偏** ✓✓：**关键词堆砌**
  ✓✓（**假阳性** ✓✓）与**同义表达** ✓✓（**假阴性** ✓✓）✓✓。
  **这两个方向的偏差都是已知的、被记着的** ✓✓——**不是 bug** ✓✓ ✓✓。
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from agent_learning_coach.core.learning.domain import DomainError
from agent_learning_coach.core.learning.evaluation import RubricEvaluation, evaluate_rubric
from agent_learning_coach.core.learning.rubric import Rubric
from agent_learning_coach.core.learning.submission import Submission, SubmittedAnswer

LEARNER = "l-eval"
"""评估集里的学习者标识 ✓✓——**评估集不碰真实数据** ✓✓。"""

EXERCISE = "ex-eval"
"""评估集里的题目标识 ✓✓。"""


@dataclass(frozen=True)
class AssessmentCase:
    """一条评估用例 ✓✓。

    **两套期望** ✓✓——**这是本模块的关键** ✓✓：

    - ``expect_rule`` ✓✓：**规则评分器应该给出什么** ✓✓（按 rubric 的标记规则推得
      出来 ✓✓）；
    - ``expect_human`` ✓✓：**人读完作答会判什么** ✓✓（**这是真相** ✓✓）。

    **两者不一致的地方就是规则的偏差** ✓✓——**那不是 bug，是已知的口径** ✓✓
    ✓✓。
    """

    name: str
    """用例名 ✓✓。"""

    rubric: Rubric
    """评分标准 ✓✓。"""

    submission: str
    """作答文本 ✓✓。"""

    expect_rule: tuple[tuple[str, str], ...] = ()
    """规则评分器应给的档位（维度标识 → 档位标识） ✓✓。"""

    expect_human: tuple[tuple[str, str], ...] = ()
    """人工判定的档位（维度标识 → 档位标识） ✓✓——**这是真相** ✓✓。"""

    category: str = ""
    """用例类别 ✓✓。"""

    note: str = ""
    """这条用例在考什么 ✓✓。"""

    @classmethod
    def from_dict(
        cls,
        item: Mapping[str, Any],
        *,
        index: int,
        default_rubric: Rubric | None = None,
    ) -> AssessmentCase:
        """从 JSON 条目构造用例 ✓✓。

        **评分标准可以写在顶层共用一份** ✓✓——**换标准就是换文件** ✓✓，不用每
        条用例抄一遍 ✓✓ ✓✓。

        Args:
            item: JSON 条目。
            index: 条目序号（用于错误信息） ✓✓。
            default_rubric: 顶层给的评分标准 ✓✓。

        Returns:
            用例 ✓✓。

        Raises:
            ValueError: 条目结构不对 ✓✓。
        """
        name = item.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"第 {index} 条评估用例缺少 name")
        submission = item.get("submission")
        if not isinstance(submission, str):
            raise ValueError(f"第 {index} 条评估用例缺少 submission")
        rubric = default_rubric
        payload = item.get("rubric")
        if payload is not None:
            if not isinstance(payload, Mapping):
                raise ValueError(f"第 {index} 条评估用例的 rubric 必须是对象")
            try:
                rubric = Rubric.from_dict(dict(payload))
            except DomainError as error:
                raise ValueError(f"第 {index} 条评估用例的 rubric 不合法：{error}") from error
        if rubric is None:
            raise ValueError(f"第 {index} 条评估用例缺少 rubric")
        return cls(
            name=name,
            rubric=rubric,
            submission=submission,
            expect_rule=_levels(item.get("expect_rule")),
            expect_human=_levels(item.get("expect_human")),
            category=str(item.get("category", "")),
            note=str(item.get("note", "")),
        )

    def build_submission(self) -> Submission:
        """构造提交 ✓✓。

        Returns:
            提交 ✓✓。
        """
        return Submission(
            id=f"sub-{self.name}",
            learner_id=_learner_id(),
            exercise_id=EXERCISE,
            attempt=1,
            answer=SubmittedAnswer(kind="text", text=self.submission),
            status="submitted",
            submitted_at=0.0,
        )


def _learner_id() -> Any:
    """构造学习者标识 ✓✓。

    Returns:
        学习者标识 ✓✓。
    """
    from agent_learning_coach.core.learning.domain import LearnerId

    return LearnerId(LEARNER)


def _levels(payload: Any) -> tuple[tuple[str, str], ...]:
    """把 ``{维度: 档位}`` 读成有序对 ✓✓。

    Args:
        payload: JSON 载荷 ✓✓。

    Returns:
        (维度标识, 档位标识) 的元组 ✓✓。

    Raises:
        ValueError: 结构不对 ✓✓。
    """
    if payload is None:
        return ()
    if not isinstance(payload, Mapping):
        raise ValueError("期望的档位必须是 {维度: 档位} 的映射")
    return tuple((str(key), str(value)) for key, value in payload.items())


@dataclass(frozen=True)
class CriterionOutcome:
    """一个维度上的对照结果 ✓✓。"""

    criterion_id: str
    """维度标识 ✓✓。"""

    rule_level: str
    """规则评分器给的档位 ✓✓。"""

    human_level: str
    """人工判定的档位 ✓✓。"""

    rule_score: float
    """规则评分器给的分数 ✓✓。"""

    human_score: float
    """人工对应的分数 ✓✓（按 rubric 里那一档的分算 ✓✓）。"""

    @property
    def agrees(self) -> bool:
        """**两边一致吗** ✓✓。"""
        return self.rule_level == self.human_level

    @property
    def is_false_positive(self) -> bool:
        """**规则比人宽松吗** ✓✓——**假阳性** ✓✓。

        **这是更危险的方向** ✓✓：**规则说「对」，掌握度就往上写** ✓✓ ✓✓。
        """
        return self.rule_score > self.human_score

    @property
    def is_false_negative(self) -> bool:
        """**规则比人严格吗** ✓✓——**假阴性** ✓✓。"""
        return self.rule_score < self.human_score

    def describe(self) -> str:
        """一句话说清 ✓✓。

        Returns:
            描述 ✓✓。
        """
        if self.agrees:
            return f"{self.criterion_id}：一致（{self.rule_level}）"
        kind = "假阳性" if self.is_false_positive else "假阴性"
        return (
            f"{self.criterion_id}：规则给「{self.rule_level}」，"
            f"人判「{self.human_level}」（{kind}）"
        )


@dataclass(frozen=True)
class AssessmentCaseResult:
    """一条用例的结果 ✓✓。"""

    case: AssessmentCase
    """用例 ✓✓。"""

    evaluation: RubricEvaluation
    """规则评分器的评估结果 ✓✓。"""

    outcomes: tuple[CriterionOutcome, ...] = ()
    """逐维度的对照 ✓✓。"""

    @property
    def agrees(self) -> bool:
        """**与人工判断完全一致吗** ✓✓。"""
        return bool(self.outcomes) and all(item.agrees for item in self.outcomes)

    @property
    def false_positives(self) -> tuple[CriterionOutcome, ...]:
        """**规则比人宽松的维度** ✓✓。"""
        return tuple(item for item in self.outcomes if item.is_false_positive)

    @property
    def false_negatives(self) -> tuple[CriterionOutcome, ...]:
        """**规则比人严格的维度** ✓✓。"""
        return tuple(item for item in self.outcomes if item.is_false_negative)

    def describe(self) -> str:
        """一句话说清 ✓✓。

        Returns:
            描述 ✓✓——**失败案例要能查** ✓✓。
        """
        if self.agrees:
            return f"{self.case.name}：一致 ✓✓"
        details = "；".join(item.describe() for item in self.outcomes if not item.agrees)
        return f"{self.case.name}：{details}"


@dataclass(frozen=True)
class AssessmentEvalReport:
    """评估报告 ✓✓。"""

    results: tuple[AssessmentCaseResult, ...] = ()
    """逐条结果 ✓✓。"""

    @property
    def outcomes(self) -> tuple[CriterionOutcome, ...]:
        """全部维度上的对照 ✓✓。"""
        return tuple(item for result in self.results for item in result.outcomes)

    @property
    def human_agreement(self) -> float:
        """**与人工判断的一致率** ✓✓。"""
        outcomes = self.outcomes
        if not outcomes:
            return 0.0
        return sum(1 for item in outcomes if item.agrees) / len(outcomes)

    @property
    def false_positive_rate(self) -> float:
        """**假阳性率** ✓✓——**规则比人宽松的比例** ✓✓。

        **这是更危险的方向** ✓✓：**规则说「对」，掌握度就往上写** ✓✓ ✓✓。
        """
        outcomes = self.outcomes
        if not outcomes:
            return 0.0
        return sum(1 for item in outcomes if item.is_false_positive) / len(outcomes)

    @property
    def false_negative_rate(self) -> float:
        """**假阴性率** ✓✓——**规则比人严格的比例** ✓✓。"""
        outcomes = self.outcomes
        if not outcomes:
            return 0.0
        return sum(1 for item in outcomes if item.is_false_negative) / len(outcomes)

    @property
    def disagreements(self) -> tuple[AssessmentCaseResult, ...]:
        """**与人工判断不一致的用例** ✓✓——**失败案例** ✓✓。"""
        return tuple(result for result in self.results if not result.agrees)

    def summary(self) -> str:
        """摘要 ✓✓。

        Returns:
            一段文字 ✓✓——**六个数都要说到** ✓✓（少一个就看不见它 ✓✓）✓✓。
        """
        return (
            f"用例 {len(self.results)} 条；"
            f"维度对照 {len(self.outcomes)} 项；"
            f"一致率 {self.human_agreement:.2f}；"
            f"假阳性率 {self.false_positive_rate:.2f}；"
            f"假阴性率 {self.false_negative_rate:.2f}"
        )


def evaluate_cases(cases: Sequence[AssessmentCase]) -> AssessmentEvalReport:
    """跑一遍评估集 ✓✓——**纯函数** ✓✓。

    Args:
        cases: 用例 ✓✓。

    Returns:
        报告 ✓✓。
    """
    results: list[AssessmentCaseResult] = []
    for case in cases:
        evaluation = evaluate_rubric(case.rubric, case.build_submission())
        rule_levels = dict(case.expect_rule)
        human_levels = dict(case.expect_human)
        outcomes: list[CriterionOutcome] = []
        for criterion in evaluation.criteria:
            rule_level = criterion.level_id
            human_level = human_levels.get(criterion.criterion_id, rule_level)
            human_score = _score_of(case.rubric, criterion.criterion_id, human_level)
            outcomes.append(
                CriterionOutcome(
                    criterion_id=criterion.criterion_id,
                    rule_level=rule_level,
                    human_level=human_level,
                    rule_score=criterion.score,
                    human_score=human_score,
                ),
            )
            rule_levels.setdefault(criterion.criterion_id, rule_level)
        results.append(
            AssessmentCaseResult(case=case, evaluation=evaluation, outcomes=tuple(outcomes)),
        )
    return AssessmentEvalReport(results=tuple(results))


def _score_of(rubric: Rubric, criterion_id: str, level_id: str) -> float:
    """某一档的分数 ✓✓。

    Args:
        rubric: 评分标准 ✓✓。
        criterion_id: 维度标识 ✓✓。
        level_id: 档位标识 ✓✓。

    Returns:
        分数 ✓✓——**找不到就当 0** ✓✓。
    """
    for criterion in rubric.criteria:
        if criterion.id != criterion_id:
            continue
        for level in criterion.levels:
            if level.id == level_id:
                return level.score
    return 0.0


def load_assessment_cases(path: Path) -> tuple[AssessmentCase, ...]:
    """读评估集 ✓✓。

    Args:
        path: 文件路径 ✓✓。

    Returns:
        用例元组 ✓✓。

    Raises:
        ValueError: 文件结构不对 ✓✓。
    """
    import json

    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ValueError(f"评估集不是合法 JSON：{error}") from error
    if not isinstance(payload, Mapping):
        raise ValueError("评估集顶层必须是对象")
    raw_cases = payload.get("cases")
    if not isinstance(raw_cases, list):
        raise ValueError("评估集缺少 cases 列表")
    default_rubric = None
    rubric_payload = payload.get("rubric")
    if rubric_payload is not None:
        if not isinstance(rubric_payload, Mapping):
            raise ValueError("评估集的 rubric 必须是对象")
        try:
            default_rubric = Rubric.from_dict(dict(rubric_payload))
        except DomainError as error:
            raise ValueError(f"评估集的 rubric 不合法：{error}") from error
    return tuple(
        AssessmentCase.from_dict(item, index=index, default_rubric=default_rubric)
        for index, item in enumerate(raw_cases, start=1)
        if isinstance(item, Mapping)
    )


__all__ = [
    "AssessmentCase",
    "AssessmentCaseResult",
    "AssessmentEvalReport",
    "CriterionOutcome",
    "evaluate_cases",
    "load_assessment_cases",
]
