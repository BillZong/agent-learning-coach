"""练习——Phase 3 的题目实体。

Topic 37 的工程问题是：**练习类型（选择 / 问答 / 编码 / 开放）如何定义？题目结构
需要哪些必填字段？**

四个答案：

1. **类型决定判定方式** ✓✓。选择��可以自动判、简答题可以文本匹配、编程题可以
   跑测试、开放题只能靠判官 + rubric ✓——**类型的差别不是外观差别，是「谁来判」
   的差别** ✓✓。因此类型是**必填**字段，不是可选标签 ✓。
2. **一道题可以考多个知识点，权重表达「这道题的分各归谁」** ✓✓。这是教育测量里
   的 knowledge component 映射 ✓——一道题 60% 考作用域、40% 考闭包，是常见
   情形 ✓✓。权重之和为 1 ✓（否则「分」无从分配 ✓）。
3. **练习必须有考点** ✓✓。诊断题允许「不知道考哪个点」（外部题库、历史题），
   因为诊断要覆盖这种情况 ✓✓（ADR-0023）；但**练习是为掌握度服务的**——没有
   考点的练习对掌握度没有贡献 ✓✓，因此这里**要求至少一个映射** ✓。
4. **类型专属的字段不能越界** ✓✓。选择题不能带参考答案，开放题不能带标准答案，
   非编程题不能带语言 ✓——**同一个事实有两个地方就会不一致** ✓✓（ADR-0015 的
   同一条理由 ✓）。这些矛盾在**构造期**就被拒绝，不等到落库 ✓。

**练习与诊断题的区别**（两个模型都在仓库里，不要混）：

| | 诊断题（``diagnosis.DiagnosticExercise``） | 练习（本模块） |
| -- | -------------------------------------- | -------------- |
| 目的 | 判定「会不会」 | 练习 + 评估 + 计入掌握度 |
| 判定 | 二元（对 / 错 / 无法判定）✓ | rubric 分项评分（Day 39–40 ✓） |
| 考点 | **可空**（映射缺失是一等状态 ✓✓） | **必填** ✓ |
| 身份 | 值对象 ✓ | 实体（有 id、课程归属 ✓） |

**难度是题目的属性**，不是知识点的属性 ✓✓——同一个知识点可以出不同难度的题 ✓。
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Any, Literal, cast

from agent_learning_coach.core.learning.domain import (
    CourseId,
    DomainError,
    KnowledgePointId,
    require_text,
)

ExerciseType = Literal["choice", "short_answer", "code", "open"]
"""练习类型。

- ``choice``：**选择题**。有选项与正确选项，判定可以完全自动 ✓。
- ``short_answer``：**简答题**。有参考答案，判定靠文本匹配，匹配不了要判官 ✓。
- ``code``：**编程题**。有语言与代码骨架，判定靠跑测试 ✓。
- ``open``：**开放题**。没有标准答案，判定只能靠判官 + rubric ✓✓。

**这四类的差别不是外观差别，是「谁来判」的差别** ✓——它决定了提交形态、判定方式
与反馈的粒度 ✓✓。
"""

Difficulty = Literal["basic", "intermediate", "advanced"]
"""题目难度。

难度是**题目**的属性，不是知识点的属性 ✓——同一个知识点可以出不同难度的题 ✓。
「知识点有多难」属于课程侧（ADR-0017 已决定难度不建模为目标约束）；「这道题有
多难」是出题时的选择，因此放在题目上 ✓✓。
"""

_WEIGHT_TOLERANCE = 1e-6
"""权重之和的容差。

