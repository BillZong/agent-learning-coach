"""学习看板--**把散在各处的事实凑成一屏** ✓✓。

**为什么需要它** ✓✓--**界面不该自己拼** ✗✗：**「接下来做什么」要跨进度、计划
与薄弱点** ✓✓，**那是判断** ✗✗--**判断在应用层** ✓✓（ADR-0015 ✓✓）✓✓。

**它只做编排** ✓✓--**不发明规则** ✓✓：

- **进度是事实** ✓✓--**从进度仓储读** ✓✓；
- **掌握度是现算的** ✓✓--**由证据算出** ✓✓（ADR-0026 ✓✓），**不落库** ✓✓；
- **薄弱点是规则的结果** ✓✓--**规则在领域层** ✓✓（``core.learning.weakness``
  ✓✓），**这里只调用** ✓✓；
- **计划与变更是事实** ✓✓--**版本在版本仓储里** ✓✓；
- **「下一个该学哪个」是现算的** ✓✓--**计划是快照，进度会往前走** ✓✓
  （``next_unit`` ✓✓）✓✓；
- **到期复习是算出来的** ✓✓--**从复习历史与进度算** ✓✓--**但「现在」由调用方
  给** ✓✓（ADR-0053 ✓✓）✓✓。

**它不预测** ✗✗--**「以后会怎样」没有证据** ✗✗（ADR-0023 ✓✓）✓✓。
**它不下判断式的结论** ✗✗--**「你落后了」这种话不进看板** ✗✗--**只说下一步**
✓✓ ✓✓。

**它不替计划排期** ✗✗--**复习单元排在哪儿** ✗✗--**那是计划的事** ✗✗（**P4-2**
✓✓--**复习单元进计划了** ✓✓）✓✓--**看板只报事实，不发明排期** ✓✓--**同一个
顺序不能放两处** ✓✓（ADR-0015 ✓✓）✓✓。

**「该复习的」与「计划里的复习单元」不是同一个事实** ✗✗ ✗✗--**前者是到期这件事**
✓✓，**后者是计划排了什么** ✓✓--**各说各的** ✓✓ ✓✓。

**「不知道」是显示得出来的一等状态** ✓✓--**没有证据就没有掌握度** ✓✓，
**不是 0** ✗✗（ADR-0023 ✓✓）✓✓。
"""

from __future__ import annotations

from dataclasses import dataclass, field

from agent_learning_coach.core.application.mastery import (
    MasteryHistorySource,
    MasteryRecord,
    MasterySource,
)
from agent_learning_coach.core.application.review import DueReviewSource
from agent_learning_coach.core.application.weakness import WeaknessService
from agent_learning_coach.core.application.workflow import NotFoundError
from agent_learning_coach.core.learning.domain import (
    CourseId,
    GoalId,
    KnowledgePointId,
    LearnerId,
)
from agent_learning_coach.core.learning.mastery import MasterySample
from agent_learning_coach.core.learning.planning import next_unit
from agent_learning_coach.core.learning.progress import LearningProgress, LearningState
from agent_learning_coach.core.learning.review import ReviewTask
from agent_learning_coach.core.learning.versions import (
    PlanChange,
    PlanVersion,
    current_plan_version,
    plan_change_history,
    plan_versions,
)
from agent_learning_coach.core.learning.weakness import Weakness
from agent_learning_coach.core.storage.protocols import (
    CourseRepository,
    GoalRepository,
    PlanVersionRepository,
    ProgressRepository,
)

_NEXT_STEP_UNIT = "unit"
"""**下一步是计划里的一个单元** ✓✓。"""

_NEXT_STEP_WEAKNESS = "weakness"
"""**下一步是补一个薄弱点** ✓✓。"""

_NEXT_STEP_DONE = "done"
"""**没有待学的了** ✓✓。"""

_NEXT_STEP_EMPTY = "empty"
"""**还没有可说的** ✓✓--**什么都没有的时候要说「没有」** ✓✓，
**不能拿一个空计划冒充「都学会了」** ✗✗ ✓✓。"""


