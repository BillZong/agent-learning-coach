"""评分标准（Rubric）：「按什么标准判」的显式约定。

**它是什么**：一组**评分维度** ✓✓，每个维度有若干**表现档位** ✓✓，以及**怎么把
各维度的分合成总分** ✓✓。

**为什么要有它** ✓✓：没有显式标准，「评得好不好」就只剩判官的一句话 ✓✗；有了
它，**学习者看得见标准** ✓✓、**判官有一致的依据** ✓✓、**诊断能落到维度上**
✓✓✓。

**三条来自研究的硬约束** ✓✓（依据见 ADR-0043 ✓✓）：

1. **必须写明聚合规则** ✓✓——维度分怎么合成总分、权重怎么分 ✓✓。**没有聚合规则
   的 rubric，两个评分者即使每个维度都打一样的分，也可能给出不同的总分** ✓✓✓；
2. **每个维度必须指向一个学习结果** ✓✓——在本项目里就是**知识点** ✓✓（**构造性
   对齐** ✓✓）。没有知识点的维度**对掌握度没有贡献** ✓✓；
3. **档位之间要有质的差别** ✓✓——「清楚指出 / 指出 / 部分指出」这种只差副词程度
   的写法**不算分档** ✓✓。

**三种结构** ✓✓（Day 37 已定 ✓✓）：

| 结构 | 长什么样 | 拿到什么 |
| ---- | -------- | -------- |
| ``analytic`` ✓ | 3–6 个维度，每个维度 3–5 档 ✓✓ | **逐维度的诊断画像** ✓✓ |
| ``holistic`` ✓ | 整体一个判断（1 个维度）✓✓ | 一个总分 ✓✓ |
| ``atomic`` ✓ | 每个维度是一个**二元命题**（恰好 2 档）✓✓ | 逐条的是 / 否 ✓✓ |

**analytic 更可靠** ✓✓（generalizability theory 的实证 ✓✓），而且**逐维度打分才
有诊断价值** ✓✓——所以**默认走 analytic** ✓✓。

**输出层与过程层** ✓✓（``output`` / ``process`` ✓✓）：过程层看的是**推理** ✓✓——
「答案对但推理错」只有过程层能发现 ✓✓。
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from itertools import pairwise
from typing import Any, Literal, cast

from agent_learning_coach.core.learning.domain import (
    CourseId,
    DomainError,
    KnowledgePointId,
    require_text,
)
from agent_learning_coach.core.learning.exercise import Exercise

RubricStructure = Literal["analytic", "holistic", "atomic"]
"""评分标准的结构 ✓✓。"""

AssessmentLevel = Literal["output", "process"]
"""评估的层级 ✓✓。

- ``output`` ✓✓：**只看结果** ✓✓——答案对不对、代码跑不跑得过 ✓✓；
- ``process`` ✓✓：**看推理过程** ✓✓——「答案对但思路错」只有这一层能发现 ✓✓。
"""

_STRUCTURES: tuple[RubricStructure, ...] = ("analytic", "holistic", "atomic")
"""合法的结构 ✓✓。"""

_ASSESSMENT_LEVELS: tuple[AssessmentLevel, ...] = ("output", "process")
"""合法的评估层级 ✓✓。"""

_MIN_CRITERIA = 3
"""分析型与原子型 rubric 的最少维度数 ✓✓。

