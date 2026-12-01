"""API 层的路由——**HTTP 形状与用例之间的翻译**。

**每个路由只做四件事** ✓✓：

1. **收下请求体** ✓✓（**Pydantic 校验** ✓✓）；
2. **调应用层的用例** ✓✓（**不碰仓储、不碰领域规则** ✓✓）；
3. **把结果翻译成响应模型** ✓✓；
4. **出错就往上抛** ✓✓（**统一错误响应在 ``errors.py`` 里装** ✓✓，
   **路由里没有 ``try/except``** ✓✓）✓✓。

**为什么路由里一行业务判断都没有** ✓✓：**业务规则在领域层** ✓✓，
**编排顺序在应用层** ✓✓——**路由只是第三个角色** ✓✓：**把 HTTP 变成一次用例调用**
✓✓ ✓✓。

**五个资源各一个路由** ✓✓：**学习者、课程、目标、诊断、计划** ✓✓——
**资源边界与领域聚合对齐** ✓✓，**不按「技术上方便」拆** ✓✓ ✓✓。

**服务从 ``app.state`` 取** ✓✓——**FastAPI 的 ``Depends`` 适合「按请求解析的
依赖」** ✓✓（**比如会话、鉴权** ✓✓），**而应用服务是「整个应用一份」** ✓✓——
**它是应用状态，不是请求依赖** ✓✓ ✓✓。
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Path, Query, Request, status

from agent_learning_coach.api.dependencies import Services
from agent_learning_coach.api.schemas import (
    BindRequirementsRequest,
    CapabilityRequirementInput,
    CourseCreate,
    CourseResponse,
    DiagnosisCreate,
    DiagnosisResponse,
    GoalCreate,
    GoalResponse,
    GoalTransitionRequest,
    KnowledgePointInput,
    KnowledgeRelationInput,
    LearnerCreate,
    LearnerResponse,
    PlanVersionResponse,
    course_to_response,
    diagnosis_to_response,
    evidence_input_to_domain,
    goal_to_response,
    learner_to_response,
    plan_version_to_response,
    verdict_input_to_domain,
)
from agent_learning_coach.core.application.workflow import NotFoundError
from agent_learning_coach.core.learning.domain import (
    CourseId,
    DiagnosisId,
    GoalId,
    KnowledgePoint,
    KnowledgePointId,
    KnowledgeRelation,
    LearnerId,
)
from agent_learning_coach.core.learning.goal import (
    CapabilityRequirement,
    DailyEffort,
    TimeWindow,
)

learner_router = APIRouter(prefix="/learners", tags=["学习者"])
"""学习者的路由 ✓✓。"""

course_router = APIRouter(prefix="/courses", tags=["课程"])
"""课程的路由 ✓✓。"""

goal_router = APIRouter(prefix="/goals", tags=["学习目标"])
"""学习目标的路由 ✓✓。"""

diagnosis_router = APIRouter(tags=["诊断"])
"""诊断的路由 ✓✓。

