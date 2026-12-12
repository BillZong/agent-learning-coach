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

import asyncio
from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Path, Query, Request, Response, status
from fastapi.sse import EventSourceResponse, ServerSentEvent

from agent_learning_coach.api.dependencies import Services
from agent_learning_coach.api.schemas import (
    BindRequirementsRequest,
    CapabilityRequirementInput,
    CourseCreate,
    CourseResponse,
    DashboardResponse,
    DiagnosisCreate,
    DiagnosisResponse,
    DiagnosticExerciseCreate,
    DiagnosticExerciseGenerate,
    DiagnosticExerciseGeneratedResponse,
    DiagnosticExerciseResponse,
    DueReviewResponse,
    EventTicketResponse,
    ExerciseResponse,
    FeedbackResponse,
    GoalCreate,
    GoalResponse,
    GoalTransitionRequest,
    KnowledgePointInput,
    KnowledgeRelationInput,
    LearnerCreate,
    LearnerResponse,
    MessageCreate,
    PlanVersionResponse,
    PracticeExerciseCreate,
    PracticeExerciseGenerate,
    ProgressResponse,
    ReviewCreate,
    ReviewHistoryResponse,
    RubricResponse,
    SessionCreate,
    SessionResponse,
    SubmissionCreate,
    TaskAnswerRequest,
    TaskCancelRequest,
    TaskCreate,
    TaskResponse,
    course_to_response,
    dashboard_to_response,
    diagnosis_to_response,
    due_review_to_response,
    evidence_input_to_domain,
    exercise_to_response,
    feedback_to_response,
    goal_to_response,
    learner_to_response,
    plan_version_to_response,
    progress_to_response,
    review_history_to_response,
    rubric_to_response,
    session_to_response,
    task_event_to_response,
    task_to_response,
    verdict_input_to_domain,
)
from agent_learning_coach.api.tickets import TicketSigner
from agent_learning_coach.core.application.authentication import UnauthorizedError
from agent_learning_coach.core.application.tutor import TutorRequest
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
from agent_learning_coach.core.learning.exercise import (
    Exercise,
    ExerciseChoice,
    KnowledgeMapping,
    derive_exercise_id,
)
from agent_learning_coach.core.learning.exercise_generation import (
    ExercisePointBrief,
    PracticeExerciseRequest,
)
from agent_learning_coach.core.learning.goal import (
    CapabilityRequirement,
    DailyEffort,
    TimeWindow,
)
from agent_learning_coach.core.learning.submission import SubmittedAnswer
from agent_learning_coach.core.storage import Stored
from agent_learning_coach.core.tasks.types import TaskId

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

_EVENT_POLL_SECONDS = 0.02
"""**事件流的轮询间隔** ✓✓——**秒** ✓✓。

**为什么轮询而不是订阅** ✓✓——**存储层没有「订阅」这个口子** ✗✗，
**加一个就等于把推送机制塞进存储** ✗✗（**存储只负责存取** ✓✓）；
**任务事件都在同一份记录里** ✓✓，**读一次切一刀就够了** ✓✓ ✓✓。
"""

session_router = APIRouter(prefix="/sessions", tags=["学习会话"])
"""**学习会话的路由** ✓✓--**一场会话围绕一个知识点** ✓✓ ✓✓。"""

exercise_router = APIRouter(prefix="/exercises", tags=["练习"])
"""**练习的路由** ✓✓。"""

submission_router = APIRouter(prefix="/submissions", tags=["作答"])
"""**作答的路由** ✓✓--**提交与反馈一次走完** ✓✓ ✓✓。"""

rubric_router = APIRouter(prefix="/rubrics", tags=["评分标准"])
"""**评分标准的路由** ✓✓--**学习者要看得见标准** ✓✓ ✓✓。"""

dashboard_router = APIRouter(prefix="/dashboard", tags=["学习看板"])
"""**学习看板的路由** ✓✓--**一屏看完** ✓✓。

**它有统一前缀** ✓✓--**看板本身就是一个资源** ✓✓（**不是一个动作** ✗✗）✓✓。
"""


progress_router = APIRouter(prefix="/progress", tags=["学习进度"])
"""**学习进度的路由** ✓✓。

**它没有前缀下的资源** ✗✗--**进度的身份是一对** ✓✓，**所以用查询参数** ✓✓ ✓✓。
"""

review_router = APIRouter(prefix="/reviews", tags=["复习"])
"""**复习的路由** ✓✓。

**复习的身份也是一对** ✓✓--**（学习者, 课程）** ✓✓--**所以用查询参数** ✓✓，
**不是一个路径段** ✓✓ ✓✓。
"""

task_router = APIRouter(prefix="/tasks", tags=["异步任务"])
"""异步任务的路由 ✓✓。

**它多一条 SSE** ✓✓——**「任务走到哪了」不该靠轮询** ✗✗，**服务端该把事件推过来**
✓✓ ✓✓。
"""


async def _principal(
    request: Request,
    authorization: Annotated[str | None, Header(description="**Bearer 凭证**")] = None,
) -> LearnerId:
    """**解析调用方** ✓✓--**「你是谁」** ✓✓。

    **没有凭证就是 401** ✗✗--**学习者标识是请求参数，不是凭证** ✗✗（安全评审 S-1
    ✓✓）✓✓ ✓✓。

    Args:
        request: 当前请求 ✓✓。
        authorization: **Authorization 头** ✓✓。

    Returns:
        调用方对应的学习者 ✓✓。

    Raises:
        UnauthorizedError: 没有凭证或凭证不对 ✓✓。
    """
    if not authorization or not authorization.startswith("Bearer "):
        raise UnauthorizedError("缺少凭证")
    token = authorization[len("Bearer ") :].strip()
    if not token:
        raise UnauthorizedError("缺少凭证")
    return await _services(request).authentication.authenticate(token)


async def _goal_learner(request: Request, goal_id: str) -> LearnerId:
    """**这个目标属于哪个学习者** ✓✓--**目标作用域的端点要靠它** ✓✓ ✓✓。

    Args:
        request: 当前请求 ✓✓。
        goal_id: 目标标识 ✓✓。

    Returns:
        目标所属的学习者 ✓✓。

    Raises:
        NotFoundError: 目标不存在 ✓✓。
    """
    goal = await _services(request).registration.get_goal(GoalId(goal_id))
    return goal.value.learner_id


async def _session_learner(request: Request, session_id: str) -> LearnerId:
    """**这场会话属于哪个学习者** ✓✓ ✓✓。

    Args:
        request: 当前请求 ✓✓。
        session_id: 会话标识 ✓✓。

    Returns:
        会话所属的学习者 ✓✓。

    Raises:
        NotFoundError: 会话不存在 ✓✓。
    """
    session = await _services(request).sessions.get(session_id)
    if session is None:
        raise NotFoundError(f"会话 {session_id} 不存在")
    return session.learner_id


