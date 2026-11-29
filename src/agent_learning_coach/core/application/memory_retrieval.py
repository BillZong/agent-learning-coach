"""相关记忆的召回——「该带哪些记忆进这一轮」。

**这不是检索，是取舍**。RegulaTutor（arXiv:2610.13399）把这件事说得很清楚：
「retrieving relevant records does not by itself specify how those records should
guide teaching」——**找得到不等于该用** ✓✓。而且它把「累积的学习者信息」与
「送进这一次模型调用的上下文」分开：后者是一个 **bounded retrieval view**（有
界的检索视图）✓✓。本模块就是那个视图的构造器 ✓。

**四条规则，全部是确定性的**（不调模型、不猜）：

1. **先分类，再判相关性**。语义记忆（事实）→ 进**画像**；情节与程序记忆 → 进
   **相关笔记** ✓。混在一起画像就会被情节记忆污染 ✓。
2. **作用域匹配**：记忆的 ``scope`` 指向本轮相关的知识点（焦点 + 前置）→ 相关 ✓；
   指向别的知识点 → 不相关 ✓。
3. **过期判定**：对某个知识点的**负面判断**（``weakness``），而那个知识点**已经
   学会** → **过期，丢掉** ✓✓。这是 RegulaTutor 的那条提醒：「过去的错误仍是
   有效观察，但学习者已经克服之后还去补这个错误就不合适了」——**记录的生命周期
   与解读的生命周期要分开管** ✓✓✓。
4. **有界**：笔记有上限 ✓。几十轮闲聊能把预算吃光，记忆也一样 ✓。

**每一份取舍都留痕**：丢掉的记忆带**原因**一起返回 ✓——不然没人知道为什么
这次上下文变短了 ✓（与 Day 32 的「如实报告丢掉什么」同一个原则 ✓）。
"""

from __future__ import annotations

from dataclasses import dataclass

from agent_learning_coach.core.application.mastery import MasteryRecord
from agent_learning_coach.core.learning.domain import KnowledgePointId
from agent_learning_coach.core.memory.store import MemoryStore
from agent_learning_coach.core.memory.types import LearnerProfile, Memory

SUPERSEDED_KINDS: tuple[str, ...] = ("weakness",)
"""会被「已经学会」推翻的类别。

**只有对某个知识点的负面判断会过期** ✓——「闭包是弱点」在闭包学会之后就是
过期的解读 ✓；而「上周在闭包这里卡住」是**经历**，即使学会了也仍是发生过的事 ✓✓
（记录留着，解读过期——两者分开管 ✓）。
"""


@dataclass(frozen=True)
class MemoryRelevance:
    """一条记忆与本轮的相关性判定。

    **带原因** ✓——「为什么带它」「为什么丢它」都要能回答 ✓。
    """

    memory: Memory
    """这条记忆。"""

    relevant: bool
    """是否相关。"""

    reason: str
    """判定理由。"""

    def render(self) -> str:
        """渲染成一行。

        Returns:
            一行描述。
        """
        mark = "带" if self.relevant else "丢"
        return f"[{mark}] {self.memory.kind}：{self.memory.content}（{self.reason}）"


@dataclass(frozen=True)
class MemoryView:
    """送进模型的那份记忆。

    **有界** ✓——累积的记忆在外面，这里只有这一轮用得上的那部分 ✓✓。
    """

    profile: LearnerProfile
    """学习者画像（由语义记忆聚合而成 ✓）。"""

    notes: tuple[Memory, ...] = ()
    """与本轮相关的记忆（情节 / 程序）✓。"""

    dropped: tuple[MemoryRelevance, ...] = ()
    """被丢掉的记忆与原因 ✓。"""

    notes_reasons: tuple[str, ...] = ()
    """每条笔记被带上的原因（与 ``notes`` 一一对应 ✓）。"""

    def render(self) -> str:
        """渲染成上下文段落。

        Returns:
            多行文本。没有笔记时返回空字符串。
        """
        if not self.notes:
            return ""
        lines = ["## 关于这个学习者的相关记忆"]
        lines.extend(
            f"- [{memory.kind}] {memory.content}（{reason}）"
            for memory, reason in zip(self.notes, self.notes_reasons, strict=True)
        )
        return "\n".join(lines)

    def report(self) -> str:
        """渲染取舍报告——**为什么带、为什么丢** ✓。

        Returns:
            多行文本。
        """
        lines = ["记忆取舍："]
        lines.extend(
            f"  [带] {memory.content}（{reason}）"
            for memory, reason in zip(self.notes, self.notes_reasons, strict=True)
        )
        lines.extend(f"  [丢] {item.memory.content}（{item.reason}）" for item in self.dropped)
        return "\n".join(lines)


