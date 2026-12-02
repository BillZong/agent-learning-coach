"""API 层的请求与响应模型——**Pydantic 模型**。

**为什么要单独一层模型** ✓✓：**领域对象是不可变数据类** ✓✓，**直接拿它当响应
模型，等于把领域形状原样暴露给客户端** ✗✗——**领域加一个字段，API 的契约就变**
✗✗；**而且领域对象的 ``id`` 是值对象** ✓✓（``LearnerId("x")`` ✓✓），**序列化成
JSON 是个惊喜** ✗✗ ✓✓。

**所以领域模型与 API 模型是两回事** ✓✓——**中间的翻译写在转换函数里** ✓✓：
**领域 → API** ✓✓（``*_to_response`` ✓✓）、**API → 领域** ✓✓（``*_to_domain``
✓✓）✓✓。

**转换函数是「翻译」，不是「规则」** ✓✓——**规则在领域层** ✓✓：
**这里不校验、不推导、不补默认值** ✓✓——**校验交给 Pydantic** ✓✓，
**业务不变量交给领域层** ✓✓ ✓✓。

**响应的 ``revision`` 一定要带上** ✓✓——**它是乐观锁的版本号** ✓✓，
**客户端下次写的时候要带上它** ✓✓，**不然并发写就是静默覆盖** ✗✗ ✓✓。
"""

from __future__ import annotations

from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, Field

from agent_learning_coach.core.application.registration import EvidenceInput, VerdictInput
from agent_learning_coach.core.learning.diagnosis import (
    Diagnosis,
    DiagnosticEvidence,
    DiagnosticVerdict,
    Grading,
    Verdict,
)
from agent_learning_coach.core.learning.domain import (
    Course,
    KnowledgePointId,
    Learner,
    RelationKind,
)
from agent_learning_coach.core.learning.goal import LearningGoal
from agent_learning_coach.core.learning.planning import LearningPlan, LearningUnit
from agent_learning_coach.core.learning.progress import LearningProgress
from agent_learning_coach.core.learning.versions import PlanVersion
from agent_learning_coach.core.tasks.types import Task, TaskEvent

# --- 学习者 ---------------------------------------------------------------


class LearnerCreate(BaseModel):
    """登记学习者的请求体 ✓✓。"""

    name: str = Field(min_length=1, description="学习者名称")
    background: list[str] = Field(default_factory=list, description="学习背景")
    preferences: list[str] = Field(default_factory=list, description="学习偏好")


class LearnerResponse(BaseModel):
    """学习者的响应体 ✓✓。"""

    id: str
    name: str
    background: list[str]
    preferences: list[str]
    revision: int


def learner_to_response(learner: Learner, revision: int) -> LearnerResponse:
    """学习者 → 响应体 ✓✓。

    Args:
        learner: 学习者 ✓✓。
        revision: 存储版本号 ✓✓。

    Returns:
        响应体 ✓✓。
    """
    return LearnerResponse(
        id=str(learner.id),
        name=learner.name,
        background=list(learner.background),
        preferences=list(learner.preferences),
        revision=revision,
    )


# --- 课程 -----------------------------------------------------------------


class KnowledgePointInput(BaseModel):
    """知识点的请求体 ✓✓。"""

    id: str = Field(min_length=1, description="知识点标识")
    title: str = Field(min_length=1, description="知识点名称")
    summary: str = Field(default="", description="一句话说明")


class KnowledgeRelationInput(BaseModel):
    """知识点关系的请求体 ✓✓。"""

    kind: RelationKind = Field(description="关系种类：requires / part_of")
    source: str = Field(min_length=1, description="起点知识点")
    target: str = Field(min_length=1, description="终点知识点")


class CourseCreate(BaseModel):
    """登记课程的请求体 ✓✓。"""

    title: str = Field(min_length=1, description="课程名称")
    points: list[KnowledgePointInput] = Field(default_factory=list, description="知识点")
    relations: list[KnowledgeRelationInput] = Field(
        default_factory=list,
        description="知识点之间的关系",
    )


class KnowledgePointResponse(BaseModel):
    """知识点的响应体 ✓✓。"""

    id: str
    title: str
    summary: str


