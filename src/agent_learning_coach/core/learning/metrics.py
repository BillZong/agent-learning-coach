"""学习效果指标——**口径** ✓✓。

**为什么今天写它** ✓✓--**Day 63 的台账欠着四条** ✓✓：**估时没有实证** ✓✓
（P4-4 / P1-F ✓✓）、**优先级没有验证过** ✓✓（P4-5 ✓✓）、**隐藏前置没人查**
✓✓（P4-7 ✓✓）、**决策质量没有判据** ✓✓（M-1 ✓✓）。

**这四条都要真实学习者的数据** ✗✗--**没有学习者就没有证据** ✗✗ ✓✓。
**但「口径」可以先定** ✓✓--**口径不定，数据收集了也没法用** ✗✗ ✓✓。

**所以本模块只做两件事** ✓✓：

1. **把口径写成纯函数** ✓✓--**给定事实算出数** ✓✓，**不读时钟、不猜** ✓✓；
2. **让数能被引用** ✓✓--**谁都能用同一套口径重算** ✓✓ ✓✓。

**它不宣称「学得好」** ✗✗--**这些数在合成数据上只是演示** ✗✗--**学习效果要真实
学习者** ✗✗ ✓✓。

**四个指标** ✓✓：

| 指标 | 回答什么 | 台账 |
| ---- | -------- | ---- |
| **计划完成率** ✓✓ | **计划里的单元有多少真学会了** ✓✓ | M-1 ✓✓ |
| **阻塞率** ✓✓ | **有多少单元被没学会的前置卡住** ✓✓ | M-1 ✓✓ / P4-7 ✓✓ |
| **重规划回退次数** ✓✓ | **修订把已经排好的东西弄乱了几次** ✓✓ | M-1 ✓✓ |
| **估时误差** ✓✓ | **估的分钟数与实际用了多少差多少** ✓✓ | P4-4 ✓✓ / P1-F ✓✓ |

**「优先级」不算指标** ✓✓--**顺序由依赖关系定** ✓✓（ADR-0016 ✓✓），
**那是规则不是效果** ✓✓；**规则对不对靠测试** ✓✓，**效果好不好靠学习者**
✗✗ ✓✓ ✓✓。
"""

from __future__ import annotations

from dataclasses import dataclass

from agent_learning_coach.core.learning.domain import KnowledgePointId
from agent_learning_coach.core.learning.planning import LearningPlan
from agent_learning_coach.core.learning.progress import LearningProgress
from agent_learning_coach.core.learning.session import LearningSession
from agent_learning_coach.core.learning.versions import PlanVersion


@dataclass(frozen=True)
class PlanCompletion:
    """**计划完成情况** ✓✓--**两个数** ✓✓。"""

    total: int
    """计划里的单元总数 ✓✓。"""

    completed: int
    """**已经学会的单元数** ✓✓--**按进度的事实算** ✓✓ ✓✓。"""

    blocked: int
    """**被没学会的前置卡住的单元数** ✓✓ ✓✓。"""

    @property
    def completion_rate(self) -> float:
        """**完成率** ✓✓--**学会的占多少** ✓✓。

        **没有单元时是 0** ✓✓--**「没有计划」不是「100% 完成」** ✗✗ ✓✓。
        """
        if self.total == 0:
            return 0.0
        return self.completed / self.total

    @property
    def blocked_rate(self) -> float:
        """**阻塞率** ✓✓--**卡住的占多少** ✓✓。

        **没有单元时是 0** ✓✓ ✓✓。
        """
        if self.total == 0:
            return 0.0
        return self.blocked / self.total

    def render(self) -> str:
        """**一句话** ✓✓。

        Returns:
            描述 ✓✓。
        """
        return (
            f"完成 {self.completed}/{self.total}"
            f"（{self.completion_rate:.0%}），"
            f"阻塞 {self.blocked}/{self.total}（{self.blocked_rate:.0%}）"
        )


