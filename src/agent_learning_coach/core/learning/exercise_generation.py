"""练习生成——把「模型能出题」与「题目是否合格」分成两件事。

沿用 Day 21 的两层校验 ✓✓：**结构层**（模型有没有按格式回答）与**领域层**
（这个回答在业务上成不成立）✓✓。但练习比诊断题多了三件事：

1. **类型由调用方决定** ✓✓——类型的差别是「**谁来判**」的差别 ✓（选择 / 简答 /
   编程 / 开放 ✓），那是产品决策，不是模型的选择 ✓。
2. **考点映射由调用方给出**（知识点 + 权重 ✓✓），模型只写**理由** ✓✓——
   考点与权重是**给定的事实**，不是模型的猜测 ✓✓（诊断题里模型可以提「题目针对
   知识点」，因为只有它一个 ✓）。
3. **题目 id 由内容推导** ✓✓——同样的内容永远是同一道题 ✓✓（重复生成是覆盖，
   不是追加 ✓✓；否则重跑一次生成就多一道题 ✓✗）。

**除了领域不变量，另有三道质量闸** ✓✓——它们测的是**真实常见的失败模式** ✓：

| 闸 | 拦什么 |
| -- | ------ |
| **题面不泄露答案** ✓ | 题面里直接写出正确选项 / 参考答案——学习者不用读题就会 ✓✓ |
| **选项互不重复** ✓ | 两个选项文字一样——这道题没法判 ✓✓ |
| **难度与请求一致** ✓ | 模型给了另一档难度（Day 21 已有 ✓） |

**「正确答案总是最长的」这个偏差拦不住** ✓✓——它是**语料级**的统计现象，单题
看不出来 ✓✓；要拦它得先有一批题 ✓（留给评估集 ✓✓）。

**重试边界**：结构失败与领域失败都**带反馈重试** ✓✓（模型能看见自己错在哪，
重试才有意义 ✓）；**调用失败（超时、限流）不上抛重试** ✓——重试不会让超时变好
✓✓（Day 21 的决定 ✓）。重试耗尽即失败，**不合格题目绝不外流** ✓✓
（ADR-0021 ✓✓）。
"""

from __future__ import annotations

from dataclasses import dataclass

from pydantic import BaseModel, Field

from agent_learning_coach.core.learning.domain import (
    CourseId,
    DomainError,
    KnowledgePointId,
)
from agent_learning_coach.core.learning.exercise import (
    Difficulty,
    Exercise,
    ExerciseChoice,
    ExerciseType,
    KnowledgeMapping,
    derive_exercise_id,
)
from agent_learning_coach.core.llm.errors import LLMError, LLMParseError
from agent_learning_coach.core.llm.models import LLMRequest
from agent_learning_coach.core.llm.protocol import LLMClient
from agent_learning_coach.core.llm.types import Message
from agent_learning_coach.core.text import normalize_for_match

_MIN_PROMPT_LENGTH = 8
"""题面最短长度（字符）。

短于此的题面多半是「闭包是什么」这种没有信息量的反问——它能测出什么？答：
测不出「会」与「不会」的差别 ✓✓。
"""

_MIN_RATIONALE_LENGTH = 4
"""出题理由最短长度 ✓——理由太短等于没有理由 ✓。"""

_DIFFICULTY_LABELS: dict[Difficulty, str] = {
    "basic": "基础",
    "intermediate": "进阶",
    "advanced": "高级",
}

_TYPE_LABELS: dict[ExerciseType, str] = {
    "choice": "选择题",
    "short_answer": "简答题",
    "code": "编程题",
    "open": "开放题",
}

_TYPE_REQUIREMENTS: dict[ExerciseType, str] = {
    "choice": (
        "出 4 个选项，其中**恰好一个**正确；"
        "干扰项要像学习者真会犯的错（不要明显荒唐的选项）；"
        "题面里不要写出正确选项的内容"
    ),
    "short_answer": ("给出一个参考答案（判定作答对错的标准）；题面里不要写出参考答案的内容"),
    "code": "给出代码骨架（学习者要补全的部分），题面要说明要实现什么",
    "open": "题面要开放到能看出理解，但仍有明确的评判方向；不需要参考答案",
}

_INSTRUCTION = """\
你是一位经验丰富的课程出题老师。请按要求出一道**练习题**。

要求：
1. 题面必须是一个能暴露理解程度的具体问题，不要问「你知道什么是 X 吗」；
2. 难度必须与要求一致；
3. 按题目类型补充对应内容；
4. 对每个考点给出**出题理由**：这道题如何检验那个知识点；
5. 题面里**不要泄露答案**——学习者读了题面就会做，这道题就废了。
"""