class KnowledgeRelationResponse(BaseModel):
    """知识点关系的响应体 ✓✓。"""

    kind: str
    source: str
    target: str


class CourseResponse(BaseModel):
    """课程的响应体 ✓✓。"""

    id: str
    title: str
    points: list[KnowledgePointResponse]
    relations: list[KnowledgeRelationResponse]
    revision: int


def course_to_response(course: Course, revision: int) -> CourseResponse:
    """课程 → 响应体 ✓✓。

    Args:
        course: 课程 ✓✓。
        revision: 存储版本号 ✓✓。

    Returns:
        响应体 ✓✓。
    """
    return CourseResponse(
        id=str(course.id),
        title=course.title,
        points=[
            KnowledgePointResponse(
                id=str(point.id),
                title=point.title,
                summary=point.summary,
            )
            for point in course.structure.points
        ],
        relations=[
            KnowledgeRelationResponse(
                kind=relation.kind,
                source=str(relation.source),
                target=str(relation.target),
            )
            for relation in course.structure.relations
        ],
        revision=revision,
    )


# --- 学习目标 -------------------------------------------------------------


class TimeWindowInput(BaseModel):
    """时间范围的请求体 ✓✓。"""

    start: date
    end: date


class DailyEffortInput(BaseModel):
    """每日投入的请求体 ✓✓。"""

    minutes_per_day: int = Field(gt=0, description="每天投入的分钟数")


class CapabilityRequirementInput(BaseModel):
    """能力要求的请求体 ✓✓。"""

    point_id: str = Field(min_length=1, description="知识点标识")
    outcome: str = Field(min_length=1, description="支撑目标的哪一条学习结果")


class GoalCreate(BaseModel):
    """登记学习目标的请求体 ✓✓。"""

    learner_id: str = Field(min_length=1, description="学习者标识")
    course_id: str = Field(min_length=1, description="课程标识")
    statement: str = Field(min_length=1, description="目标陈述")
    outcomes: list[str] = Field(min_length=1, description="可验证的学习结果")
    requirements: list[CapabilityRequirementInput] = Field(
        default_factory=list,
        description="能力要求",
    )
    time_window: TimeWindowInput | None = Field(default=None, description="时间范围")
    daily_effort: DailyEffortInput | None = Field(default=None, description="每日投入")
    prerequisites: list[str] = Field(default_factory=list, description="前置条件")


class BindRequirementsRequest(BaseModel):
    """绑定能力要求的请求体 ✓✓。

    **它对应领域层的两步流程** ✓✓——**目标是草稿时先绑定要求、再激活** ✓✓
    （**诊断之前还不知道要掌握哪些知识点** ✓✓，**激活之后就不许改了** ✓✓——
    **那是范围变更** ✓✓，**归计划调整管** ✓✓）✓✓。
    """

    requirements: list[CapabilityRequirementInput] = Field(
        description="要绑定的能力要求",
    )


class GoalTransitionRequest(BaseModel):
    """目标状态迁移的请求体 ✓✓。"""

    action: Literal["activate", "suspend", "resume", "achieve", "abandon", "expire"] = Field(
        description="迁移动作"
    )
    reason: str = Field(min_length=1, description="迁移理由")
    at: float = Field(description="发生时刻（epoch 秒）")


class GoalResponse(BaseModel):
    """学习目标的响应体 ✓✓。"""

    id: str
    learner_id: str
    course_id: str
    statement: str
    outcomes: list[str]
    requirements: list[CapabilityRequirementInput]
    time_window: TimeWindowInput | None
    daily_effort: DailyEffortInput | None
    prerequisites: list[str]
    status: str
    revision: int