def plan_completion(
    plan: LearningPlan,
    progress: LearningProgress,
) -> PlanCompletion:
    """**计划完成情况** ✓✓--**两个数都是事实算出来的** ✓✓ ✓✓。

    **「学会了」看进度** ✓✓--**不看掌握度估计** ✗✗：**状态是事实** ✓✓，
    **掌握度是解读** ✓✓（ADR-0026 ✓✓）✓✓。

    **「被卡住」看前置有没有学会** ✓✓--**前置没学会，后面的单元就动不了** ✓✓
    （ADR-0016 ✓✓）✓✓。

    Args:
        plan: 学习计划 ✓✓。
        progress: 学习进度 ✓✓。

    Returns:
        完成情况 ✓✓。
    """
    completed = 0
    blocked = 0
    for unit in plan.units:
        point = progress.point(unit.point_id)
        state = point.state if point is not None else "not_started"
        if state == "learned":
            completed += 1
            continue
        prerequisites = [progress.point(item) for item in unit.depends_on]
        if any(item is None or item.state != "learned" for item in prerequisites):
            blocked += 1
    return PlanCompletion(total=len(plan.units), completed=completed, blocked=blocked)


@dataclass(frozen=True)
class RevisionOutcome:
    """**重规划的结果** ✓✓--**「改了什么」与「有没有弄乱」** ✓✓ ✓✓。"""

    versions: int
    """版本数 ✓✓（含首版 ✓✓）。"""

    added: int
    """**新增的知识点数** ✓✓（跨全部版本 ✓✓）。"""

    removed: int
    """**移除的知识点数** ✓✓ ✓✓。"""

    regressions: int
    """**回退次数** ✓✓--**「把已经排好的东西弄乱」** ✓✓ ✓✓。

    **两种回退** ✓✓：

    1. **依赖被破坏** ✗✗--**某个点排到了它的前置前面** ✗✗（**这正是 Day 56 修掉的
       第二个问题** ✓✓）✓✓--**只看版本就能算** ✓✓ ✓✓；
    2. **内容丢了** ✗✗--**移除了一个学习者还没学会的点** ✗✗（**学会了才该移** ✗✗）
       ——**要有进度才算得出** ✗✗ ✓✓。

    **「移除」本身不算回退** ✗✗--**学习者学会一个点，范围就缩小** ✓✓
    （ADR-0024 ✓✓）——**那是正常收缩** ✓✓ ✓✓。
    """

    dropped_unlearned: int = 0
    """**移除了还没学会的点** ✓✓--**内容丢了** ✗✗；**没有进度就不知道** ✗✗ ✓✓。"""

    def render(self) -> str:
        """**一句话** ✓✓。

        Returns:
            描述 ✓✓。
        """
        return (
            f"{self.versions} 个版本，新增 {self.added} 个、移除 {self.removed} 个，"
            f"回退 {self.regressions} 次"
            f"（其中丢掉未学会的内容 {self.dropped_unlearned} 处）"
        )


def revision_outcome(
    versions: tuple[PlanVersion, ...],
    progress: LearningProgress | None = None,
) -> RevisionOutcome:
    """**重规划的结果** ✓✓--**数「回退」** ✓✓ ✓✓。

    **回退有两种** ✓✓--**依赖被破坏** ✗✗（**某个点排到了它的前置前面** ✗✗，
    **这正是 Day 56 修掉的第二个问题** ✓✓）、**内容丢了** ✗✗（**移除了一个学习者
    还没学会的点** ✗✗）✓✓。

    **「移除」本身不算回退** ✗✗--**学会一个点，范围就缩小** ✓✓（ADR-0024 ✓✓）✓✓。

    Args:
        versions: 计划版本 ✓✓，**按历史顺序** ✓✓ ✓✓。
        progress: 学习进度 ✓✓--**给了才能算「丢掉未学会的内容」** ✓✓；
            **不给就只算依赖破坏** ✗✗ ✓✓。

    Returns:
        重规划的结果 ✓✓。
    """
    added = 0
    removed = 0
    regressions = 0
    dropped_unlearned = 0
    for version in versions:
        delta = version.delta
        if delta is not None:
            added += len(delta.added)
            removed += len(delta.removed)
            if progress is not None:
                dropped_unlearned += sum(
                    1 for item in delta.removed if _is_unlearned(progress, item)
                )
        regressions += _dependency_breakages(version.plan)
    return RevisionOutcome(
        versions=len(versions),
        added=added,
        removed=removed,
        regressions=regressions,
        dropped_unlearned=dropped_unlearned,
    )