浮点数相加不等于 1 是常事（0.6 + 0.4 = 0.9999999999999999 ✓✓），因此校验要给
容差 ✓——但容差必须**小到能抓住真的错误** ✓。
"""


@dataclass(frozen=True)
class ExerciseChoice:
    """一个选项——**值对象**。

    **选项有 id 而不是只有文本** ✓：判分与反馈都要引用「第几个选项」✓，用文本
    引用会在选项文案改动后指错 ✓✓。
    """

    id: str
    """选项标识（在这道题内唯一 ✓）。"""

    text: str
    """选项正文 ✓。"""

    def __post_init__(self) -> None:
        """校验选项内容。

        Raises:
            DomainError: 标识或正文为空。
        """
        require_text("选项标识", self.id)
        require_text("选项正文", self.text)


@dataclass(frozen=True)
class KnowledgeMapping:
    """一道题对某个知识点的映射——**带权重** ✓。

    **权重是「这道题的分有多少归这个点」** ✓✓：一道题 60% 考作用域、40% 考
    闭包，就写成 0.6 与 0.4 ✓。它是**该题在这一点上的贡献比例**，不是「这个点
    有多重要」✓——后者属于知识结构 ✓✓。
    """

    point_id: KnowledgePointId
    """知识点标识 ✓。"""

    weight: float = 1.0
    """权重（0 到 1）✓。一道题的多个映射权重之和为 1 ✓✓。"""

    rationale: str = ""
    """出题理由——**这道题如何检验这个知识点** ✓。

    它让题目可被审阅：「为什么用这道题考这个点」有答案，而不是只能相信它 ✓✓。
    """

    def __post_init__(self) -> None:
        """校验权重。

        Raises:
            DomainError: 权重不在 (0, 1] 之间。
        """
        if not 0 < self.weight <= 1:
            raise DomainError(f"知识点映射的权重必须在 0 到 1 之间：{self.weight}")


@dataclass(frozen=True)
class Exercise:
    """一道练习——**实体**。

    **实体而不是值对象**：它有身份（``id``）、有归属（``course_id``），会被
    生成、被作答、被评估、被引用 ✓✓——不像诊断题那样随用随扔 ✓。
    """

    id: str
    """题目标识 ✓。"""

    course_id: CourseId
    """所属课程 ✓✓——知识点是课程内的身份，映射要落到具体的知识点上，
    就得先知道是哪门课 ✓。"""

    type: ExerciseType
    """练习类型 ✓。**决定判定方式** ✓✓。"""

    prompt: str
    """题面 ✓。"""

    difficulty: Difficulty = "intermediate"
    """题目难度 ✓。"""

    knowledge: tuple[KnowledgeMapping, ...] = ()
    """考点映射 ✓。**至少一个** ✓——没有考点的练习对掌握度没有贡献 ✓✓。"""

    choices: tuple[ExerciseChoice, ...] = ()
    """选项。**只有选择题有** ✓。"""

    correct_choices: tuple[str, ...] = ()
    """正确选项的标识。**只有选择题有** ✓；多个即多选题 ✓。"""

    expected_answer: str = ""
    """参考答案。**简答题有** ✓；开放题没有 ✓；选择题用 ``correct_choices`` ✓
    （同一个事实只放一处 ✓✓）。"""

    language: str = ""
    """编程语言。**只有编程题有** ✓。"""

    starter_code: str = ""
    """代码骨架。**只有编程题有** ✓。"""

    def __post_init__(self) -> None:
        """校验题目。

        **校验分两层**：通用字段（标识、题面、类型、难度）与**类型一致性**
        ✓✓——类型专属的字段不能越界 ✓。

        Raises:
            DomainError: 字段非法，或类型与字段自相矛盾。
        """
        require_text("练习题标识", self.id)
        require_text("练习题面", self.prompt)
        if self.type not in ("choice", "short_answer", "code", "open"):
            raise DomainError(f"练习类型不认识：{self.type!r}")
        if self.difficulty not in ("basic", "intermediate", "advanced"):
            raise DomainError(f"练习难度不认识：{self.difficulty!r}")
        self._check_knowledge()
        self._check_by_type()

    def _check_knowledge(self) -> None:
        """校验考点映射。

        **至少一个映射** ✓；**同一个点不重复** ✓；**权重之和为 1** ✓✓。

        Raises:
            DomainError: 映射缺失、重复或权重之和不对。
        """
        if not self.knowledge:
            raise DomainError(
                f"练习 {self.id} 必须声明至少一个考点映射——没有考点的练习对掌握度没有贡献",
            )
        seen: set[KnowledgePointId] = set()
        for mapping in self.knowledge:
            if mapping.point_id in seen:
                raise DomainError(f"练习 {self.id} 对知识点 {mapping.point_id} 重复映射")
            seen.add(mapping.point_id)
        total = sum(mapping.weight for mapping in self.knowledge)
        if abs(total - 1.0) > _WEIGHT_TOLERANCE:
            raise DomainError(
                f"练习 {self.id} 的考点权重之和应为 1，实际为 {total:.6f}",
            )

    def _check_by_type(self) -> None:
        """按类型校验专属字段。

        Raises:
            DomainError: 字段与类型矛盾。
        """
        if self.type == "choice":
            if not self.choices:
                raise DomainError(f"选择题 {self.id} 必须有选项")
            choice_ids = [choice.id for choice in self.choices]
            if len(set(choice_ids)) != len(choice_ids):
                raise DomainError(f"选择题 {self.id} 的选项标识重复")
            if not self.correct_choices:
                raise DomainError(f"选择题 {self.id} 必须声明正确选项")
            unknown = set(self.correct_choices) - set(choice_ids)
            if unknown:
                raise DomainError(
                    f"选择题 {self.id} 的正确选项不在选项里：{sorted(unknown)}",
                )
            if self.expected_answer:
                raise DomainError(
                    f"选择题 {self.id} 不该带参考答案——正确选项已经说明了答案",
                )
            self._check_no_code()
            return

        if self.choices or self.correct_choices:
            raise DomainError(f"只有选择题能有选项，练习 {self.id} 的类型是 {self.type}")

        if self.type == "code":
            require_text("编程题语言", self.language)
            return

        self._check_no_code()

        if self.type == "short_answer":
            require_text("简答题参考答案", self.expected_answer)
            return

        if self.expected_answer:
            raise DomainError(
                f"开放题 {self.id} 不该有标准答案——它只能靠判官与 rubric 判定",
            )

    def _check_no_code(self) -> None:
        """校验编程题专属字段没有越界。

        Raises:
            DomainError: 非编程题带了语言或代码骨架。
        """
        if self.language or self.starter_code:
            raise DomainError(f"只有编程题能有语言与代码骨架，练习 {self.id} 不是编程题")

    @property
    def point_ids(self) -> tuple[KnowledgePointId, ...]:
        """这道题覆盖的知识点 ✓。"""
        return tuple(mapping.point_id for mapping in self.knowledge)

    def weight_of(self, point_id: KnowledgePointId) -> float:
        """取某个知识点的权重。

        Args:
            point_id: 知识点标识。

        Returns:
            权重；这道题不考它时为 ``0.0`` ✓。
        """
        for mapping in self.knowledge:
            if mapping.point_id == point_id:
                return mapping.weight
        return 0.0

    def to_dict(self) -> dict[str, Any]:
        """序列化成字典。

        Returns:
            字典 ✓。
        """
        return {
            "id": self.id,
            "course_id": str(self.course_id),
            "type": self.type,
            "prompt": self.prompt,
            "difficulty": self.difficulty,
            "knowledge": [
                {
                    "point_id": str(mapping.point_id),
                    "weight": mapping.weight,
                    "rationale": mapping.rationale,
                }
                for mapping in self.knowledge
            ],
            "choices": [{"id": choice.id, "text": choice.text} for choice in self.choices],
            "correct_choices": list(self.correct_choices),
            "expected_answer": self.expected_answer,
            "language": self.language,
            "starter_code": self.starter_code,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> Exercise:
        """从字典还原。

        **还原时重跑领域层不变量** ✓✓——只守写的一端，数据库就能绕过守门人 ✓
        （ADR-0026 的硬要求 ✓）。

        Args:
            payload: 字典。

        Returns:
            练习 ✓。

        Raises:
            DomainError: 负载缺字段或内容非法 ✓。
        """
        try:
            return cls(
                id=str(payload["id"]),
                course_id=CourseId(str(payload["course_id"])),
                type=cast("ExerciseType", str(payload["type"])),
                prompt=str(payload["prompt"]),
                difficulty=cast("Difficulty", str(payload.get("difficulty", "intermediate"))),
                knowledge=tuple(
                    KnowledgeMapping(
                        point_id=KnowledgePointId(str(item["point_id"])),
                        weight=float(item.get("weight", 1.0)),
                        rationale=str(item.get("rationale", "")),
                    )
                    for item in payload.get("knowledge", [])
                ),
                choices=tuple(
                    ExerciseChoice(id=str(item["id"]), text=str(item["text"]))
                    for item in payload.get("choices", [])
                ),
                correct_choices=tuple(str(item) for item in payload.get("correct_choices", [])),
                expected_answer=str(payload.get("expected_answer", "")),
                language=str(payload.get("language", "")),
                starter_code=str(payload.get("starter_code", "")),
            )
        except KeyError as error:
            raise DomainError(f"练习负载缺少字段：{error}") from error


def derive_exercise_id(
    *,
    course_id: CourseId,
    exercise_type: ExerciseType,
    prompt: str,
    choices: tuple[ExerciseChoice, ...] = (),
    correct_choices: tuple[str, ...] = (),
    expected_answer: str = "",
    language: str = "",
    starter_code: str = "",
    knowledge: tuple[KnowledgeMapping, ...] = (),
) -> str:
    """按**内容**推导题目标识 ✓✓。

    **同样的内容永远是同一道题** ✓✓——重复生成是覆盖，不是追加 ✓✓；否则重跑
    一次生成就多一道题 ✓✗。

    **哈希用 SHA-256 而不是 Python 内置 ``hash()``** ✓✓——后者每个进程的随机种子
    不同，会让「同样的内容得到同样的 id」这条性质失效 ✓✓。

    **理由不进哈希** ✓✓：理由是「为什么考这个点」的说明，改写理由不该让题目
    变成另一道题 ✓✓（它与诊断题的 rationale 同理 ✓）。

    **课程必须在哈希里** ✓✓——**内容相同不等于同一道题** ✓：两门课可以有字面
    相同的一道题 ✓✓（同一个知识点编号、同一段题干 ✓），但它们是**两道题** ✓✓
    ——标识混了，一道课会拿到另一道课的题 ✓✗（课程归属是实体的身份的一部分
    ✓✓，ADR-0039 ✓）。

    Args:
        course_id: 课程标识 ✓✓——标识按课程作用域推导 ✓✓。
        exercise_type: 题目类型。
        prompt: 题面。
        choices: 选项。
        correct_choices: 正确选项。
        expected_answer: 参考答案。
        language: 编程语言。
        starter_code: 代码骨架。
        knowledge: 考点映射。

    Returns:
        题目标识 ✓。
    """
    parts = [
        str(course_id),
        exercise_type,
        prompt.strip(),
        expected_answer.strip(),
        language.strip(),
        starter_code.strip(),
        *(f"{choice.id}:{choice.text}" for choice in choices),
        *correct_choices,
        *(f"{mapping.point_id}:{mapping.weight}" for mapping in knowledge),
    ]
    digest = hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()
    return f"ex-{digest[:12]}"


__all__ = [
    "Difficulty",
    "Exercise",
    "ExerciseChoice",
    "ExerciseType",
    "KnowledgeMapping",
    "derive_exercise_id",
]
