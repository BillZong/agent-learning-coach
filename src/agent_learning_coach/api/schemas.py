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

from agent_learning_coach.core.application.dashboard import DashboardView
from agent_learning_coach.core.application.practice import PracticeOutcome
from agent_learning_coach.core.application.registration import EvidenceInput, VerdictInput
from agent_learning_coach.core.learning.diagnosis import (
    DegradationReport,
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
from agent_learning_coach.core.learning.exercise import Exercise
from agent_learning_coach.core.learning.goal import LearningGoal
from agent_learning_coach.core.learning.planning import LearningPlan, LearningUnit
from agent_learning_coach.core.learning.progress import LearningProgress
from agent_learning_coach.core.learning.review import ReviewHistory, ReviewTask
from agent_learning_coach.core.learning.rubric import Rubric
from agent_learning_coach.core.learning.session import LearningSession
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
    api_key: str | None = None
    """**签发的凭证** ✓✓--**只在登记与重签发时出现一次** ✓✓。

    **之后谁都没有** ✗✗--**只存哈希** ✗✗ ✓✓。**客户端要自己存好** ✓✓ ✓✓。
    """


def learner_to_response(
    learner: Learner,
    revision: int,
    api_key: str | None = None,
) -> LearnerResponse:
    """学习者 → 响应体 ✓✓。

    Args:
        learner: 学习者 ✓✓。
        revision: 存储版本号 ✓✓。
        api_key: **刚签发的凭证** ✓✓；不给就不出现 ✓✓ ✓✓。

    Returns:
        响应体 ✓✓。
    """
    return LearnerResponse(
        id=str(learner.id),
        name=learner.name,
        background=list(learner.background),
        preferences=list(learner.preferences),
        revision=revision,
        api_key=api_key,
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


class DiagnosisDegradationResponse(BaseModel):
    """**这次诊断降级了什么** ✓✓--**学习者要看得见** ✓✓。

    **降级不是失败** ✓✓--**它是一次诊断的正常结果** ✓✓--**但学习者有权知道
    「这次没测到什么」** ✓✓ ✓✓。
    """

    unmapped: int = 0
    """**有几道题没对上考点** ✓✓--**它们的作答还在，但不计入任何判定** ✓✓ ✓✓。"""

    undecided: int = 0
    """**有几道判不了** ✓✓--**开放题之类没有唯一答案** ✓✓ ✓✓。"""

    points: list[str] = Field(default_factory=list)
    """**受影响的知识点** ✓✓--**映射缺失的不在里面** ✓✓（**它们不指向任何知识点**
    ✓✓）✓✓。"""


class DiagnosisResponse(BaseModel):
    """诊断的响应体 ✓✓。"""

    id: str
    learner_id: str
    goal_id: str
    at: float
    verdicts: list[DiagnosticVerdictResponse]
    evidence: list[DiagnosticEvidenceResponse]
    revision: int
    degradation: DiagnosisDegradationResponse = Field(default_factory=DiagnosisDegradationResponse)
    """**降级情况** ✓✓--**没有降级时是空的** ✓✓--**「没有降级」与「没有报告」是
    同一件事** ✓✓ ✓✓。"""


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
        degradation=_degradation_response(diagnosis.degradation()),
    )


def _degradation_response(report: DegradationReport) -> DiagnosisDegradationResponse:
    """降级报告 → 响应体 ✓✓。

    Args:
        report: 降级报告 ✓✓。

    Returns:
        响应体 ✓✓。
    """
    return DiagnosisDegradationResponse(
        unmapped=len(report.unmapped_evidence),
        undecided=len(report.undecided_evidence),
        points=[str(item) for item in report.affected_points],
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
    kind: str = Field(default="learn", description="learn / review")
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
        kind=unit.kind,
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


# --- 学习看板 -------------------------------------------------------------


class DashboardNextStepResponse(BaseModel):
    """「接下来做什么」的响应体 ✓✓。

    **它只有四种** ✓✓：``unit`` / ``weakness`` / ``done`` / ``empty`` ✓✓。
    """

    kind: str = Field(description="unit / weakness / done / empty")
    point_id: str | None = None
    title: str = ""
    detail: str = ""
    estimated_minutes: int | None = None
    day: int | None = None
    unit_kind: str = Field(default="learn", description="单元的种类：learn / review")


class DashboardMasterySampleResponse(BaseModel):
    """**掌握度曲线上的一个样本** ✓✓--**时间维度** ✓✓。

    **它是「截至那一刻」的估计** ✓✓--**不是变化量** ✓✓ ✓✓。
    """

    at: float = Field(description="那一刻（epoch 秒）")
    """**那一刻** ✓✓。"""

    mastery: float | None = Field(default=None, description="那一刻的掌握度")
    """**掌握度** ✓✓--**「不知道」是空，不是 0** ✓✓（ADR-0023 ✓✓）✓✓。"""

    certainty: float | None = Field(default=None, description="那一刻的确信度")
    """**确信度** ✓✓--**没有估计时是空** ✓✓ ✓✓。"""


class DashboardPointResponse(BaseModel):
    """一个知识点在看板上的响应体 ✓✓。

    **``mastery`` 与 ``certainty`` 可以是空** ✓✓--**没有证据就没有估计** ✓✓，
    **「不知道」不是 0** ✓✓（ADR-0023 ✓✓）✓✓。

    **``mastery_history`` 是时间维度** ✓✓--**没有证据时是空的** ✓✓--**空列表既
    可能表示「没有证据」，也表示「这一段没给」** ✗✗--**所以它是可选的** ✓✓
    ✓✓。
    """

    point_id: str
    title: str
    state: str
    mastery: float | None = None
    certainty: float | None = None
    evidence: list[str] = Field(default_factory=list)
    weak: bool = False
    urgency: float | None = None
    blocked_by: list[str] = Field(default_factory=list)
    blocking: list[str] = Field(default_factory=list)
    mastery_history: list[DashboardMasterySampleResponse] = Field(
        default_factory=list,
        description="**掌握度曲线**——截至那一刻的估计",
    )
    """**时间维度** ✓✓--**按时刻升序** ✓✓ ✓✓。"""


class WeaknessResponse(BaseModel):
    """薄弱点的响应体 ✓✓。

    **它自带解释** ✓✓--**「为什么说他弱」要能回答** ✓✓（ADR-0058 ✓✓）✓✓。
    """

    point_id: str
    title: str
    mastery: float
    certainty: float
    urgency: float
    evidence: list[str] = Field(default_factory=list)
    blocked_by: list[str] = Field(default_factory=list)
    blocking: list[str] = Field(default_factory=list)
    root_cause: bool = False
    explanation: str


class PlanChangeResponse(BaseModel):
    """计划变更的响应体 ✓✓。"""

    number: int
    at: float
    reason: str
    summary: str
    added: list[str] = Field(default_factory=list)
    removed: list[str] = Field(default_factory=list)
    changed: list[str] = Field(default_factory=list)


class DashboardResponse(BaseModel):
    """学习看板的响应体 ✓✓。

    **它是一个读模型** ✓✓--**把事实拼起来的样子** ✓✓--**所以它不落库** ✓✓
    （ADR-0026 ✓✓）✓✓。
    """

    learner_id: str
    course_id: str
    goal_id: str | None = None
    next_step: DashboardNextStepResponse
    points: list[DashboardPointResponse] = Field(default_factory=list)
    weaknesses: list[WeaknessResponse] = Field(default_factory=list)
    plan: PlanVersionResponse | None = None
    changes: list[PlanChangeResponse] = Field(default_factory=list)

    due_reviews: list[DueReviewResponse] = Field(
        default_factory=list,
        description="到期该复习的点；空的时候看 reviews_at 才知道是「没有」还是「不知道」",
    )
    """**到期该复习的点** ✓✓--**按到期时刻排** ✓✓ ✓✓。"""

    reviews_at: float | None = Field(
        default=None,
        description="这些复习是按哪个时刻算的；为空表示没问过",
    )
    """**算复习的时刻** ✓✓--**为空是「不知道」，不是「没有到期」** ✓✓ ✓✓。"""


def dashboard_to_response(view: DashboardView) -> DashboardResponse:
    """学习看板 → 响应体 ✓✓。

    Args:
        view: 看板 ✓✓。

    Returns:
        响应体 ✓✓。
    """
    titles = {item.point_id: item.title for item in view.points}
    names = dict(view.titles)
    for point_id, title in titles.items():
        names.setdefault(point_id, title)
    step = view.next_step
    return DashboardResponse(
        learner_id=str(view.learner_id),
        course_id=str(view.course_id),
        goal_id=str(view.goal_id) if view.goal_id is not None else None,
        next_step=DashboardNextStepResponse(
            kind=step.kind,
            point_id=str(step.point_id) if step.point_id is not None else None,
            title=step.title,
            detail=step.detail,
            estimated_minutes=step.estimated_minutes,
            unit_kind=step.unit_kind,
            day=step.day,
        ),
        points=[
            DashboardPointResponse(
                point_id=str(item.point_id),
                title=item.title,
                state=item.state,
                mastery=item.mastery,
                certainty=item.certainty,
                evidence=list(item.evidence),
                weak=item.weak,
                urgency=item.urgency,
                blocked_by=[str(value) for value in item.blocked_by],
                blocking=[str(value) for value in item.blocking],
                mastery_history=[
                    DashboardMasterySampleResponse(
                        at=sample.at,
                        mastery=sample.mastery,
                        certainty=sample.certainty,
                    )
                    for sample in item.history
                ],
            )
            for item in view.points
        ],
        weaknesses=[
            WeaknessResponse(
                point_id=str(item.point_id),
                title=titles.get(item.point_id, str(item.point_id)),
                mastery=item.mastery,
                certainty=item.certainty,
                urgency=item.urgency,
                evidence=list(item.evidence),
                blocked_by=[str(value) for value in item.blocked_by],
                blocking=[str(value) for value in item.blocking],
                root_cause=item.is_root_cause,
                explanation=item.explain(names),
            )
            for item in view.weaknesses
        ],
        plan=plan_version_to_response(view.plan) if view.plan is not None else None,
        changes=[
            PlanChangeResponse(
                number=change.version.number,
                at=change.version.at,
                reason=change.version.reason,
                summary=change.summary(),
                added=(
                    [str(value) for value in change.version.delta.added]
                    if change.version.delta is not None
                    else []
                ),
                removed=(
                    [str(value) for value in change.version.delta.removed]
                    if change.version.delta is not None
                    else []
                ),
                changed=(
                    [str(value) for value in change.version.delta.changed]
                    if change.version.delta is not None
                    else []
                ),
            )
            for change in view.changes
        ],
        due_reviews=[due_review_to_response(task) for task in view.due_reviews],
        reviews_at=view.reviews_at,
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

    fingerprint: str = Field(default="", description="你看到的那一版的指纹；点头时必填")
    """**提案指纹** ✓✓——**点头时必填** ✓✓（**提案变了，指纹就变** ✓✓，
    ADR-0058 ✓✓）--**拒绝时不用给** ✓✓ ✓✓。"""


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


class EventTicketResponse(BaseModel):
    """**事件流票据** ✓✓——**给 ``EventSource`` 用** ✓✓（ADR-0095 ✓✓）。

    **它不是密钥** ✓✓：**只能用一次、几十秒就过期、只换一条任务的事件流** ✓✓
    ✓✓。
    """

    ticket: str = Field(description="**一次性票据**——放进事件流的查询串")
    """**票面** ✓✓——**不透明字符串** ✓✓ ✓✓。"""

    expires_at: float = Field(description="什么时候过期（epoch 秒）")
    """**过期时刻** ✓✓——**客户端据此知道还剩多久** ✓✓ ✓✓。"""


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


class ReviewCreate(BaseModel):
    """**记一次复习** 的请求体 ✓✓。"""

    point_id: str = Field(description="复习的是哪个知识点")
    """**知识点标识** ✓✓。"""

    at: float = Field(description="复习时刻（epoch 秒）")
    """**复习时刻** ✓✓--**由调用方给** ✓✓--**服务端不替学习者决定「现在」** ✗✗ ✓✓。"""

    passed: bool = Field(description="这次有没有记住")
    """**这次有没有记住** ✓✓--**是判定，不是服务端猜的** ✓✓ ✓✓。"""


class ReviewRecordResponse(BaseModel):
    """**一条复习记录** 的响应体 ✓✓。"""

    point_id: str = Field(description="知识点标识")
    """**知识点标识** ✓✓。"""

    at: float = Field(description="复习时刻（epoch 秒）")
    """**复习时刻** ✓✓。"""

    passed: bool = Field(description="这次有没有记住")
    """**这次有没有记住** ✓✓。"""


class ReviewHistoryResponse(BaseModel):
    """**复习历史** 的响应体 ✓✓。"""

    learner_id: str = Field(description="学习者标识")
    """**学习者标识** ✓✓。"""

    course_id: str = Field(description="课程标识")
    """**课程标识** ✓✓。"""

    records: list[ReviewRecordResponse] = Field(default_factory=list, description="复习记录")
    """**复习记录** ✓✓--**按时间排** ✓✓ ✓✓。"""


class DueReviewResponse(BaseModel):
    """**一个到期的复习任务** 的响应体 ✓✓。"""

    point_id: str = Field(description="该复习哪个知识点")
    """**知识点标识** ✓✓。"""

    due_at: float = Field(description="到期时刻（epoch 秒）")
    """**到期时刻** ✓✓。"""

    interval_days: int = Field(description="这次的间隔（天）")
    """**间隔** ✓✓--**从复习历史算出来的** ✓✓--**没有实证** ✗✗ ✓✓。"""

    reason: str = Field(description="为什么现在该复习它")
    """**为什么** ✓✓--**「为什么学它」要能回答** ✓✓ ✓✓。"""


def review_history_to_response(history: ReviewHistory) -> ReviewHistoryResponse:
    """复习历史 → 响应体 ✓✓。

    Args:
        history: 复习历史。

    Returns:
        响应体。
    """
    return ReviewHistoryResponse(
        learner_id=str(history.learner_id),
        course_id=str(history.course_id),
        records=[
            ReviewRecordResponse(
                point_id=str(record.point_id),
                at=record.at,
                passed=record.passed,
            )
            for record in history.records
        ],
    )


def due_review_to_response(task: ReviewTask) -> DueReviewResponse:
    """到期复习任务 → 响应体 ✓✓。

    Args:
        task: 到期复习任务。

    Returns:
        响应体。
    """
    return DueReviewResponse(
        point_id=str(task.point_id),
        due_at=task.due_at,
        interval_days=task.interval_days,
        reason=task.reason,
    )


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


class DiagnosticExerciseCreate(BaseModel):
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


class DiagnosticExerciseGenerate(BaseModel):
    """**为目标生成诊断题**的请求体 ✓✓。

    **``point_ids`` 不给 = 目标要求的全部知识点** ✓✓--**诊断是给目标服务的**
    ✓✓--**不给就是「这个目标要诊断的那些点」** ✓✓ ✓✓。
    """

    point_ids: list[str] | None = Field(
        default=None,
        description="要考哪些点；不给则取目标要求的全部点",
    )
    """**要考哪些点** ✓✓--**给了就必须都在目标的要求里** ✓✓ ✓✓。"""

    difficulty: Literal["basic", "intermediate", "advanced"] = Field(
        default="intermediate",
        description="难度",
    )
    """**难度** ✓✓。"""


class DiagnosticExerciseGeneratedResponse(BaseModel):
    """**生成出来的诊断题** ✓✓--**附带「是新建的还是已有的」** ✓✓。"""

    exercises: list[DiagnosticExerciseResponse] = Field(description="题目列表")
    """**题目列表** ✓✓--**按点的顺序** ✓✓ ✓✓。"""

    created: bool = Field(description="这次有没有新建题目")
    """**True 表示这次新建了记录** ✓✓--**False 表示同内容的题此前已经在库里**
    ✓✓--**重复生成是覆盖，不是追加** ✓✓ ✓✓。"""


# --- 学习会话、练习与作答 -------------------------------------------------


class MessageResponse(BaseModel):
    """会话里的一条消息 ✓✓。"""

    message_id: str = Field(description="消息标识")
    """**消息标识** ✓✓。"""

    role: str = Field(description="谁说的：learner / coach")
    """**谁说的** ✓✓。"""

    content: str = Field(description="说了什么")
    """**说了什么** ✓✓。"""

    at: float = Field(description="什么时候说的")
    """**什么时候说的** ✓✓。"""

    citations: list[str] = Field(default_factory=list, description="引用了哪些材料")
    """**引用了哪些材料** ✓✓。"""


class SessionResponse(BaseModel):
    """学习会话的响应体 ✓✓。"""

    session_id: str = Field(description="会话标识")
    """**会话标识** ✓✓。"""

    learner_id: str = Field(description="学习者标识")
    """**学习者标识** ✓✓。"""

    course_id: str = Field(description="课程标识")
    """**课程标识** ✓✓。"""

    focus_point_id: str = Field(description="这次会话围绕的知识点")
    """**焦点知识点** ✓✓。"""

    mode: str = Field(description="教学模式")
    """**教学模式** ✓✓。"""

    created_at: float = Field(description="什么时候开始的")
    """**什么时候开始的** ✓✓。"""

    updated_at: float = Field(description="最后一条消息是什么时候")
    """**最后一条消息是什么时候** ✓✓。"""

    messages: list[MessageResponse] = Field(default_factory=list, description="消息")
    """**消息** ✓✓。"""


class SessionCreate(BaseModel):
    """开始一场会话的请求体 ✓✓。"""

    learner_id: str = Field(min_length=1, description="学习者标识")
    """**学习者标识** ✓✓。"""

    course_id: str = Field(min_length=1, description="课程标识")
    """**课程标识** ✓✓。"""

    focus_point_id: str = Field(min_length=1, description="这次会话围绕的知识点")
    """**焦点知识点** ✓✓。"""

    mode: Literal["direct", "socratic"] = Field(default="direct", description="教学模式")
    """**教学模式** ✓✓--**`direct` 讲清楚** ✓✓--**`socratic` 用追问引导** ✓✓。

    **两个选项现在都兑现得了** ✓✓--**Day 101 把 `socratic` 收掉了** ✗✗（**当时生产
    装配没接注入点，请求会 500** ✗✗）--**Day 102 把线接上，选项才回来** ✓✓
    （台账 P0-H ✓✓，ADR-0104 ✓✓）✓✓。"""

    at: float = Field(description="开始时刻（epoch 秒）")
    """**开始时刻** ✓✓。"""


class MessageCreate(BaseModel):
    """学习者发一条消息的请求体 ✓✓。"""

    content: str = Field(min_length=1, description="说了什么")
    """**说了什么** ✓✓。"""

    at: float = Field(description="什么时候说的（epoch 秒）")
    """**什么时候说的** ✓✓。"""


class ExerciseChoiceResponse(BaseModel):
    """一个选项 ✓✓。"""

    id: str = Field(description="选项标识")
    """**选项标识** ✓✓。"""

    text: str = Field(description="选项文字")
    """**选项文字** ✓✓。"""


class ExerciseResponse(BaseModel):
    """练习的响应体 ✓✓。

    **它不带答案** ✓✓——**正确选项与参考答案不发给浏览器** ✗✗，
    **那等于把题抄在客户端** ✗✗ ✓✓。
    """

    id: str = Field(description="题目标识")
    """**题目标识** ✓✓。"""

    course_id: str = Field(description="课程标识")
    """**课程标识** ✓✓。"""

    type: str = Field(description="题型：choice / short_answer / code / open")
    """**题型** ✓✓。"""

    prompt: str = Field(description="题面")
    """**题面** ✓✓。"""

    difficulty: str = Field(description="难度")
    """**难度** ✓✓。"""

    choices: list[ExerciseChoiceResponse] = Field(default_factory=list, description="选项")
    """**选项** ✓✓。"""

    knowledge: list[str] = Field(default_factory=list, description="考哪些知识点")
    """**考哪些知识点** ✓✓。"""

    language: str = Field(default="", description="代码题的语言")
    """**代码题的语言** ✓✓。"""

    starter_code: str = Field(default="", description="代码题的起始代码")
    """**代码题的起始代码** ✓✓。"""


class ExerciseChoiceInput(BaseModel):
    """一个选项的输入 ✓✓。"""

    id: str = Field(min_length=1, description="选项标识")
    """**选项标识** ✓✓。"""

    text: str = Field(min_length=1, description="选项文字")
    """**选项文字** ✓✓。"""


class PracticeExerciseGenerate(BaseModel):
    """**出题请求** ✓✓--**要考哪个点、什么题型、多难** ✓✓。

    **跟「登记一道练习」不同** ✓✓--**登记是手写的** ✗✗--**这里是模型出的**
    ✓✓ ✓✓。
    """

    course_id: str = Field(min_length=1, description="课程标识")
    """**课程标识** ✓✓--**练习属于哪门课** ✓✓。"""

    point_ids: list[str] = Field(min_length=1, description="考哪些知识点")
    """**考哪些知识点** ✓✓--**至少一个** ✓✓--**顺序就是出题理由的顺序** ✓✓ ✓✓。"""

    type: Literal["choice", "short_answer", "code", "open"] = Field(
        default="choice",
        description="题型",
    )
    """**题型** ✓✓--**由调用方决定** ✓✓--**模型不替它选** ✓✓ ✓✓。"""

    difficulty: Literal["basic", "intermediate", "advanced"] = Field(
        default="basic",
        description="难度",
    )
    """**难度** ✓✓--**必须与题目一致** ✓✓--**不一致会被质量闸拦下** ✓✓ ✓✓。"""

    language: str = Field(default="", description="编程语言（编程题必填）")
    """**编程语言** ✓✓--**编程题必填** ✓✓ ✓✓。"""

    target_outcome: str = Field(default="", description="要验证的能力")
    """**要验证哪条能力** ✓✓--**给了模型才知道这道题服务于什么** ✓✓ ✓✓。"""


class PracticeExerciseCreate(BaseModel):
    """登记一道练习的请求体 ✓✓。

    **练习是登记进来的** ✓✓——**跟诊断题一样** ✓✓（Day 59 ✓✓）：
    **生成要调模型** ✗✗，**而手写的题同样合法** ✓✓ ✓✓。
    """

    course_id: str = Field(min_length=1, description="课程标识")
    """**课程标识** ✓✓。"""

    type: Literal["choice", "short_answer", "code", "open"] = Field(
        description="题型",
    )
    """**题型** ✓✓。"""

    prompt: str = Field(min_length=1, description="题面")
    """**题面** ✓✓。"""

    difficulty: Literal["basic", "intermediate", "advanced"] = Field(
        default="intermediate",
        description="难度",
    )
    """**难度** ✓✓。"""

    point_ids: list[str] = Field(min_length=1, description="考哪些知识点")
    """**考哪些知识点** ✓✓——**至少一个** ✓✓ ✓✓。"""

    choices: list[ExerciseChoiceInput] = Field(default_factory=list, description="选项")
    """**选项** ✓✓。"""

    correct_choices: list[str] = Field(default_factory=list, description="哪些选项是对的")
    """**哪些选项是对的** ✓✓。"""

    expected_answer: str = Field(default="", description="参考答案")
    """**参考答案** ✓✓。"""

    language: str = Field(default="", description="代码题的语言")
    """**代码题的语言** ✓✓。"""

    starter_code: str = Field(default="", description="代码题的起始代码")
    """**代码题的起始代码** ✓✓。"""


class SubmissionCreate(BaseModel):
    """提交一次作答的请求体 ✓✓。"""

    learner_id: str = Field(min_length=1, description="学习者标识")
    """**学习者标识** ✓✓。"""

    exercise_id: str = Field(min_length=1, description="题目标识")
    """**题目标识** ✓✓。"""

    kind: Literal["choices", "text"] = Field(description="答案的形态")
    """**答案的形态** ✓✓。"""

    choices: list[str] = Field(default_factory=list, description="选了哪些选项")
    """**选了哪些选项** ✓✓。"""

    text: str = Field(default="", description="写的答案")
    """**写的答案** ✓✓。"""

    process: list[str] = Field(default_factory=list, description="作答过程")
    """**作答过程** ✓✓。"""

    at: float = Field(description="提交时刻（epoch 秒）")
    """**提交时刻** ✓✓。"""


class CriterionFeedbackResponse(BaseModel):
    """一个维度的评估结果 ✓✓。"""

    criterion_id: str = Field(description="维度标识")
    """**维度标识** ✓✓。"""

    name: str = Field(default="", description="维度名称")
    """**维度名称** ✓✓。"""

    level_id: str = Field(description="落在哪一档")
    """**落在哪一档** ✓✓。"""

    score: float = Field(description="这一档的分数")
    """**这一档的分数** ✓✓。"""

    weight: float = Field(description="维度权重")
    """**维度权重** ✓✓。"""

    verdict: str = Field(description="判定")
    """**判定** ✓✓。"""

    feedback: str = Field(default="", description="给学习者的反馈")
    """**给学习者的反馈** ✓✓——**用评分标准自己的话** ✓✓ ✓✓。"""

    evidence: list[str] = Field(default_factory=list, description="依据")
    """**依据** ✓✓——**逐字来自作答的片段** ✓✓ ✓✓。"""


class FeedbackResponse(BaseModel):
    """**一次作答的评估反馈** ✓✓——**界面要展示的就是它** ✓✓ ✓✓。"""

    submission_id: str = Field(description="提交标识")
    """**提交标识** ✓✓。"""

    exercise_id: str = Field(description="题目标识")
    """**题目标识** ✓✓。"""

    attempt: int = Field(description="第几次尝试")
    """**第几次尝试** ✓✓。"""

    verdict: str = Field(description="判定：correct / incorrect / undecided")
    """**判定** ✓✓。"""

    score: float | None = Field(default=None, description="得分；判不了时为空")
    """**得分** ✓✓——**判不了时是空的** ✓✓（**不是 0** ✓✓）✓✓。"""

    feedback: str = Field(description="一句话反馈")
    """**一句话反馈** ✓✓。"""

    criteria: list[CriterionFeedbackResponse] = Field(
        default_factory=list,
        description="逐维度结果",
    )
    """**逐维度结果** ✓✓。"""


class RubricLevelResponse(BaseModel):
    """评分标准的一档 ✓✓。"""

    id: str = Field(description="档位标识")
    """**档位标识** ✓✓。"""

    score: float = Field(description="这一档的分数")
    """**这一档的分数** ✓✓。"""

    descriptor: str = Field(default="", description="这一档长什么样")
    """**这一档长什么样** ✓✓。"""

    required: list[str] = Field(default_factory=list, description="必须出现的标记")
    """**必须出现的标记** ✓✓。"""

    forbidden: list[str] = Field(default_factory=list, description="不能出现的标记")
    """**不能出现的标记** ✓✓。"""


class RubricCriterionResponse(BaseModel):
    """评分标准的一个维度 ✓✓。"""

    id: str = Field(description="维度标识")
    """**维度标识** ✓✓。"""

    name: str = Field(description="维度名称")
    """**维度名称** ✓✓。"""

    description: str = Field(default="", description="维度说明")
    """**维度说明** ✓✓。"""

    weight: float = Field(description="权重")
    """**权重** ✓✓。"""

    levels: list[RubricLevelResponse] = Field(default_factory=list, description="档位")
    """**档位** ✓✓。"""


class RubricResponse(BaseModel):
    """评分标准的响应体 ✓✓。

    **学习者要看得见标准** ✓✓——**不然判分就是黑箱** ✗✗ ✓✓。
    """

    id: str = Field(description="标准标识")
    """**标准标识** ✓✓。"""

    course_id: str = Field(description="课程标识")
    """**课程标识** ✓✓。"""

    exercise_id: str = Field(description="题目标识")
    """**题目标识** ✓✓。"""

    structure: str = Field(description="结构：analytic / holistic / atomic")
    """**结构** ✓✓。"""

    level: str = Field(description="评估层面：output / process")
    """**评估层面** ✓✓。"""

    criteria: list[RubricCriterionResponse] = Field(default_factory=list, description="维度")
    """**维度** ✓✓。"""


def session_to_response(session: LearningSession) -> SessionResponse:
    """学习会话 → 响应体 ✓✓。

    Args:
        session: 会话 ✓✓。

    Returns:
        响应体 ✓✓--**带全部消息** ✓✓ ✓✓。
    """
    return SessionResponse(
        session_id=session.session_id,
        learner_id=str(session.learner_id),
        course_id=str(session.course_id),
        focus_point_id=session.focus_point_id,
        mode=session.mode,
        created_at=session.created_at,
        updated_at=session.updated_at,
        messages=[
            MessageResponse(
                message_id=message.identifier,
                role=message.role,
                content=message.content,
                at=message.at,
                citations=list(message.citations),
            )
            for message in session.messages
        ],
    )


def exercise_to_response(exercise: Exercise) -> ExerciseResponse:
    """练习 → 响应体 ✓✓。

    **它不带答案** ✓✓--**正确选项与参考答案不发给浏览器** ✗✗，
    **那等于把题抄在客户端** ✗✗ ✓✓。

    Args:
        exercise: 练习 ✓✓。

    Returns:
        响应体 ✓✓。
    """
    return ExerciseResponse(
        id=exercise.id,
        course_id=str(exercise.course_id),
        type=exercise.type,
        prompt=exercise.prompt,
        difficulty=exercise.difficulty,
        choices=[
            ExerciseChoiceResponse(id=choice.id, text=choice.text) for choice in exercise.choices
        ],
        knowledge=[str(point_id) for point_id in exercise.point_ids],
        language=exercise.language,
        starter_code=exercise.starter_code,
    )


def feedback_to_response(outcome: PracticeOutcome) -> FeedbackResponse:
    """**一次练习的结果 → 反馈响应体** ✓✓。

    Args:
        outcome: 练习结果 ✓✓。

    Returns:
        响应体 ✓✓。
    """
    evaluation = outcome.evaluation
    judgement = outcome.judgement
    criteria: list[CriterionFeedbackResponse] = []
    verdict = "undecided"
    if evaluation is not None:
        criteria.extend(
            CriterionFeedbackResponse(
                criterion_id=item.criterion_id,
                name=item.criterion_id,
                level_id=item.level_id,
                score=item.score,
                weight=item.weight,
                verdict=item.verdict,
                feedback=item.feedback,
                evidence=list(item.evidence),
            )
            for item in evaluation.criteria
        )
    if judgement is not None:
        verdict = judgement.verdict
    return FeedbackResponse(
        submission_id=outcome.submission.id,
        exercise_id=outcome.submission.exercise_id,
        attempt=outcome.submission.attempt,
        verdict=verdict,
        score=outcome.score,
        feedback=outcome.feedback,
        criteria=criteria,
    )


def rubric_to_response(rubric: Rubric) -> RubricResponse:
    """评分标准 → 响应体 ✓✓。

    Args:
        rubric: 评分标准 ✓✓。

    Returns:
        响应体 ✓✓。
    """
    return RubricResponse(
        id=rubric.id,
        course_id=str(rubric.course_id),
        exercise_id=rubric.exercise_id,
        structure=rubric.structure,
        level=rubric.level,
        criteria=[
            RubricCriterionResponse(
                id=criterion.id,
                name=criterion.name,
                description=criterion.description,
                weight=criterion.weight,
                levels=[
                    RubricLevelResponse(
                        id=level.id,
                        score=level.score,
                        descriptor=level.descriptor,
                        required=list(level.required),
                        forbidden=list(level.forbidden),
                    )
                    for level in criterion.levels
                ],
            )
            for criterion in rubric.criteria
        ],
    )


__all__ = [
    "BindRequirementsRequest",
    "CapabilityRequirementInput",
    "CourseCreate",
    "CourseResponse",
    "DailyEffortInput",
    "DashboardNextStepResponse",
    "DashboardPointResponse",
    "DashboardResponse",
    "DiagnosisCreate",
    "DiagnosisResponse",
    "DiagnosticEvidenceResponse",
    "DiagnosticExerciseCreate",
    "DiagnosticExerciseResponse",
    "DiagnosticVerdictResponse",
    "DueReviewResponse",
    "EvidenceInputModel",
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
    "PlanChangeResponse",
    "PlanOverloadResponse",
    "PlanVersionResponse",
    "PointProgressResponse",
    "PointTransitionResponse",
    "PracticeExerciseCreate",
    "ProgressResponse",
    "ReviewCreate",
    "ReviewHistoryResponse",
    "ReviewRecordResponse",
    "TaskAnswerRequest",
    "TaskCancelRequest",
    "TaskConfirmationResponse",
    "TaskCreate",
    "TaskEventResponse",
    "TaskResponse",
    "TaskResultResponse",
    "TimeWindowInput",
    "VerdictInputModel",
    "WeaknessResponse",
    "course_to_response",
    "dashboard_to_response",
    "diagnosis_to_response",
    "due_review_to_response",
    "evidence_input_to_domain",
    "exercise_to_response",
    "feedback_to_response",
    "goal_to_response",
    "learner_to_response",
    "plan_to_response",
    "plan_version_to_response",
    "progress_to_response",
    "review_history_to_response",
    "rubric_to_response",
    "session_to_response",
    "task_event_to_response",
    "task_to_response",
    "unit_to_response",
    "verdict_input_to_domain",
]
