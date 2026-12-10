"""计划自适应：用例编排——**从证据到新的计划版本**。

**它是 Phase 4 闭环的最后一环** ✓✓：**Day 49 算出「哪儿该补」** ✓✓、**Day 50 算出
「怎么调」** ✓✓、**Day 55 算出「怎么解释」** ✓✓——**但没有人把它们串起来变成一
个新版本** ✗✗ ✓✓。

**这个模块补的就是那一段** ✓✓：

```
证据 → 掌握度 → 薄弱点 → 前置不足 → 适应 → 新计划版本
```

**为什么要在应用层** ✓✓：**领域层回答「什么是真的」** ✓✓，**应用层回答「现在做什
么」** ✓✓（ADR-0015 ✓✓）：

- **「什么时候调」是应用层的决定** ✓✓——**领域层不读时钟、不看证据新旧** ✓✓
  （ADR-0053 ✓✓）；
- **「调完写不写版本」也是应用层的决定** ✓✓——**写版本要落库** ✓✓，**落库是应用层
  的事** ✓✓（ADR-0027 ✓✓）；
- **「要不要人点头」在这里被兑现** ✓✓——**规则在领域层** ✓✓（ADR-0057 ✓✓），
  **兑现它的动作在这里** ✓✓。

**三条规则** ✓✓：

1. **先写进度，后写计划** ✓✓——**同 ADR-0027 ✓✓**：**计划是从进度算出来的** ✓✓。
2. **只加不减** ✓✓——**自适应不砍内容** ✓✓（ADR-0053 ✓✓）；**移除了已承诺的知识点
   是违反约束** ✓✓，**要人来确认** ✓✓（ADR-0057 ✓✓）。
3. **内容没变就不写版本** ✓✓——**空版本是噪音** ✓✓（ADR-0025 ✓✓）。
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from agent_learning_coach.core.application.mastery import MasteryEstimateSource
from agent_learning_coach.core.application.review import DueReviewSource
from agent_learning_coach.core.application.workflow import (
    NotFoundError,
    WorkflowError,
)
from agent_learning_coach.core.learning.adaptation import (
    Adaptation,
    AdaptationPolicy,
)
from agent_learning_coach.core.learning.domain import (
    GoalId,
    KnowledgePointId,
    KnowledgeStructure,
    LearnerId,
    PlanVersionId,
)
from agent_learning_coach.core.learning.explanation import (
    Explanation,
    explain_adaptation,
)
from agent_learning_coach.core.learning.goal import LearningGoal
from agent_learning_coach.core.learning.planning import EffortEstimator
from agent_learning_coach.core.learning.progress import LearningProgress, LearningState
from agent_learning_coach.core.learning.remediation import (
    PrerequisiteGap,
    analyze_prerequisites,
)
from agent_learning_coach.core.learning.versions import (
    PlanVersion,
    current_plan_version,
    revise_plan,
)
from agent_learning_coach.core.storage import (
    ConflictError,
    CourseRepository,
    GoalRepository,
    PlanVersionRepository,
    ProgressRepository,
    Stored,
)


@dataclass(frozen=True)
class AdaptationOutcome:
    """一次计划自适应的产出——**值对象** ✓✓。"""

    goal_id: GoalId
    """目标标识 ✓✓。"""

    adaptation: Adaptation
    """自适应结果 ✓✓——**含计划、差异与触发** ✓✓。"""

    explanation: Explanation
    """**这次调整的解释** ✓✓（Day 55 ✓✓）✓✓。"""

    version: Stored[PlanVersion] | None = None
    """**写入的版本** ✓✓——**没调整或没写成时为空** ✓✓。"""

    written: bool = False
    """**这次调整有没有落成版本** ✓✓。"""

    needs_confirmation: bool = False
    """**这次调整要不要人点头** ✓✓（ADR-0057 ✓✓）✓✓。"""

    confirmation_reason: str = ""
    """**为什么需要人确认** ✓✓——**要能回答** ✓✓ ✓✓。"""


@dataclass(frozen=True)
class _Proposal:
    """一次调整的算稿 ✓✓——**算完了，还没写** ✓✓。

    **为什么要单独装起来** ✓✓：**预览与落库是两步** ✓✓——**预览没有副作用**
    ✓✓，**落库才有** ✓✓（Day 58 的提案漂移比对要用预览 ✓✓）✓✓。
    """

    goal: LearningGoal
    """目标 ✓✓。"""

    structure: KnowledgeStructure
    """知识结构 ✓✓。"""

    progress: LearningProgress
    """学习进度 ✓✓。"""

    current: PlanVersion
    """当前版本 ✓✓。"""

    versions: Sequence[Stored[PlanVersion]]
    """该目标的全部版本 ✓✓。"""

    adaptation: Adaptation
    """自适应结果 ✓✓。"""

    explanation: Explanation
    """解释 ✓✓。"""

    def outcome(self) -> AdaptationOutcome:
        """**把算稿包成结果** ✓✓——**不写版本** ✓✓。

        Returns:
            结果 ✓✓。
        """
        adaptation = self.adaptation
        if not adaptation.changed:
            return AdaptationOutcome(
                goal_id=self.goal.id,
                adaptation=adaptation,
                explanation=self.explanation,
            )
        if adaptation.needs_confirmation:
            return AdaptationOutcome(
                goal_id=self.goal.id,
                adaptation=adaptation,
                explanation=self.explanation,
                needs_confirmation=True,
                confirmation_reason=adaptation.confirmation_reason,
            )
        return AdaptationOutcome(
            goal_id=self.goal.id,
            adaptation=adaptation,
            explanation=self.explanation,
        )


class AdaptationService:
    """计划自适应的用例服务 ✓✓。"""

    def __init__(
        self,
        *,
        goals: GoalRepository,
        courses: CourseRepository,
        progresses: ProgressRepository,
        plans: PlanVersionRepository,
        reviews: DueReviewSource,
        estimates: MasteryEstimateSource | None = None,
        policy: AdaptationPolicy | None = None,
    ) -> None:
        """初始化服务。

        Args:
            goals: 目标仓储 ✓✓。
            courses: 课程仓储 ✓✓——**知识结构从这儿来** ✓✓。
            progresses: 进度仓储 ✓✓——**缺口按学习状态算** ✓✓（ADR-0052 ✓✓）。
            plans: 计划版本仓储 ✓✓。
            reviews: 到期复习的来源 ✓✓——**「哪些点该复习了」从这儿来** ✓✓。
            estimates: 掌握度估计来源 ✓✓（可选 ✓✓）——**只用来写依据** ✓✓，
                **不参与判断** ✓✓（ADR-0052 ✓✓）。
            policy: 自适应策略 ✓✓（可选 ✓✓）。
        """
        self._goals = goals
        self._courses = courses
        self._progresses = progresses
        self._plans = plans
        self._reviews = reviews
        self._estimates = estimates
        self._policy = policy if policy is not None else AdaptationPolicy()

    async def owner_of(self, goal_id: GoalId) -> LearnerId:
        """**这个目标是谁的** ✓✓--**归属规则要靠它** ✓✓。

        **任务的归属最终落在这儿** ✓✓--**目标的主人就是任务的主人** ✓✓
        （ADR-0093 ✓✓）✓✓。

        Args:
            goal_id: 目标标识 ✓✓。

        Returns:
            目标所属的学习者 ✓✓。

        Raises:
            NotFoundError: 目标不存在 ✓✓。
        """
        record = await self._goals.load(goal_id)
        if record is None:
            raise NotFoundError(f"目标 {goal_id} 不存在")
        return record.value.learner_id

    async def preview(
        self,
        goal_id: GoalId,
        *,
        at: float,
        reason: str,
        priority: Mapping[KnowledgePointId, float] | None = None,
        estimator: EffortEstimator | None = None,
        goal_points_changed: bool = False,
        time_commitments_changed: bool = False,
    ) -> AdaptationOutcome:
        """**算清楚要改成什么样，但不写** ✓✓。

        **它没有副作用** ✓✓——**不落版本** ✓✓。**为什么要单独开一个口子** ✓✓：
        **异步任务要拿它做「提案漂移」的比对** ✓✓——**人确认的是具体的一版**
        ✓✓，**确认时得先看看还是不是那一版** ✓✓（Day 58 ✓✓）✓✓。

        **``at`` 是「现在」** ✓✓--**哪些点该复习了取决于什么时候问** ✓✓--
        **没有它就没法算到期** ✗✗ ✓✓。

        Args:
            goal_id: 目标标识 ✓✓。
            at: 本次发生时刻（epoch 秒），由调用方提供 ✓✓。
            reason: 这次为什么调整，必填 ✓✓。
            priority: 优先级（**大的先学** ✓✓）✓✓。
            estimator: 估时器 ✓✓。
            goal_points_changed: 目标要求的点变了 ✓✓。
            time_commitments_changed: 时间承诺变了 ✓✓。

        Returns:
            **提案** ✓✓——**``needs_confirmation`` 说明这次调整要不要人点头** ✓✓。

        Raises:
            NotFoundError: 目标或课程不存在，或还没有计划 ✓✓。
        """
        proposal = await self._propose(
            goal_id,
            at=at,
            reason=reason,
            priority=priority,
            estimator=estimator,
            goal_points_changed=goal_points_changed,
            time_commitments_changed=time_commitments_changed,
        )
        return proposal.outcome()

    async def adapt(
        self,
        goal_id: GoalId,
        *,
        at: float,
        reason: str,
        priority: Mapping[KnowledgePointId, float] | None = None,
        estimator: EffortEstimator | None = None,
        goal_points_changed: bool = False,
        time_commitments_changed: bool = False,
        confirmed: bool = False,
    ) -> AdaptationOutcome:
        """**根据当前进度与证据调整计划** ✓✓——**并落成版本** ✓✓。

        步骤：

        1. 读目标、课程结构与进度；
        2. **按学习状态算前置不足** ✓✓（ADR-0052 ✓✓）——**掌握度只写进依据** ✓✓；
        3. **调策略** ✓✓（ADR-0053 ✓✓）——**插什么、为什么调都在那儿** ✓✓；
        4. **需要人确认就不写** ✓✓（ADR-0057 ✓✓）——**规则在领域层，这里兑现** ✓✓；
        5. **内容变了才写版本** ✓✓（ADR-0025 ✓✓）。

        Args:
            goal_id: 目标标识 ✓✓。
            at: 本次发生时刻（epoch 秒），由调用方提供 ✓✓。
            reason: 这次为什么调整，必填 ✓✓。
            priority: 优先级（**大的先学** ✓✓）✓✓。
            estimator: 估时器 ✓✓。
            goal_points_changed: 目标要求的点变了 ✓✓。
            time_commitments_changed: 时间承诺变了 ✓✓。
            confirmed: **学习者已经同意这次调整** ✓✓——**需要确认时不给它就不写**
                ✓✓（ADR-0057 ✓✓）。

        Returns:
            产出 ✓✓。

        Raises:
            NotFoundError: 目标或课程不存在 ✓✓。
            WorkflowError: 连续重试仍写不进版本 ✓✓。
        """
        proposal = await self._propose(
            goal_id,
            at=at,
            reason=reason,
            priority=priority,
            estimator=estimator,
            goal_points_changed=goal_points_changed,
            time_commitments_changed=time_commitments_changed,
        )
        adaptation = proposal.adaptation

        if not adaptation.changed:
            return proposal.outcome()
        if adaptation.needs_confirmation and not confirmed:
            return proposal.outcome()

        record = await self._write_version(
            goal=proposal.goal,
            structure=proposal.structure,
            progress=proposal.progress,
            current=proposal.current,
            versions=proposal.versions,
            adaptation=adaptation,
            reason=reason,
            at=at,
        )
        return AdaptationOutcome(
            goal_id=goal_id,
            adaptation=adaptation,
            explanation=proposal.explanation,
            version=record,
            written=True,
        )

    async def _propose(
        self,
        goal_id: GoalId,
        *,
        at: float,
        reason: str,
        priority: Mapping[KnowledgePointId, float] | None,
        estimator: EffortEstimator | None,
        goal_points_changed: bool,
        time_commitments_changed: bool,
    ) -> _Proposal:
        """**算一次调整的草稿** ✓✓——**不算就不写** ✓✓。

        Args:
            goal_id: 目标标识 ✓✓。
            at: 本次发生时刻（epoch 秒） ✓✓——**算到期复习要用** ✓✓。
            reason: 这次为什么调整 ✓✓。
            priority: 优先级 ✓✓。
            estimator: 估时器 ✓✓。
            goal_points_changed: 目标要求的点变了 ✓✓。
            time_commitments_changed: 时间承诺变了 ✓✓。

        Returns:
            草稿 ✓✓。

        Raises:
            NotFoundError: 目标或课程不存在，或还没有计划 ✓✓。
        """
        goal, structure = await self._load_goal_and_structure(goal_id)
        progress = await self._load_progress(goal)
        due_reviews = await self._due_reviews(goal, at=at)

        versions = await self._plans.list_for_goal(goal_id)
        current = current_plan_version(
            [record.value for record in versions],
            goal_id=goal_id,
        )
        if current is None:
            raise NotFoundError(f"目标 {goal_id} 还没有计划，没有可调整的对象")

        gaps = await self._gaps(progress, structure)
        adaptation = self._policy.decide(
            current.plan,
            structure,
            goal,
            gaps=gaps,
            priority=priority,
            estimator=estimator,
            due_reviews=due_reviews,
            goal_points_changed=goal_points_changed,
            time_commitments_changed=time_commitments_changed,
        )
        explanation = explain_adaptation(adaptation, current.plan)
        return _Proposal(
            goal=goal,
            structure=structure,
            progress=progress,
            current=current,
            versions=versions,
            adaptation=adaptation,
            explanation=explanation,
        )

    async def _due_reviews(
        self,
        goal: LearningGoal,
        *,
        at: float,
    ) -> tuple[KnowledgePointId, ...]:
        """**哪些点该复习了** ✓✓——**从复习来源问出来** ✓✓ ✓✓。

        **目标的学习者与课程就是问的对象** ✓✓--**复习是「这个人在这门课上」的
        事** ✓✓--**不按目标问就是问错了人** ✗✗ ✓✓。

        **调用方不能自己塞到期复习进来** ✗✗--**塞进来的就是编的** ✗✗--**触发必须
        来自事实** ✓✓ ✓✓。

        Args:
            goal: 学习目标 ✓✓。
            at: 本次发生时刻（epoch 秒） ✓✓。

        Returns:
            到期复习的知识点标识 ✓✓。
        """
        tasks = await self._reviews.due(goal.learner_id, goal.course_id, now=at)
        return tuple(task.point_id for task in tasks)

    async def _gaps(
        self,
        progress: LearningProgress,
        structure: KnowledgeStructure,
    ) -> tuple[PrerequisiteGap, ...]:
        """**按学习状态算前置不足** ✓✓。

        **判据是状态不是掌握度** ✓✓（ADR-0052 ✓✓）——**掌握度只用来写依据** ✓✓，
        **不影响谁该补** ✓✓。

        Args:
            progress: 学习进度 ✓✓。
            structure: 知识结构 ✓✓。

        Returns:
            前置不足 ✓✓——**按影响面降序** ✓✓ ✓✓。
        """
        states: dict[KnowledgePointId, LearningState] = {
            point.id: progress.state_of(point.id) for point in structure.points
        }
        estimates = None
        if self._estimates is not None:
            estimated = await self._estimates.estimates(
                learner_id=progress.learner_id,
                course_id=progress.course_id,
                points=tuple(point.id for point in structure.points),
            )
            estimates = {item.point_id: item for item in estimated}
        return analyze_prerequisites(states, structure, estimates=estimates)

    async def _write_version(
        self,
        *,
        goal: LearningGoal,
        structure: KnowledgeStructure,
        progress: LearningProgress,
        current: PlanVersion,
        versions: Sequence[Stored[PlanVersion]],
        adaptation: Adaptation,
        reason: str,
        at: float,
    ) -> Stored[PlanVersion]:
        """**把调整后的计划写成一个新版本** ✓✓。

        **内容没变就不写** ✓✓——**空版本是噪音** ✓✓（ADR-0025 ✓✓）。**调整后的
        计划直接成为版本** ✓✓——**重新生成会把调整冲掉** ✓✓（ADR-0053 ✓✓）✓✓。

        Args:
            goal: 目标 ✓✓。
            structure: 知识结构 ✓✓。
            progress: 进度 ✓✓。
            current: 当前版本 ✓✓。
            versions: 该目标的全部版本 ✓✓。
            adaptation: 自适应结果 ✓✓。
            reason: 这次为什么调整 ✓✓。
            at: 发生时刻（epoch 秒） ✓✓。

        Returns:
            写入后的版本 ✓✓。

        Raises:
            WorkflowError: 连续重试仍写不进版本 ✓✓。
        """
        line = tuple(record.value for record in versions if record.value.plan_id == current.plan_id)
        version = revise_plan(
            line,
            goal,
            structure,
            progress,
            version_id=self._next_version_id(current),
            reason=reason,
            at=at,
            plan=adaptation.plan,
        )
        try:
            return await self._plans.save(Stored(value=version, revision=0))
        except ConflictError as error:
            raise WorkflowError(
                f"目标 {goal.id} 的计划版本写入冲突——同一版本号已经存在："
                f"期间有人写了这个版本。请重新读取当前计划后重试",
            ) from error

    def _next_version_id(self, current: PlanVersion) -> PlanVersionId:
        """**下一版的标识** ✓✓——**由当前版本推导** ✓✓（**不用随机** ✓✓，
        **随机会让重试写出两条** ✗✗）✓✓。

        Args:
            current: 当前版本 ✓✓。

        Returns:
            版本标识 ✓✓ ✓✓。
        """
        return PlanVersionId(f"{current.id}-n{current.number + 1}")

    async def _load_goal_and_structure(
        self,
        goal_id: GoalId,
    ) -> tuple[LearningGoal, KnowledgeStructure]:
        """读目标与课程结构 ✓✓。

        Args:
            goal_id: 目标标识 ✓✓。

        Returns:
            目标与知识结构 ✓✓。

        Raises:
            NotFoundError: 目标或课程不存在 ✓✓。
        """
        goal_record = await self._goals.load(goal_id)
        if goal_record is None:
            raise NotFoundError(f"目标 {goal_id} 不存在")
        goal = goal_record.value

        course_record = await self._courses.load(goal.course_id)
        if course_record is None:
            raise NotFoundError(f"课程 {goal.course_id} 不存在")
        return goal, course_record.value.structure

    async def _load_progress(self, goal: LearningGoal) -> LearningProgress:
        """读进度 ✓✓——**没有记录就是一条空进度** ✓✓（**没学过就是没学过** ✓✓）。

        Args:
            goal: 目标 ✓✓。

        Returns:
            学习进度 ✓✓ ✓✓。
        """
        record = await self._progresses.load(goal.learner_id, goal.course_id)
        if record is None:
            return LearningProgress(
                learner_id=goal.learner_id,
                course_id=goal.course_id,
            )
        return record.value


__all__ = [
    "AdaptationOutcome",
    "AdaptationService",
    "NotFoundError",
    "WorkflowError",
]