class GeneratedChoice(BaseModel):
    """模型给出的一个选项 ✓。"""

    id: str = Field(min_length=1, description="选项标识（本题内唯一，如 a / b / c）")
    text: str = Field(min_length=1, description="选项正文")


class PracticeExerciseSchema(BaseModel):
    """练习生成的结构层输出 ✓。

    **所有类型的字段都在这里** ✓——哪些字段该填由领域层按类型校验 ✓✓
    （「结构层是模型有没有按格式回答，领域层是这个回答成不成立」✓✓）。
    """

    prompt: str = Field(
        min_length=_MIN_PROMPT_LENGTH,
        description="题面：一个能暴露理解程度的具体问题",
    )
    difficulty: Difficulty = Field(description="题目难度：basic / intermediate / advanced")
    choices: list[GeneratedChoice] = Field(
        default_factory=list,
        description="选项（只有选择题有）",
    )
    correct_choices: list[str] = Field(
        default_factory=list,
        description="正确选项的标识（只有选择题有）",
    )
    expected_answer: str = Field(
        default="",
        description="参考答案（只有简答题有）",
    )
    language: str = Field(default="", description="编程语言（只有编程题有）")
    starter_code: str = Field(default="", description="代码骨架（只有编程题有）")
    rationales: list[str] = Field(
        default_factory=list,
        description="出题理由：按请求里知识点的顺序，逐个说明这道题如何检验它",
    )


@dataclass(frozen=True)
class ExercisePointBrief:
    """给模型看的知识点简述 ✓。

    **权重也在这里** ✓✓——它随请求一起给模型看，模型才知道「这个点占这道题的
    多少」 ✓✓。
    """

    point_id: KnowledgePointId
    """知识点标识 ✓。"""

    title: str
    """知识点名称 ✓。"""

    summary: str = ""
    """知识点摘要 ✓。"""

    weight: float = 1.0
    """权重——**这道题的分有多少归这个点** ✓✓。"""


@dataclass(frozen=True)
class PracticeExerciseRequest:
    """出题请求——**值对象** ✓。

    **刻意不含学习者信息** ✓：练习考的是知识点，**针对某个人的定制题**需要
    「这个人卡在哪」的信息 ✓✓（那是 Phase 4 的自适应策略 ✓✓）。
    """

    course_id: CourseId
    """课程标识 ✓——练习属于哪门课 ✓。"""

    exercise_type: ExerciseType
    """题目类型 ✓✓——由调用方决定 ✓。"""

    points: tuple[ExercisePointBrief, ...] = ()
    """要考的知识点与权重 ✓✓。"""

    difficulty: Difficulty = "intermediate"
    """要求的难度 ✓。"""

    language: str = ""
    """编程语言（编程题必填 ✓）。"""

    target_outcome: str = ""
    """要验证的能力结果（来自目标的能力要求），供模型对齐考什么 ✓。"""


@dataclass
class PracticeExerciseGenerationError(Exception):
    """练习生成失败 ✓。

    **失败发生在重试耗尽之后** ✓✓：每一步的失败都已尝试用反馈重试过 ✓✓。

    **摘要与细节并存**（ADR-0022 ✓✓）：``message`` 是给调用方与日志看的摘要；
    ``detail`` 是原始错误细节 ✓✓。

    **它不是 frozen 的** ✗✗--**异常要能挂 ``__traceback__``** ✓✓--**框架接住
    异常时会给它挂上调用栈** ✓✓--**frozen 会让那一步直接崩** ✗✗ ✓✓。
    """

    message: str
    """失败原因摘要 ✓。"""

    attempts: int
    """尝试次数 ✓。"""

    detail: str = ""
    """原始错误细节；为空表示没有更细的上下文 ✓。"""

    def __str__(self) -> str:
        """返回可读的错误信息（摘要级）✓。"""
        return f"{self.message}（已尝试 {self.attempts} 次）"