def goal_to_response(goal: LearningGoal, revision: int) -> GoalResponse:
    """学习目标 → 响应体 ✓✓。

    Args:
        goal: 学习目标 ✓✓。
        revision: 存储版本号 ✓✓。

    Returns:
        响应体 ✓✓。
    """
    return GoalResponse(
        id=str(goal.id),
        learner_id=str(goal.learner_id),
        course_id=str(goal.course_id),
        statement=goal.statement,
        outcomes=list(goal.outcomes),
        requirements=[
            CapabilityRequirementInput(
                point_id=str(item.point_id),
                outcome=item.outcome,
            )
            for item in goal.requirements
        ],
        time_window=(
            TimeWindowInput(start=goal.time_window.start, end=goal.time_window.end)
            if goal.time_window is not None
            else None
        ),
        daily_effort=(
            DailyEffortInput(minutes_per_day=goal.daily_effort.minutes_per_day)
            if goal.daily_effort is not None
            else None
        ),
        prerequisites=[str(item) for item in goal.prerequisites],
        status=goal.status,
        revision=revision,
    )


# --- 诊断 -----------------------------------------------------------------


class EvidenceInputModel(BaseModel):
    """诊断证据的请求体 ✓✓。"""

    exercise_id: str = Field(min_length=1, description="题目标识")
    answer: str = Field(min_length=1, description="学习者的作答")
    grading: Grading = Field(description="判官的结论：correct / incorrect / undecided")


class VerdictInputModel(BaseModel):
    """诊断判定的请求体 ✓✓。"""

    point_id: str = Field(min_length=1, description="被判定的知识点")
    verdict: Verdict = Field(description="判定结果：known / unknown / gap")
    reason: str = Field(min_length=1, description="判定理由")
    evidence: list[EvidenceInputModel] = Field(
        default_factory=list,
        description="支撑这条判定的依据",
    )


class DiagnosisCreate(BaseModel):
    """记录诊断的请求体 ✓✓。"""

    at: float = Field(description="诊断发生的时刻（epoch 秒）")
    verdicts: list[VerdictInputModel] = Field(description="判定与依据")
    unmapped_evidence: list[EvidenceInputModel] = Field(
        default_factory=list,
        description="不支撑任何判定的作答（映射缺失的作答仍然是事实）",
    )


class DiagnosticExerciseResponse(BaseModel):
    """诊断题的响应体 ✓✓。"""

    id: str
    prompt: str
    point_id: str | None
    difficulty: str
    expected_answer: str


class DiagnosticEvidenceResponse(BaseModel):
    """诊断证据的响应体 ✓✓。"""

    exercise: DiagnosticExerciseResponse
    answer: str
    grading: str
    point_id: str | None


class DiagnosticVerdictResponse(BaseModel):
    """诊断判定的响应体 ✓✓。"""

    point_id: str
    verdict: str
    reason: str
    evidence: list[DiagnosticEvidenceResponse]


class DiagnosisResponse(BaseModel):
    """诊断的响应体 ✓✓。"""

    id: str
    learner_id: str
    goal_id: str
    at: float
    verdicts: list[DiagnosticVerdictResponse]
    evidence: list[DiagnosticEvidenceResponse]
    revision: int


def evidence_to_response(evidence: DiagnosticEvidence) -> DiagnosticEvidenceResponse:
    """诊断证据 → 响应体 ✓✓。

    Args:
        evidence: 诊断证据 ✓✓。

    Returns:
        响应体 ✓✓。
    """
    return DiagnosticEvidenceResponse(
        exercise=DiagnosticExerciseResponse(
            id=evidence.exercise.id,
            prompt=evidence.exercise.prompt,
            point_id=(
                str(evidence.exercise.point_id) if evidence.exercise.point_id is not None else None
            ),
            difficulty=evidence.exercise.difficulty,
            expected_answer=evidence.exercise.expected_answer,
        ),
        answer=evidence.submission.answer,
        grading=evidence.grading,
        point_id=str(evidence.point_id) if evidence.point_id is not None else None,
    )


def verdict_to_response(verdict: DiagnosticVerdict) -> DiagnosticVerdictResponse:
    """诊断判定 → 响应体 ✓✓。

    Args:
        verdict: 诊断判定 ✓✓。

    Returns:
        响应体 ✓✓。
    """
    return DiagnosticVerdictResponse(
        point_id=str(verdict.point_id),
        verdict=verdict.verdict,
        reason=verdict.reason,
        evidence=[evidence_to_response(item) for item in verdict.evidence],
    )