@dataclass(frozen=True)
class DashboardNextStep:
    """「接下来做什么」--**一条建议** ✓✓。

    **它只有四种** ✓✓：**按计划学** ✓✓、**补薄弱点** ✓✓、**都学完了** ✓✓、
    **还没有可说的** ✓✓。**没有第五种** ✗✗--**不预测、不评价、不排序人生** ✗✗
    ✓✓。
    """

    kind: str
    """四种之一 ✓✓：``unit`` / ``weakness`` / ``done`` / ``empty`` ✓✓。"""

    point_id: KnowledgePointId | None = None
    """建议学的知识点 ✓✓；没有具体对象时为空 ✓✓。"""

    title: str = ""
    """知识点名称 ✓✓--**「k-closure」没人看得懂** ✓✓ ✓✓。"""

    detail: str = ""
    """人话说明 ✓✓--**为什么是它** ✓✓。"""

    estimated_minutes: int | None = None
    """预计投入分钟数 ✓✓；不知道时为空 ✓✓。"""

    day: int | None = None
    """排在第几天 ✓✓；**没有排期时为空** ✓✓--**硬排一个「第 0 天」是假精度**
    ✗✗ ✓✓。"""

    unit_kind: str = "learn"
    """**这个单元是「学」还是「复习」** ✓✓--**复习的点是到期的** ✗✗ ✗✗ ✓✓。

    **它不改变下一步的种类** ✓✓--**下一步仍然是「按计划走」** ✓✓--**只是内容
    不一样** ✗✗ ✓✓（**P4-2** ✓✓）✓✓。
    """


@dataclass(frozen=True)
class DashboardPoint:
    """一个知识点在看板上的样子 ✓✓。

    **状态是事实** ✓✓（**来自进度** ✓✓），**掌握度是解读** ✓✓（**来自证据**
    ✓✓）--**两者放一行是因为它们说的不是一回事** ✓✓，**不是同一个事实放两处**
    ✗✗ ✓✓。
    """

    point_id: KnowledgePointId
    """知识点标识 ✓✓。"""

    title: str = ""
    """知识点名称 ✓✓。"""

    state: LearningState = "not_started"
    """学习状态 ✓✓--**由迁移历史派生** ✓✓ ✓✓。"""

    mastery: float | None = None
    """掌握度估计 ✓✓；**没有证据时为空** ✓✓--**「不知道」不是 0** ✓✓ ✓✓。"""

    certainty: float | None = None
    """确信度 ✓✓；**没有估计时为空** ✓✓ ✓✓。"""

    evidence: tuple[str, ...] = ()
    """依据 ✓✓--**凭什么这么说** ✓✓（ADR-0058 ✓✓）✓✓。"""

    weak: bool = False
    """是不是薄弱点 ✓✓。"""

    urgency: float | None = None
    """紧急度 ✓✓；**不是薄弱点时为空** ✓✓ ✓✓。"""

    blocked_by: tuple[KnowledgePointId, ...] = ()
    """也弱的前置 ✓✓--**它的弱是症状** ✓✓ ✓✓。"""

    blocking: tuple[KnowledgePointId, ...] = ()
    """它卡住了哪些点 ✓✓--**补好它能解锁什么** ✓✓ ✓✓。"""

    history: tuple[MasterySample, ...] = ()
    """**掌握度曲线** ✓✓--**时间维度** ✓✓。

    **每一步都是「截至那一刻」的估计** ✓✓--**没有证据时是空的** ✓✓--**「不知道」
    不是一条零线** ✗✗（ADR-0023 ✓✓）✓✓。

    **它是解读不是事实** ✓✓--**同一批证据永远得到同一条曲线** ✓✓（纯函数 ✓✓）✓✓。
    """


