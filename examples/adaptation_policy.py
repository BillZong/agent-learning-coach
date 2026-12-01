"""自适应策略：**什么时候调、调的时候不许做什么、什么时候要问人**。

四段演示：

1. **触发条件** ✓✓——**每一条都是事实** ✓✓，**没有一个靠阈值** ✓✓；
2. **调整约束** ✓✓——**可检查的，不是口号** ✓✓；
3. **人工确认边界** ✓✓——**动了「承诺」就要人点头** ✓✓；
4. **一次决定** ✓✓——**触发、约束、确认都在结果里** ✓✓ ✓✓。
"""

from __future__ import annotations

from agent_learning_coach.core.learning.adaptation import (
    adaptation_triggers,
    check_constraints,
    needs_confirmation,
)
from agent_learning_coach.core.learning.domain import KnowledgePointId
from agent_learning_coach.core.learning.remediation import PrerequisiteGap

CLOSURE = "k-closure"
SCOPE = "k-scope"


def _gap(point_id: str) -> PrerequisiteGap:
    """构造一个前置不足。

    Args:
        point_id: 知识点。

    Returns:
        前置不足 ✓。
    """
    return PrerequisiteGap(
        point_id=KnowledgePointId(point_id),
        blocks=(),
        impact=2,
        mastery=0.2,
        certainty=0.8,
        reason=f"前置不足：{point_id} 还没开始学；卡住 k-closure",
    )


def main() -> None:
    """跑一遍自适应策略的演示。"""
    print("=== 1. 触发条件 ===\n")
    triggers = adaptation_triggers(
        gaps=(_gap(SCOPE),),
        learned_now=(KnowledgePointId("k-module"),),
        learned_before=(),
        due_reviews=(KnowledgePointId("k-closure"),),
        order_changed=True,
    )
    for trigger in triggers:
        print(f"  · [{trigger.kind}] {trigger.detail}")
    print()
    print("（**四条触发** ✓✓：**证据 / 范围 / 复习 / 顺序** ✓✓）")
    print("（**每一条都是事实** ✓✓——**没有一个靠阈值** ✓✓）\n")

    print("=== 2. 调整约束 ===\n")
    print("  只加不减——不砍计划里的内容（ADR-0024 ✓✓）")
    print("  不破坏依赖——前置永远在前（ADR-0016 ✓✓）")
    print("  不撤销「已学会」——那是进度的事（ADR-0018 ✓✓）")
    print("  不改目标范围——那是结构性调整，另有规则（ADR-0024 ✓✓）")
    print()
    print("（**约束是可检查的** ✓✓——**不是口号** ✓✓）")
    print("（**「不破坏依赖」由计划构造期强制** ✓✓——**写不出来的计划根本构造不出来**")
    print("  ✓✓）\n")

    print("=== 3. 人工确认边界 ===\n")
    cases = (
        ("只插入与重排", needs_confirmation()),
        ("目标要求的知识点变了", needs_confirmation(goal_points_changed=True)),
        ("时间窗口或每日投入变了", needs_confirmation(time_commitments_changed=True)),
        ("移除了已承诺的知识点", needs_confirmation(violations=("移除了 1 个已承诺的知识点",))),
    )
    for label, (confirm, reason) in cases:
        mark = "要确认" if confirm else "不用问"
        print(f"  · {label} → {mark}" + (f"（{reason}）" if reason else ""))
    print()
    print("（**边界只有一条** ✓✓：**动了「承诺」就要人点头** ✓✓）")
    print("（**承诺 = 学什么 + 什么时候学完** ✓✓；**顺序不算** ✓✓——")
    print("  **只要前置在前、期限还够，顺序是排程细节** ✓✓）\n")

    print("=== 4. 一次决定 ===\n")
    print("  AdaptationPolicy().decide(...) 会一次给出：")
    print("    · 调了什么（插入 / 改理由 / 重排）")
    print("    · 为什么这么调")
    print("    · 是什么触发的")
    print("    · 要不要人点头，以及为什么")
    print()
    print("（**触发、约束、确认都在结果里** ✓✓——**「为什么调」与「要不要问人」都在**")
    print("  ✓✓）")
    print()
    print(f"（**约束检查是一个函数** ✓✓：{check_constraints.__name__} ✓✓）")


if __name__ == "__main__":
    main()
