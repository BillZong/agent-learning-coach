"""知识依赖分析的测试（Day 47）。

覆盖：**依赖查询** ✓✓（直接后继 ✓✓、依赖深度 ✓✓）、**循环依赖检查** ✓✓（能不能
加 ✓✓、原因与构造器一致 ✓✓）、**方向** ✓✓（**写反了会静默空掉** ✓✓）✓✓。
"""

from __future__ import annotations

import pytest

from agent_learning_coach.core.learning import (
    DomainError,
    KnowledgePoint,
    KnowledgePointId,
    KnowledgeRelation,
    KnowledgeStructure,
)


def _kp(point_id: str, title: str) -> KnowledgePoint:
    """构造一个知识点。

    Args:
        point_id: 标识。
        title: 标题。

    Returns:
        知识点 ✓。
    """
    return KnowledgePoint(id=KnowledgePointId(point_id), title=title)


def _rel(kind: str, source: str, target: str) -> KnowledgeRelation:
    """构造一条关系。

    Args:
        kind: 关系种类。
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


def _structure() -> KnowledgeStructure:
    """构造一个知识结构。

    **链**：k1 → k2 → k3（k2 依赖 k1 ✓✓，k3 依赖 k2 ✓✓）；**k4 是分叉** ✓✓
    （k2 与 k4 都依赖 k1 ✓✓）；**k5 没有前置** ✓✓。

    Returns:
        知识结构 ✓。
    """
    return KnowledgeStructure(
        points=(
            _kp("k5", "模块化"),
            _kp("k4", "箭头函数"),
            _kp("k3", "高阶函数"),
            _kp("k2", "闭包"),
            _kp("k1", "函数与作用域"),
        ),
        relations=(
            _rel("requires", "k3", "k2"),
            _rel("requires", "k2", "k1"),
            _rel("requires", "k4", "k1"),
        ),
    )


# --- 方向 ------------------------------------------------------------------


def test_the_requires_direction_is_source_needs_target() -> None:
    """**方向钉死** ✓✓——**`source` 必须先掌握 `target`** ✓✓。

    **写反了前置闭包会静默空掉** ✓✓——**所以这条要钉死** ✓✓ ✓✓。
    """
    structure = _structure()

    assert [str(item.id) for item in structure.prerequisites_of(KnowledgePointId("k2"))] == ["k1"]
    assert [str(item.id) for item in structure.prerequisite_closure(KnowledgePointId("k3"))] == [
        "k1",
        "k2",
    ]


def test_the_dependent_closure_is_the_other_direction() -> None:
    """**反向闭包是「谁依赖我」** ✓✓。"""
    structure = _structure()

    assert [str(item.id) for item in structure.dependent_closure(KnowledgePointId("k1"))] == [
        "k4",
        "k2",
        "k3",
    ]


# --- 直接依赖 --------------------------------------------------------------


def test_the_direct_dependents_are_the_ones_that_need_it() -> None:
    """**直接后继** ✓✓——**只一步，不传递** ✓✓。"""
    structure = _structure()

    dependents = structure.direct_dependents(KnowledgePointId("k1"))

    assert [str(item.id) for item in dependents] == ["k4", "k2"]


def test_a_leaf_has_no_direct_dependents() -> None:
    """**没有点依赖它 → 空** ✓✓。"""
    structure = _structure()

    assert structure.direct_dependents(KnowledgePointId("k3")) == ()


def test_the_direct_dependents_are_in_declaration_order() -> None:
    """**按声明顺序** ✓✓——**结果确定** ✓✓。"""
    structure = _structure()

    dependents = structure.direct_dependents(KnowledgePointId("k1"))

    assert [str(item.id) for item in dependents] == ["k4", "k2"]


def test_the_direct_dependents_reject_an_unknown_point() -> None:
    """**未知知识点要报错** ✓✓。"""
    structure = _structure()

    with pytest.raises(DomainError):
        structure.direct_dependents(KnowledgePointId("nope"))


# --- 依赖深度 --------------------------------------------------------------


def test_a_point_without_prerequisites_has_depth_zero() -> None:
    """**没有前置 → 深度 0** ✓✓。"""
    structure = _structure()

    assert structure.dependency_depth(KnowledgePointId("k1")) == 0
    assert structure.dependency_depth(KnowledgePointId("k5")) == 0


def test_the_depth_counts_the_longest_prerequisite_chain() -> None:
    """**深度 = 最长前置链** ✓✓——**不是最短** ✓✓ ✓✓。"""
    structure = _structure()

    assert structure.dependency_depth(KnowledgePointId("k2")) == 1
    assert structure.dependency_depth(KnowledgePointId("k3")) == 2
    assert structure.dependency_depth(KnowledgePointId("k4")) == 1


def test_the_depth_rejects_an_unknown_point() -> None:
    """**未知知识点要报错** ✓✓。"""
    structure = _structure()

    with pytest.raises(DomainError):
        structure.dependency_depth(KnowledgePointId("nope"))


# --- 循环依赖检查 ----------------------------------------------------------


def test_a_relation_that_can_be_added_passes_the_check() -> None:
    """**能加的关系 → 没有原因** ✓✓。"""
    structure = _structure()

    assert structure.check_relation(_rel("requires", "k5", "k1")) is None


def test_a_relation_that_creates_a_cycle_is_rejected() -> None:
    """**会成环的关系要说清环在哪** ✓✓——**不是「有环」** ✓✓ ✓✓。"""
    structure = _structure()

    reason = structure.check_relation(_rel("requires", "k1", "k3"))

    assert reason is not None
    assert "成环" in reason
    assert "k1" in reason
    assert "k3" in reason


def test_a_duplicate_relation_is_rejected() -> None:
    """**重复的关系要报错** ✓✓。"""
    structure = _structure()

    reason = structure.check_relation(_rel("requires", "k2", "k1"))

    assert reason is not None
    assert "重复" in reason


def test_a_relation_with_an_unknown_endpoint_is_rejected() -> None:
    """**端点不存在要报错** ✓✓。"""
    structure = _structure()

    reason = structure.check_relation(_rel("requires", "k1", "nope"))

    assert reason is not None
    assert "不存在的知识点" in reason


def test_a_second_parent_is_rejected() -> None:
    """**``part_of`` 一子一父** ✓✓——**加第二个父节点要报错** ✓✓。"""
    structure = KnowledgeStructure(
        points=(_kp("k1", "闭包"), _kp("t1", "语言基础"), _kp("t2", "函数式")),
        relations=(_rel("part_of", "k1", "t1"),),
    )

    reason = structure.check_relation(_rel("part_of", "k1", "t2"))

    assert reason is not None
    assert "父节点" in reason


def test_the_check_agrees_with_the_constructor() -> None:
    """**检查与构造走同一条路** ✓✓——**不会「检查说行、构造说不行」** ✓✓ ✓✓。

    **这是这个方法存在的全部理由** ✓✓：**规则只写一处** ✓✓ ✓✓。
    """
    structure = _structure()
    relations = (
        _rel("requires", "k3", "k2"),
        _rel("requires", "k2", "k1"),
        _rel("requires", "k4", "k1"),
    )

    for relation in (
        _rel("requires", "k5", "k1"),
        _rel("requires", "k1", "k3"),
        _rel("requires", "k2", "k1"),
        _rel("requires", "k1", "nope"),
    ):
        reason = structure.check_relation(relation)
        if reason is None:
            # **能加 → 构造也不该报错** ✓✓
            KnowledgeStructure(
                points=structure.points,
                relations=(*relations, relation),
            )
            continue
        with pytest.raises(DomainError) as error:
            KnowledgeStructure(
                points=structure.points,
                relations=(*relations, relation),
            )
        assert reason == str(error.value)


def test_the_check_does_not_mutate_the_structure() -> None:
    """**检查不改结构** ✓✓——**它是查询** ✓✓ ✓✓。"""
    structure = _structure()
    before = structure.relations

    structure.check_relation(_rel("requires", "k1", "k3"))

    assert structure.relations == before