@dataclass(frozen=True)
class DashboardView:
    """一屏看板 ✓✓--**读模型** ✓✓。

    **它不是事实** ✗✗--**它是把事实拼起来的样子** ✓✓--**所以它不落库** ✓✓
    （ADR-0026 ✓✓）✓✓。
    """

    learner_id: LearnerId
    """学习者标识 ✓✓。"""

    course_id: CourseId
    """课程标识 ✓✓。"""

    goal_id: GoalId | None = None
    """目标标识 ✓✓；**没给目标时为空** ✓✓--**看板不替学习者选目标** ✗✗ ✓✓。"""

    next_step: DashboardNextStep = field(
        default_factory=lambda: DashboardNextStep(kind=_NEXT_STEP_EMPTY, detail="还没有学习记录。")
    )
    """「接下来做什么」 ✓✓。"""

    points: tuple[DashboardPoint, ...] = ()
    """各知识点的进度与掌握情况 ✓✓。"""

    weaknesses: tuple[Weakness, ...] = ()
    """薄弱点 ✓✓--**按根因优先、紧急度降序** ✓✓（领域层排好的 ✓✓）✓✓。"""

    plan: PlanVersion | None = None
    """当前计划版本 ✓✓；**没有计划时为空** ✓✓ ✓✓。"""

    changes: tuple[PlanChange, ...] = ()
    """计划变更历史 ✓✓--**按历史顺序** ✓✓ ✓✓。"""

    titles: tuple[tuple[KnowledgePointId, str], ...] = ()
    """知识点 → 名字 ✓✓--**给解释用** ✓✓--**「k-closure」没人看得懂** ✓✓ ✓✓。"""

    due_reviews: tuple[ReviewTask, ...] = ()
    """**到期该复习的点** ✓✓--**按到期时刻排** ✓✓ ✓✓。

    **空的有两种意思** ✓✓--**看 ``reviews_at`` 才分得清** ✓✓：**``reviews_at``
    有值而这里是空** ✓✓--**真的没有到期** ✓✓；**``reviews_at`` 是空的** ✓✓--
    **没问过** ✓✓--**那是「不知道」，不是「没有到期」** ✓✓（ADR-0023 ✓✓）✓✓。
    """

    reviews_at: float | None = None
    """**这些复习是按哪个时刻算的** ✓✓--**为空表示没问过** ✓✓--**「不知道」
    是一等状态** ✓✓（ADR-0023 ✓✓）✓✓。"""