async def _goal_principal(
    request: Request,
    goal_id: Annotated[str, Path(description="目标标识")],
    authorization: Annotated[str | None, Header(description="**Bearer 凭证**")] = None,
) -> LearnerId:
    """**目标作用域的守卫** ✓✓--**凭证必须就是这个目标的主人** ✓✓ ✓✓。

    Args:
        request: 当前请求 ✓✓。
        goal_id: 路径里的目标标识 ✓✓。
        authorization: **Authorization 头** ✓✓。

    Returns:
        调用方对应的学习者 ✓✓。

    Raises:
        UnauthorizedError: 没有凭证、凭证不对，或不是这个目标的主人 ✓✓。
        NotFoundError: 目标不存在 ✓✓。
    """
    principal = await _principal(request, authorization)
    _same_learner(principal, await _goal_learner(request, goal_id))
    return principal


async def _session_principal(
    request: Request,
    session_id: Annotated[str, Path(description="会话标识")],
    authorization: Annotated[str | None, Header(description="**Bearer 凭证**")] = None,
) -> LearnerId:
    """**会话作用域的守卫** ✓✓--**凭证必须就是这场会话的主人** ✓✓ ✓✓。

    Args:
        request: 当前请求 ✓✓。
        session_id: 路径里的会话标识 ✓✓。
        authorization: **Authorization 头** ✓✓。

    Returns:
        调用方对应的学习者 ✓✓。

    Raises:
        UnauthorizedError: 没有凭证、凭证不对，或不是这场会话的主人 ✓✓。
        NotFoundError: 会话不存在 ✓✓。
    """
    principal = await _principal(request, authorization)
    _same_learner(principal, await _session_learner(request, session_id))
    return principal


def _same_learner(principal: LearnerId, learner_id: LearnerId) -> None:
    """**凭证与请求里的学习者必须一致** ✓✓。

    **不一致就是 401** ✗✗--**不给 403** ✗✗：**分开就成了枚举口** ✗✗
    （**「这个凭证不是那个学习者的」已经够泄露了** ✗✗）✓✓ ✓✓。

    Args:
        principal: 凭证对应的学习者 ✓✓。
        learner_id: 请求里指的学习者 ✓✓。

    Raises:
        UnauthorizedError: 不是同一个学习者 ✓✓。
    """
    if principal != learner_id:
        raise UnauthorizedError("凭证与学习者不匹配")


def _services(request: Request) -> Services:
    """从应用状态里取应用服务 ✓✓。

    Args:
        request: 当前请求 ✓✓。

    Returns:
        应用服务 ✓✓。
    """
    services: Services = request.app.state.services
    return services


def _tickets(request: Request) -> TicketSigner:
    """**这个应用的票据签名器** ✓✓——**事件流的无状态票** ✓✓（ADR-0096 ✓✓）。

    **它和 ``Services`` 一样挂在应用状态上** ✓✓——**整个进程一份** ✓✓；
    **它不是应用服务** ✓✓：**票据是传输层的凭据，与领域无关** ✓✓ ✓✓。

    **它不存任何东西** ✓✓--**无状态** ✓✓--**多 worker 各有一份也能互认** ✓✓
    （**前提是共享密钥** ✓✓）✓✓ ✓✓。

    Args:
        request: 当前请求 ✓✓。

    Returns:
        签名器 ✓✓。
    """
    signer: TicketSigner = request.app.state.tickets
    return signer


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
    api_key = await _services(request).authentication.issue(record.value.id)
    return learner_to_response(record.value, record.revision, api_key=api_key)


@learner_router.get(
    "/me",
    response_model=LearnerResponse,
    summary="我是谁",
)
async def read_current_learner(
    request: Request,
    principal: Annotated[LearnerId, Depends(_principal)],
) -> LearnerResponse:
    """**凭证对应的是哪个学习者** ✓✓--**界面登录时靠它** ✓✓。

    **为什么要有它** ✓✓--**密钥里带着学习者标识** ✗✗--**但界面不该去拆那个
    格式** ✗✗--**那是令牌的内部** ✗✗--**问服务端** ✓✓ ✓✓。

    **它必须在 ``/learners/{learner_id}`` 之前声明** ✗✗--**否则「me」会被当成
    一个学习者标识** ✗✗--**FastAPI 按声明顺序匹配** ✗✗ ✓✓。

    Args:
        request: 当前请求 ✓✓。
        principal: 调用方 ✓✓。

    Returns:
        凭证对应的学习者 ✓✓。

    Raises:
        NotFoundError: 学习者不存在 ✓✓。
    """
    record = await _services(request).registration.get_learner(principal)
    return learner_to_response(record.value, record.revision)


@learner_router.get(
    "/{learner_id}",
    response_model=LearnerResponse,
    summary="读取学习者",
)
async def read_learner(
    request: Request,
    learner_id: Annotated[str, Path(description="学习者标识")],
    principal: Annotated[LearnerId, Depends(_principal)],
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
    _same_learner(principal, LearnerId(learner_id))
    record = await _services(request).registration.get_learner(LearnerId(learner_id))
    return learner_to_response(record.value, record.revision)


@learner_router.get(
    "/{learner_id}/goals",
    response_model=list[GoalResponse],
    summary="列出学习者的目标",
)
async def list_learner_goals(
    request: Request,
    learner_id: Annotated[str, Path(description="学习者标识")],
    principal: Annotated[LearnerId, Depends(_principal)],
) -> list[GoalResponse]:
    """**列出一个学习者的全部目标** ✓✓。

    **没有它，界面只能一个一个猜 id** ✗✗ ✓✓。

    Args:
        request: 当前请求 ✓✓。
        learner_id: 学习者标识 ✓✓。

    Returns:
        目标列表 ✓✓。
    """
    _same_learner(principal, LearnerId(learner_id))
    goals = await _services(request).registration.list_goals(LearnerId(learner_id))
    return [goal_to_response(goal.value, goal.revision) for goal in goals]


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
    principal: Annotated[LearnerId, Depends(_principal)],
) -> GoalResponse:
    """登记一个学习目标 ✓✓。

    **跨聚合一致性由应用层判** ✓✓——**目标引用的知识点必须真的在那门课里** ✓✓，
    **否则拒绝保存** ✓✓ ✓✓。

    **目标得挂在某个学习者名下** ✓✓--**只认这个人自己的凭证** ✓✓--请求体里的
    ``learner_id`` 不是自己就 401 ✓✓（ADR-0070 ✓✓，Day 88 补齐 ✓✓）✓✓。

    Args:
        request: 当前请求 ✓✓。
        body: 请求体 ✓✓。
        principal: 凭证对应的学习者 ✓✓。

    Returns:
        落库后的目标 ✓✓。

    Raises:
        UnauthorizedError: **没有凭证、凭证不对，或不是这个学习者** ✓✓。
        DomainError: 目标引用的知识点不在课程里 ✓✓。
    """
    # **先认证，再看课程** ✓✓--**没凭证时连「课程在不在」都不说** ✗✗ ✓✓。
    _same_learner(principal, LearnerId(body.learner_id))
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
    principal: Annotated[LearnerId, Depends(_goal_principal)],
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
    principal: Annotated[LearnerId, Depends(_goal_principal)],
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
    principal: Annotated[LearnerId, Depends(_goal_principal)],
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
    principal: Annotated[LearnerId, Depends(_goal_principal)],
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
    principal: Annotated[LearnerId, Depends(_principal)],
) -> DiagnosisResponse:
    """读取一次诊断 ✓✓。

    **诊断里有学习者的作答与判定** ✓✓--**只认这个人自己的凭证** ✓✓--不是他的就是
    401 ✓✓（ADR-0070 ✓✓，Day 88 补齐 ✓✓）✓✓。

    Args:
        request: 当前请求 ✓✓。
        diagnosis_id: 诊断标识 ✓✓。
        principal: 凭证对应的学习者 ✓✓。

    Returns:
        诊断 ✓✓。

    Raises:
        UnauthorizedError: **没有凭证、凭证不对，或不是这个学习者的诊断** ✓✓。
        NotFoundError: 诊断不存在 ✓✓。
    """
    record = await _services(request).registration.get_diagnosis(DiagnosisId(diagnosis_id))
    # **诊断自己写着它是谁的** ✓✓--**不用绕道目标去解析主人** ✓✓。
    _same_learner(principal, record.value.learner_id)
    return diagnosis_to_response(record.value, record.revision)


