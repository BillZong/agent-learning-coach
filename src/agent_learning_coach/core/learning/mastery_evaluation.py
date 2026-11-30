"""掌握度回归——**证据到估计的形状锁住**。

**它锁的是什么** ✓✓：**同��批证据永远得到同一个估计** ✓✓（Day 43 ✓✓）——**规则改
了，这些数就该变** ✓✓，**而且改之前要有人知道为什么改** ✓✓。

**它不是什么** ✓✓：**不是正确性证明** ✓✓——**真值要靠真实数据** ✓✓（**每个学习者
只有 1 个样本** ✗✗，Day 44 ✓✓）✓✓。**它是回归基线** ✓✓：**让漂移看得见** ✓✓ ✓✓。

**它同时锁两个数** ✓✓：**掌握度** ✓✓ 与 **置信度** ✓✓——**只锁一个的话，另一个
悄悄漂了没人知道** ✓✓ ✓✓。
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from dataclasses import field as dataclasses_field
from pathlib import Path
from typing import Any

from agent_learning_coach.core.learning.domain import CourseId, KnowledgePointId, LearnerId
from agent_learning_coach.core.learning.evidence import AssessmentEvidence
from agent_learning_coach.core.learning.mastery import EstimatedMastery, estimate_mastery

LEARNER = LearnerId("l-regression")
"""回归集里的学习者标识 ✓✓——**回归集不碰真实数据** ✓✓。"""

COURSE = CourseId("course-js-core")
"""回归集里的课程标识 ✓✓。"""


@dataclass(frozen=True)
class MasteryCase:
    """一条掌握度回归用例 ✓✓。"""

    name: str
    """用例名 ✓✓。"""

    evidence: tuple[AssessmentEvidence, ...]
    """证据 ✓✓。"""

    reliability: dict[str, float] = dataclasses_field(default_factory=dict)
    """每道题的证据可靠度 ✓✓（**难度换算出来的** ✓✓）。"""

    expect_mastery: float = 0.0
    """期望的掌握度 ✓✓。"""

    expect_certainty: float = 0.0
    """期望的置信度 ✓✓。"""

    note: str = ""
    """这条用例在考什么 ✓✓。"""

    @classmethod
    def from_dict(cls, item: Mapping[str, Any], *, index: int) -> MasteryCase:
        """从 JSON 条目构造用例 ✓✓。

        Args:
            item: JSON 条目。
            index: 条目序号（用于错误信息） ✓✓。

        Returns:
            用例 ✓✓。

        Raises:
            ValueError: 条目结构不对 ✓✓。
        """
        name = item.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ValueError(f"第 {index} 条掌握度用例缺少 name")
        raw_evidence = item.get("evidence")
        if not isinstance(raw_evidence, list) or not raw_evidence:
            raise ValueError(f"第 {index} 条掌握度用例的 evidence 必须是非空列表")
        evidence: list[AssessmentEvidence] = []
        for entry in raw_evidence:
            if not isinstance(entry, Mapping):
                raise ValueError(f"第 {index} 条掌握度用例的 evidence 条目必须是对象")
            evidence.append(
                AssessmentEvidence(
                    id=str(entry["id"]),
                    learner_id=LEARNER,
                    course_id=COURSE,
                    point_id=KnowledgePointId(str(entry.get("point_id", "k-closure"))),
                    source="practice",
                    score=float(entry["score"]),
                    weight=float(entry.get("weight", 1.0)),
                    at=float(entry.get("at", 0.0)),
                    submission_id=str(entry.get("submission_id", f"sub-{entry['id']}")),
                    exercise_id=str(entry.get("exercise_id", "ex-1")),
                ),
            )
        reliability = item.get("reliability") or {}
        if not isinstance(reliability, Mapping):
            raise ValueError(f"第 {index} 条掌握度用例的 reliability 必须是对象")
        return cls(
            name=name,
            evidence=tuple(evidence),
            reliability={str(key): float(value) for key, value in reliability.items()},
            expect_mastery=float(item.get("expect_mastery", 0.0)),
            expect_certainty=float(item.get("expect_certainty", 0.0)),
            note=str(item.get("note", "")),
        )

    def estimate(self) -> EstimatedMastery:
        """算一次估计 ✓✓。

        Returns:
            估计 ✓✓。
        """
        return estimate_mastery(self.evidence, reliability_by_exercise=self.reliability or None)


@dataclass(frozen=True)
class MasteryCaseResult:
    """一条回归用例的结果 ✓✓。"""

    case: MasteryCase
    """用例 ✓✓。"""

    estimate: EstimatedMastery
    """算出来的估计 ✓✓。"""

    @property
    def matches(self) -> bool:
        """**与基线一致吗** ✓✓。"""
        mastery = self.estimate.mastery if self.estimate.mastery is not None else 0.0
        certainty = self.estimate.certainty if self.estimate.certainty is not None else 0.0
        return (
            abs(mastery - self.case.expect_mastery) <= 1e-6
            and abs(certainty - self.case.expect_certainty) <= 1e-6
        )

    def describe(self) -> str:
        """一句话说清 ✓✓。

        Returns:
            描述 ✓✓——**漂移要能查** ✓✓。
        """
        if self.matches:
            return f"{self.case.name}：一致 ✓✓"
        mastery = self.estimate.mastery if self.estimate.mastery is not None else 0.0
        certainty = self.estimate.certainty if self.estimate.certainty is not None else 0.0
        return (
            f"{self.case.name}：掌握度 {mastery:.6f}（基线 {self.case.expect_mastery:.6f}），"
            f"置信度 {certainty:.6f}（基线 {self.case.expect_certainty:.6f}）"
        )


@dataclass(frozen=True)
class MasteryEvalReport:
    """回归报告 ✓✓。"""

    results: tuple[MasteryCaseResult, ...] = ()
    """逐条结果 ✓✓。"""

    @property
    def mismatches(self) -> tuple[MasteryCaseResult, ...]:
        """**漂移了的用例** ✓✓。"""
        return tuple(result for result in self.results if not result.matches)

    def summary(self) -> str:
        """摘要 ✓✓。

        Returns:
            一段文字 ✓✓。
        """
        return f"用例 {len(self.results)} 条；漂移 {len(self.mismatches)} 条"


def evaluate_mastery_cases(cases: Sequence[MasteryCase]) -> MasteryEvalReport:
    """跑一遍回归集 ✓✓——**纯函数** ✓✓。

    Args:
        cases: 用例 ✓✓。

    Returns:
        报告 ✓✓。
    """
    return MasteryEvalReport(
        results=tuple(MasteryCaseResult(case=case, estimate=case.estimate()) for case in cases),
    )


def load_mastery_cases(path: Path) -> tuple[MasteryCase, ...]:
    """读回归集 ✓✓。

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
        raise ValueError(f"回归集不是合法 JSON：{error}") from error
    if not isinstance(payload, Mapping):
        raise ValueError("回归集顶层必须是对象")
    raw_cases = payload.get("cases")
    if not isinstance(raw_cases, list):
        raise ValueError("回归集缺少 cases 列表")
    return tuple(
        MasteryCase.from_dict(item, index=index)
        for index, item in enumerate(raw_cases, start=1)
        if isinstance(item, Mapping)
    )


__all__ = [
    "MasteryCase",
    "MasteryCaseResult",
    "MasteryEvalReport",
    "evaluate_mastery_cases",
    "load_mastery_cases",
]