@dataclass(frozen=True)
class MemoryRetriever:
    """相关记忆的召回器。

    **它只做取舍，不做解释** ✓——「这些证据该怎么教」是模型与教学策略的事
    （RegulaTutor 的那条提醒 ✓）。
    """

    store: MemoryStore
    """记忆存储。"""

    limit: int = 5
    """笔记上限。**有界的检索视图** ✓✓。"""

    async def recall(
        self,
        *,
        subject: str,
        points: tuple[KnowledgePointId, ...] = (),
        focus_title: str = "",
        mastery: tuple[MasteryRecord, ...] = (),
    ) -> MemoryView:
        """召回与本轮相关的记忆。

        Args:
            subject: 学习者标识。
            points: 本轮相关的知识点（焦点 + 前置）✓。
            focus_title: 当前焦点知识点的标题（标题不全局唯一，因此只对焦点生效）✓。
            mastery: 掌握记录，用来判断某条解读是否**过期** ✓。

        Returns:
            记忆视图（含被丢掉的记忆与原因 ✓）。
        """
        memories = await self.store.find(subject=subject)
        semantic = tuple(item for item in memories if item.memory_type == "semantic")
        profile = LearnerProfile.from_memories(list(semantic))

        relevant_ids = {str(point_id) for point_id in points}
        mastered = {str(record.point_id) for record in mastery if record.is_learned}

        notes: list[Memory] = []
        notes_reasons: list[str] = []
        dropped: list[MemoryRelevance] = []

        for memory in memories:
            if memory.memory_type == "semantic":
                continue
            judgement = self._judge(
                memory,
                relevant_ids=relevant_ids,
                focus_title=focus_title,
                mastered=mastered,
            )
            if judgement.relevant:
                if len(notes) >= self.limit:
                    dropped.append(
                        MemoryRelevance(
                            memory=memory,
                            relevant=False,
                            reason=f"超出笔记上限（{self.limit} 条）",
                        ),
                    )
                    continue
                notes.append(memory)
                notes_reasons.append(judgement.reason)
            else:
                dropped.append(judgement)

        return MemoryView(
            profile=profile,
            notes=tuple(notes),
            notes_reasons=tuple(notes_reasons),
            dropped=tuple(dropped),
        )

    def _judge(
        self,
        memory: Memory,
        *,
        relevant_ids: set[str],
        focus_title: str,
        mastered: set[str],
    ) -> MemoryRelevance:
        """判定一条记忆与本轮的相关性。

        Args:
            memory: 记忆。
            relevant_ids: 本轮相关知识点的标识集合。
            focus_title: 当前焦点知识点的标题。
            mastered: 已学会的知识点的标识集合。

        Returns:
            判定（含理由）。
        """
        scope = memory.scope.strip()
        if not scope:
            return MemoryRelevance(
                memory=memory,
                relevant=True,
                reason="通用规则，不限知识点",
            )
        if memory.kind in SUPERSEDED_KINDS and scope in mastered:
            # **过期判定排在作用域匹配之前** ✓——学会了之后再拿「弱点」讲一遍
            # 就是在教一个已经不成立的解读 ✓✓
            return MemoryRelevance(
                memory=memory,
                relevant=False,
                reason=f"该知识点已经学会，这条「{memory.kind}」的解读已过期",
            )
        if scope in relevant_ids:
            return MemoryRelevance(
                memory=memory,
                relevant=True,
                reason="作用域是本轮相关的知识点",
            )
        if focus_title and scope == focus_title:
            return MemoryRelevance(
                memory=memory,
                relevant=True,
                reason="作用域是当前焦点知识点",
            )
        return MemoryRelevance(
            memory=memory,
            relevant=False,
            reason="作用域不是本轮相关的知识点",
        )


__all__ = [
    "SUPERSEDED_KINDS",
    "MemoryRelevance",
    "MemoryRetriever",
    "MemoryView",
]
