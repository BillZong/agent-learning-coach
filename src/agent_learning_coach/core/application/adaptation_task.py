"""把「计划自适应」跑成一个异步任务 ✓✓。

**它接的是 P4-3** ✓✓——**「学习者侧的确认与控制」** ✓✓（Phase 4 验收 §5 ✓✓）：
**机制全有** ✓✓（**规则在 Day 54** ✓✓、**执行者在 Day 56** ✓✓），**但学习者
看不到、也没法说不** ✗✗——**没有入口** ✗✗ ✓✓。**这一段就是那个入口** ✓✓ ✓✓。

**为什么它值得做成异步任务** ✓✓：**它可能要等人** ✓✓——**「动了承诺就要人点
头」** ✓✓（ADR-0057 ✓✓），**人可能几小时后才看到** ✓✓；**HTTP 请求挂在那里等
不合理** ✗✗ ✓✓。

**它还多做了一件事** ✓✓：**提案漂移检测** ✓✓——**人确认的是具体的一版** ✓✓，
**确认的时候先看看还是不是那一版** ✓✓——**变了就重新问** ✓✓，**不能拿旧的确认
去批准新的提案** ✗✗ ✓✓。
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass

from agent_learning_coach.core.application.adaptation import AdaptationService
from agent_learning_coach.core.application.tasks import (
    ConfirmationDrifted,
    TaskOutcome,
    TaskPreparation,
    TaskReady,
    TaskWaiting,
)
from agent_learning_coach.core.learning.adaptation import Adaptation
from agent_learning_coach.core.learning.domain import DomainError, GoalId, LearnerId
from agent_learning_coach.core.tasks.types import (
    Task,
    TaskConfirmation,
    TaskResult,
)

ADAPTATION = "adaptation"
"""**这类任务的种类** ✓✓——**「按进度调整计划」** ✓✓ ✓✓。"""


@dataclass(frozen=True)
class AdaptationTaskHandler:
    """**把计划自适应跑成异步任务的处理器** ✓✓。

    **它调的是应用层的用例** ✓✓——**不是领域层的纯函数** ✓✓，
    **因为它要落库** ✓✓ ✓✓。
    """

    adaptation: AdaptationService
    """**自适应用例服务** ✓✓。"""

    async def owner_of(self, subject: str) -> LearnerId:
        """**这条任务的主体是目标标识** ✓✓--**任务归这个目标的主人** ✓✓。

        **归属规则住在处理器里** ✓✓--**只有处理器知道自己主体的形状** ✓✓
        （ADR-0093 ✓✓）✓✓。

        Args:
            subject: 目标标识 ✓✓。

        Returns:
            目标所属的学习者 ✓✓。

        Raises:
            NotFoundError: 目标不存在 ✓✓。
        """
        return await self.adaptation.owner_of(GoalId(subject))

    async def prepare(self, task: Task) -> TaskPreparation:
        """**算清楚这次要改成什么样** ✓✓。

        **要不要人点头是领域层的事** ✓✓——**这里只把结论翻译成任务事件** ✓✓
        ✓✓。

        Args:
            task: 任务 ✓✓——**``subject`` 是目标标识** ✓✓。

        Returns:
            **要么直接完成** ✓✓，**要么要等人确认** ✓✓ ✓✓。

        Raises:
            DomainError: 目标或计划不存在 ✓✓。
        """
        outcome = await self.adaptation.preview(
            GoalId(task.subject),
            at=self._at(task),
            reason=self._reason(task),
            goal_points_changed=self._flag(task, "goal_points_changed"),
            time_commitments_changed=self._flag(task, "time_commitments_changed"),
        )
        if outcome.needs_confirmation:
            return TaskWaiting(
                confirmation=TaskConfirmation(
                    id=f"confirm-{task.id}",
                    kind=ADAPTATION,
                    summary=outcome.adaptation.describe(),
                    changes=self._changes(outcome.adaptation),
                    reason=outcome.confirmation_reason,
                    fingerprint=proposal_fingerprint(outcome.adaptation),
                ),
            )
        return TaskReady()

    async def complete(
        self,
        task: Task,
        confirmation: TaskConfirmation | None,
    ) -> TaskOutcome:
        """**把调整落成版本** ✓✓。

        **两条路** ✓✓：

        - **有人点头** ✓✓--**先比指纹** ✓✓——**人确认的是具体的一版** ✓✓，
          **变了就重新问** ✓✓ ✓✓；
        - **不用人点头** ✓✓--**直接做** ✓✓--**「不需要确认」不等于「不需要做」**
          ✗✗ ✓✓。

        **不用人点头时 ``confirmed`` 给 ``False``** ✓✓--**万一现在又需要确认了，
        就不写** ✓✓--**宁可少写，不可乱写** ✓✓ ✓✓。

        Args:
            task: 任务 ✓✓。
            confirmation: **人确认的那一版提案** ✓✓--**不用人点头时是 ``None``**
                ✓✓ ✓✓。

        Returns:
            产出 ✓✓。

        Raises:
            ConfirmationDrifted: 提案变了 ✓✓。
        """
        if confirmation is None:
            return await self._apply(task, confirmed=False)
        probe = await self.adaptation.preview(
            GoalId(task.subject),
            at=self._at(task),
            reason=self._reason(task),
            goal_points_changed=self._flag(task, "goal_points_changed"),
            time_commitments_changed=self._flag(task, "time_commitments_changed"),
        )
        if probe.needs_confirmation:
            current = proposal_fingerprint(probe.adaptation)
            if current != confirmation.fingerprint:
                raise ConfirmationDrifted(
                    TaskConfirmation(
                        id=f"confirm-{task.id}",
                        kind=ADAPTATION,
                        summary=probe.adaptation.describe(),
                        changes=self._changes(probe.adaptation),
                        reason=probe.confirmation_reason,
                        fingerprint=current,
                    ),
                )
        return await self._apply(task, confirmed=True)

    async def _apply(self, task: Task, *, confirmed: bool) -> TaskOutcome:
        """**把调整落成版本** ✓✓。

        Args:
            task: 任务 ✓✓。
            confirmed: **学习者已经点头了吗** ✓✓。

        Returns:
            产出 ✓✓。
        """
        outcome = await self.adaptation.adapt(
            GoalId(task.subject),
            at=self._at(task),
            reason=self._reason(task),
            goal_points_changed=self._flag(task, "goal_points_changed"),
            time_commitments_changed=self._flag(task, "time_commitments_changed"),
            confirmed=confirmed,
        )
        if outcome.version is None:
            # **没写版本也要说清为什么** ✓✓--**「没有需要写入的调整」是一句话，
            # 但它得是真的** ✓✓--**到期复习这种「报了但没排」的情况要说出来** ✓✓
            # ✓✓。
            return TaskOutcome(message=outcome.adaptation.describe())
        return TaskOutcome(
            message=outcome.adaptation.describe(),
            result=TaskResult(
                kind="plan_version",
                id=str(outcome.version.value.id),
                summary=outcome.adaptation.describe(),
            ),
        )

    @staticmethod
    def _reason(task: Task) -> str:
        """**这次为什么调整** ✓✓——**必填** ✓✓。

        Args:
            task: 任务 ✓✓。

        Returns:
            理由 ✓✓。

        Raises:
            DomainError: 没给理由 ✓✓。
        """
        reason = str(task.payload.get("reason", "")).strip()
        if not reason:
            raise DomainError("调整计划要说理由")
        return reason

    @staticmethod
    def _flag(task: Task, key: str) -> bool:
        """**读一个布尔开关** ✓✓。

        Args:
            task: 任务 ✓✓。
            key: 开关名 ✓✓。

        Returns:
            开关的值 ✓✓。
        """
        return bool(task.payload.get(key, False))

    @staticmethod
    def _at(task: Task) -> float:
        """**这次调整的时刻** ✓✓——**没给就用任务创建的时刻** ✓✓。

        Args:
            task: 任务 ✓✓。

        Returns:
            时刻（epoch 秒）✓✓。
        """
        value = task.payload.get("at")
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            return task.created_at
        return float(value)

    @staticmethod
    def _changes(adaptation: Adaptation) -> tuple[str, ...]:
        """**逐条列出这次要改什么** ✓✓——**让人能看懂** ✓✓。

        Args:
            adaptation: 自适应结果 ✓✓。

        Returns:
            逐条说明 ✓✓。
        """
        changes: list[str] = []
        if adaptation.inserted:
            names = "、".join(str(item) for item in adaptation.inserted)
            changes.append(f"插入 {len(adaptation.inserted)} 个补习单元（{names}）")
        if adaptation.updated:
            changes.append(f"{len(adaptation.updated)} 个单元的理由改了")
        if adaptation.reordered:
            changes.append(f"{len(adaptation.reordered)} 个单元换了位置")
        if adaptation.out_of_scope_gaps:
            names = "、".join(str(item) for item in adaptation.out_of_scope_gaps)
            changes.append(f"范围外的缺口没有采纳（{names}）")
        return tuple(changes)


def proposal_fingerprint(adaptation: Adaptation) -> str:
    """**算出提案的指纹** ✓✓。

    **指纹覆盖提案的全部内容** ✓✓——**插了什么、改了什么、换了什么位置、理由
    是什么** ✓✓，**全变了指纹就变** ✓✓ ✓✓。

    **为什么要有它** ✓✓：**「确认的是具体的一版」** ✓✓——**没有指纹就只能说
    「同意这次调整」** ✗✗，**那一版变了也照样同意** ✗✗ ✓✓。

    Args:
        adaptation: 自适应结果 ✓✓。

    Returns:
        16 位十六进制指纹 ✓✓。
    """
    parts = [
        adaptation.reason,
        adaptation.confirmation_reason,
        str(adaptation.needs_confirmation),
        *(str(item) for item in adaptation.inserted),
        *(str(item) for item in adaptation.reordered),
        *(str(item) for item in adaptation.updated),
        *(str(item) for item in adaptation.out_of_scope_gaps),
    ]
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:16]


__all__ = [
    "ADAPTATION",
    "AdaptationTaskHandler",
    "proposal_fingerprint",
]