# --- 学习计划 -------------------------------------------------------------


@diagnosis_router.post(
    "/goals/{goal_id}/exercises/generate",
    response_model=DiagnosticExerciseGeneratedResponse,
    status_code=status.HTTP_201_CREATED,
    summary="为目标生成诊断题",
)
async def generate_exercises(
    request: Request,
    body: DiagnosticExerciseGenerate,
    goal_id: Annotated[str, Path(description="目标标识")],
    principal: Annotated[LearnerId, Depends(_goal_principal)],
    response: Response,
) -> DiagnosticExerciseGeneratedResponse:
    """**为目标生成诊断题** ✓✓--**题目由模型出** ✓✓。

    **核心层的生成器早就有了** ✓✓（Topic 21 ✓✓）——**它缺的是端点** ✓✓，
    **诊断题于是只能手写** ✗✗。**这一条补的就是那一块** ✓✓（与 Day 75 补练习
    生成入口是同一件事 ✓✓）✓✓。

    **考哪些点** ✓✓--**给了就按给的** ✓✓，**不给就按目标要求的全部** ✓✓--
    **诊断是给目标服务的** ✓✓ ✓✓。

    **同内容不重复入库** ✓✓--**标识由内容推导** ✓✓--**第二次拿回同一条** ✓✓
    （**重复生成是覆盖，不是追加** ✓✓）--**所以第二次是 200 而不是 201** ✓✓ ✓✓。

    Args:
        request: 当前请求 ✓✓。
        body: 请求体 ✓✓。
        goal_id: 目标标识 ✓✓。
        principal: 调用方 ✓✓--**必须是这个目标的主人** ✓✓ ✓✓。
        response: 响应对象 ✓✓--**用来区分新建与已有** ✓✓ ✓✓。

    Returns:
        生成的题目 ✓✓--**附带「是新建的还是已有的」** ✓✓ ✓✓。

    Raises:
        NotFoundError: 目标不存在 ✓✓；**要的点不在目标要求里** ✗✗ ✓✓。
        DomainError: 模型没能产出合格的题目 ✓✓。
    """
    outcome = await _services(request).diagnosis_questions.generate_for_goal(
        GoalId(goal_id),
        point_ids=(
            tuple(KnowledgePointId(item) for item in body.point_ids)
            if body.point_ids is not None
            else None
        ),
        difficulty=body.difficulty,
    )
    created = any(item.created for item in outcome)
    response.status_code = 201 if created else 200
    return DiagnosticExerciseGeneratedResponse(
        exercises=[
            DiagnosticExerciseResponse(
                id=str(item.exercise.id),
                prompt=item.exercise.prompt,
                point_id=(
                    str(item.exercise.point_id) if item.exercise.point_id is not None else None
                ),
                difficulty=item.exercise.difficulty,
                expected_answer=item.exercise.expected_answer,
            )
            for item in outcome
        ],
        created=created,
    )


@diagnosis_router.post(
    "/goals/{goal_id}/exercises",
    response_model=DiagnosticExerciseResponse,
    status_code=status.HTTP_201_CREATED,
    summary="登记一道诊断题",
)
async def register_exercise(
    request: Request,
    body: DiagnosticExerciseCreate,
    goal_id: Annotated[str, Path(description="目标标识")],
    principal: Annotated[LearnerId, Depends(_goal_principal)],
) -> DiagnosticExerciseResponse:
    """**给目标加一道诊断题** ✓✓。

    **题目是登记进来的** ✓✓--**生成一次就固定** ✓✓（ADR-0021 ✓✓）✓✓。

    **这是往别人的目标里写题** ✓✓--**只认这个目标的主人** ✓✓（ADR-0070 §5 ✓✓，
    Day 90 补齐 ✓✓：端点清单摊开时发现的漏项 ✓✓）✓✓。

    Args:
        request: 当前请求 ✓✓。
        body: 请求体 ✓✓。
        goal_id: 目标标识 ✓✓。
        principal: 凭证对应的学习者 ✓✓。

    Returns:
        题目 ✓✓。

    Raises:
        UnauthorizedError: **没有凭证、凭证不对，或不是这个目标的主人** ✓✓。
        NotFoundError: 目标或课程不存在 ✓✓。
        DomainError: 知识点不在这门课里 ✓✓。
    """
    record = await _services(request).registration.create_exercise(
        GoalId(goal_id),
        prompt=body.prompt,
        point_id=KnowledgePointId(body.point_id) if body.point_id else None,
        expected_answer=body.expected_answer,
        difficulty=body.difficulty,
        rationale=body.rationale,
    )
    exercise = record.value
    return DiagnosticExerciseResponse(
        id=str(exercise.id),
        prompt=exercise.prompt,
        point_id=str(exercise.point_id) if exercise.point_id is not None else None,
        difficulty=exercise.difficulty,
        expected_answer=exercise.expected_answer,
    )


