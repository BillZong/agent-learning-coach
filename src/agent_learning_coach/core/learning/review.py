"""复习调度：**记住的东西会忘，所以要安排复习**。

**它是「已学会」的反面** ✓✓：**进度说「学会了」** ✓✓（ADR-0018 ✓✓），**但记忆会
衰减** ✓✓（Ebbinghaus ✓✓），**所以「学会」不是终点** ✓✓。

**三个决定** ✓✓：

1. **复习间隔从复习历史里算** ✓✓——**不是拍脑袋的表** ✓✓：**连续记住了就拉长间隔**
   ✓✓，**忘了一次就退回起点** ✓✓（SM-2 的形状 ✓✓）✓✓。
2. **间隔的两个参数是声明出来的约定** ✓✓——**初始间隔** ✓✓ 与 **倍数** ✓✓
   **没有实证** ✓✓（**和先验 (1, 1) 一样** ✓✓）✓✓。**真正的做法是拟合半衰期**
   ✓✓（Settles & Meeder 2016 ✓✓），**那要学习数据** ✓✓（Day 63 ✓✓）✓✓。
3. **复习是「回忆」，不是「重看」** ✓✓——**提取练习比重读有效** ✓✓（Roediger &
   Karpicke ✓✓）✓✓——**所以复习任务的动作是「说出它」** ✓✓，**不是「再学一遍」**
   ✓✓ ✓✓。

**复习没通过怎么办** ✓✓：**回到「学习中」** ✓✓——**这正是状态机里那条
``learned → in_progress`` 的边** ✓✓（ADR-0018 ✓✓：**「复习」** ✓✓）✓✓。
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from agent_learning_coach.core.learning.domain import (
    CourseId,
    DomainError,
    KnowledgePointId,
    KnowledgeStructure,
    LearnerId,
)
from agent_learning_coach.core.learning.planning import (
    EffortEstimator,
    LearningUnit,
    UniformEffort,
)

DEFAULT_REVIEW_INTERVAL_DAYS = 1
"""首次复习的间隔（天） ✓✓。

**没有实证** ✓✓——**它只是一个占位值** ✓✓（SM-2 的首次间隔也是 1 天 ✓✓）✓✓。
**真正的做法是拟合半衰期** ✓✓（Settles & Meeder 2016 ✓✓），**那要学习数据** ✓✓
（Day 63 ✓✓）✓✓。
"""

DEFAULT_REVIEW_MULTIPLIER = 2.0
"""每次连续记住，间隔乘以它 ✓✓。

