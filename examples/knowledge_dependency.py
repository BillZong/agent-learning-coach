"""知识依赖分析：**谁依赖谁、有多深、加一条会不会成环**。

四段演示：

1. **学习顺序** —— `requires` 决定的拓扑序 ✓✓；
2. **直接后继 vs 传递后继** ✓✓ —— **出度是「这个点有多基础」的度量** ✓✓；
3. **依赖深度** ✓✓ —— **拓扑分层** ✓✓，**深度大的点不能早学** ✓✓；
4. **成环检查** ✓✓ —— **给内容作者用** ✓✓，**检查与构造走同一条路** ✓✓。
"""

from __future__ import annotations

from agent_learning_coach.core.learning import (
    KnowledgePoint,
    KnowledgePointId,
    KnowledgeRelation,
    KnowledgeStructure,
)


def _point(point_id: str, title: str) -> KnowledgePoint:
    """构造一个知识点。

    Args:
        point_id: 标识。
        title: 标题。

    Returns:
        知识点 ✓。
    """
    return KnowledgePoint(id=KnowledgePointId(point_id), title=title)


def _relation(kind: str, source: str, target: str) -> KnowledgeRelation:
    """构造一条关系。

    Args:
        kind: 种类。
        source: 起点。
        target: 终点。

    Returns:
        关系 ✓。
    """
    return KnowledgeRelation(
        kind=kind,  # type: ignore[arg-type]
        source=KnowledgePointId(source),
        target=KnowledgePointId(target),
    )


STRUCTURE = KnowledgeStructure(
    points=(
        _point("k-async", "异步与事件循环"),
        _point("k-closure", "闭包"),
        _point("k-scope", "作用域"),
        _point("k-arrow", "箭头函数"),
        _point("k-module", "模块化"),
    ),
    relations=(
        _relation("requires", "k-closure", "k-scope"),
        _relation("requires", "k-arrow", "k-scope"),
        _relation("requires", "k-async", "k-closure"),
    ),
)


def main() -> None:
    """跑一遍依赖分析的演示。"""
    print("=== 1. 学习顺序 ===\n")
    for index, point in enumerate(STRUCTURE.order(), start=1):
        print(f"  {index}. {point.title}")
    print()
    print("（**`requires` 决定顺序** ✓✓——**`source` 必须先掌握 `target`** ✓✓）")
    print("（**并列按声明顺序** ✓✓——**结果确定** ✓✓）\n")

    print("=== 2. 直接后继 vs 传递后继 ===\n")
    direct = STRUCTURE.direct_dependents(KnowledgePointId("k-scope"))
    closure = STRUCTURE.dependent_closure(KnowledgePointId("k-scope"))
    print(f"  直接依赖「作用域」的：{'、'.join(point.title for point in direct)}")
    print(f"  传递依赖「作用域」的：{'、'.join(point.title for point in closure)}")
    print()
    print("（**直接后继 = 出度** ✓✓——**被越多点直接依赖，它越是绕不开的地基** ✓✓）")
    print("（**文献里出度比入度更适合度量重要性** ✓✓：**入度是自己能定的，出度是别人")
    print("  定的** ✓✓）\n")

    print("=== 3. 依赖深度 ===\n")
    for point in STRUCTURE.order():
        depth = STRUCTURE.dependency_depth(point.id)
        print(f"  · {point.title}：深度 {depth}")
    print()
    print("（**深度 = 最长前置链** ✓✓——**这就是拓扑分层** ✓✓）")
    print("（**深度大的点不能早学** ✓✓——**它的前置还没到位** ✓✓）\n")

    print("=== 4. 成环检查 ===\n")
    ok = STRUCTURE.check_relation(_relation("requires", "k-module", "k-scope"))
    print(f"  「模块化」依赖「作用域」→ {ok or '可以加 ✓✓'}")
    cycle = STRUCTURE.check_relation(_relation("requires", "k-scope", "k-async"))
    print(f"  「作用域」依赖「异步」→ {cycle}")
    print()
    print("（**检查与构造走同一条路** ✓✓——**真的去构造一次** ✓✓，**让构造器自己报错**")
    print("  ✓✓——**不会出现「检查说行、构造说不行」** ✓✗ ✓✓）")
    print("（**错误信息直接给出环路径** ✓✓——**「有环」没人能修** ✓✓）")


if __name__ == "__main__":
    main()