def diagnosis_to_response(diagnosis: Diagnosis, revision: int) -> DiagnosisResponse:
    """诊断 → 响应体 ✓✓。

    Args:
        diagnosis: 诊断 ✓✓。
        revision: 存储版本号 ✓✓。

    Returns:
        响应体 ✓✓。
    """
    return DiagnosisResponse(
        id=str(diagnosis.id),
        learner_id=str(diagnosis.learner_id),
        goal_id=str(diagnosis.goal_id),
        at=diagnosis.at,
        verdicts=[verdict_to_response(item) for item in diagnosis.verdicts],
        evidence=[evidence_to_response(item) for item in diagnosis.evidence],
        revision=revision,
    )


def evidence_input_to_domain(entry: EvidenceInputModel) -> EvidenceInput:
    """证据请求体 → 应用层输入 ✓✓。

    Args:
        entry: 请求体 ✓✓。

    Returns:
        应用层输入 ✓✓。
    """
    return EvidenceInput(
        exercise_id=entry.exercise_id,
        answer=entry.answer,
        grading=entry.grading,
    )


def verdict_input_to_domain(entry: VerdictInputModel) -> VerdictInput:
    """判定请求体 → 应用层输入 ✓✓。

    Args:
        entry: 请求体 ✓✓。

    Returns:
        应用层输入 ✓✓。
    """
    return VerdictInput(
        point_id=KnowledgePointId(entry.point_id),
        verdict=entry.verdict,
        reason=entry.reason,
        evidence=tuple(evidence_input_to_domain(item) for item in entry.evidence),
    )


# --- 学习计划 -------------------------------------------------------------


class LearningUnitResponse(BaseModel):
    """学习单元的响应体 ✓✓。"""

    point_id: str
    title: str
    reason: str
    outcomes: list[str]
    estimated_minutes: int
    depends_on: list[str]
    day: int | None


class PlanOverloadResponse(BaseModel):
    """时间超载的响应体 ✓✓。

    **它不是错误** ✓✓——**装不下是需要人来决定的事实** ✓✓（**加时间、延期限，
    还是砍范围** ✓✓），**所以它在响应里，不在错误里** ✓✓ ✓✓。
    """

    total_minutes: int
    required_days: int
    available_days: int
    daily_capacity: int
    critical_days: int
    shortfall_days: int
    capacity_days: int


class LearningPlanResponse(BaseModel):
    """学习计划的响应体 ✓✓。"""

    goal_id: str
    units: list[LearningUnitResponse]
    overload: PlanOverloadResponse | None
    unmet_prerequisites: list[str]
    diagnosis_id: str | None


class PlanVersionResponse(BaseModel):
    """计划版本的响应体 ✓✓。"""

    id: str
    plan_id: str
    number: int
    at: float
    reason: str
    plan: LearningPlanResponse
    added: list[str]
    removed: list[str]
    changed: list[str]


def plan_to_response(plan: LearningPlan) -> LearningPlanResponse:
    """学习计划 → 响应体 ✓✓。

    Args:
        plan: 学习计划 ✓✓。

    Returns:
        响应体 ✓✓。
    """
    return LearningPlanResponse(
        goal_id=str(plan.goal_id),
        units=[unit_to_response(unit) for unit in plan.units],
        overload=(
            PlanOverloadResponse(
                total_minutes=plan.overload.total_minutes,
                required_days=plan.overload.required_days,
                available_days=plan.overload.available_days,
                daily_capacity=plan.overload.daily_capacity,
                critical_days=plan.overload.critical_days,
                shortfall_days=plan.overload.shortfall_days,
                capacity_days=plan.overload.capacity_days,
            )
            if plan.overload is not None
            else None
        ),
        unmet_prerequisites=[str(item) for item in plan.unmet_prerequisites],
        diagnosis_id=str(plan.diagnosis_id) if plan.diagnosis_id is not None else None,
    )


def unit_to_response(unit: LearningUnit) -> LearningUnitResponse:
    """学习单元 → 响应体 ✓✓。

    Args:
        unit: 学习单元 ✓✓。

    Returns:
        响应体 ✓✓。
    """
    return LearningUnitResponse(
        point_id=str(unit.point_id),
        title=unit.title,
        reason=unit.reason,
        outcomes=list(unit.outcomes),
        estimated_minutes=unit.estimated_minutes,
        depends_on=[str(item) for item in unit.depends_on],
        day=unit.day,
    )