@dataclass
class PracticeExerciseGenerator:
    """练习生成器 ✓。

    它是**唯一**同时认识模型与练习领域的地方 ✓：调用模型拿结构化输出，校验后
    产出领域对象 ``Exercise`` ✓。

    **它不认识判定与评估流程** ✓：那道题怎么判、判完怎么更新掌握度，都不是
    它的事 ✓✓（那是 Day 39–43 ✓）。
    """

    client: LLMClient
    """模型客户端 ✓。"""

    model: str | None = None
    """模型名；``None`` 时由客户端自行决定 ✓。"""

    max_attempts: int = 2
    """题目不合格时的最大尝试次数（含首次）✓。"""

    def __init__(
        self,
        client: LLMClient,
        *,
        model: str | None = None,
        max_attempts: int = 2,
    ) -> None:
        """初始化生成器。

        Args:
            client: 模型客户端。
            model: 模型名；``None`` 时由客户端自行决定。
            max_attempts: 题目不合格时的最大尝试次数（含首次），至少为 1。

        Raises:
            ValueError: max_attempts 小于 1。
        """
        if max_attempts < 1:
            raise ValueError("max_attempts 至少为 1")
        self.client = client
        self.model = model
        self.max_attempts = max_attempts

    async def generate(self, request: PracticeExerciseRequest) -> Exercise:
        """生成一道练习。

        流程：调用模型 → 结构层校验 → 领域层校验 →（失败则带反馈重试）✓✓。

        Args:
            request: 出题请求。

        Returns:
            合格的练习 ✓✓。

        Raises:
            PracticeExerciseGenerationError: 重试耗尽仍未产出合格题目 ✓。
        """
        feedback = ""
        last_error = ""
        last_detail = ""
        for _ in range(self.max_attempts):
            llm_request = self._build_request(request, feedback)
            try:
                result = await self.client.generate_structured(
                    llm_request,
                    PracticeExerciseSchema,
                )
            except LLMParseError as exc:
                # 原始错误留在异常里（事实依据），这里只取结构化摘要喂给模型 ✓✓
                last_error = f"输出不符合要求的结构：{exc.summary}"
                last_detail = exc.detail
                feedback = self._feedback(last_error)
                continue
            except LLMError as exc:
                # 调用失败不是「题目不合格」，重试也不会变好——直接上抛 ✓✓
                raise PracticeExerciseGenerationError(
                    f"调用模型失败：{exc}",
                    attempts=self.max_attempts,
                ) from exc

            try:
                return self._to_exercise(request, result)
            except DomainError as exc:
                last_error = str(exc)
                last_detail = str(exc)
                feedback = self._feedback(last_error)

        raise PracticeExerciseGenerationError(
            last_error or "模型未能产出合格的练习",
            attempts=self.max_attempts,
            detail=last_detail,
        )

    def _build_request(
        self,
        request: PracticeExerciseRequest,
        feedback: str,
    ) -> LLMRequest:
        """构造模型请求 ✓。

        Args:
            request: 出题请求。
            feedback: 上一次失败的原因；首次为空 ✓。

        Returns:
            模型请求 ✓。
        """
        instructions = [_INSTRUCTION]
        if feedback:
            instructions.append(feedback)
        return LLMRequest(
            model=self.model,
            instructions=instructions,
            contents=[Message(role="user", content=_render_request(request))],
        )

    def _to_exercise(
        self,
        request: PracticeExerciseRequest,
        result: PracticeExerciseSchema,
    ) -> Exercise:
        """把模型输出转成领域练习 ✓。

        **质量闸在这里** ✓：难度、理由、选项重复、题面泄露答案 ✓✓；类型相关的
        一致性由 ``Exercise`` 的构造期校验兜住 ✓✓✓。

        Args:
            request: 出题请求。
            result: 模型的结构化输出。

        Returns:
            领域练习 ✓。

        Raises:
            DomainError: 题目在业务上不成立 ✓。
        """
        if result.difficulty != request.difficulty:
            raise DomainError(
                f"题目难度为{_DIFFICULTY_LABELS[result.difficulty]}，"
                f"与要求的{_DIFFICULTY_LABELS[request.difficulty]}不符",
            )
        if len(result.rationales) != len(request.points):
            raise DomainError(
                f"出题理由有 {len(result.rationales)} 条，"
                f"与请求的 {len(request.points)} 个考点对不上",
            )
        for rationale in result.rationales:
            if len(rationale.strip()) < _MIN_RATIONALE_LENGTH:
                raise DomainError("出题理由太短——理由太短等于没有理由")

        choices = tuple(ExerciseChoice(id=choice.id, text=choice.text) for choice in result.choices)
        _check_duplicated_choices(choices)
        _check_leaked_answer(request, result, choices)

        mappings = tuple(
            KnowledgeMapping(
                point_id=brief.point_id,
                weight=brief.weight,
                rationale=rationale.strip(),
            )
            for brief, rationale in zip(request.points, result.rationales, strict=True)
        )

        return Exercise(
            id=derive_exercise_id(
                course_id=request.course_id,
                exercise_type=request.exercise_type,
                prompt=result.prompt.strip(),
                choices=choices,
                correct_choices=tuple(result.correct_choices),
                expected_answer=result.expected_answer.strip(),
                language=result.language.strip() or request.language,
                starter_code=result.starter_code,
                knowledge=mappings,
            ),
            course_id=request.course_id,
            type=request.exercise_type,
            prompt=result.prompt.strip(),
            difficulty=result.difficulty,
            knowledge=mappings,
            choices=choices,
            correct_choices=tuple(result.correct_choices),
            expected_answer=result.expected_answer.strip(),
            language=result.language.strip() or request.language,
            starter_code=result.starter_code,
        )

    def _feedback(self, error: str) -> str:
        """把失败原因转成给模型的反馈 ✓。

        模型能看见自己错在哪，重试才有意义——只说「失败了」等于没给信息 ✓✓。

        Args:
            error: 失败原因。

        Returns:
            反馈指令 ✓。
        """
        return (
            f"上一次生成的练习不合格：{error}\n"
            "请重新生成：题面针对目标知识点、难度符合要求、"
            "按类型补齐内容、给出每个考点的出题理由，"
            "并且**题面里不能出现答案**。"
        )