@dataclass
class DashboardService:
    """学习看板的用例服务 ✓✓。"""

    progresses: ProgressRepository
    """进度仓储 ✓✓--**进度是事实** ✓✓。"""

    mastery: MasterySource
    """掌握度的来源 ✓✓--**接口是接缝** ✓✓（ADR-0038 ✓✓）✓✓。"""

    weaknesses: WeaknessService
    """薄弱点识别 ✓✓--**规则在领域层** ✓✓，**这里只调用** ✓✓ ✓✓。"""

    courses: CourseRepository | None = None
    """课程仓储 ✓✓（可选 ✓✓）--**知识点清单从课程来** ✓✓。"""

    goals: GoalRepository | None = None
    """目标仓储 ✓✓（可选 ✓✓）--**校验目标存在** ✓✓。"""

    plans: PlanVersionRepository | None = None
    """计划版本仓储 ✓✓（可选 ✓✓）--**没有它就没有计划段** ✓✓ ✓✓。"""

    history: MasteryHistorySource | None = None
    """**掌握度曲线的来源** ✓✓（可选 ✓✓）--**不给就没有时间维度** ✓✓。

    **窄端口** ✓✓--**看板不自己算曲线** ✗✗--**那是掌握度模型的活** ✓✓ ✓✓。
    """

    reviews: DueReviewSource | None = None
    """**到期复习的来源** ✓✓--**窄端口** ✓✓--**跟自适应问的是同一个问题**
    ✓✓（**端口让它们问同一个问题** ✓✓）✓✓。

    **不给就没有复习段** ✓✓--**看板不自己算复习** ✗✗--**那是复习服务的活**
    ✓✓ ✓✓。
    """

    async def view(
        self,
        *,
        learner_id: LearnerId,
        course_id: CourseId,
        goal_id: GoalId | None = None,
        now: float | None = None,
    ) -> DashboardView:
        """凑出一屏看板 ✓✓。

        **目标可以不给** ✓✓--**不给就只看板级的部分** ✓✓（进度、掌握度、薄弱点
        ✓✓），**不给计划段** ✓✓--**看板不替学习者选目标** ✗✗ ✓✓。

        **时刻可以不给** ✓✓--**不给就不问到期复习** ✓✓--**看板说「不知道」，
        不说「没有到期」** ✓✓（ADR-0023 ✓✓）✓✓。

        Args:
            learner_id: 学习者标识 ✓✓。
            course_id: 课程标识 ✓✓。
            goal_id: 目标标识 ✓✓；不给时为空 ✓✓。
            now: 当前时刻（epoch 秒） ✓✓--**不给就不知道有没有到期的复习** ✓✓
                --**由调用方传入** ✓✓--**领域层与应用层都不读时钟** ✓✓
                （ADR-0053 ✓✓）✓✓。

        Returns:
            看板 ✓✓。

        Raises:
            NotFoundError: 给了目标但它不存在 ✓✓。
        """
        await self._check_goal(goal_id)

        titles, course_points = await self._course_points(course_id)

        record = await self.progresses.load(learner_id, course_id)
        progress = record.value if record is not None else None
        learned = (
            tuple(item.point_id for item in progress.points if item.state == "learned")
            if progress is not None
            else ()
        )

        point_ids = _merge_points(course_points, progress, learned)
        records = await self.mastery.mastery(
            learner_id=learner_id,
            course_id=course_id,
            points=point_ids,
        )
        by_point = {item.point_id: item for item in records}

        found = await self.weaknesses.detect(
            learner_id=learner_id,
            course_id=course_id,
            points=point_ids,
        )
        weak_by_point = {item.point_id: item for item in found}

        histories = await self._history(learner_id, course_id, point_ids)

        points = tuple(
            _to_dashboard_point(
                point_id=point_id,
                title=titles.get(point_id, str(point_id)),
                record=by_point.get(point_id),
                weakness=weak_by_point.get(point_id),
                history=histories.get(point_id, ()),
            )
            for point_id in point_ids
        )

        plan, changes = await self._plan(goal_id)

        due_reviews, reviews_at = await self._due_reviews(learner_id, course_id, now)

        return DashboardView(
            learner_id=learner_id,
            course_id=course_id,
            goal_id=goal_id,
            next_step=_next_step(
                plan=plan,
                weaknesses=found,
                learned=learned,
                titles=titles,
                has_progress=progress is not None,
            ),
            points=points,
            weaknesses=found,
            plan=plan,
            changes=changes,
            titles=tuple(titles.items()),
            due_reviews=due_reviews,
            reviews_at=reviews_at,
        )

    async def _history(
        self,
        learner_id: LearnerId,
        course_id: CourseId,
        point_ids: tuple[KnowledgePointId, ...],
    ) -> dict[KnowledgePointId, tuple[MasterySample, ...]]:
        """**取掌握度曲线** ✓✓--**没有来源就什么都没有** ✓✓ ✓✓。

        **没有来源不是「曲线是空的」** ✗✗--**是「没有这一段」** ✓✓--**接口上它
        仍然是一个空列表** ✓✓--**读的人分不出「没给曲线」与「没有证据」** ✗✗--
        **所以要么给来源，要么不给** ✗✗--**这里选了后者** ✓✓（**看板的其它可选段
        也是这么做的** ✓✓）✓✓。

        Args:
            learner_id: 学习者标识 ✓✓。
            course_id: 课程标识 ✓✓。
            point_ids: 关心的知识点 ✓✓。

        Returns:
            知识点 → 曲线 ✓✓。
        """
        if self.history is None or not point_ids:
            return {}
        found = await self.history.history(
            learner_id=learner_id,
            course_id=course_id,
            points=point_ids,
        )
        return {item.point_id: item.samples for item in found}

    async def _check_goal(self, goal_id: GoalId | None) -> None:
        """目标不存在要说清楚 ✓✓。

        **不给目标时不管** ✓✓--**看板不替学习者选目标** ✗✗ ✓✓。

        Args:
            goal_id: 目标标识 ✓✓；不给时为空 ✓✓。

        Raises:
            NotFoundError: 目标不存在 ✓✓。
        """
        if goal_id is None or self.goals is None:
            return
        if await self.goals.load(goal_id) is None:
            raise NotFoundError(f"目标 {goal_id} 不存在")

    async def _course_points(
        self,
        course_id: CourseId,
    ) -> tuple[dict[KnowledgePointId, str], tuple[KnowledgePointId, ...]]:
        """课程的知识点清单与标题 ✓✓。

        **没有课程记录时清单是空的** ✓✓--**看板不编知识点** ✗✗ ✓✓。

        Args:
            course_id: 课程标识 ✓✓。

        Returns:
            知识点 → 标题的映射 ✓✓，与知识点顺序 ✓✓。
        """
        if self.courses is None:
            return {}, ()
        record = await self.courses.load(course_id)
        if record is None:
            return {}, ()
        structure = record.value.structure
        titles = {point.id: point.title for point in structure.points}
        return titles, tuple(point.id for point in structure.points)

    async def _plan(
        self,
        goal_id: GoalId | None,
    ) -> tuple[PlanVersion | None, tuple[PlanChange, ...]]:
        """目标的当前计划与变更历史 ✓✓。

        Args:
            goal_id: 目标标识 ✓✓；不给时为空 ✓✓。

        Returns:
            当前版本与变更历史 ✓✓。
        """
        if goal_id is None or self.plans is None:
            return None, ()
        stored = await self.plans.list_for_goal(goal_id)
        versions = [record.value for record in stored]
        current = current_plan_version(versions, goal_id=goal_id)
        history = plan_change_history(plan_versions(versions, goal_id=goal_id))
        return current, history

    async def _due_reviews(
        self,
        learner_id: LearnerId,
        course_id: CourseId,
        now: float | None,
    ) -> tuple[tuple[ReviewTask, ...], float | None]:
        """**到期该复习的点** ✓✓--**问复习服务，不自己算** ✓✓。

        **没给时刻就不问** ✓✓--**没有时刻就没有「到期」这回事** ✗✗--**问了
        只能问出一个假的答案** ✗✗--**所以这一段是「不知道」** ✓✓（ADR-0023 ✓✓）
        ✓✓。

        Args:
            learner_id: 学习者标识 ✓✓。
            course_id: 课程标识 ✓✓。
            now: 当前时刻（epoch 秒） ✓✓；不给时为空 ✓✓。

        Returns:
            到期的复习任务与**算它们的时刻** ✓✓--**时刻为空就是没问过** ✓✓ ✓✓。
        """
        if self.reviews is None or now is None:
            return (), None
        tasks = await self.reviews.due(learner_id, course_id, now=now)
        return tasks, now


