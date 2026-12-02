"""API 层的依赖装配——**「谁把仓储接起来」**。

**为什么要有这一层** ✓✓：**FastAPI 的依赖注入需要一个「提供器」** ✓✓，
**而仓储是异步的、还带乐观锁** ✗✗——**不能在路由里现造** ✗✗，**也不能让路由
自己知道仓储的存在** ✗✗ ✓✓。

**所以这里的规则很简单** ✓✓：

1. **仓储与应用服务在应用启动时装一次** ✓✓——**不是每个请求装一次** ✓✓；
2. **路由通过 ``Depends`` 拿服务** ✓✓——**它不 import 仓储** ✓✓；
3. **测试可以换成内存仓储** ✓✓——**装配函数接受现成的仓储** ✓✓，
   **不用 monkeypatch** ✓✓ ✓✓。

**这一层是「装配」，不是「逻辑」** ✓✓——**一行业务判断都没有** ✓✓ ✓✓。
"""

from __future__ import annotations

from dataclasses import dataclass

from agent_learning_coach.core.application.adaptation import AdaptationService
from agent_learning_coach.core.application.adaptation_task import (
    ADAPTATION,
    AdaptationTaskHandler,
)
from agent_learning_coach.core.application.registration import RegistrationService
from agent_learning_coach.core.application.tasks import TaskService
from agent_learning_coach.core.application.workflow import LearningWorkflow
from agent_learning_coach.core.storage import (
    CourseRepository,
    DiagnosisRepository,
    DiagnosticExerciseRepository,
    GoalRepository,
    LearnerRepository,
    PlanVersionRepository,
    ProgressRepository,
    TaskRepository,
)


@dataclass(frozen=True)
class Repositories:
    """API 层要用的全部仓储——**一个盒子** ✓✓。

    **为什么要打包** ✓✓：**应用服务要五六个仓储** ✓✓——**逐个传参会让装配函数
    的签名长到没法看** ✗✗；**打包成一个盒子，装配处一目了然** ✓✓ ✓✓。

    **它只装仓储** ✓✓——**应用服务在 ``build_services`` 里造** ✓✓，
    **仓储与服务的边界留在那一步** ✓✓ ✓✓。
    """

    learners: LearnerRepository
    """学习者仓储 ✓✓。"""

    courses: CourseRepository
    """课程仓储 ✓✓。"""

    goals: GoalRepository
    """目标仓储 ✓✓。"""

    progresses: ProgressRepository
    """进度仓储 ✓✓。"""

    diagnoses: DiagnosisRepository
    """诊断仓储 ✓✓。"""

    plans: PlanVersionRepository
    """计划版本仓储 ✓✓。"""

    exercises: DiagnosticExerciseRepository
    """诊断题仓储 ✓✓。"""

    tasks: TaskRepository
    """**异步任务仓储** ✓✓——**任务记录在这儿** ✓✓。"""


@dataclass(frozen=True)
class Services:
    """API 层要用的全部应用服务——**一个盒子** ✓✓。"""

    registration: RegistrationService
    """登记与绑定 ✓✓。"""

    workflow: LearningWorkflow
    """学习闭环编排 ✓✓。"""

    adaptation: AdaptationService
    """计划自适应 ✓✓。"""

    tasks: TaskService
    """**异步任务** ✓✓——**提交、查询、取消、回答确认** ✓✓。"""


def build_services(repositories: Repositories) -> Services:
    """用仓储装配出应用服务 ✓✓。

    Args:
        repositories: 仓储盒子 ✓✓。

    Returns:
        服务盒子 ✓✓。
    """
    adaptation = AdaptationService(
        goals=repositories.goals,
        courses=repositories.courses,
        progresses=repositories.progresses,
        plans=repositories.plans,
    )
    return Services(
        registration=RegistrationService(
            learners=repositories.learners,
            courses=repositories.courses,
            goals=repositories.goals,
            diagnoses=repositories.diagnoses,
            exercises=repositories.exercises,
        ),
        workflow=LearningWorkflow(
            goals=repositories.goals,
            progresses=repositories.progresses,
            diagnoses=repositories.diagnoses,
            plans=repositories.plans,
            courses=repositories.courses,
        ),
        adaptation=adaptation,
        tasks=TaskService(
            tasks=repositories.tasks,
            handlers={
                ADAPTATION: AdaptationTaskHandler(adaptation=adaptation),
            },
        ),
    )


__all__ = [
    "Repositories",
    "Services",
    "build_services",
]