def plan_version_to_response(version: PlanVersion) -> PlanVersionResponse:
    """计划版本 → 响应体 ✓✓。

    Args:
        version: 计划版本 ✓✓。

    Returns:
        响应体 ✓✓。
    """
    delta = version.delta
    return PlanVersionResponse(
        id=str(version.id),
        plan_id=str(version.plan_id),
        number=version.number,
        at=version.at,
        reason=version.reason,
        plan=plan_to_response(version.plan),
        added=[str(item) for item in delta.added] if delta is not None else [],
        removed=[str(item) for item in delta.removed] if delta is not None else [],
        changed=[str(item) for item in delta.changed] if delta is not None else [],
    )


# --- 异步任务 -----------------------------------------------------------


class TaskCreate(BaseModel):
    """提交任务的请求体 ✓✓。

    **``payload`` 是处理器自己解释的** ✓✓——**API 层不认识它的形状** ✓✓，
    **那是处理器的事** ✓✓（**API 层是薄翻译层** ✓✓，ADR-0060 ✓✓）✓✓。
    """

    kind: str = Field(min_length=1, description="任务种类")
    """**任务种类** ✓✓——**决定谁处理它** ✓✓。"""

    subject: str = Field(min_length=1, description="任务对象")
    """**这件事是关于什么的** ✓✓。"""

    payload: dict[str, Any] = Field(default_factory=dict, description="处理器自己解释的数据")
    """**处理器的数据** ✓✓。"""


class TaskCancelRequest(BaseModel):
    """叫停任务的请求体 ✓✓。"""

    reason: str = Field(min_length=1, description="叫停的理由")
    """**为什么叫停** ✓✓——**要能回答** ✓✓ ✓✓。"""


class TaskAnswerRequest(BaseModel):
    """回答确认的请求体 ✓✓。

    **「点头」与「说不」是两个值** ✓✓——**不是布尔** ✓✓。
    **布尔分不出「还没答」与「明确拒绝」** ✗✗ ✓✓。
    """

    decision: Literal["approve", "reject"] = Field(description="approve 或 reject")
    """**人的决定** ✓✓。"""

    reason: str = Field(default="", description="理由；拒绝时必填")
    """**理由** ✓✓——**拒绝时必填** ✓✓ ✓✓。"""


class TaskConfirmationResponse(BaseModel):
    """待确认内容的响应体 ✓✓。"""

    id: str = Field(description="确认凭证的标识")
    """**确认凭证的标识** ✓✓。"""

    kind: str = Field(description="要确认的东西是什么")
    """**要确认的东西是什么** ✓✓。"""

    summary: str = Field(description="一句话说清要确认什么")
    """**一句话说清** ✓✓。"""

    changes: list[str] = Field(default_factory=list, description="逐条列出这次要改什么")
    """**逐条列出** ✓✓。"""

    reason: str = Field(default="", description="为什么需要确认")
    """**为什么需要确认** ✓✓。"""

    fingerprint: str = Field(default="", description="提案内容的指纹")
    """**提案内容的指纹** ✓✓——**确认的是具体的一版** ✓✓ ✓✓。"""


class TaskResultResponse(BaseModel):
    """产出物的响应体 ✓✓。"""

    kind: str = Field(description="产出的种类")
    """**产出的种类** ✓✓。"""

    id: str = Field(description="产出的标识")
    """**产出的标识** ✓✓。"""

    summary: str = Field(default="", description="一句话说明")
    """**一句话说明** ✓✓。"""


class TaskEventResponse(BaseModel):
    """任务事件的响应体 ✓✓。

    **``sequence`` 是 SSE 的游标** ✓✓——**客户端拿它接着收** ✓✓ ✓✓。
    """

    sequence: int = Field(description="第几条")
    """**第几条** ✓✓。"""

    kind: str = Field(description="发生了什么")
    """**发生了什么** ✓✓。"""

    at: float = Field(description="什么时候发生的")
    """**什么时候发生的** ✓✓。"""

    message: str = Field(description="一句话说清")
    """**一句话说清** ✓✓。"""

    confirmation: TaskConfirmationResponse | None = Field(
        default=None,
        description="待确认的内容",
    )
    """**待确认的内容** ✓✓。"""

    result: TaskResultResponse | None = Field(default=None, description="产出物")
    """**产出物** ✓✓。"""


