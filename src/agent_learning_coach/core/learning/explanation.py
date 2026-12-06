"""可解释性：**把决策说清楚，而且说清的话要能被核对**。

**为什么单独一个模块** ✓✓：到目前为止，**理由散在各个对象里** ✓✓——

- 自适应有 ``reason`` ✓✓（**一句话** ✓✓）、有 ``triggers`` ✓✓（**是什么触发的**
  ✓✓）；
- 薄弱点有 ``explain()`` ✓✓（**一段话** ✓✓）；
- 计划版本有 ``PlanChange.summary()`` ✓✓（**一行历史** ✓✓）。

**三处都各自说得清，但合起来看有一个洞** ✗✗：**没有一个统一的形状** ✗✗，
**也就没法检查「这段解释还对不对」** ✗✗——**解释一旦自己写出来，它就会漂** ✗✗：
**计划改了，解释还挂着旧理由** ✗✗，**没人看得出来** ✗✗ ✓✓。

**今天的做法** ✓✓：

1. **统一形状** ✓✓——`Explanation` ✓✓：**结论** ✓✓、**判断依据** ✓✓、**证据** ✓✓、
   **变更明细** ✓✓（**三段结构照搬 ADR-0013 的反思** ✓✓——**形状一样，领域不同**
   ✓✓）✓✓；
2. **解释只能从决策派生** ✓✓——**每个解释函数都吃那个决策对象** ✓✓，**自己算出
   结论、依据、证据与明细** ✓✓（**不是另写一份说辞** ✓✓）✓✓；
3. **派生结果带指纹** ✓✓——**决策内容变了，解释的指纹就变** ✓✓（**SHA-256 推导**
   ✓✓，**不用 Python 内置 hash** ✓✓）；
4. **不一致要能报出来** ✓✓——`check_*_explanation` ✓✓ 逐项比对 ✓✓：**漂了就说漂
   了** ✓✓（**而不是等人发现** ✗✗）✓✓ ✓✓。

**为什么要能核对** ✓✓：**解释会被存下来** ✓✓（**历史页面要看当时的解释** ✓✓），
**也会被交给模型或学习者看** ✓✓——**一份对不上的解释比没有解释更糟** ✗✗（**它会让
人信错的东西** ✗✗）✓✓ ✓✓。

**边界** ✓✓：**今天只做领域层的形状与核对** ✓✓——**界面怎么展示是 API 层** ✗✗
（Day 58 ✓✓）✓✓；**解释要不要用模型润色** ✗✗（**领域层给的是事实与依据** ✓✓，
**润色是应用层的事** ✓✓）✓✓ ✓✓。
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from agent_learning_coach.core.learning.adaptation import Adaptation
from agent_learning_coach.core.learning.domain import KnowledgePointId
from agent_learning_coach.core.learning.planning import LearningPlan
from agent_learning_coach.core.learning.versions import PlanChange
from agent_learning_coach.core.learning.weakness import Weakness

_ADAPTATION_SUBJECT = "计划自适应"
"""自适应解释的主题 ✓✓。"""

_WEAKNESS_SUBJECT = "薄弱点判断"
"""薄弱点解释的主题 ✓✓。"""

_PLAN_CHANGE_SUBJECT = "计划版本变更"
"""计划变更解释的主题 ✓✓。"""


@dataclass(frozen=True)
class ExplanationClaim:
    """解释里的一条**可核对的主张** ✓✓——**值对象**。

    **主张要能对上事实** ✓✓：**种类** ✓✓ + **落在哪个知识点上** ✓✓ + **具体是什
    么** ✓✓——**「插入了 k5，第 2 天，60 分钟」** ✓✓ 是能核对的主张 ✓✓，
    **「为了更好地学习」** ✗✗ 不是 ✓✓ ✓✓。
    """

    kind: str
    """主张的种类 ✓✓（``inserted`` / ``removed`` / ``moved`` / ``reordered`` /
    ``updated`` / ``added`` / ``changed`` / ``weakness`` ✓✓）。"""

    point_id: KnowledgePointId | None = None
    """**落在哪个知识点上** ✓✓；**落不上就为空** ✓✓（**映射不上就说映射不上**
    ✓✓）✓✓。"""

    detail: str = ""
    """**主张的具体内容** ✓✓。"""


@dataclass(frozen=True)
class Explanation:
    """一份决策的解释 ✓✓——**值对象**。

    **三段结构照搬 ADR-0013 的反思** ✓✓（**结论 / 判断依据 / 证据** ✓✓），
    **外加一段可核对的变更明细** ✓✓ ✓✓。
    """

    subject: str
    """**解释的是哪个决策** ✓✓。"""

    conclusion: str
    """**结论** ✓✓——**一句话** ✓✓（**不是评价好坏** ✗✗）✓✓。"""

    basis: tuple[str, ...] = ()
    """**判断依据** ✓✓——**这段结论是从哪些事实推出来的** ✓✓ ✓✓。"""

    evidence: tuple[str, ...] = ()
    """**证据标识** ✓✓——**能一路查回去** ✓✓（**知识点标识、证据标识** ✓✓）✓✓。"""

    claims: tuple[ExplanationClaim, ...] = ()
    """**变更明细** ✓✓——**逐条可核对的主张** ✓✓ ✓✓。"""

    fingerprint: str = ""
    """**解释所依据的决策内容的指纹** ✓✓。

    **决策内容变了，指纹就变** ✓✓——**漂了的解释对不上** ✓✓ ✓✓。
    """

    def render(self) -> str:
        """渲染成一段可读的文字 ✓✓。

        Returns:
            多行文本 ✓✓。
        """
        lines = [f"{self.subject}：{self.conclusion}"]
        if self.basis:
            lines.append(f"判断依据：{'；'.join(self.basis)}")
        if self.evidence:
            lines.append(f"证据：{'、'.join(self.evidence)}")
        if self.claims:
            lines.append("变更明细：")
            lines.extend(f"  · [{claim.kind}] {claim.detail}" for claim in self.claims)
        return "\n".join(lines)


def explain_adaptation(
    adaptation: Adaptation,
    previous_plan: LearningPlan | None = None,
) -> Explanation:
    """解释**一次计划自适应** ✓✓——**纯函数** ✓✓。

    **结论** ✓✓：**为什么这么调** ✓✓；**判断依据** ✓✓：**是什么触发的** ✓✓、
    **动了哪些承诺** ✓✓；**证据** ✓✓：**被调整的知识点标识** ✓✓；**变更明细** ✓✓：
    **插入 / 移除 / 换位置 / 改理由** ✓✓（**逐条能对上两个计划** ✓✓）✓✓。

    Args:
        adaptation: 自适应结果 ✓✓。
        previous_plan: 调整前的计划 ✓✓（**给了就能说清「前后差在哪」** ✓✓；
            **不给就只说当前这次调了什么** ✓✓）✓✓。

    Returns:
        解释 ✓✓ ✓✓。
    """
    basis: list[str] = [f"{trigger.kind}：{trigger.detail}" for trigger in adaptation.triggers]
    if not basis:
        basis.append(adaptation.reason)
    if adaptation.needs_confirmation:
        basis.append(f"需要确认：{adaptation.confirmation_reason}")

    claims: list[ExplanationClaim] = []
    evidence: list[str] = []
    if previous_plan is not None:
        claims.extend(_plan_diff_claims(previous_plan, adaptation.plan))
    else:
        # **没有之前的计划，就只说这次调了什么** ✓✓——**别把两边的说法混在一起**
        # ✓✓（**同一件事说两遍，解释就开始不可信了** ✗✗）✓✓
        claims.extend(
            ExplanationClaim(kind="inserted", point_id=point_id, detail=f"插入了 {point_id}")
            for point_id in adaptation.inserted
        )
        claims.extend(
            ExplanationClaim(
                kind="updated",
                point_id=point_id,
                detail=f"{point_id} 的理由改了",
            )
            for point_id in adaptation.updated
        )
    covered = {(claim.kind, claim.point_id) for claim in claims}
    for point_id in adaptation.reordered:
        if ("reordered", point_id) in covered:
            continue
        claims.append(
            ExplanationClaim(kind="reordered", point_id=point_id, detail=f"{point_id} 换了位置"),
        )
    evidence.extend(str(claim.point_id) for claim in claims if claim.point_id is not None)

    return Explanation(
        subject=_ADAPTATION_SUBJECT,
        conclusion=adaptation.reason,
        basis=tuple(basis),
        evidence=tuple(evidence),
        claims=tuple(claims),
        fingerprint=_fingerprint(
            _ADAPTATION_SUBJECT,
            adaptation.reason,
            tuple(basis),
            tuple(evidence),
            tuple(claims),
        ),
    )


def explain_weakness(weakness: Weakness) -> Explanation:
    """解释**一个薄弱点判断** ✓✓——**纯函数** ✓✓。

    **结论** ✓✓：**为什么说他弱** ✓✓；**判断依据** ✓✓：**掌握度、置信度、紧急度**
    ✓✓、**是根因还是症状** ✓✓；**证据** ✓✓：**证据标识** ✓✓（**能一路查回去**
    ✓✓）✓✓。

    Args:
        weakness: 薄弱点 ✓✓。

    Returns:
        解释 ✓✓ ✓✓。
    """
    detail = weakness.explain()
    claims = (
        ExplanationClaim(
            kind="weakness",
            point_id=weakness.point_id,
            detail=(
                f"掌握度 {weakness.mastery:.2f}／置信度 {weakness.certainty:.2f}"
                f"／紧急度 {weakness.urgency:.2f}"
            ),
        ),
    )
    conclusion = f"{weakness.point_id} 是薄弱点：{detail}"
    return Explanation(
        subject=_WEAKNESS_SUBJECT,
        conclusion=conclusion,
        basis=(detail,),
        evidence=weakness.evidence,
        claims=claims,
        fingerprint=_fingerprint(
            _WEAKNESS_SUBJECT,
            conclusion,
            (detail,),
            weakness.evidence,
            claims,
        ),
    )


def explain_plan_change(change: PlanChange) -> Explanation:
    """解释**一次计划版本变更** ✓✓——**纯函数** ✓✓。

    **结论** ✓✓：**这一版改了什么** ✓✓；**判断依据** ✓✓：**为什么改** ✓✓（**理由
    是版本自己的** ✓✓）；**变更明细** ✓✓：**新增 / 移除 / 改了排期、估时或种类** ✓✓ ✓✓。

    Args:
        change: 一次变更 ✓✓。

    Returns:
        解释 ✓✓ ✓✓。
    """
    version = change.version
    delta = version.delta
    claims: list[ExplanationClaim] = []
    evidence: list[str] = [str(version.id)]
    if delta is not None:
        for point_id in delta.added:
            claims.append(
                ExplanationClaim(kind="added", point_id=point_id, detail=f"新增了 {point_id}"),
            )
            evidence.append(str(point_id))
        for point_id in delta.removed:
            claims.append(
                ExplanationClaim(kind="removed", point_id=point_id, detail=f"移除了 {point_id}"),
            )
            evidence.append(str(point_id))
        for point_id in delta.changed:
            claims.append(
                ExplanationClaim(
                    kind="changed",
                    point_id=point_id,
                    detail=f"{point_id} 改了排期、估时或种类",
                ),
            )
            evidence.append(str(point_id))
    conclusion = change.summary()
    return Explanation(
        subject=_PLAN_CHANGE_SUBJECT,
        conclusion=conclusion,
        basis=(version.reason,),
        evidence=tuple(evidence),
        claims=tuple(claims),
        fingerprint=_fingerprint(
            _PLAN_CHANGE_SUBJECT,
            conclusion,
            (version.reason,),
            tuple(evidence),
            tuple(claims),
        ),
    )


def check_adaptation_explanation(
    explanation: Explanation,
    adaptation: Adaptation,
    previous_plan: LearningPlan | None = None,
) -> tuple[str, ...]:
    """核对**自适应解释与真实决策是否一致** ✓✓——**纯函数** ✓✓。

    **报什么** ✓✓：**解释与决策对不上的地方** ✓✓——**逐项比对** ✓✓：**结论** ✓✓、
    **依据** ✓✓、**证据** ✓✓、**变更明细** ✓✓、**指纹** ✓✓，**外加策略自己报的
    变更与两个计划的实际差异对不对得上** ✓✓ ✓✓。

    Args:
        explanation: 解释 ✓✓。
        adaptation: 自适应结果 ✓✓。
        previous_plan: 调整前的计划 ✓✓。

    Returns:
        不一致之处 ✓✓——**没有不一致时是空元组** ✓✓ ✓✓。
    """
    expected = explain_adaptation(adaptation, previous_plan)
    issues: list[str] = list(_compare(explanation, expected))
    if previous_plan is not None:
        derived_inserted = {unit.point_id for unit in adaptation.plan.units} - {
            unit.point_id for unit in previous_plan.units
        }
        if derived_inserted != set(adaptation.inserted):
            issues.append("策略说插入的单元与两个计划的实际差异对不上")
        old_reasons = {unit.point_id: unit.reason for unit in previous_plan.units}
        changed_reasons = {
            unit.point_id
            for unit in adaptation.plan.units
            if unit.point_id in old_reasons and unit.reason != old_reasons[unit.point_id]
        }
        if not changed_reasons <= set(adaptation.updated):
            issues.append("计划里有理由变了，但策略没报")
    return tuple(issues)


def check_weakness_explanation(
    explanation: Explanation,
    weakness: Weakness,
) -> tuple[str, ...]:
    """核对**薄弱点解释与真实判断是否一致** ✓✓——**纯函数** ✓✓。

    Args:
        explanation: 解释 ✓✓。
        weakness: 薄弱点 ✓✓。

    Returns:
        不一致之处 ✓✓——**没有不一致时是空元组** ✓✓ ✓✓。
    """
    return _compare(explanation, explain_weakness(weakness))


def check_plan_change_explanation(
    explanation: Explanation,
    change: PlanChange,
) -> tuple[str, ...]:
    """核对**计划变更解释与真实版本是否一致** ✓✓——**纯函数** ✓✓。

    Args:
        explanation: 解释 ✓✓。
        change: 一次变更 ✓✓。

    Returns:
        不一致之处 ✓✓——**没有不一致时是空元组** ✓✓ ✓✓。
    """
    return _compare(explanation, explain_plan_change(change))


def _plan_diff_claims(
    previous: LearningPlan,
    current: LearningPlan,
) -> list[ExplanationClaim]:
    """两个计划之间的**变更明细** ✓✓。

    **只比排程** ✓✓——**谁进来了、谁走了、谁换了位置、谁改了理由** ✓✓（**解释与
    排程分开** ✓✓，ADR-0025 ✓✓）✓✓。

    Args:
        previous: 之前的计划 ✓✓。
        current: 之后的计划 ✓✓。

    Returns:
        明细 ✓✓ ✓✓。
    """
    old_units = {unit.point_id: unit for unit in previous.units}
    new_units = {unit.point_id: unit for unit in current.units}
    old_order = {unit.point_id: index for index, unit in enumerate(previous.units)}
    new_order = {unit.point_id: index for index, unit in enumerate(current.units)}
    claims: list[ExplanationClaim] = []
    for point_id, unit in new_units.items():
        old = old_units.get(point_id)
        if old is None:
            claims.append(
                ExplanationClaim(kind="inserted", point_id=point_id, detail=f"插入了 {point_id}"),
            )
            continue
        if old.day != unit.day:
            claims.append(
                ExplanationClaim(
                    kind="moved",
                    point_id=point_id,
                    detail=f"{point_id} 从第 {old.day} 天挪到第 {unit.day} 天",
                ),
            )
        elif old_order[point_id] != new_order[point_id]:
            claims.append(
                ExplanationClaim(
                    kind="reordered",
                    point_id=point_id,
                    detail=f"{point_id} 换了位置",
                ),
            )
        if old.reason != unit.reason:
            claims.append(
                ExplanationClaim(
                    kind="updated", point_id=point_id, detail=f"{point_id} 的理由改了"
                ),
            )
    claims.extend(
        ExplanationClaim(kind="removed", point_id=point_id, detail=f"移除了 {point_id}")
        for point_id in old_units
        if point_id not in new_units
    )
    return claims


def _compare(explanation: Explanation, expected: Explanation) -> tuple[str, ...]:
    """逐项比对两份解释 ✓✓。

    Args:
        explanation: 待核对的解释 ✓✓。
        expected: 从决策重新派生的解释 ✓✓。

    Returns:
        不一致之处 ✓✓ ✓✓。
    """
    issues: list[str] = []
    if explanation.subject != expected.subject:
        issues.append(f"解释的主题是「{explanation.subject}」，应该是「{expected.subject}」")
    if explanation.conclusion != expected.conclusion:
        issues.append("解释的结论与决策对不上")
    if explanation.basis != expected.basis:
        issues.append("解释的依据与决策对不上")
    if explanation.evidence != expected.evidence:
        issues.append("解释的证据与决策对不上")
    if explanation.claims != expected.claims:
        issues.append("解释的变更明细与决策对不上")
    if explanation.fingerprint != expected.fingerprint:
        issues.append("解释的指纹与决策内容对不上")
    return tuple(issues)


def _fingerprint(
    subject: str,
    conclusion: str,
    basis: tuple[str, ...],
    evidence: tuple[str, ...],
    claims: tuple[ExplanationClaim, ...],
) -> str:
    """算出解释内容的指纹 ✓✓。

    **指纹覆盖整份解释** ✓✓——**主题、结论、依据、证据、明细都在里面** ✓✓
    （**决策变了，解释就变了，指纹就变了** ✓✓）✓✓。

    Args:
        subject: 主题 ✓✓。
        conclusion: 结论 ✓✓。
        basis: 判断依据 ✓✓。
        evidence: 证据 ✓✓。
        claims: 变更明细 ✓✓。

    Returns:
        16 位十六进制指纹 ✓✓。
    """
    parts: list[str] = [subject, conclusion, *basis, *evidence]
    parts.extend(f"{claim.kind}|{claim.point_id or ''}|{claim.detail}" for claim in claims)
    payload = "\n".join(parts).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()[:16]


__all__ = [
    "Explanation",
    "ExplanationClaim",
    "check_adaptation_explanation",
    "check_plan_change_explanation",
    "check_weakness_explanation",
    "explain_adaptation",
    "explain_plan_change",
    "explain_weakness",
]