def _merge_points(
    course_points: tuple[KnowledgePointId, ...],
    progress: LearningProgress | None,
    learned: tuple[KnowledgePointId, ...],
) -> tuple[KnowledgePointId, ...]:
    """把三处提到的知识点合成一份清单 ✓✓。

    **为什么要合** ✓✓--**课程清单是「应该有的」** ✓✓，**进度是「已经有的」**
    ✓✓--**两者不一定一样** ✓✓--**看板不能因为课程清单缺一个就把它藏起来** ✗✗
    ✓✓ ✓✓。

    Args:
        course_points: 课程里的知识点 ✓✓。
        progress: 学习进度 ✓✓。
        learned: 已学会的知识点 ✓✓。

    Returns:
        知识点清单 ✓✓--**课程顺序在前** ✓✓，**其余追加在后** ✓✓ ✓✓。
    """
    ordered: list[KnowledgePointId] = list(course_points)
    seen = set(ordered)
    extra: list[KnowledgePointId] = []
    if progress is not None:
        for item in progress.points:
            if item.point_id not in seen:
                seen.add(item.point_id)
                extra.append(item.point_id)
    for point_id in learned:
        if point_id not in seen:
            seen.add(point_id)
            extra.append(point_id)
    return tuple(ordered) + tuple(extra)