class TaskResponse(BaseModel):
    """任务的响应体 ✓✓。

    **它带 ``revision``** ✓✓——**乐观锁的版本号要露给客户端** ✓✓，
    **不然下次写就是静默覆盖** ✗✗ ✓✓。
    """

    id: str = Field(description="任务标识")
    """**任务标识** ✓✓。"""

    kind: str = Field(description="任务种类")
    """**任务种类** ✓✓。"""

    subject: str = Field(description="任务对象")
    """**任务对象** ✓✓。"""

    state: str = Field(description="当前状态")
    """**当前状态** ✓✓。"""

    created_at: float = Field(description="什么时候提交的")
    """**什么时候提交的** ✓✓。"""

    revision: int = Field(description="存储版本号")
    """**存储版本号** ✓✓。"""

    confirmation: TaskConfirmationResponse | None = Field(
        default=None,
        description="当前待确认的内容",
    )
    """**当前待确认的内容** ✓✓。"""

    result: TaskResultResponse | None = Field(default=None, description="产出物")
    """**产出物** ✓✓。"""


def task_event_to_response(event: TaskEvent) -> TaskEventResponse:
    """任务事件 → 响应体 ✓✓。

    Args:
        event: 事件 ✓✓。

    Returns:
        响应体 ✓✓。
    """
    confirmation = event.confirmation
    result = event.result
    return TaskEventResponse(
        sequence=event.sequence,
        kind=event.kind,
        at=event.at,
        message=event.message,
        confirmation=(
            TaskConfirmationResponse(
                id=confirmation.id,
                kind=confirmation.kind,
                summary=confirmation.summary,
                changes=list(confirmation.changes),
                reason=confirmation.reason,
                fingerprint=confirmation.fingerprint,
            )
            if confirmation is not None
            else None
        ),
        result=(
            TaskResultResponse(
                kind=result.kind,
                id=result.id,
                summary=result.summary,
            )
            if result is not None
            else None
        ),
    )


def task_to_response(task: Task, revision: int) -> TaskResponse:
    """任务 → 响应体 ✓✓。

    Args:
        task: 任务 ✓✓。
        revision: 存储版本号 ✓✓。

    Returns:
        响应体 ✓✓。
    """
    confirmation = task.confirmation
    result = task.result
    return TaskResponse(
        id=str(task.id),
        kind=task.kind,
        subject=task.subject,
        state=task.state,
        created_at=task.created_at,
        revision=revision,
        confirmation=(
            TaskConfirmationResponse(
                id=confirmation.id,
                kind=confirmation.kind,
                summary=confirmation.summary,
                changes=list(confirmation.changes),
                reason=confirmation.reason,
                fingerprint=confirmation.fingerprint,
            )
            if confirmation is not None
            else None
        ),
        result=(
            TaskResultResponse(kind=result.kind, id=result.id, summary=result.summary)
            if result is not None
            else None
        ),
    )


# --- 列表与学习进度 -------------------------------------------------------


class PointTransitionResponse(BaseModel):
    """知识点学习状态的一次迁移 ✓✓。

    **它是历史** ✓✓--**状态由迁移折叠出来** ✓✓（ADR-0018 ✓✓），
    **所以进度响应里给的是历史，不是状态** ✓✓ ✓✓。
    """

    source: str = Field(description="从哪个状态来")
    """**从哪个状态来** ✓✓。"""

    target: str = Field(description="到哪个状态去")
    """**到哪个状态去** ✓✓。"""

    at: float = Field(description="什么时候发生的")
    """**什么时候发生的** ✓✓。"""

    reason: str = Field(description="为什么")
    """**为什么** ✓✓。"""