def _render_request(request: PracticeExerciseRequest) -> str:
    """把出题请求渲染成给模型的文本 ✓。

    Args:
        request: 出题请求。

    Returns:
        文本 ✓。
    """
    lines = [
        f"请出一道**{_TYPE_LABELS[request.exercise_type]}**。",
        f"要求难度：{_DIFFICULTY_LABELS[request.difficulty]}",
        f"题型要求：{_TYPE_REQUIREMENTS[request.exercise_type]}",
    ]
    if request.language:
        lines.append(f"编程语言：{request.language}")
    if request.target_outcome:
        lines.append(f"要验证的能力：{request.target_outcome}")
    lines.append("考点（按顺序给出理由）：")
    for brief in request.points:
        lines.append(f"- {brief.title}（权重 {brief.weight}）")
        if brief.summary:
            lines.append(f"  摘要：{brief.summary}")
    lines.append(
        f"请给出 {len(request.points)} 条出题理由，顺序与上面的考点一致。",
    )
    return "\n".join(lines)


def _check_duplicated_choices(choices: tuple[ExerciseChoice, ...]) -> None:
    """检查选项有没有重复 ✓。

    **两个选项文字一样，这道题就没法判** ✓✓——学习者选哪个都「对」或都「错」✓。

    Args:
        choices: 选项。

    Raises:
        DomainError: 选项文字重复 ✓。
    """
    seen: set[str] = set()
    for choice in choices:
        normalized = normalize_for_match(choice.text)
        if normalized in seen:
            raise DomainError(f"选项重复：「{choice.text}」出现了两次")
        seen.add(normalized)


def _check_leaked_answer(
    request: PracticeExerciseRequest,
    result: PracticeExerciseSchema,
    choices: tuple[ExerciseChoice, ...],
) -> None:
    """检查题面有没有泄露答案 ✓。

    **学习者读了题面就会做，这道题就废了** ✓✓——这是模型出题最常见的失败模式
    之一 ✓✓。

    Args:
        request: 出题请求。
        result: 模型输出。
        choices: 选项。

    Raises:
        DomainError: 题面里出现了答案 ✓。
    """
    prompt = normalize_for_match(result.prompt)
    if request.exercise_type == "choice":
        for marker in result.correct_choices:
            for choice in choices:
                if choice.id != marker:
                    continue
                if (
                    normalize_for_match(choice.text)
                    and normalize_for_match(
                        choice.text,
                    )
                    in prompt
                ):
                    raise DomainError(
                        f"题面里泄露了正确选项「{choice.text}」——学习者读了题面就会",
                    )
        return
    if request.exercise_type == "short_answer" and result.expected_answer:
        answer = normalize_for_match(result.expected_answer)
        if len(answer) >= _MIN_PROMPT_LENGTH and answer in prompt:
            raise DomainError("题面里泄露了参考答案——学习者读了题面就会")


__all__ = [
    "ExercisePointBrief",
    "GeneratedChoice",
    "PracticeExerciseGenerationError",
    "PracticeExerciseGenerator",
    "PracticeExerciseRequest",
    "PracticeExerciseSchema",
]