@diagnosis_router.get(
    "/goals/{goal_id}/diagnoses",
    response_model=list[DiagnosisResponse],
    summary="列出目标的诊断",
)
async def list_goal_diagnoses(
    request: Request,
    goal_id: Annotated[str, Path(description="目标标识")],
    principal: Annotated[LearnerId, Depends(_goal_principal)],
) -> list[DiagnosisResponse]:
    """**列出一个目标的全部诊断** ✓✓。

    **诊断是活动** ✓✓--**同一个目标可以诊断多次** ✓✓（初诊、复诊）✓✓，
    **所以要能列出来，而不是只留最新一份** ✗✗ ✓✓。

    Args:
        request: 当前请求 ✓✓。
        goal_id: 目标标识 ✓✓。

    Returns:
        诊断列表 ✓✓--**按发生时间升序** ✓✓ ✓✓。
    """
    records = await _services(request).registration.list_diagnoses(GoalId(goal_id))
    ordered = sorted(records, key=lambda record: record.value.at)
    return [diagnosis_to_response(record.value, record.revision) for record in ordered]


@diagnosis_router.get(
    "/goals/{goal_id}/exercises",
    response_model=list[DiagnosticExerciseResponse],
    summary="列出目标的诊断题",
)
async def list_goal_exercises(
    request: Request,
    goal_id: Annotated[str, Path(description="目标标识")],
    principal: Annotated[LearnerId, Depends(_goal_principal)],
) -> list[DiagnosticExerciseResponse]:
    """**列出一个目标的诊断题** ✓✓。

    **题目是生成一次就固定的东西** ✓✓（ADR-0021 ✓✓）✓✓。

    Args:
        request: 当前请求 ✓✓。
        goal_id: 目标标识 ✓✓。

    Returns:
        题目列表 ✓✓。
    """
    records = await _services(request).registration.list_exercises(GoalId(goal_id))
    return [
        DiagnosticExerciseResponse(
            id=str(record.value.id),
            prompt=record.value.prompt,
            point_id=(str(record.value.point_id) if record.value.point_id is not None else None),
            difficulty=record.value.difficulty,
            expected_answer=record.value.expected_answer,
        )
        for record in records
    ]