class PointProgressResponse(BaseModel):
    """某个知识点的学习进度 ✓✓。"""

    point_id: str = Field(description="知识点标识")
    """**知识点标识** ✓✓。"""

    state: str = Field(description="当前学习状态")
    """**当前学习状态** ✓✓--**由迁移历史派生** ✓✓ ✓✓。"""

    transitions: list[PointTransitionResponse] = Field(
        default_factory=list,
        description="状态迁移历史",
    )
    """**状态迁移历史** ✓✓。"""


class ProgressResponse(BaseModel):
    """学习进度的响应体 ✓✓。"""

    learner_id: str = Field(description="学习者标识")
    """**学习者标识** ✓✓。"""

    course_id: str = Field(description="课程标识")
    """**课程标识** ✓✓。"""

    points: list[PointProgressResponse] = Field(default_factory=list, description="各知识点的进度")
    """**各知识点的进度** ✓✓。"""


def progress_to_response(progress: LearningProgress) -> ProgressResponse:
    """学习进度 → 响应体 ✓✓。

    Args:
        progress: 学习进度 ✓✓。

    Returns:
        响应体 ✓✓。
    """
    return ProgressResponse(
        learner_id=str(progress.learner_id),
        course_id=str(progress.course_id),
        points=[
            PointProgressResponse(
                point_id=str(item.point_id),
                state=item.state,
                transitions=[
                    PointTransitionResponse(
                        source=transition.source,
                        target=transition.target,
                        at=transition.at,
                        reason=transition.reason,
                    )
                    for transition in item.transitions
                ],
            )
            for item in progress.points
        ],
    )


class ExerciseCreate(BaseModel):
    """登记一道诊断题的请求体 ✓✓。

    **题目是登记进来的** ✓✓--**不是当场生成的** ✓✓（**生成要调模型** ✗✗，
    **手写的题同样合法** ✓✓）✓✓。

    **``point_id`` 可以不给** ✓✓--**映射缺失必须能被表达** ✓✓
    （ADR-0023 ✓✓）✓✓。
    """

    prompt: str = Field(min_length=1, description="题面")
    """**题面** ✓✓。"""

    point_id: str | None = Field(default=None, description="考哪个知识点")
    """**考哪个知识点** ✓✓--**不给就是映射缺失** ✓✓ ✓✓。"""

    expected_answer: str = Field(default="", description="参考答案")
    """**参考答案** ✓✓--**判定对错的标准** ✓✓ ✓✓。"""

    difficulty: Literal["basic", "intermediate", "advanced"] = Field(
        default="intermediate",
        description="难度",
    )
    """**难度** ✓✓。"""

    rationale: str = Field(default="", description="出题理由")
    """**出题理由** ✓✓--**让人能审** ✓✓ ✓✓。"""


__all__ = [
    "BindRequirementsRequest",
    "CapabilityRequirementInput",
    "CourseCreate",
    "CourseResponse",
    "DailyEffortInput",
    "DiagnosisCreate",
    "DiagnosisResponse",
    "DiagnosticEvidenceResponse",
    "DiagnosticExerciseResponse",
    "DiagnosticVerdictResponse",
    "EvidenceInputModel",
    "ExerciseCreate",
    "GoalCreate",
    "GoalResponse",
    "GoalTransitionRequest",
    "KnowledgePointInput",
    "KnowledgePointResponse",
    "KnowledgeRelationInput",
    "KnowledgeRelationResponse",
    "LearnerCreate",
    "LearnerResponse",
    "LearningPlanResponse",
    "LearningUnitResponse",
    "PlanOverloadResponse",
    "PlanVersionResponse",
    "PointProgressResponse",
    "PointTransitionResponse",
    "ProgressResponse",
    "TaskAnswerRequest",
    "TaskCancelRequest",
    "TaskConfirmationResponse",
    "TaskCreate",
    "TaskEventResponse",
    "TaskResponse",
    "TaskResultResponse",
    "TimeWindowInput",
    "VerdictInputModel",
    "course_to_response",
    "diagnosis_to_response",
    "evidence_input_to_domain",
    "goal_to_response",
    "learner_to_response",
    "plan_to_response",
    "plan_version_to_response",
    "progress_to_response",
    "task_event_to_response",
    "task_to_response",
    "unit_to_response",
    "verdict_input_to_domain",
]
