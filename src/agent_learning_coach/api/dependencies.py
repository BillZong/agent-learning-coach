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
from agent_learning_coach.core.application.assessment import AssessmentService
from agent_learning_coach.core.application.authentication import AuthenticationService
from agent_learning_coach.core.application.dashboard import DashboardService
from agent_learning_coach.core.application.diagnosis_questions import (
    DiagnosticQuestionService,
)
from agent_learning_coach.core.application.grounding import GroundingPolicy
from agent_learning_coach.core.application.mastery import (
    EvidenceMasterySource,
    ProgressMasterySource,
)
from agent_learning_coach.core.application.memory_retrieval import MemoryRetriever
from agent_learning_coach.core.application.practice import (
    PracticeService,
    PracticeWorkflow,
)
from agent_learning_coach.core.application.registration import RegistrationService
from agent_learning_coach.core.application.review import (
    ReviewService,
)
from agent_learning_coach.core.application.session import LearningSessionService
from agent_learning_coach.core.application.socratic import SocraticTeacher
from agent_learning_coach.core.application.submission import SubmissionService
from agent_learning_coach.core.application.tasks import TaskService
from agent_learning_coach.core.application.teaching import DirectTeacher
from agent_learning_coach.core.application.tutor import TutorService
from agent_learning_coach.core.application.weakness import WeaknessService
from agent_learning_coach.core.application.workflow import LearningWorkflow
from agent_learning_coach.core.learning.exercise_generation import PracticeExerciseGenerator
from agent_learning_coach.core.learning.generation import ExerciseGenerator
from agent_learning_coach.core.llm.protocol import LLMClient
from agent_learning_coach.core.memory.store import InMemoryMemoryStore
from agent_learning_coach.core.storage import (
    AssessmentRepository,
    CourseRepository,
    DiagnosisRepository,
    DiagnosticExerciseRepository,
    EvidenceRepository,
    ExerciseRepository,
    GoalRepository,
    LearnerRepository,
    LearningSessionRepository,
    PlanVersionRepository,
    PostgresAssessmentRepository,
    PostgresCourseRepository,
    PostgresDiagnosisRepository,
    PostgresDiagnosticExerciseRepository,
    PostgresEvidenceRepository,
    PostgresExerciseRepository,
    PostgresGoalRepository,
    PostgresLearnerRepository,
    PostgresLearningSessionRepository,
    PostgresPlanVersionRepository,
    PostgresPool,
    PostgresProgressRepository,
    PostgresReviewRepository,
    PostgresRubricRepository,
    PostgresSubmissionRepository,
    PostgresTaskRepository,
    ProgressRepository,
    ReviewRepository,
    RubricRepository,
    SubmissionRepository,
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

    reviews: ReviewRepository
    """**复习历史仓储** ✓✓--**「复习过」是事实，得存下来** ✓✓（P4-8 ✓✓）✓✓。"""

    diagnoses: DiagnosisRepository
    """诊断仓储 ✓✓。"""

    plans: PlanVersionRepository
    """计划版本仓储 ✓✓。"""

    diagnostic_exercises: DiagnosticExerciseRepository
    """**诊断题仓储** ✓✓--**诊断题与练习是两回事** ✓✓（Day 59 ✓✓）✓✓。"""

    tasks: TaskRepository
    """**异步任务仓储** ✓✓——**任务记录在这儿** ✓✓。"""

    exercises: ExerciseRepository
    """**练习仓储** ✓✓——**练习是实体** ✓✓。"""

    rubrics: RubricRepository
    """**评分标准仓储** ✓✓。"""

    submissions: SubmissionRepository
    """**提交仓储** ✓✓。"""

    assessments: AssessmentRepository
    """**评估记录仓储** ✓✓。"""

    evidences: EvidenceRepository
    """**证据仓储** ✓✓——**掌握度由它现算** ✓✓。"""

    sessions: LearningSessionRepository
    """**学习会话仓储** ✓✓。"""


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

    sessions: LearningSessionService
    """**学习会话** ✓✓。"""

    practice: PracticeService
    """**练习** ✓✓——**生成与登记** ✓✓。"""

    practice_workflow: PracticeWorkflow
    """**「提交 → 评估 → 证据 → 进度」** ✓✓。"""

    tutor: TutorService
    """**AI Tutor** ✓✓——**一轮教学** ✓✓。"""

    rubrics: RubricRepository
    """**评分标准仓储** ✓✓——**学习者要看得见标准** ✓✓。"""

    dashboard: DashboardService
    """**学习看板** ✓✓--**一屏看完进度、掌握度、薄弱点与计划** ✓✓。"""

    diagnosis_questions: DiagnosticQuestionService
    """**诊断题的生成** ✓✓--**为核心层生成器补上端点** ✓✓（Topic 21 ✓✓）✓✓。"""

    authentication: AuthenticationService
    """**认证** ✓✓--**签发与校验凭证** ✓✓（**S-1** ✓✓）✓✓。"""

    reviews: ReviewService
    """**复习** ✓✓--**记下「复习过」，算出「该复习了」** ✓✓（**P4-8** ✓✓）✓✓。"""


def build_services(
    repositories: Repositories,
    *,
    llm: LLMClient,
    auth_pepper: str = "",
) -> Services:
    """用仓储装配出应用服务 ✓✓。

    Args:
        repositories: 仓储盒子 ✓✓。
        llm: 模型客户端 ✓✓——**教练的答复与出题都靠它** ✓✓。

    Returns:
        服务盒子 ✓✓。
    """
    evidence_mastery = EvidenceMasterySource(
        evidence=repositories.evidences,
        progresses=repositories.progresses,
        exercises=repositories.exercises,
    )
    review_service = ReviewService(
        progresses=repositories.progresses,
        reviews=repositories.reviews,
    )
    adaptation = AdaptationService(
        goals=repositories.goals,
        courses=repositories.courses,
        progresses=repositories.progresses,
        plans=repositories.plans,
        # **「哪些点该复习了」从复习服务问** ✓✓--**自适应自己不存复习历史** ✗✗--
        # **那是复习服务的活** ✓✓ ✓✓。
        reviews=review_service,
    )
    registration = RegistrationService(
        learners=repositories.learners,
        courses=repositories.courses,
        goals=repositories.goals,
        diagnoses=repositories.diagnoses,
        diagnostic_exercises=repositories.diagnostic_exercises,
    )
    return Services(
        registration=registration,
        workflow=LearningWorkflow(
            goals=repositories.goals,
            progresses=repositories.progresses,
            diagnoses=repositories.diagnoses,
            plans=repositories.plans,
            courses=repositories.courses,
            # **复习单元要进计划** ✓✓--**「哪些点该复习了」从复习服务问** ✓✓
            # （**P4-2** ✓✓）✓✓。
            due_reviews=review_service,
        ),
        adaptation=adaptation,
        tasks=TaskService(
            tasks=repositories.tasks,
            handlers={
                ADAPTATION: AdaptationTaskHandler(adaptation=adaptation),
            },
        ),
        sessions=LearningSessionService(repository=repositories.sessions),
        practice=PracticeService(
            generator=PracticeExerciseGenerator(client=llm),
            repository=repositories.exercises,
        ),
        diagnosis_questions=DiagnosticQuestionService(
            generator=ExerciseGenerator(client=llm),
            registration=registration,
            exercises=repositories.diagnostic_exercises,
        ),
        practice_workflow=PracticeWorkflow(
            submissions=SubmissionService(
                repository=repositories.submissions,
                exercises=repositories.exercises,
            ),
            assessment=AssessmentService(
                repository=repositories.evidences,
                assessments=repositories.assessments,
                progresses=repositories.progresses,
            ),
            exercises=repositories.exercises,
            rubrics=repositories.rubrics,
        ),
        tutor=TutorService(
            teacher=DirectTeacher(
                client=llm,
                policy=GroundingPolicy(require_citation=True),
            ),
            sessions=LearningSessionService(repository=repositories.sessions),
            memory=MemoryRetriever(store=InMemoryMemoryStore()),
            mastery=ProgressMasterySource(progresses=repositories.progresses),
            goals=repositories.goals,
            courses=repositories.courses,
            # **苏格拉底式教学接上了** ✓✓--**与直接教学共用同一个模型客户端与同一套
            # 上下文装配** ✓✓--**模式只决定指令** ✓✓（Day 33 的设计 ✓✓）✓✓。
            # **接上之前，API 里的那个选项会 500** ✗✗--**Day 101 把选项收掉了** ✗✗--
            # **Day 102 把线接上，选项才回来** ✓✓（台账 P0-H ✓✓）✓✓。
            socratic=SocraticTeacher(client=llm),
        ),
        rubrics=repositories.rubrics,
        authentication=AuthenticationService(
            learners=repositories.learners,
            pepper=auth_pepper,
        ),
        reviews=review_service,
        dashboard=DashboardService(
            progresses=repositories.progresses,
            mastery=evidence_mastery,
            weaknesses=WeaknessService(
                estimates=evidence_mastery,
                courses=repositories.courses,
            ),
            courses=repositories.courses,
            goals=repositories.goals,
            plans=repositories.plans,
            # **掌握度曲线也问同一个来源** ✓✓--**它与当前估计同一套口径** ✓✓--
            # **曲线的最后一个样本就是当前估计** ✓✓ ✓✓。
            history=evidence_mastery,
            # **「哪些点该复习了」从复习服务问** ✓✓--**看板自己不存复习历史**
            # ✗✗--**那是复习服务的活** ✓✓--**跟自适应问的是同一个端口** ✓✓ ✓✓。
            reviews=review_service,
        ),
    )


def build_postgres_repositories(pool: PostgresPool) -> Repositories:
    """用 PostgreSQL 造一套仓储 ✓✓--**数据活过进程重启** ✓✓。

    **它与内存实现是同一套协议** ✓✓--**应用层不用知道底下是哪一个** ✓✓
    （ADR-0026 §9 ✓✓）✓✓。

    **为什么这个工厂在 API 层** ✓✓--**仓储盒子是 API 层的形状** ✓✓--**存储层不该
    知道 API 怎么装配** ✓✓ ✓✓。

    Args:
        pool: 连接池 ✓✓。

    Returns:
        仓储盒子 ✓✓。
    """
    return Repositories(
        learners=PostgresLearnerRepository(pool),
        courses=PostgresCourseRepository(pool),
        goals=PostgresGoalRepository(pool),
        progresses=PostgresProgressRepository(pool),
        reviews=PostgresReviewRepository(pool),
        diagnoses=PostgresDiagnosisRepository(pool),
        plans=PostgresPlanVersionRepository(pool),
        diagnostic_exercises=PostgresDiagnosticExerciseRepository(pool),
        tasks=PostgresTaskRepository(pool),
        exercises=PostgresExerciseRepository(pool),
        rubrics=PostgresRubricRepository(pool),
        submissions=PostgresSubmissionRepository(pool),
        assessments=PostgresAssessmentRepository(pool),
        evidences=PostgresEvidenceRepository(pool),
        sessions=PostgresLearningSessionRepository(pool),
    )


__all__ = [
    "Repositories",
    "Services",
    "build_postgres_repositories",
    "build_services",
]