**它没有统一前缀** ✓✓——**两个动作的形状不一样** ✓✓：**记录诊断是某个目标的
子资源** ✓✓（``POST /goals/{goal_id}/diagnoses`` ✓✓），**读诊断是独立资源**
✓✓（``GET /diagnoses/{diagnosis_id}`` ✓✓）——**硬凑一个前缀只会让路径变形**
✗✗ ✓✓。
"""

plan_router = APIRouter(prefix="/goals", tags=["学习计划"])
"""学习计划的路由 ✓✓。"""


def _services(request: Request) -> Services:
    """从应用状态里取应用服务 ✓✓。

    Args:
        request: 当前请求 ✓✓。

    Returns:
        应用服务 ✓✓。
    """
    services: Services = request.app.state.services
    return services


# --- 学习者 ---------------------------------------------------------------


@learner_router.post(
    "",
    response_model=LearnerResponse,
    status_code=status.HTTP_201_CREATED,
    summary="登记学习者",
)
async def register_learner(
    request: Request,
    body: LearnerCreate,
) -> LearnerResponse:
    """登记一个学习者 ✓✓。

    Args:
        request: 当前请求 ✓✓。
        body: 请求体 ✓✓。

    Returns:
        落库后的学习者 ✓✓。
    """
    record = await _services(request).registration.register_learner(
        name=body.name,
        background=tuple(body.background),
        preferences=tuple(body.preferences),
    )
    return learner_to_response(record.value, record.revision)


@learner_router.get(
    "/{learner_id}",
    response_model=LearnerResponse,
    summary="读取学习者",
)
async def read_learner(
    request: Request,
    learner_id: Annotated[str, Path(description="学习者标识")],
) -> LearnerResponse:
    """读取一个学习者 ✓✓。

    Args:
        request: 当前请求 ✓✓。
        learner_id: 学习者标识 ✓✓。

    Returns:
        学习者 ✓✓。

    Raises:
        NotFoundError: 学习者不存在 ✓✓。
    """
    record = await _services(request).registration.get_learner(LearnerId(learner_id))
    return learner_to_response(record.value, record.revision)


# --- 课程 -----------------------------------------------------------------


@course_router.post(
    "",
    response_model=CourseResponse,
    status_code=status.HTTP_201_CREATED,
    summary="登记课程",
)
async def register_course(
    request: Request,
    body: CourseCreate,
) -> CourseResponse:
    """登记一门课（含知识结构）✓✓。

    **知识结构自洽性由领域层判** ✓✓——**成环、端点缺失都在这里被拒** ✓✓，
    **API 层不重复实现一遍** ✓✓ ✓✓。

    Args:
        request: 当前请求 ✓✓。
        body: 请求体 ✓✓。

    Returns:
        落库后的课程 ✓✓。
    """
    record = await _services(request).registration.register_course(
        title=body.title,
        points=tuple(_point_to_domain(point) for point in body.points),
        relations=tuple(_relation_to_domain(relation) for relation in body.relations),
    )
    return course_to_response(record.value, record.revision)


@course_router.get(
    "/{course_id}",
    response_model=CourseResponse,
    summary="读取课程",
)
async def read_course(
    request: Request,
    course_id: Annotated[str, Path(description="课程标识")],
) -> CourseResponse:
    """读取一门课 ✓✓。

    Args:
        request: 当前请求 ✓✓。
        course_id: 课程标识 ✓✓。

    Returns:
        课程 ✓✓。

    Raises:
        NotFoundError: 课程不存在 ✓✓。
    """
    record = await _services(request).registration.get_course(CourseId(course_id))
    return course_to_response(record.value, record.revision)


# --- 学习目标 -------------------------------------------------------------


@goal_router.post(
    "",
    response_model=GoalResponse,
    status_code=status.HTTP_201_CREATED,
    summary="登记学习目标",
)
async def register_goal(
    request: Request,
    body: GoalCreate,
) -> GoalResponse:
    """登记一个学习目标 ✓✓。

    **跨聚合一致性由应用层判** ✓✓——**目标引用的知识点必须真的在那门课里** ✓✓，
    **否则拒绝保存** ✓✓ ✓✓。

    Args:
        request: 当前请求 ✓✓。
        body: 请求体 ✓✓。

    Returns:
        落库后的目标 ✓✓。
    """
    record = await _services(request).registration.register_goal(
        learner_id=LearnerId(body.learner_id),
        course_id=CourseId(body.course_id),
        statement=body.statement,
        outcomes=tuple(body.outcomes),
        requirements=tuple(_requirement_to_domain(item) for item in body.requirements),
        time_window=(
            TimeWindow(start=body.time_window.start, end=body.time_window.end)
            if body.time_window is not None
            else None
        ),
        daily_effort=(
            DailyEffort(minutes_per_day=body.daily_effort.minutes_per_day)
            if body.daily_effort is not None
            else None
        ),
        prerequisites=tuple(KnowledgePointId(item) for item in body.prerequisites),
    )
    return goal_to_response(record.value, record.revision)


@goal_router.get(
    "/{goal_id}",
    response_model=GoalResponse,
    summary="读取学习目标",
)
async def read_goal(
    request: Request,
    goal_id: Annotated[str, Path(description="目标标识")],
) -> GoalResponse:
    """读取一个学习目标 ✓✓。

    Args:
        request: 当前请求 ✓✓。
        goal_id: 目标标识 ✓✓。

    Returns:
        目标 ✓✓。

    Raises:
        NotFoundError: 目标不存在 ✓✓。
    """
    record = await _services(request).registration.get_goal(GoalId(goal_id))
    return goal_to_response(record.value, record.revision)


@goal_router.post(
    "/{goal_id}/requirements",
    response_model=GoalResponse,
    summary="绑定能力要求",
)
async def bind_requirements(
    request: Request,
    body: BindRequirementsRequest,
    goal_id: Annotated[str, Path(description="目标标识")],
) -> GoalResponse:
    """给草稿目标绑定能力要求 ✓✓。

    **只有草稿能绑** ✓✓——**已激活的目标改绑定是一次范围变更** ✓✓，
    **那是计划调整的事** ✓✓，**不是目标建模** ✓✓ ✓✓。

    Args:
        request: 当前请求 ✓✓。
        body: 请求体 ✓✓。
        goal_id: 目标标识 ✓✓。

    Returns:
        落库后的目标 ✓✓。

    Raises:
        NotFoundError: 目标不存在 ✓✓。
        DomainError: 目标已不是草稿，或要求不合法 ✓✓。
    """
    record = await _services(request).registration.bind_requirements(
        GoalId(goal_id),
        tuple(_requirement_to_domain(item) for item in body.requirements),
    )
    return goal_to_response(record.value, record.revision)


@goal_router.post(
    "/{goal_id}/transitions",
    response_model=GoalResponse,
    summary="推进目标状态",
)
async def transition_goal(
    request: Request,
    body: GoalTransitionRequest,
    goal_id: Annotated[str, Path(description="目标标识")],
) -> GoalResponse:
    """推进目标状态 ✓✓。

    **合不合法由领域层的迁移表判** ✓✓——**动作名只是入口** ✓✓ ✓✓。

    Args:
        request: 当前请求 ✓✓。
        body: 请求体 ✓✓。
        goal_id: 目标标识 ✓✓。

    Returns:
        落库后的目标 ✓✓。

    Raises:
        NotFoundError: 目标不存在 ✓✓。
        DomainError: 迁移不合法 ✓✓。
    """
    record = await _services(request).registration.transition_goal(
        GoalId(goal_id),
        action=body.action,
        at=body.at,
        reason=body.reason,
    )
    return goal_to_response(record.value, record.revision)


# --- 诊断 -----------------------------------------------------------------


@diagnosis_router.post(
    "/goals/{goal_id}/diagnoses",
    response_model=DiagnosisResponse,
    status_code=status.HTTP_201_CREATED,
    summary="记录诊断",
)
async def record_diagnosis(
    request: Request,
    body: DiagnosisCreate,
    goal_id: Annotated[str, Path(description="目标标识")],
) -> DiagnosisResponse:
    """记录一次诊断 ✓✓。

    **题面不在请求里** ✓✓——**题目是生成一次就固定的东西** ✓✓（ADR-0021 ✓✓），
    **客户端只提交「答了什么、判官怎么判」** ✓✓ ✓✓。

    Args:
        request: 当前请求 ✓✓。
        body: 请求体 ✓✓。
        goal_id: 目标标识 ✓✓。

    Returns:
        落库后的诊断 ✓✓。

    Raises:
        NotFoundError: 目标或某道题不存在 ✓✓。
        DomainError: 判定与依据不自洽 ✓✓。
    """
    record = await _services(request).registration.record_diagnosis(
        goal_id=GoalId(goal_id),
        at=body.at,
        verdicts=tuple(verdict_input_to_domain(item) for item in body.verdicts),
        unmapped_evidence=tuple(evidence_input_to_domain(item) for item in body.unmapped_evidence),
    )
    return diagnosis_to_response(record.value, record.revision)


@diagnosis_router.get(
    "/diagnoses/{diagnosis_id}",
    response_model=DiagnosisResponse,
    summary="读取诊断",
)
async def read_diagnosis(
    request: Request,
    diagnosis_id: Annotated[str, Path(description="诊断标识")],
) -> DiagnosisResponse:
    """读取一次诊断 ✓✓。

    Args:
        request: 当前请求 ✓✓。
        diagnosis_id: 诊断标识 ✓✓。

    Returns:
        诊断 ✓✓。

    Raises:
        NotFoundError: 诊断不存在 ✓✓。
    """
    record = await _services(request).registration.get_diagnosis(DiagnosisId(diagnosis_id))
    return diagnosis_to_response(record.value, record.revision)


# --- 学习计划 -------------------------------------------------------------


@plan_router.post(
    "/{goal_id}/plan",
    response_model=PlanVersionResponse,
    summary="生成或修订计划",
)
async def write_plan(
    request: Request,
    goal_id: Annotated[str, Path(description="目标标识")],
    reason: Annotated[str, Query(description="这次为什么重新规划")],
    at: Annotated[float, Query(description="发生时刻（epoch 秒）")],
    diagnosis_id: Annotated[str | None, Query(description="参考哪一份诊断")] = None,
) -> PlanVersionResponse:
    """诊断 → 进度 → 计划，**一步走完** ✓✓。

    **它调的是已有的学习闭环用例** ✓✓——**API 层不重排一遍** ✓✓ ✓✓。

    Args:
        request: 当前请求 ✓✓。
        goal_id: 目标标识 ✓✓。
        reason: 重新规划的理由 ✓✓。
        at: 发生时刻（epoch 秒）✓✓。
        diagnosis_id: 参考哪一份诊断；不给则取最新一份 ✓✓。

    Returns:
        计划版本 ✓✓——**内容没变时不产生新版本** ✓✓（ADR-0025 ✓✓）✓✓。

    Raises:
        NotFoundError: 目标、课程或诊断不存在 ✓✓。
        WorkflowError: 用例执行失败 ✓✓。
    """
    result = await _services(request).workflow.diagnose_and_plan(
        GoalId(goal_id),
        at=at,
        reason=reason,
        diagnosis_id=DiagnosisId(diagnosis_id) if diagnosis_id is not None else None,
    )
    return plan_version_to_response(result.plan_version.value)


@plan_router.get(
    "/{goal_id}/plan",
    response_model=PlanVersionResponse,
    summary="读取当前计划",
)
async def read_current_plan(
    request: Request,
    goal_id: Annotated[str, Path(description="目标标识")],
) -> PlanVersionResponse:
    """读取目标的当前计划版本 ✓✓。

    Args:
        request: 当前请求 ✓✓。
        goal_id: 目标标识 ✓✓。

    Returns:
        当前版本 ✓✓。

    Raises:
        NotFoundError: 目标还没有计划 ✓✓。
    """
    version = await _services(request).workflow.current_plan(GoalId(goal_id))
    if version is None:
        raise NotFoundError(f"目标 {goal_id} 还没有计划")
    return plan_version_to_response(version)


@plan_router.get(
    "/{goal_id}/plan/versions",
    response_model=list[PlanVersionResponse],
    summary="读取计划版本历史",
)
async def read_plan_history(
    request: Request,
    goal_id: Annotated[str, Path(description="目标标识")],
) -> list[PlanVersionResponse]:
    """读取目标的计划版本历史 ✓✓。

    **排序规则在领域层** ✓✓（ADR-0025 §3 ✓✓）✓✓。

    Args:
        request: 当前请求 ✓✓。
        goal_id: 目标标识 ✓✓。

    Returns:
        版本列表，按历史顺序 ✓✓。
    """
    versions = await _services(request).workflow.plan_history(GoalId(goal_id))
    return [plan_version_to_response(version) for version in versions]


def _point_to_domain(point: KnowledgePointInput) -> KnowledgePoint:
    """知识点请求体 → 领域对象 ✓✓。

    **这里只做翻译** ✓✓——**不校验、不推导** ✓✓：**构造期的校验是领域层的**
    ✓✓ ✓✓。

    Args:
        point: 请求体里的知识点 ✓✓。

    Returns:
        领域知识点 ✓✓。
    """
    return KnowledgePoint(
        id=KnowledgePointId(point.id),
        title=point.title,
        summary=point.summary,
    )


def _relation_to_domain(relation: KnowledgeRelationInput) -> KnowledgeRelation:
    """知识点关系请求体 → 领域对象 ✓✓。

    Args:
        relation: 请求体里的关系 ✓✓。

    Returns:
        领域关系 ✓✓。
    """
    return KnowledgeRelation(
        kind=relation.kind,
        source=KnowledgePointId(relation.source),
        target=KnowledgePointId(relation.target),
    )


def _requirement_to_domain(item: CapabilityRequirementInput) -> CapabilityRequirement:
    """能力要求请求体 → 领域对象 ✓✓。

    Args:
        item: 请求体里的能力要求 ✓✓。

    Returns:
        领域能力要求 ✓✓。
    """
    return CapabilityRequirement(
        point_id=KnowledgePointId(item.point_id),
        outcome=item.outcome,
    )


__all__ = [
    "course_router",
    "diagnosis_router",
    "goal_router",
    "learner_router",
    "plan_router",
]