@plan_router.post(
    "/{goal_id}/plan",
    response_model=PlanVersionResponse,
    summary="生成或修订计划",
)
async def write_plan(  # noqa: PLR0917 -- 六个参数都是这个端点要用的
    request: Request,
    goal_id: Annotated[str, Path(description="目标标识")],
    principal: Annotated[LearnerId, Depends(_goal_principal)],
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
    principal: Annotated[LearnerId, Depends(_goal_principal)],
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
    principal: Annotated[LearnerId, Depends(_goal_principal)],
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


# --- 复习 ----------------------------------------------------------------


@review_router.post(
    "",
    response_model=ReviewHistoryResponse,
    status_code=status.HTTP_201_CREATED,
    summary="记一次复习",
)
async def record_review(
    request: Request,
    body: ReviewCreate,
    learner_id: Annotated[str, Query(description="学习者标识")],
    course_id: Annotated[str, Query(description="课程标识")],
    principal: Annotated[LearnerId, Depends(_principal)],
) -> ReviewHistoryResponse:
    """**记一次复习** ✓✓--**「复习过」是事实，得存下来** ✓✓ ✓✓。

    **「这次算不算通过」是调用方的判定** ✓✓--**服务端不判断学习者答对没答对**
    ✗✗--**它只记事实** ✓✓ ✓✓。

    **重试同一时刻的复习不会多出一条** ✓✓--**重试不该造出两条事实** ✓✓ ✓✓。

    Args:
        request: 当前请求 ✓✓。
        body: 请求体 ✓✓。
        learner_id: 学习者标识 ✓✓。
        course_id: 课程标识 ✓✓。
        principal: 调用方 ✓✓。

    Returns:
        记完之后的复习历史 ✓✓。

    Raises:
        NotFoundError: 这个学习者在这门课上还没有进度 ✓✓。
    """
    _same_learner(principal, LearnerId(learner_id))
    outcome = await _services(request).reviews.record(
        LearnerId(learner_id),
        CourseId(course_id),
        KnowledgePointId(body.point_id),
        at=body.at,
        passed=body.passed,
    )
    return review_history_to_response(outcome.history)


@review_router.get(
    "/due",
    response_model=list[DueReviewResponse],
    summary="该复习哪些点了",
)
async def read_due_reviews(
    request: Request,
    learner_id: Annotated[str, Query(description="学习者标识")],
    course_id: Annotated[str, Query(description="课程标识")],
    principal: Annotated[LearnerId, Depends(_principal)],
    now: Annotated[float, Query(description="当前时刻（epoch 秒）")],
) -> list[DueReviewResponse]:
    """**算出该复习哪些点了** ✓✓--**从进度与复习历史算出来** ✓✓ ✓✓。

    **候选是「当前已学会」的点** ✓✓--**没学会的复习不了** ✓✓ ✓✓。

    **时刻是必填的** ✓✓--**没有时刻就没有「到期」这回事** ✗✗--**默认当成 0 会
    变成「什么都不到期」** ✗✗--**那是把「不知道」说成「没有」** ✗✗ ✓✓。

    Args:
        request: 当前请求 ✓✓。
        learner_id: 学习者标识 ✓✓。
        course_id: 课程标识 ✓✓。
        principal: 调用方 ✓✓。
        now: 当前时刻（epoch 秒） ✓✓--**不给就答不了这个问题** ✓✓ ✓✓。

    Returns:
        到期的复习任务 ✓✓--**按到期时刻排** ✓✓ ✓✓。
    """
    _same_learner(principal, LearnerId(learner_id))
    tasks = await _services(request).reviews.due(
        LearnerId(learner_id),
        CourseId(course_id),
        now=now,
    )
    return [due_review_to_response(task) for task in tasks]


# --- 学习进度 ------------------------------------------------------------


@progress_router.get(
    "",
    response_model=ProgressResponse,
    summary="读取学习进度",
)
async def read_progress(
    request: Request,
    learner_id: Annotated[str, Query(description="学习者标识")],
    course_id: Annotated[str, Query(description="课程标识")],
    principal: Annotated[LearnerId, Depends(_principal)],
) -> ProgressResponse:
    """**读某学习者在某门课上的进度** ✓✓。

    **进度的身份是 ``(learner_id, course_id)`` 这一对** ✓✓（ADR-0018 ✓✓）——
    **所以用两个查询参数** ✓✓，**不是一个路径段** ✓✓ ✓✓。

    Args:
        request: 当前请求 ✓✓。
        learner_id: 学习者标识 ✓✓。
        course_id: 课程标识 ✓✓。

    Returns:
        学习进度 ✓✓--**给的是迁移历史，状态由它派生** ✓✓ ✓✓。

    Raises:
        NotFoundError: 还没有记录过进度 ✓✓。
    """
    _same_learner(principal, LearnerId(learner_id))
    progress = await _services(request).workflow.progress(
        LearnerId(learner_id),
        CourseId(course_id),
    )
    return progress_to_response(progress)


@dashboard_router.get(
    "",
    response_model=DashboardResponse,
    summary="学习看板",
)
async def read_dashboard(  # noqa: PLR0917 -- 六个参数都是这个端点要用的
    request: Request,
    learner_id: Annotated[str, Query(description="学习者标识")],
    course_id: Annotated[str, Query(description="课程标识")],
    principal: Annotated[LearnerId, Depends(_principal)],
    goal_id: Annotated[
        str | None,
        Query(description="目标标识；不给就只看课程级的部分"),
    ] = None,
    now: Annotated[
        float | None,
        Query(description="当前时刻（epoch 秒）；不给就不知道有没有到期的复习"),
    ] = None,
) -> DashboardResponse:
    """**一屏看板** ✓✓--**进度、掌握度、薄弱点、计划、计划变更与到期复习** ✓✓。

    **目标可以不给** ✓✓--**不给就只看课程级的部分** ✓✓（进度、掌握度、薄弱点
    ✓✓），**计划段就没有** ✓✓--**看板不替学习者选目标** ✗✗ ✓✓。

    **时刻可以不给** ✓✓--**不给就没有到期复习那一段** ✓✓--**那一段说的是
    「不知道」，不是「没有到期」** ✓✓（ADR-0023 ✓✓）✓✓。

    **为什么是一个端点而不是五个** ✓✓--**看板要的是「一致的一屏」** ✓✓：
    **分五次请求，五段数据来自五个时刻** ✗✗--**那是撕开的视图** ✗✗ ✓✓。

    Args:
        request: 当前请求 ✓✓。
        learner_id: 学习者标识 ✓✓。
        course_id: 课程标识 ✓✓。
        goal_id: 目标标识 ✓✓；不给时为空 ✓✓。
        now: 当前时刻（epoch 秒） ✓✓；不给时为空 ✓✓。

    Returns:
        看板 ✓✓。

    Raises:
        NotFoundError: 给了目标但它不存在 ✓✓。
    """
    _same_learner(principal, LearnerId(learner_id))
    view = await _services(request).dashboard.view(
        learner_id=LearnerId(learner_id),
        course_id=CourseId(course_id),
        goal_id=GoalId(goal_id) if goal_id else None,
        now=now,
    )
    return dashboard_to_response(view)


# --- 学习会话、练习与作答 -------------------------------------------------


@session_router.post(
    "",
    response_model=SessionResponse,
    status_code=status.HTTP_201_CREATED,
    summary="开始一场学习会话",
)
async def start_session(
    request: Request,
    body: SessionCreate,
    principal: Annotated[LearnerId, Depends(_principal)],
) -> SessionResponse:
    """**开始一场会话** ✓✓--**围绕一个知识点** ✓✓ ✓✓。

    **会话也挂在学习者名下** ✓✓--**只认这个人自己的凭证** ✓✓--请求体里的
    ``learner_id`` 不是自己就 401 ✓✓（ADR-0070 ✓✓，Day 88 补齐 ✓✓）✓✓。

    Args:
        request: 当前请求 ✓✓。
        body: 请求体 ✓✓。
        principal: 凭证对应的学习者 ✓✓。

    Returns:
        新建的会话 ✓✓。

    Raises:
        UnauthorizedError: **没有凭证、凭证不对，或不是这个学习者** ✓✓。
    """
    # **先认证，再看课程与知识点** ✓✓--**没凭证时什么都不说** ✗✗ ✓✓。
    _same_learner(principal, LearnerId(body.learner_id))
    service = _services(request).sessions
    session = await service.start(
        learner_id=LearnerId(body.learner_id),
        course_id=CourseId(body.course_id),
        focus_point_id=KnowledgePointId(body.focus_point_id),
        mode=body.mode,
        at=body.at,
    )
    # **开完要落库** ✓✓--**否则这场会话谁也读不到** ✗✗ ✓✓。
    await service.save(session)
    return session_to_response(session)


@session_router.get(
    "",
    response_model=list[SessionResponse],
    summary="列出会话",
)
async def list_sessions(
    request: Request,
    learner_id: Annotated[str, Query(description="学习者标识")],
    course_id: Annotated[str, Query(description="课程标识")],
    principal: Annotated[LearnerId, Depends(_principal)],
) -> list[SessionResponse]:
    """**列出一个学习者在一门课上的会话** ✓✓。

    **只认这个人自己的凭证** ✓✓--``learner_id`` 不是自己就 401 ✓✓
    （ADR-0070 ✓✓，Day 88 补齐 ✓✓）✓✓。

    Args:
        request: 当前请求 ✓✓。
        learner_id: 学习者标识 ✓✓。
        course_id: 课程标识 ✓✓。
        principal: 凭证对应的学习者 ✓✓。

    Returns:
        会话列表 ✓✓。

    Raises:
        UnauthorizedError: **没有凭证、凭证不对，或不是这个学习者** ✓✓。
    """
    _same_learner(principal, LearnerId(learner_id))
    sessions = await _services(request).sessions.list_for_learner(LearnerId(learner_id))
    return [
        session_to_response(record.value)
        for record in sessions
        if str(record.value.course_id) == course_id
    ]


@session_router.get(
    "/{session_id}",
    response_model=SessionResponse,
    summary="读取会话与消息",
)
async def read_session(
    request: Request,
    session_id: Annotated[str, Path(description="会话标识")],
    principal: Annotated[LearnerId, Depends(_session_principal)],
) -> SessionResponse:
    """**读一场会话与它的消息** ✓✓。

    Args:
        request: 当前请求 ✓✓。
        session_id: 会话标识 ✓✓。

    Returns:
        会话 ✓✓--**带全部消息** ✓✓ ✓✓。

    Raises:
        NotFoundError: 没有这场会话 ✓✓。
    """
    session = await _services(request).sessions.get(session_id)
    if session is None:
        raise NotFoundError(f"会话 {session_id} 不存在")
    return session_to_response(session)


@session_router.post(
    "/{session_id}/messages",
    response_model=SessionResponse,
    summary="学习者发一条消息",
)
async def post_message(
    request: Request,
    body: MessageCreate,
    session_id: Annotated[str, Path(description="会话标识")],
    principal: Annotated[LearnerId, Depends(_session_principal)],
) -> SessionResponse:
    """**学习者说一句话，教练回一句** ✓✓--**一轮对话** ✓✓ ✓✓。

    **教练的答复来自模型** ✓✓--**今天接的是 mock 客户端** ✓✓
    （**接真模型要配 API key** ✓✓）✓✓。

    Args:
        request: 当前请求 ✓✓。
        body: 请求体 ✓✓。
        session_id: 会话标识 ✓✓。

    Returns:
        更新后的会话 ✓✓--**带新消息** ✓✓ ✓✓。

    Raises:
        NotFoundError: 没有这场会话 ✓✓。
    """
    service = _services(request)
    session = await service.sessions.get(session_id)
    if session is None:
        raise NotFoundError(f"会话 {session_id} 不存在")
    turn = await service.tutor.teach(
        TutorRequest(
            learner_id=session.learner_id,
            course_id=session.course_id,
            question=body.content,
            session_id=session.session_id,
            focus_point_id=KnowledgePointId(session.focus_point_id),
            mode=session.mode,
            at=body.at,
        ),
    )
    return session_to_response(turn.session)


@exercise_router.get(
    "",
    response_model=list[ExerciseResponse],
    summary="列出练习",
)
async def list_exercises(
    request: Request,
    point_id: Annotated[str, Query(description="考哪个知识点")],
) -> list[ExerciseResponse]:
    """**列出考某个知识点的练习** ✓✓。

    **响应里没有答案** ✓✓--**正确选项与参考答案不发给浏览器** ✗✗ ✓✓。

    Args:
        request: 当前请求 ✓✓。
        point_id: 知识点标识 ✓✓。

    Returns:
        练习列表 ✓✓。
    """
    records = await _services(request).practice.list_for_point(KnowledgePointId(point_id))
    return [exercise_to_response(record.value) for record in records]


@exercise_router.post(
    "",
    response_model=ExerciseResponse,
    status_code=status.HTTP_201_CREATED,
    summary="登记一道练习",
)
async def register_practice_exercise(
    request: Request,
    body: PracticeExerciseCreate,
) -> ExerciseResponse:
    """**登记一道练习** ✓✓--**跟诊断题一样** ✓✓（Day 59 ✓✓）。

    **生成要调模型** ✗✗，**而手写的题同样合法** ✓✓ ✓✓。

    Args:
        request: 当前请求 ✓✓。
        body: 请求体 ✓✓。

    Returns:
        练习 ✓✓。

    Raises:
        DomainError: 题目内容与题型不符 ✓✓。
    """
    exercise = Exercise(
        id=derive_exercise_id(
            course_id=CourseId(body.course_id),
            exercise_type=body.type,
            prompt=body.prompt,
            choices=tuple(ExerciseChoice(id=item.id, text=item.text) for item in body.choices),
            correct_choices=tuple(body.correct_choices),
            expected_answer=body.expected_answer,
            language=body.language,
            starter_code=body.starter_code,
            knowledge=tuple(
                KnowledgeMapping(point_id=KnowledgePointId(item), weight=1.0 / len(body.point_ids))
                for item in body.point_ids
            ),
        ),
        course_id=CourseId(body.course_id),
        type=body.type,
        prompt=body.prompt,
        difficulty=body.difficulty,
        knowledge=tuple(
            KnowledgeMapping(point_id=KnowledgePointId(item), weight=1.0 / len(body.point_ids))
            for item in body.point_ids
        ),
        choices=tuple(ExerciseChoice(id=item.id, text=item.text) for item in body.choices),
        correct_choices=tuple(body.correct_choices),
        expected_answer=body.expected_answer,
        language=body.language,
        starter_code=body.starter_code,
    )
    record = await _services(request).practice.repository.save(Stored(value=exercise, revision=0))
    return exercise_to_response(record.value)


@exercise_router.post(
    "/generate",
    response_model=ExerciseResponse,
    summary="出一道练习",
)
async def generate_practice_exercise(
    request: Request,
    body: PracticeExerciseGenerate,
    response: Response,
) -> ExerciseResponse:
    """**出一道练习** ✓✓--**题目由模型出** ✓✓。

    **这是「机制有、端点无」的那一条** ✓✓--**生成器早就有了** ✗✗--**但没有端点
    调它** ✗✗--**界面里只能「先登记一道」** ✗✗ ✓✓（P5-7 ✓✓）✓✓。

    **考点从课程里取** ✓✓--**标题与摘要是课程侧的事实** ✓✓--**模型只写理由**
    ✓✓ ✓✓。

    **同内容不重复入库** ✓✓--**标识由内容推导** ✓✓--**再次出同一道题会拿回已有
    的那条** ✓✓--**所以返回 200 而不是 201** ✓✓ ✓✓。

    Args:
        request: 当前请求 ✓✓。
        body: 请求体 ✓✓。
        response: 响应对象 ✓✓--**用来区分新建与已有** ✓✓ ✓✓。

    Returns:
        练习 ✓✓。

    Raises:
        NotFoundError: 课程或知识点不存在 ✓✓。
        PracticeExerciseGenerationError: 模型没能产出合格的题目 ✓✓。
    """
    course = await _services(request).registration.get_course(CourseId(body.course_id))
    structure = course.value.structure
    briefs = []
    for point_id in body.point_ids:
        point = structure.point(KnowledgePointId(point_id))
        if point is None:
            raise NotFoundError(f"课程里没有知识点 {point_id}")
        briefs.append(
            ExercisePointBrief(
                point_id=point.id,
                title=point.title,
                summary=point.summary,
                weight=1.0 / len(body.point_ids),
            ),
        )
    outcome = await _services(request).practice.generate(
        PracticeExerciseRequest(
            course_id=CourseId(body.course_id),
            exercise_type=body.type,
            points=tuple(briefs),
            difficulty=body.difficulty,
            language=body.language,
            target_outcome=body.target_outcome,
        ),
    )
    response.status_code = 201 if outcome.created else 200
    return exercise_to_response(outcome.exercise)


@submission_router.post(
    "",
    response_model=FeedbackResponse,
    status_code=status.HTTP_201_CREATED,
    summary="提交作答并拿反馈",
)
async def submit_answer(
    request: Request,
    body: SubmissionCreate,
    principal: Annotated[LearnerId, Depends(_principal)],
) -> FeedbackResponse:
    """**提交一次作答，当场拿到反馈** ✓✓。

    **四步在服务端一次走完** ✓✓--**提交 → 评估 → 证据 → 进度** ✓✓
    （ADR-0027 ✓✓）✓✓。

    **只认这个学习者自己的凭证** ✓✓--**它写的是这个人的证据与进度** ✓✓--
    凭证与请求体里的 ``learner_id`` 不一致就 401 ✓✓（ADR-0070 ✓✓，Day 87 补齐：
    这条一直写在 ADR-0070 §5 的表里，代码里漏了 ✓✓）✓✓。

    Args:
        request: 当前请求 ✓✓。
        body: 请求体 ✓✓。
        principal: 凭证对应的学习者 ✓✓。

    Returns:
        **评估反馈** ✓✓--**逐维度结果** ✓✓ ✓✓。

    Raises:
        UnauthorizedError: **没有凭证、凭证不对，或不是这个学习者** ✓✓。
        ExerciseNotFoundError: 题目不存在 ✓✓。
        DomainError: 答案与题型不符 ✓✓。
    """
    # **先认证，再看资源** ✓✓--**没凭证的时候连「题存不存在」都不说** ✗✗ ✓✓。
    _same_learner(principal, LearnerId(body.learner_id))
    outcome = await _services(request).practice_workflow.submit_and_evaluate(
        learner_id=LearnerId(body.learner_id),
        exercise_id=body.exercise_id,
        answer=SubmittedAnswer(
            kind=body.kind,
            choices=tuple(body.choices),
            text=body.text,
        ),
        process=tuple(body.process),
        at=body.at,
    )
    return feedback_to_response(outcome)


@rubric_router.get(
    "",
    response_model=list[RubricResponse],
    summary="列出评分标准",
)
async def list_rubrics(
    request: Request,
    exercise_id: Annotated[str, Query(description="题目标识")],
) -> list[RubricResponse]:
    """**列出某道题的评分标准** ✓✓。

    **学习者要看得见标准** ✓✓--**不然判分就是黑箱** ✗✗ ✓✓。

    Args:
        request: 当前请求 ✓✓。
        exercise_id: 题目标识 ✓✓。

    Returns:
        评分标准列表 ✓✓。
    """
    records = await _services(request).rubrics.list_for_exercise(exercise_id)
    return [rubric_to_response(record.value) for record in records]


# --- 异步任务 ------------------------------------------------------------


@task_router.post(
    "",
    response_model=TaskResponse,
    status_code=status.HTTP_202_ACCEPTED,
    summary="提交一个异步任务",
)
async def submit_task(
    request: Request,
    body: TaskCreate,
    principal: Annotated[LearnerId, Depends(_principal)],
    idempotency_key: Annotated[
        str | None,
        Header(description="**幂等键**——同一个键重发不会产生第二个任务"),
    ] = None,
) -> TaskResponse:
    """**提交一个任务，立刻返回** ✓✓--**不等它做完** ✓✓。

    **202 Accepted** ✓✓--**「收到了，正在办」** ✓✓，**不是「办完了」** ✓✓ ✓✓。

    **``Idempotency-Key`` 让重发不变成两件事** ✓✓--**网络会重发** ✗✗：
    **客户端没收到响应就再发一次** ✗✗ --> **不该产生第二个任务** ✗✗ ✓✓。
    **「这是重发」只有客户端知道** ✗✗ --> **键由客户端给** ✓✓ ✓✓。

    **任务归它的主体的主人** ✓✓--**主体怎么解析主人，由处理器说** ✓✓
    （ADR-0093 ✓✓）--**不能替别人提交任务** ✗✗ ✓✓。

    Args:
        request: 当前请求 ✓✓。
        body: 请求体 ✓✓。
        principal: 凭证对应的学习者 ✓✓。
        idempotency_key: **幂等键** ✓✓；不给就每次都是新任务 ✓✓ ✓✓。

    Returns:
        处于「已提交」状态的任务 ✓✓--**带键时可能是已经存在的那个** ✓✓ ✓✓。

    Raises:
        UnauthorizedError: **没有凭证、凭证不对，或不是这个主体的主人** ✓✓。
        DomainError: 没人接这种任务 ✓✓。
    """
    # **先认证，再看主体** ✓✓--**任务归它的主体的主人** ✓✓（ADR-0093 ✓✓）✓✓。
    owner = await _services(request).tasks.owner_of(body.kind, body.subject)
    _same_learner(principal, owner)
    task = await _services(request).tasks.submit(
        body.kind,
        body.subject,
        payload=body.payload,
        idempotency_key=idempotency_key,
    )
    return task_to_response(task, revision=0)


@task_router.get(
    "/{task_id}",
    response_model=TaskResponse,
    summary="读取任务状态",
)
async def read_task(
    request: Request,
    task_id: Annotated[str, Path(description="任务标识")],
    principal: Annotated[LearnerId, Depends(_task_principal)],
) -> TaskResponse:
    """**读一个任务现在走到哪了** ✓✓。

    Args:
        request: 当前请求 ✓✓。
        task_id: 任务标识 ✓✓。

    Returns:
        任务 ✓✓。

    Raises:
        NotFoundError: 没有这个任务 ✓✓。
    """
    record = await _services(request).tasks.load(TaskId(task_id))
    return task_to_response(record.value, revision=record.revision)


async def _task_principal(
    request: Request,
    task_id: Annotated[str, Path(description="任务标识")],
    authorization: Annotated[str | None, Header(description="**Bearer 凭证**")] = None,
) -> LearnerId:
    """**任务作用域的守卫** ✓✓--**凭证必须就是这条任务的主人的主人** ✓✓。

    **任务归它的「主体」的主人** ✓✓--**主体怎么解析主人，由处理器说** ✓✓
    （ADR-0093 ✓✓）--**这里只做比对** ✓✓，**不自己解析主体** ✓✓ ✓✓。

    Args:
        request: 当前请求 ✓✓。
        task_id: 路径里的任务标识 ✓✓。
        authorization: **Authorization 头** ✓✓。

    Returns:
        调用方对应的学习者 ✓✓。

    Raises:
        UnauthorizedError: **没有凭证、凭证不对，或不是这条任务的主人** ✓✓。
        NotFoundError: 没有这个任务 ✓✓。
    """
    principal = await _principal(request, authorization)
    record = await _services(request).tasks.load(TaskId(task_id))
    owner = await _services(request).tasks.owner_of(record.value.kind, record.value.subject)
    _same_learner(principal, owner)
    return principal


async def _ticket_principal(
    request: Request,
    task_id: Annotated[str, Path(description="任务标识")],
    ticket: Annotated[
        str | None,
        Query(description="**一次性票据**——用凭证换来的（ADR-0095）"),
    ] = None,
) -> LearnerId:
    """**事件流的守卫** ✓✓——**票据替 ``Authorization`` 头** ✓✓（ADR-0095 ✓✓）。

    **``EventSource`` 带不了头** ✗✗——**所以先用凭证换一张一次性票** ✓✓，
    **再用票开流** ✓✓；**换票那一步已经验过归属** ✓✓（ADR-0093 ✓✓）✓✓。

    **先验票，再看任务** ✓✓——**票不对的时候连「任务在不在」都不说** ✗✗
    （**枚举口** ✗✗，ADR-0070 §3 ✓✓）✓✓。

    Args:
        request: 当前请求 ✓✓。
        task_id: 路径里的任务标识 ✓✓。
        ticket: **查询串里的票** ✓✓。

    Returns:
        换票的人 ✓✓。

    Raises:
        UnauthorizedError: **没有票、票无效、票过期、票已用过，或不是给这条任务的**
            ✓✓。
        NotFoundError: 没有这个任务 ✓✓。
    """
    if not ticket:
        raise UnauthorizedError("缺少票据")
    learner_id = _tickets(request).redeem(ticket=ticket, task_id=task_id)
    await _services(request).tasks.load(TaskId(task_id))
    return learner_id


@task_router.post(
    "/{task_id}/events/ticket",
    response_model=EventTicketResponse,
    summary="换一张事件流票据",
)
async def mint_event_ticket(
    request: Request,
    task_id: Annotated[str, Path(description="任务标识")],
    principal: Annotated[LearnerId, Depends(_task_principal)],
) -> EventTicketResponse:
    """**用凭证换一张一次性票据** ✓✓——**给 ``EventSource`` 用** ✓✓（ADR-0095 ✓✓）。

    **为什么不直接把票放进开流的请求里** ✗✗：**``EventSource`` 带不了
    ``Authorization`` 头** ✗✗——**这一步带头换票，下一步用票开流** ✓✓ ✓✓。

    **归属照旧** ✓✓：**换票走 ``_task_principal``** ✓✓——**不是这条任务的主人就
    401** ✗✗（ADR-0093 ✓✓）✓✓。

    Args:
        request: 当前请求 ✓✓。
        task_id: 任务标识 ✓✓。
        principal: 凭证对应的学习者 ✓✓。

    Returns:
        票面与过期时刻 ✓✓。

    Raises:
        UnauthorizedError: **没有凭证、凭证不对，或不是这条任务的主人** ✓✓。
        NotFoundError: 没有这个任务 ✓✓。
    """
    grant = _tickets(request).issue(task_id=task_id, learner_id=principal)
    return EventTicketResponse(ticket=grant.ticket, expires_at=grant.expires_at)


@task_router.get(
    "/{task_id}/events",
    response_class=EventSourceResponse,
    summary="订阅任务事件（SSE）",
)
async def stream_task_events(
    request: Request,
    task_id: Annotated[str, Path(description="任务标识")],
    principal: Annotated[LearnerId, Depends(_ticket_principal)],
    after: Annotated[int, Query(ge=0, description="从第几条之后开始")] = 0,
    last_event_id: Annotated[
        str | None,
        Header(alias="Last-Event-ID", description="客户端已收到的最后一条序号"),
    ] = None,
) -> AsyncIterator[ServerSentEvent]:
    """**订阅任务的事件流** ✓✓——**凭票开流** ✓✓（ADR-0095 ✓✓）。

    **``EventSource`` 带不了 ``Authorization`` 头** ✗✗——**所以先 ``POST
    /tasks/{task_id}/events/ticket`` 换一张一次性票** ✓✓，**再把它放进查询串**
    ✓✓；**密钥本身始终不进 URL** ✓✓（ADR-0070 ✓✓）✓✓。

    **断线重连靠 ``Last-Event-ID``** ✓✓——**客户端带着最后收到的序号回来，服务
    端从那儿接着发** ✓✓；**没有序号就只能说「从头再发一遍」** ✗✗ ✓✓。

    **流会自己收尾** ✓✓——**任务到了终态，或者在等人确认，就不再有新事件了**
    ✓✓，**这时候挂着连接没有意义** ✓✓。**等确认的那一段由客户端自己发起**
    ✓✓ ✓✓。

    Args:
        request: 当前请求 ✓✓。
        task_id: 任务标识 ✓✓。
        principal: **票据换来的学习者** ✓✓（依赖里校验并把票作废 ✓✓）。
        after: 从第几条之后开始 ✓✓。
        last_event_id: 客户端已收到的最后一条序号 ✓✓。

    Yields:
        SSE 事件 ✓✓。

    Raises:
        NotFoundError: 没有这个任务 ✓✓。
    """
    cursor = after
    if last_event_id is not None and last_event_id.strip().isdigit():
        cursor = int(last_event_id.strip())
    service = _services(request).tasks
    while True:
        record = await service.load(TaskId(task_id))
        for event in record.value.events_after(cursor):
            cursor = event.sequence
            yield ServerSentEvent(
                data=task_event_to_response(event).model_dump(mode="json"),
                event=event.kind,
                id=str(event.sequence),
            )
        if record.value.is_quiescent:
            return
        await asyncio.sleep(_EVENT_POLL_SECONDS)


@task_router.post(
    "/{task_id}/cancel",
    response_model=TaskResponse,
    summary="叫停一个任务",
)
async def cancel_task(
    request: Request,
    task_id: Annotated[str, Path(description="任务标识")],
    body: TaskCancelRequest,
    principal: Annotated[LearnerId, Depends(_task_principal)],
) -> TaskResponse:
    """**叫停一个任务** ✓✓。

    **取消是「不再往下走」** ✓✓——**已经在跑的那一步跑完就算了，但结果不会再被
    记下来** ✓✓ ✓✓。

    Args:
        request: 当前请求 ✓✓。
        task_id: 任务标识 ✓✓。
        body: 请求体 ✓✓。

    Returns:
        处于「已取消」状态的任务 ✓✓。

    Raises:
        NotFoundError: 没有这个任务 ✓✓。
        DomainError: 任务已经到终态了 ✓✓。
    """
    service = _services(request).tasks
    await service.cancel(TaskId(task_id), reason=body.reason)
    record = await service.load(TaskId(task_id))
    return task_to_response(record.value, revision=record.revision)


@task_router.post(
    "/{task_id}/confirmation",
    response_model=TaskResponse,
    summary="回答等待中的确认",
)
async def answer_confirmation(
    request: Request,
    task_id: Annotated[str, Path(description="任务标识")],
    body: TaskAnswerRequest,
    principal: Annotated[LearnerId, Depends(_task_principal)],
) -> TaskResponse:
    """**回答一次等待中的确认** ✓✓——**「P4-3 学习者侧确认入口」** ✓✓。

    **「点头」与「说不」是两个值** ✓✓——**不是布尔** ✓✓（**布尔分不出「还没答」
    与「明确拒绝」** ✗✗ ✓✓）。

    Args:
        request: 当前请求 ✓✓。
        task_id: 任务标识 ✓✓。
        body: 请求体 ✓✓。

    Returns:
        回答之后的任务 ✓✓。

    Raises:
        NotFoundError: 没有这个任务 ✓✓。
        DomainError: 任务不在等人确认 ✓✓。
    """
    service = _services(request).tasks
    await service.answer(
        TaskId(task_id),
        decision=body.decision,
        reason=body.reason,
        fingerprint=body.fingerprint,
    )
    record = await service.load(TaskId(task_id))
    return task_to_response(record.value, revision=record.revision)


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
    "exercise_router",
    "goal_router",
    "learner_router",
    "plan_router",
    "progress_router",
    "rubric_router",
    "session_router",
    "submission_router",
    "task_router",
]