**少于三个维度抓不住重要的维度** ✓✓；**多于六个会让评分者与学习者都认知过载**
✓✓，实践中超过八九个的 rubric 很少被完整执行 ✓✓。
"""

_MAX_CRITERIA = 6
"""维度数上限 ✓✓（同上 ✓✓）。"""

_MIN_LEVELS = 3
"""分析型与整体型 rubric 的最少档位数 ✓✓——**少于三档没有区分力** ✓✓。"""

_MAX_LEVELS = 5
"""档位数上限 ✓✓——**多于五档是假精度**，还会拉低评分者之间的一致性 ✓✓。"""

_ATOMIC_LEVELS = 2
"""原子型维度的档位数 ✓✓——二元命题 ✓✓。"""

_WEIGHT_TOLERANCE = 1e-6
"""权重之和的容差 ✓✓（与练习的考点权重同一条规则 ✓✓，ADR-0039 ✓✓）。"""


@dataclass(frozen=True)
class PerformanceLevel:
    """一个表现档位 ✓✓。"""

    id: str
    """档位标识 ✓✓。"""

    score: float
    """这一档的分数 ✓✓——**归一化到 [0, 1]** ✓✓。

    **为什么归一化** ✓✓：维度分要按权重合成总分 ✓✓，归一化之后总分也落在 [0, 1]
    ✓✓，不用在每个维度上再定一次满分 ✓✓。
    """

    descriptor: str
    """这一档的描述 ✓✓——**可观察的** ✓✓，不是「很好」「一般」 ✓✓。

    **描述要能被人核对** ✓✓：「用了闭包并且举了例子」✓✓ 可核对；「理解较深入」
    ✗✗ 不可核对 ✓✓。
    """

    required: tuple[str, ...] = ()
    """这一档**要求出现**的标记 ✓✓——**全部出现**才算达到这一档 ✓✓。

    **为什么要标记** ✓✓：**规则评分要靠它** ✓✓——否则「按 rubric 评分」就退化成
    「让模型凭感觉判」 ✓✗（那是 Day 41 的 LLM 判官 ✓✓，**两者的差别就在这里**
    ✓✓）。
    """

    forbidden: tuple[str, ...] = ()
    """这一档**不能出现**的标记 ✓✓——出现了就降档 ✓✓。

    **典型用法** ✓✓：高档要求「没有反例」，反例出现了就掉到下一档 ✓✓。
    """

    def __post_init__(self) -> None:
        """校验档位自洽 ✓✓。

        Raises:
            DomainError: 字段非法 ✓。
        """
        require_text("档位标识", self.id)
        require_text("档位描述", self.descriptor)
        if not 0.0 <= self.score <= 1.0:
            raise DomainError(f"档位分数要落在 [0, 1]：{self.score}")
        if not self.required:
            raise DomainError(f"档位「{self.id}」没有要求标记——规则评分无法匹配它")
        for marker in self.required:
            require_text("要求的标记", marker)
        for marker in self.forbidden:
            require_text("禁用的标记", marker)
        if set(self.required) & set(self.forbidden):
            raise DomainError(f"档位「{self.id}」的同一个标记既要求出现又禁止出现")


@dataclass(frozen=True)
class RubricCriterion:
    """一个评分维度 ✓✓。"""

    id: str
    """维度标识 ✓✓。"""

    name: str
    """维度名 ✓✓——**学习者也要看得懂** ✓✓。"""

    description: str
    """这个维度看什么 ✓✓——**可观察的** ✓✓。

    **不要写提交的结构特征** ✓✓（「有 500 字」「分了三段」 ✗✗）✓✓，要写**作品
    的性质** ✓✓。
    """

    weight: float
    """权重 ✓✓——**这个维度占多少分** ✓✓。"""

    levels: tuple[PerformanceLevel, ...]
    """表现档位 ✓✓——**按从低到高排列** ✓✓。"""

    point_ids: tuple[KnowledgePointId, ...] = ()
    """这个维度 assesses 哪些知识点 ✓✓——**至少一个** ✓✓。

    **这是「构造性对齐」** ✓✓：每个维度都要能追溯到一个学习结果 ✓✓；在本项目
    里学习结果就是**知识点** ✓✓。**没有知识点的维度对掌握度没有贡献** ✓✓。
    """

    def __post_init__(self) -> None:
        """校验维度自洽 ✓✓。

        Raises:
            DomainError: 字段非法 ✓。
        """
        require_text("维度标识", self.id)
        require_text("维度名称", self.name)
        require_text("维度说明", self.description)
        if not 0.0 < self.weight <= 1.0:
            raise DomainError(f"维度权重要落在 (0, 1]：{self.weight}")
        if len(self.levels) < 2:
            raise DomainError(f"维度「{self.id}」至少要有两个档位")
        level_ids = [level.id for level in self.levels]
        if len(set(level_ids)) != len(level_ids):
            raise DomainError(f"维度「{self.id}」的档位标识重复")
        scores = [level.score for level in self.levels]
        if any(later <= earlier for earlier, later in pairwise(scores)):
            raise DomainError(f"维度「{self.id}」的档位分数必须严格递增")
        if scores[0] != 0.0:
            raise DomainError(f"维度「{self.id}」的最低档必须是 0 分——「只做到最低限度」")
        if scores[-1] != 1.0:
            raise DomainError(f"维度「{self.id}」的最高档必须是 1 分——满分")
        if not self.point_ids:
            raise DomainError(f"维度「{self.id}」必须指向至少一个知识点")
        for point_id in self.point_ids:
            require_text("维度指向的知识点标识", str(point_id))

    def to_dict(self) -> dict[str, Any]:
        """序列化成字典。

        Returns:
            字典 ✓。
        """
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "weight": self.weight,
            "levels": [
                {
                    "id": level.id,
                    "score": level.score,
                    "descriptor": level.descriptor,
                    "required": list(level.required),
                    "forbidden": list(level.forbidden),
                }
                for level in self.levels
            ],
            "point_ids": [str(point_id) for point_id in self.point_ids],
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> RubricCriterion:
        """从字典还原 ✓✓。

        Args:
            payload: 字典。

        Returns:
            维度 ✓。

        Raises:
            DomainError: 负载缺字段或内容非法 ✓。
        """
        try:
            return cls(
                id=str(payload["id"]),
                name=str(payload["name"]),
                description=str(payload["description"]),
                weight=float(payload["weight"]),
                levels=tuple(
                    PerformanceLevel(
                        id=str(item["id"]),
                        score=float(item["score"]),
                        descriptor=str(item["descriptor"]),
                        required=tuple(str(marker) for marker in item.get("required", [])),
                        forbidden=tuple(str(marker) for marker in item.get("forbidden", [])),
                    )
                    for item in payload.get("levels", [])
                ),
                point_ids=tuple(
                    KnowledgePointId(str(point_id)) for point_id in payload.get("point_ids", [])
                ),
            )
        except KeyError as error:
            raise DomainError(f"维度负载缺少字段：{error}") from error


@dataclass(frozen=True)
class Rubric:
    """一份评分标准 ✓✓。"""

    id: str
    """标识 ✓✓——由（课程 + 题目）推导 ✓✓。"""

    course_id: CourseId
    """所属课程 ✓✓。"""

    exercise_id: str
    """针对哪道题 ✓✓——**rubric 是为一道具体的题写的** ✓✓。

    **为什么绑定题目** ✓✓：维度与档位描述的是**这道题**上的表现 ✓✓；换一道题
    就要重写 ✓✓（「通用 rubric」在实践中很少被完整执行 ✓✓）。
    """

    structure: RubricStructure
    """结构 ✓✓。"""

    level: AssessmentLevel
    """评估层级 ✓✓（输出 / 过程 ✓✓）。"""

    criteria: tuple[RubricCriterion, ...]
    """评分维度 ✓✓。"""

    def __post_init__(self) -> None:
        """校验评分标准自洽 ✓✓。

        Raises:
            DomainError: 结构与内容矛盾 ✓。
        """
        require_text("评分标准标识", self.id)
        require_text("题目标识", self.exercise_id)
        if self.structure not in _STRUCTURES:
            raise DomainError(f"未知的评分标准结构：{self.structure}")
        if self.level not in _ASSESSMENT_LEVELS:
            raise DomainError(f"未知的评估层级：{self.level}")
        if not self.criteria:
            raise DomainError("评分标准至少要有一个维度")
        criterion_ids = [criterion.id for criterion in self.criteria]
        if len(set(criterion_ids)) != len(criterion_ids):
            raise DomainError("评分标准的维度标识重复")
        total = sum(criterion.weight for criterion in self.criteria)
        if abs(total - 1.0) > _WEIGHT_TOLERANCE:
            raise DomainError(f"维度权重之和要为 1（现在是 {total}）")
        self._check_structure()

    def _check_structure(self) -> None:
        """校验结构与内容对得上 ✓✓。

        Raises:
            DomainError: 结构与内容矛盾 ✓。
        """
        count = len(self.criteria)
        if self.structure == "holistic":
            if count != 1:
                raise DomainError(f"整体型评分标准只有一个维度（现在有 {count} 个）")
        elif not _MIN_CRITERIA <= count <= _MAX_CRITERIA:
            raise DomainError(
                f"分析型与原子型评分标准要有 {_MIN_CRITERIA}–{_MAX_CRITERIA} 个维度"
                f"（现在有 {count} 个）",
            )
        for criterion in self.criteria:
            levels = len(criterion.levels)
            if self.structure == "atomic":
                if levels != _ATOMIC_LEVELS:
                    raise DomainError(
                        f"原子型维度「{criterion.id}」恰好要有 {_ATOMIC_LEVELS} 档"
                        f"（现在有 {levels} 档）",
                    )
            elif not _MIN_LEVELS <= levels <= _MAX_LEVELS:
                raise DomainError(
                    f"维度「{criterion.id}」要有 {_MIN_LEVELS}–{_MAX_LEVELS} 档"
                    f"（现在有 {levels} 档）",
                )

    def criterion(self, criterion_id: str) -> RubricCriterion | None:
        """按标识取维度 ✓✓。

        Args:
            criterion_id: 维度标识。

        Returns:
            维度；不存在时为 ``None`` ✓。
        """
        for criterion in self.criteria:
            if criterion.id == criterion_id:
                return criterion
        return None

    def point_ids(self) -> tuple[KnowledgePointId, ...]:
        """这份标准覆盖的知识点 ✓✓——去重且保序 ✓✓。

        Returns:
            知识点标识元组 ✓。
        """
        seen: dict[str, KnowledgePointId] = {}
        for criterion in self.criteria:
            for point_id in criterion.point_ids:
                seen.setdefault(str(point_id), point_id)
        return tuple(seen.values())

    def to_dict(self) -> dict[str, Any]:
        """序列化成字典。

        Returns:
            字典 ✓。
        """
        return {
            "id": self.id,
            "course_id": str(self.course_id),
            "exercise_id": self.exercise_id,
            "structure": self.structure,
            "level": self.level,
            "criteria": [criterion.to_dict() for criterion in self.criteria],
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> Rubric:
        """从字典还原 ✓✓。

        **还原时重跑领域层不变量** ✓✓（ADR-0026 的硬要求 ✓✓）。

        Args:
            payload: 字典。

        Returns:
            评分标准 ✓。

        Raises:
            DomainError: 负载缺字段或内容非法 ✓。
        """
        try:
            return cls(
                id=str(payload["id"]),
                course_id=CourseId(str(payload["course_id"])),
                exercise_id=str(payload["exercise_id"]),
                structure=cast("RubricStructure", str(payload["structure"])),
                level=cast("AssessmentLevel", str(payload["level"])),
                criteria=tuple(
                    RubricCriterion.from_dict(item) for item in payload.get("criteria", [])
                ),
            )
        except KeyError as error:
            raise DomainError(f"评分标准负载缺少字段：{error}") from error


def derive_rubric_id(course_id: CourseId, exercise_id: str) -> str:
    """由（课程 + 题目）推导评分标准的标识 ✓✓。

    **一份题只有一份评分标准** ✓✓——改了内容就是**替换**同一条记录 ✓✓（更新是
    整体替换，ADR-0025 ✓✓），不是多出一条 ✓✓。

    Args:
        course_id: 课程标识。
        exercise_id: 题目标识。

    Returns:
        评分标准标识 ✓。
    """
    parts = [str(course_id), exercise_id]
    digest = hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()
    return f"rb-{digest[:12]}"


def check_rubric_matches_exercise(rubric: Rubric, exercise: Exercise) -> None:
    """校验评分标准与题目**对得上** ✓✓。

    **两个方向** ✓✓：

    - **维度指向的知识点必须在题目的考点里** ✓✓——**评估的是这道题要考的东西**
      ✓✓，不是别的 ✓✓；
    - **题目里的每个考点都要被某个维度覆盖** ✓✓——**漏了就没有诊断** ✓✓。

    Args:
        rubric: 评分标准。
        exercise: 题目。

    Raises:
        DomainError: 两边对不上 ✓。
    """
    exercise_points = {str(point_id) for point_id in exercise.point_ids}
    covered: set[str] = set()
    for criterion in rubric.criteria:
        for point_id in criterion.point_ids:
            if str(point_id) not in exercise_points:
                raise DomainError(
                    f"维度「{criterion.id}」指向的知识点 {point_id} 不在题目的考点里",
                )
            covered.add(str(point_id))
    missing = exercise_points - covered
    if missing:
        raise DomainError(f"题目的考点没有被任何维度覆盖：{'、'.join(sorted(missing))}")


__all__ = [
    "AssessmentLevel",
    "PerformanceLevel",
    "Rubric",
    "RubricCriterion",
    "RubricStructure",
    "check_rubric_matches_exercise",
    "derive_rubric_id",
]