def _to_dashboard_point(
    *,
    point_id: KnowledgePointId,
    title: str,
    record: MasteryRecord | None,
    weakness: Weakness | None,
    history: tuple[MasterySample, ...] = (),
) -> DashboardPoint:
    """把掌握记录与薄弱点合成一行 ✓✓。

    **掌握度没有就是没有** ✓✓--**不拿 0 填** ✗✗（ADR-0023 ✓✓）✓✓。

    Args:
        point_id: 知识点标识 ✓✓。
        title: 知识点名称 ✓✓。
        record: 掌握记录 ✓✓；没有时为空 ✓✓。
        weakness: 薄弱点 ✓✓；不是薄弱点时为空 ✓✓。
        history: **掌握度曲线** ✓✓；没有时为空 ✓✓。

    Returns:
        看板的一行 ✓✓。
    """
    return DashboardPoint(
        point_id=point_id,
        title=title,
        state="not_started" if record is None else record.state,
        mastery=None if record is None else record.mastery,
        certainty=None if record is None else record.certainty,
        evidence=() if record is None else record.evidence,
        weak=weakness is not None,
        urgency=None if weakness is None else weakness.urgency,
        blocked_by=() if weakness is None else weakness.blocked_by,
        blocking=() if weakness is None else weakness.blocking,
        history=history,
    )


def _next_step(
    *,
    plan: PlanVersion | None,
    weaknesses: tuple[Weakness, ...],
    learned: tuple[KnowledgePointId, ...],
    titles: dict[KnowledgePointId, str],
    has_progress: bool,
) -> DashboardNextStep:
    """定「接下来做什么」 ✓✓。

    **规则只有四条** ✓✓：

    1. **有计划就按计划走** ✓✓--**计划是学习者的承诺** ✓✓--**取第一个没学会的**
       ✓✓（``next_unit`` ✓✓）；
    2. **没有计划但有薄弱点就补最急的** ✓✓--**根因优先** ✓✓；
    3. **都学完了就说都学完了** ✓✓；
    4. **什么都没有就说「还没有」** ✓✓--**不拿空计划冒充「都学会了」** ✗✗ ✓✓。

    Args:
        plan: 当前计划版本 ✓✓；没有时为空 ✓✓。
        weaknesses: 薄弱点 ✓✓。
        learned: 已学会的知识点 ✓✓。
        titles: 知识点标题 ✓✓。
        has_progress: 有没有学习记录 ✓✓。

    Returns:
        下一步 ✓✓。
    """
    if plan is not None:
        unit = next_unit(plan.plan, learned=learned)
        if unit is not None:
            return DashboardNextStep(
                kind=_NEXT_STEP_UNIT,
                point_id=unit.point_id,
                title=unit.title,
                detail=unit.reason,
                estimated_minutes=unit.estimated_minutes,
                day=unit.day,
                unit_kind=unit.kind,
            )
        return DashboardNextStep(
            kind=_NEXT_STEP_DONE,
            detail="计划里的知识点都学会了——可以定下一个目标了。",
        )

    if weaknesses:
        root = next((item for item in weaknesses if item.is_root_cause), weaknesses[0])
        return DashboardNextStep(
            kind=_NEXT_STEP_WEAKNESS,
            point_id=root.point_id,
            title=titles.get(root.point_id, str(root.point_id)),
            detail=root.explain(titles),
        )

    if has_progress:
        return DashboardNextStep(kind=_NEXT_STEP_DONE, detail="没有待补的知识点了。")

    return DashboardNextStep(
        kind=_NEXT_STEP_EMPTY,
        detail="还没有学习记录——做一次诊断就能排出来。",
    )


__all__ = [
    "DashboardNextStep",
    "DashboardPoint",
    "DashboardService",
    "DashboardView",
]