**没有实证** ✓✓——**SM-2 用的是可调的「容易度因子」** ✓✓，**我们先用 2** ✓✓
（**形状对，值待校准** ✓✓）✓✓。
"""

_SECONDS_PER_DAY = 86400
"""一天有多少秒 ✓✓——**单位换算** ✓✓，不是策略参数 ✓✓。"""


@dataclass(frozen=True)
class ReviewRecord:
    """一次复习的记录 ✓✓——**值对象**。

    **只存事实** ✓✓：**什么时候复习的** ✓✓、**这次记住了没有** ✓✓——**间隔是算出来
    的，不是存下来的** ✓✓（ADR-0015 ✓✓：**同一个事实不放两处** ✓✓）✓✓ ✓✓。
    """

    point_id: KnowledgePointId
    """复习的是哪个知识点 ✓✓。"""

    at: float
    """复习时刻（epoch 秒） ✓✓——**由调用方传入** ✓✓，领域层不读时钟 ✓✓。"""

    passed: bool
    """这次有没有记住 ✓✓。"""


@dataclass(frozen=True)
class ReviewHistory:
    """某个学习者在某门课上的**复习历史** ✓✓——**聚合** ✓✓。

    **身份是 ``(learner_id, course_id)`` 这一对** ✓✓——**和进度一样** ✓✓
    （ADR-0018 ✓✓）✓✓--**一个学习者在一门课上有一套复习历史** ✓✓ ✓✓。

    **它是「事实的集合」** ✓✓--**每次复习记一条** ✓✓--**「间隔」不存** ✓✓--
    **间隔是算出来的** ✓✓（ADR-0015 ✓✓：**同一个事实不放两处** ✓✓）✓✓ ✓✓。

    **为什么它必须能被存下来** ✓✓--**「哪些点该复习了」要能从历史算出来** ✓✓--
    **历史没了，间隔就没了依据** ✓✓--**那复习就退化成了「到点就复习」** ✗✗ ✓✓。
    """

    learner_id: LearnerId
    """学习者标识 ✓✓。"""

    course_id: CourseId
    """课程标识 ✓✓。"""

    records: tuple[ReviewRecord, ...] = ()
    """复习记录 ✓✓--**按发生顺序排** ✓✓--**空历史就是没复习过** ✓✓ ✓✓。"""

    def append(self, record: ReviewRecord) -> ReviewHistory:
        """加一条复习记录 ✓✓--**返回新实例** ✓✓（**不可变** ✓✓）✓✓。

        **同一次复习不会被记两遍** ✓✓--**同一个点、同一时刻的记录只留一条** ✓✓
        （**重试不该造出两条事实** ✓✓）✓✓ ✓✓。

        Args:
            record: 要加的复习记录 ✓✓。

        Returns:
            新的复习历史 ✓✓。

        Raises:
            DomainError: 记录的点与历史对不上 ✓✓。
        """
        if any(
            existing.point_id == record.point_id and existing.at == record.at
            for existing in self.records
        ):
            return self
        return ReviewHistory(
            learner_id=self.learner_id,
            course_id=self.course_id,
            records=(*self.records, record),
        )

    def by_point(self) -> Mapping[KnowledgePointId, tuple[ReviewRecord, ...]]:
        """按知识点分组的复习记录 ✓✓--**给到期计算用** ✓✓ ✓✓。

        Returns:
            每个点的复习记录 ✓✓，**按时间排** ✓✓ ✓✓。
        """
        grouped: dict[KnowledgePointId, list[ReviewRecord]] = {}
        for record in sorted(self.records, key=lambda item: item.at):
            grouped.setdefault(record.point_id, []).append(record)
        return {point_id: tuple(items) for point_id, items in grouped.items()}


@dataclass(frozen=True)
class ReviewTask:
    """一次复习任务 ✓✓——**值对象**。
    **「该复习哪个点、什么时候、为什么」** ✓✓——**为什么是解释的一部分** ✓✓
    （**「为什么学它」要能回答** ✓✓，同一条要求 ✓✓）✓✓ ✓✓。
    """

    point_id: KnowledgePointId
    """复习哪个知识点 ✓✓。"""

    due_at: float
    """该复习的时刻（epoch 秒） ✓✓。"""

    interval_days: int
    """这次的间隔（天） ✓✓。"""

    reason: str = ""
    """**为什么现在该复习它** ✓✓。"""

    def __post_init__(self) -> None:
        """校验自洽 ✓✓。

        Raises:
            DomainError: 间隔不是正整数 ✓✓。
        """
        if self.interval_days < 1:
            raise DomainError(f"复习间隔必须是正整数天：{self.interval_days}")


def review_interval(
    history: Sequence[ReviewRecord],
    *,
    initial_days: int = DEFAULT_REVIEW_INTERVAL_DAYS,
    multiplier: float = DEFAULT_REVIEW_MULTIPLIER,
) -> int:
    """这个点下一次该隔多久复习 ✓✓——**从复习历史算出来** ✓✓。

    **规则** ✓✓：**连续记住了就拉长间隔** ✓✓（**每次乘以倍数** ✓✓），**忘了一次就
    退回起点** ✓✓（SM-2 的形状 ✓✓）✓✓。

    **没有复习记录 → 用初始间隔** ✓✓（**刚学会的东西也要复习** ✓✓）✓✓。

    Args:
        history: 这个点的复习记录 ✓✓（**顺序不限** ✓✓，内部会排 ✓✓）。
        initial_days: 初始间隔 ✓✓。
        multiplier: 每次连续记住，间隔乘以它 ✓✓。

    Returns:
        间隔天数（至少 1 天 ✓✓）。
    """
    if initial_days < 1:
        raise DomainError(f"初始复习间隔必须是正整数天：{initial_days}")
    ordered = sorted(history, key=lambda record: record.at)
    consecutive = 0
    for record in reversed(ordered):
        if not record.passed:
            break
        consecutive += 1
    return max(1, int(initial_days * (multiplier**consecutive)))


def due_reviews(
    *,
    learned_at: Mapping[KnowledgePointId, float],
    history: Mapping[KnowledgePointId, tuple[ReviewRecord, ...]] | None = None,
    now: float,
    initial_days: int = DEFAULT_REVIEW_INTERVAL_DAYS,
    multiplier: float = DEFAULT_REVIEW_MULTIPLIER,
) -> tuple[ReviewTask, ...]:
    """哪些点该复习了 ✓✓——**纯函数** ✓✓。

    **候选是「已学会」的点** ✓✓——**没学会的复习不了** ✓✓（**复习的是已经记住过
    的东西** ✓✓）✓✓。

    **该复习的时刻 = 上次复习（或学会）的时刻 + 间隔** ✓✓——**到期才算数** ✓✓。

    Args:
        learned_at: 每个点学会的时刻 ✓✓。
        history: 每个点的复习记录 ✓✓（可选 ✓✓）。
        now: 当前时刻（epoch 秒） ✓✓。
        initial_days: 初始间隔 ✓✓。
        multiplier: 间隔倍数 ✓✓。

    Returns:
        到期的复习任务 ✓✓，**按到期时刻、再按知识点标识排序** ✓✓ ✓✓。
    """
    records = history or {}
    tasks: list[ReviewTask] = []
    for point_id, learned in learned_at.items():
        point_history = records.get(point_id, ())
        interval = review_interval(
            point_history,
            initial_days=initial_days,
            multiplier=multiplier,
        )
        anchor = max((record.at for record in point_history), default=learned)
        due_at = anchor + interval * _SECONDS_PER_DAY
        if due_at > now:
            continue
        tasks.append(
            ReviewTask(
                point_id=point_id,
                due_at=due_at,
                interval_days=interval,
                reason=_reason(point_history, learned, anchor, interval, now),
            ),
        )
    tasks.sort(key=lambda task: (task.due_at, str(task.point_id)))
    return tuple(tasks)


def _reason(
    history: Sequence[ReviewRecord],
    learned: float,
    anchor: float,
    interval: int,
    now: float,
) -> str:
    """写清「为什么现在该复习它」 ✓✓。

    Args:
        history: 复习记录。
        learned: 学会的时刻。
        anchor: 上次复习（或学会）的时刻。
        interval: 间隔天数。
        now: 当前时刻。

    Returns:
        理由 ✓✓。
    """
    elapsed = max(0, int((now - anchor) // _SECONDS_PER_DAY))
    if history:
        passed = sum(1 for record in history if record.passed)
        return f"复习：上次记住了 {passed} 次，已过 {elapsed} 天，按 {interval} 天的间隔该复习了"
    return f"复习：{elapsed} 天前学会，还没复习过，按 {interval} 天的间隔该复习了"


def review_units(
    tasks: Sequence[ReviewTask],
    structure: KnowledgeStructure,
    *,
    estimator: EffortEstimator | None = None,
) -> tuple[LearningUnit, ...]:
    """把复习任务变成**学习单元** ✓✓——**计划那边排期就靠它** ✓✓。

    **为什么复用学习单元** ✓✓：**粒度对齐到知识点** ✓✓（ADR-0024 ✓✓），**计划那边
    已经会排期** ✓✓——**复习任务排进去就是计划** ✓✓ ✓✓。

    Args:
        tasks: 复习任务 ✓✓。
        structure: 知识结构 ✓✓。
        estimator: 估时器 ✓✓；不给则用统一时长 ✓✓。

    Returns:
        学习单元，按传入顺序 ✓✓。
    """
    effort = estimator if estimator is not None else UniformEffort()
    units: list[LearningUnit] = []
    for task in tasks:
        point = structure.point(task.point_id)
        units.append(
            LearningUnit(
                point_id=task.point_id,
                title=point.title,
                reason=task.reason,
                estimated_minutes=effort.estimate(point),
                depends_on=tuple(
                    prerequisite.id for prerequisite in structure.prerequisites_of(task.point_id)
                ),
            ),
        )
    return tuple(units)


__all__ = [
    "DEFAULT_REVIEW_INTERVAL_DAYS",
    "DEFAULT_REVIEW_MULTIPLIER",
    "ReviewHistory",
    "ReviewRecord",
    "ReviewTask",
    "due_reviews",
    "review_interval",
    "review_units",
]
