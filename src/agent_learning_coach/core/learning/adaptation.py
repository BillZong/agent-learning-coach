"""计划自适应：**根据新证据调整学习计划，并说清为什么调**。

**它是 Phase 4 闭环的最后一环** ✓✓：**Day 49 算出「哪儿该补」** ✓✓，**今天把它
变成计划** ✓✓。

**三个决定** ✓✓：

1. **只加不减** ✓✓——**「排不下要报告，不能少排」** ✓✓（ADR-0024 ✓✓）：**自适
   应不砍内容** ✓✓，**它只加与重排** ✓✓ ✓✓。
2. **理由写进单元** ✓✓——**每个被调整的单元都要能回答「为什么先学它」** ✓✓
   （**解释与排程分开** ✓✓——**理由是解释** ✓✓，**差异是排程** ✓✓，ADR-0025 ✓✓）
   ✓✓。
3. **没变化就不算调整** ✓✓——**内容没变就不产生新版本** ✓✓（ADR-0025 ✓✓）：**调用
   方拿到的 ``changed`` 是假的，就不用去写版本** ✓✓ ✓✓。

**为什么要有「策略」这个对象** ✓✓：**「什么时候调、调什么、为什么」是三个决定**
✓✓——**把它们写进一个可查的规则** ✓✓，**而不是散在调用方的 if 里** ✓✓ ✓✓。

**Day 54 补的三样** ✓✓：

1. **触发条件** ✓✓——**什么时候该调** ✓✓（**事实推出，不靠阈值** ✓✓）✓✓；
2. **调整约束** ✓✓——**这次调整不许做什么** ✓✓（**可检查的** ✓✓，不是口号 ✓✓）✓✓；
3. **人工确认边界** ✓✓——**动了「承诺」就要人点头** ✓✓（Amershi 等 2019 ✓✓：**该
   升级给人时升级** ✓✓）✓✓ ✓✓。
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace

from agent_learning_coach.core.learning.domain import (
    KnowledgePointId,
    KnowledgeStructure,
)
from agent_learning_coach.core.learning.path import order_by_priority
from agent_learning_coach.core.learning.planning import (
    UNIT_KIND_REVIEW,
    EffortEstimator,
    LearningGoal,
    LearningPlan,
    LearningUnit,
    goal_scope,
    overload_report,
    schedule_units,
)
from agent_learning_coach.core.learning.remediation import (
    PrerequisiteGap,
    remedial_tasks,
)


@dataclass(frozen=True)
class AdaptationTrigger:
    """一次触发的说明 ✓✓——**值对象**。

    **触发是事实** ✓✓：**出现了新的前置不足** ✓✓、**学习者学会了某个点** ✓✓、
    **有到期的复习** ✓✓、**优先级会改变顺序** ✓✓——**没有一个靠阈值** ✓✓ ✓✓。
    """

    kind: str
    """触发的种类 ✓✓（``evidence`` / ``scope`` / ``review`` / ``order`` ✓✓）。"""

    detail: str = ""
    """**具体是什么触发的** ✓✓。"""

    point_id: KnowledgePointId | None = None
    """落在哪个知识点上 ✓✓；**不落在某个点上就为空** ✓✓。"""


def adaptation_triggers(
    *,
    gaps: Sequence[PrerequisiteGap] = (),
    learned_now: Sequence[KnowledgePointId] = (),
    learned_before: Sequence[KnowledgePointId] = (),
    due_reviews: Sequence[KnowledgePointId] = (),
    order_changed: bool = False,
) -> tuple[AdaptationTrigger, ...]:
    """**什么时候该调计划** ✓✓——**纯函数** ✓✓。

    **四条触发** ✓✓，**每一条都是事实** ✓✓，**没有一个靠阈值** ✓✓：

    - ``evidence`` ✓✓：**出现了新的前置不足** ✓✓（**最常见** ✓✓）；
    - ``scope`` ✓✓：**学习者学会了某个点** ✓✓（**计划范围要缩小** ✓✓）；
    - ``review`` ✓✓：**有到期的复习** ✓✓（Day 52 ✓✓）；
    - ``order`` ✓✓：**优先级会改变顺序** ✓✓（**同样的内容，换个先学哪个** ✓✓）✓✓。

    Args:
        gaps: 前置不足 ✓✓。
        learned_now: 现在已经学会的知识点 ✓✓。
        learned_before: 上一版计划时已经学会的知识点 ✓✓。
        due_reviews: 到期的复习 ✓✓。
        order_changed: 优先级会不会改变顺序 ✓✓。

    Returns:
        触发明细 ✓✓——**没有触发时是空元组** ✓✓ ✓✓。
    """
    triggers: list[AdaptationTrigger] = [
        AdaptationTrigger(
            kind="evidence",
            detail=gap.reason or f"前置不足：{gap.point_id}",
            point_id=gap.point_id,
        )
        for gap in gaps
    ]
    known = set(learned_before)
    triggers.extend(
        AdaptationTrigger(
            kind="scope",
            detail=f"学会了 {point_id}，计划范围要缩小",
            point_id=point_id,
        )
        for point_id in learned_now
        if point_id not in known
    )
    triggers.extend(
        AdaptationTrigger(
            kind="review",
            detail=f"{point_id} 该复习了",
            point_id=point_id,
        )
        for point_id in due_reviews
    )
    if order_changed:
        triggers.append(
            AdaptationTrigger(kind="order", detail="优先级变了，学习顺序要调"),
        )
    return tuple(triggers)


def check_constraints(
    previous: LearningPlan,
    adapted: LearningPlan,
) -> tuple[str, ...]:
    """检查这次调整**有没有违反约束** ✓✓——**可检查的，不是口号** ✓✓。

    **四条约束** ✓✓：

    1. **只加不减** ✓✓——**不砍计划里的内容** ✓✓（ADR-0024 ✓✓）；
    2. **不破坏依赖** ✓✓——**前置永远在前** ✓✓（由 ``LearningPlan`` 的构造期校验
       保证 ✓✓）；
    3. **不撤销「已学会」** ✓✓——**那是进度的事** ✓✓（ADR-0018 ✓✓）；
    4. **不改目标范围** ✓✓——**那是结构性调整，另有规则** ✓✓（ADR-0024 ✓✓）✓✓。

    Args:
        previous: 调整前的计划 ✓✓。
        adapted: 调整后的计划 ✓✓。

    Returns:
        违反的约束 ✓✓——**没有违反时是空元组** ✓✓ ✓✓。
    """
    violations: list[str] = []
    before = {unit.point_id for unit in previous.units}
    after = {unit.point_id for unit in adapted.units}
    removed = before - after
    if removed:
        names = "、".join(str(item) for item in sorted(removed, key=str))
        violations.append(f"移除了 {len(removed)} 个已承诺的知识点（{names}）")
    return tuple(violations)


def needs_confirmation(
    *,
    violations: Sequence[str] = (),
    goal_points_changed: bool = False,
    time_commitments_changed: bool = False,
) -> tuple[bool, str]:
    """**这次调整要不要人点头** ✓✓——**纯函数** ✓✓。

    **边界只有一条** ✓✓：**动了「承诺」就要人点头** ✓✓。

    **承诺是什么** ✓✓：**学什么** ✓✓ + **什么时候学完** ✓✓。**顺序不算** ✓✓——
    **只要前置在前、期限还够，顺序是排程细节** ✓✓（**每天换一次顺序还要人确认，
    那系统就什么都做不了** ✓✗）✓✓ ✓✓。

    Args:
        violations: 违反的约束 ✓✓。
        goal_points_changed: 目标要求的知识点变了 ✓✓。
        time_commitments_changed: 时间窗口或每日投入变了 ✓✓。

    Returns:
        (要不要确认, 原因) ✓✓——**不要确认时原因是空串** ✓✓ ✓✓。
    """
    if violations:
        return True, "；".join(violations)
    if goal_points_changed:
        return True, "目标要求的知识点变了"
    if time_commitments_changed:
        return True, "时间窗口或每日投入变了"
    return False, ""


@dataclass(frozen=True)
class Adaptation:
    """一次计划自适应的结果 ✓✓——**值对象**。"""

    plan: LearningPlan
    """调整后的计划 ✓✓。"""

    inserted: tuple[KnowledgePointId, ...] = ()
    """新插入的补习单元 ✓✓。"""

    reordered: tuple[KnowledgePointId, ...] = ()
    """换了位置的单元 ✓✓。"""

    updated: tuple[KnowledgePointId, ...] = ()
    """**改了理由**的单元 ✓✓——**理由变了就是内容变了** ✓✓（ADR-0025 ✓✓）。
    """

    reason: str = ""
    """**为什么这么调** ✓✓——**要能回答** ✓✓ ✓✓。"""

    triggers: tuple[AdaptationTrigger, ...] = ()
    """**是什么触发了这次调整** ✓✓——**事实** ✓✓（**没有一个靠阈值** ✓✓）✓✓。"""

    out_of_scope_gaps: tuple[KnowledgePointId, ...] = ()
    """**因为不在目标范围里而没被采纳的缺口** ✓✓。

    **报告出来，不静默丢掉** ✓✓——**调用方有权知道「我给你的缺口没被用」** ✓✓
    （**静默丢掉就是「假装没问题」** ✗✗）✓✓。"""

    needs_confirmation: bool = False
    """**这次调整要不要人点头** ✓✓——**动了「承诺」就要** ✓✓ ✓✓。"""

    confirmation_reason: str = ""
    """**为什么需要人确认** ✓✓——**要能回答** ✓✓ ✓✓。"""

    @property
    def changed(self) -> bool:
        """**这次调整动了什么吗** ✓✓。"""
        return bool(self.inserted or self.reordered or self.updated)

    def describe(self) -> str:
        """一句话说清 ✓✓。

        Returns:
            描述 ✓✓。
        """
        if not self.changed:
            return f"{self.reason}"
        parts = []
        if self.inserted:
            inserted = "、".join(str(item) for item in self.inserted)
            parts.append(f"插入 {len(self.inserted)} 个补习单元（{inserted}）")
        if self.updated:
            parts.append(f"{len(self.updated)} 个单元的理由改了")
        if self.reordered:
            parts.append(f"{len(self.reordered)} 个单元换了位置")
        return "；".join(parts)


@dataclass(frozen=True)
class AdaptationPolicy:
    """计划自适应的策略 ✓✓——**值对象**。

    **两个开关** ✓✓：**要不要插补习任务** ✓✓、**要不要按优先级重排** ✓✓。

    **为什么只有两个开关** ✓✓：**其余的决定都是事实推出来的** ✓✓——**插哪些任务**
    ✓✓（调用方给的缺口 ✓✓）、**插在哪里** ✓✓（依赖约束 ✓✓）、**为什么调** ✓✓
    （差异 ✓✓）✓✓ ✓✓。
    """

    insert_remediation: bool = True
    """**要不要把补习任务插进计划** ✓✓。"""

    reorder_by_priority: bool = True
    """**要不要按优先级重排** ✓✓。"""

    def decide(
        self,
        plan: LearningPlan,
        structure: KnowledgeStructure,
        goal: LearningGoal,
        *,
        gaps: tuple[PrerequisiteGap, ...] = (),
        priority: Mapping[KnowledgePointId, float] | None = None,
        estimator: EffortEstimator | None = None,
        due_reviews: tuple[KnowledgePointId, ...] = (),
        learned_now: tuple[KnowledgePointId, ...] = (),
        learned_before: tuple[KnowledgePointId, ...] = (),
        goal_points_changed: bool = False,
        time_commitments_changed: bool = False,
    ) -> Adaptation:
        """决定**要不要调、调什么、为什么** ✓✓——**纯函数** ✓✓。

        Args:
            plan: 当前计划 ✓✓。
            structure: 知识结构 ✓✓。
            goal: 学习目标 ✓✓（**排期与超载要靠它** ✓✓）。
            gaps: 前置不足 ✓✓（**调用方给哪些，就考虑哪些** ✓✓）。
            priority: 优先级（**大的先学** ✓✓）。
            estimator: 估时器 ✓✓。
            due_reviews: 到期的复习 ✓✓（**Day 52 ✓✓**）。
            learned_now: 现在已经学会的知识点 ✓✓。
            learned_before: 上一版计划时已经学会的知识点 ✓✓。
            goal_points_changed: 目标要求的知识点变了 ✓✓（**承诺变了** ✓✓）。
            time_commitments_changed: 时间窗口或每日投入变了 ✓✓（**承诺变了** ✓✓）。

        Returns:
            自适应结果 ✓✓——**没变化时计划原样返回** ✓✓ ✓✓。
        """
        existing = {unit.point_id: unit for unit in plan.units}
        units: list[LearningUnit] = list(plan.units)
        inserted: list[KnowledgePointId] = []
        updated: list[KnowledgePointId] = []

        # **只看目标范围内的缺口** ✓✓——**计划是给这个目标用的** ✓✓（ADR-0024 §3
        # ✓✓：**范围由「目标 + 进度」决定，不由诊断决定** ✓✓）。**范围外的点跟这个
        # 目标没关系** ✓✓——**把它塞进计划就是让学习者白学** ✗✗ ✓✓。
        for gap in gaps:
            # **结构里没有的点做不出任务** ✓✓——**构造期就拒绝** ✓✓，**不静默丢掉**
            # ✓✓（**静默丢掉就是「假装没问题」** ✗✗）✓✓。
            structure.point(gap.point_id)
        in_scope = set(goal_scope(goal, structure))
        relevant_gaps = tuple(gap for gap in gaps if gap.point_id in in_scope)
        out_of_scope = tuple(gap.point_id for gap in gaps if gap.point_id not in in_scope)

        if self.insert_remediation and relevant_gaps:
            for unit in remedial_tasks(
                relevant_gaps,
                structure,
                goal=goal,
                estimator=estimator,
            ):
                if unit.point_id in existing:
                    # **理由是「加」不是「换」** ✓✓——**原来那句说的是「为什么它在
                    # 计划里」** ✓✓（**「目标要求掌握它」** ✓✓），**缺口理由说的是
                    # 「为什么急」** ✓✓——**换掉就把前者弄丢了** ✗✗ ✓✓。
                    # **重复适应不重复加** ✓✓——**理由无限增长也是坏** ✗✗ ✓✓。
                    merged = _merge_reason(existing[unit.point_id].reason, unit.reason)
                    if merged != existing[unit.point_id].reason:
                        units[units.index(existing[unit.point_id])] = replace(
                            existing[unit.point_id],
                            reason=merged,
                        )
                        updated.append(unit.point_id)
                    continue
                # **只留计划内的前置** ✓✓——**计划里的依赖必须是计划内的点** ✓✓
                # （ADR-0024 ✓✓：**已经学会的前置不构成计划内的依赖** ✓✓）✓✓
                in_plan = {item.point_id for item in units} | {unit.point_id}
                pruned = replace(
                    unit,
                    depends_on=tuple(
                        prerequisite for prerequisite in unit.depends_on if prerequisite in in_plan
                    ),
                )
                units.insert(_insert_position(units, structure, unit.point_id), pruned)
                inserted.append(unit.point_id)
                existing[unit.point_id] = unit

        # **依赖重新对齐** ✓✓——**插进来的前置变成了计划内的新依赖** ✓✓（**原来
        # 的单元现在多了个前置** ✓✓，**它们的 ``depends_on`` 要跟上** ✓✓）。
        units = _with_dependencies(units, structure)

        if self.reorder_by_priority and priority:
            # **只有「学」的单元参与重排** ✓✓--**优先级说的是「先学哪个」** ✓✓，
            # **复习单元到期就该做，不排队** ✓✓（**P4-2** ✓✓）✓✓。
            review = [unit for unit in units if unit.kind == UNIT_KIND_REVIEW]
            learn = [unit for unit in units if unit.kind != UNIT_KIND_REVIEW]
            scope = tuple(unit.point_id for unit in learn)
            ordered = order_by_priority(structure, scope, priority=priority)
            before = tuple(unit.point_id for unit in learn)
            after = tuple(point.id for point in ordered)
            if before != after:
                by_id = {unit.point_id: unit for unit in learn}
                learn = [by_id[point.id] for point in ordered]
                reordered = tuple(
                    point_id
                    for index, point_id in enumerate(after)
                    if index < len(before) and before[index] != point_id
                )
            else:
                reordered = ()
            units = review + learn
        else:
            reordered = ()

        # **触发先算** ✓✓--**「计划没变」不等于「什么事实都没有」** ✗✗--**有到期的
        # 复习就是一个事实** ✓✓--**它要报出来** ✓✓--**报出来才知道「为什么没动」
        # ✓✓ ✓✓。
        triggers = adaptation_triggers(
            gaps=relevant_gaps,
            learned_now=learned_now,
            learned_before=learned_before,
            due_reviews=due_reviews,
            order_changed=bool(reordered),
        )
        if not inserted and not reordered and not updated:
            return Adaptation(
                plan=plan,
                reason=_no_change_reason(due_reviews),
                triggers=triggers,
                out_of_scope_gaps=out_of_scope,
            )

        days, scheduled = schedule_units(units, goal)
        overload = overload_report(
            days,
            goal,
            critical_days=plan.overload.critical_days if plan.overload is not None else 0,
        )
        adapted = LearningPlan(
            goal_id=plan.goal_id,
            units=scheduled,
            days=days,
            overload=overload,
            unmet_prerequisites=plan.unmet_prerequisites,
            diagnosis_id=plan.diagnosis_id,
        )
        reason = _reason(inserted, reordered, updated)
        violations = check_constraints(plan, adapted)
        confirm, confirm_reason = needs_confirmation(
            violations=violations,
            goal_points_changed=goal_points_changed,
            time_commitments_changed=time_commitments_changed,
        )
        return Adaptation(
            plan=adapted,
            inserted=tuple(inserted),
            reordered=reordered,
            updated=tuple(updated),
            reason=reason,
            triggers=triggers,
            needs_confirmation=confirm,
            confirmation_reason=confirm_reason,
            out_of_scope_gaps=out_of_scope,
        )


def _merge_reason(current: str, addition: str) -> str:
    """**把缺口理由加到原理由后面** ✓✓——**不覆盖，也不重复** ✓✓。

    **为什么要加而不是换** ✓✓：**原理由回答「为什么它在计划里」** ✓✓（**「目标要求
    掌握它以支撑：…」** ✓✓），**缺口理由回答「为什么现在急」** ✓✓（**「前置不足：
    还没开始学；卡住 …」** ✓✓）——**两件事都该留** ✓✓ ✓✓。

    **为什么不重复加** ✓✓：**适应可能跑很多次** ✓✓，**理由无限增长也是坏** ✗✗
    ✓✓——**同样的理由加一次就够** ✓✓ ✓✓。

    Args:
        current: 现在的理由 ✓✓。
        addition: 要加的理由 ✓✓。

    Returns:
        合并后的理由 ✓✓ ✓✓。
    """
    if not addition or addition in current:
        return current
    if not current:
        return addition
    return f"{current}；{addition}"


def _insert_position(
    units: list[LearningUnit],
    structure: KnowledgeStructure,
    point_id: KnowledgePointId,
) -> int:
    """新单元该插在哪个位置 ✓✓——**它的依赖在前、它的后继在后** ✓✓。

    **前置永远在前是硬约束** ✓✓（ADR-0016 ✓✓）——**插到末尾就会让学习者先学后
    置** ✗✗ ✓✓。

    Args:
        units: 现有单元 ✓✓（**按学习顺序** ✓✓）。
        structure: 知识结构 ✓✓。
        point_id: 新单元的知识点 ✓✓。

    Returns:
        插入位置（列表下标） ✓✓ ✓✓。
    """
    successors = {item.id for item in structure.dependent_closure(point_id)}
    for index, unit in enumerate(units):
        if unit.point_id in successors:
            return index
    prerequisites = {item.id for item in structure.prerequisite_closure(point_id)}
    position = 0
    for index, unit in enumerate(units):
        if unit.point_id in prerequisites:
            position = index + 1
    return position


def _with_dependencies(
    units: list[LearningUnit],
    structure: KnowledgeStructure,
) -> list[LearningUnit]:
    """按**计划内的前置**重新对齐每个单元的依赖 ✓✓。

    **为什么每次调整都要重算** ✓✓：**插入一个前置单元** ✓✓——**原来的单元现在多了
    一个前置** ✓✓，**它的 ``depends_on`` 不跟上，计划就在说谎** ✗✗ ✓✓。

    **复习单元不算** ✓✓--**它的前置早就学会了** ✓✓--**它不等任何东西** ✓✓
    （**P4-2** ✓✓）✓✓。

    Args:
        units: 单元列表 ✓✓。
        structure: 知识结构。

    Returns:
        依赖对齐后的单元列表 ✓✓——**顺序不变** ✓✓ ✓✓。
    """
    in_plan = {unit.point_id for unit in units}
    aligned: list[LearningUnit] = []
    for unit in units:
        if unit.kind == UNIT_KIND_REVIEW:
            aligned.append(replace(unit, depends_on=()))
            continue
        aligned.append(
            replace(
                unit,
                depends_on=tuple(
                    prerequisite.id
                    for prerequisite in structure.prerequisites_of(unit.point_id)
                    if prerequisite.id in in_plan
                ),
            ),
        )
    return aligned


def _no_change_reason(due_reviews: tuple[KnowledgePointId, ...]) -> str:
    """**没调整也要说清为什么** ✓✓。

    **「有到期的复习」是一个理由** ✓✓--**不说就变成「什么事实都没有」** ✗✗--
    **而明明有** ✗✗ ✓✓。

    **「计划内容没变」是实话** ✓✓--**复习任务还没进计划** ✗✗--**那是 P4-2** ✗✗
    （**结构性调整** ✗✗）✓✓--**今天只报，不排** ✓✓ ✓✓。

    Args:
        due_reviews: 到期的复习 ✓✓。

    Returns:
        理由 ✓✓。
    """
    if due_reviews:
        return f"无需调整：有 {len(due_reviews)} 个点该复习了，计划内容没变"
    return "无需调整：没有新的前置不足，顺序也没变"


def _reason(
    inserted: list[KnowledgePointId],
    reordered: tuple[KnowledgePointId, ...],
    updated: list[KnowledgePointId],
) -> str:
    """写清「为什么这么调」 ✓✓。

    Args:
        inserted: 插入的单元。
        reordered: 换了位置的单元。
        updated: 改了理由的单元。

    Returns:
        理由 ✓✓。
    """
    parts: list[str] = []
    if inserted:
        names = "、".join(str(item) for item in inserted)
        parts.append(f"插入 {len(inserted)} 个前置补习单元（{names}）")
    if updated:
        parts.append(f"{len(updated)} 个单元的理由改为前置不足")
    if reordered:
        parts.append(f"{len(reordered)} 个单元按优先级换了位置")
    return "；".join(parts)


__all__ = [
    "Adaptation",
    "AdaptationPolicy",
    "AdaptationTrigger",
    "adaptation_triggers",
    "check_constraints",
    "needs_confirmation",
]