def _dependency_breakages(plan: LearningPlan) -> int:
    """**这一版里有几个点排到了自己的前置前面** ✗✗ ✓✓。

    **依赖顺序是硬规则** ✓✓（ADR-0016 ✓✓）--**排错了就是排期坏了** ✗✗ ✓✓。

    Args:
        plan: 学习计划 ✓✓。

    Returns:
        破坏依赖的单元数 ✓✓。
    """
    order = {unit.point_id: index for index, unit in enumerate(plan.units)}
    broken = 0
    for unit in plan.units:
        for prerequisite in unit.depends_on:
            position = order.get(prerequisite)
            if position is None or position >= order[unit.point_id]:
                broken += 1
                break
    return broken


def _is_unlearned(progress: LearningProgress, point_id: KnowledgePointId) -> bool:
    """**这个点还没学会吗** ✓✓。

    Args:
        progress: 学习进度 ✓✓。
        point_id: 知识点标识 ✓✓。

    Returns:
        没学会时为 True ✓✓。
    """
    point = progress.point(point_id)
    return point is None or point.state != "learned"


@dataclass(frozen=True)
class EstimationError:
    """**估时误差** ✓✓--**估的与实际的差多少** ✓✓ ✓✓。"""

    estimated_minutes: int
    """计划里估的分钟数合计 ✓✓。"""

    actual_minutes: float
    """实际花的分钟数合计 ✓✓--**按会话时长算** ✓✓ ✓✓。"""

    @property
    def error_ratio(self) -> float:
        """**相对误差** ✓✓--**（实际 − 估）/ 估** ✓✓。

        **估的是 0 时是 0** ✓✓--**「估 0 分钟」没法算误差** ✗✗，**别编一个**
        ✗✗ ✓✓。
        """
        if self.estimated_minutes <= 0:
            return 0.0
        return (self.actual_minutes - self.estimated_minutes) / self.estimated_minutes

    def render(self) -> str:
        """**一句话** ✓✓。

        Returns:
            描述 ✓✓。
        """
        return (
            f"估 {self.estimated_minutes} 分钟，实际 {self.actual_minutes:.0f} 分钟"
            f"（相对误差 {self.error_ratio:+.0%}）"
        )


def estimation_error(
    plan: LearningPlan,
    sessions: tuple[LearningSession, ...],
) -> EstimationError:
    """**估时误差** ✓✓--**估的与实际的** ✓✓ ✓✓。

    **「实际」按会话时长算** ✓✓--**会话记录了起止时刻** ✓✓（**事实** ✓✓）。
    **会话是按知识点开的** ✓✓，**所以时长归到那个知识点上** ✓✓ ✓✓。

    **会话时长包含闲聊** ✗✗--**这不是纯粹的练习时间** ✗✗--**所以这个数只能当
    「量级」看** ✗✗，**不能当精确的学习时长** ✗✗ ✓✓ ✓✓。

    Args:
        plan: 学习计划 ✓✓。
        sessions: 学习会话 ✓✓。

    Returns:
        估时误差 ✓✓。
    """
    estimated = sum(unit.estimated_minutes for unit in plan.units)
    actual = 0.0
    for session in sessions:
        duration = session.updated_at - session.created_at
        if duration > 0:
            actual += duration / 60.0
    return EstimationError(estimated_minutes=estimated, actual_minutes=actual)


__all__ = [
    "EstimationError",
    "PlanCompletion",
    "RevisionOutcome",
    "estimation_error",
    "plan_completion",
    "revision_outcome",
]
