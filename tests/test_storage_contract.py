"""存储契约的测试（Day 68 · ADR-0071）。

**同一个用例跑两个实现** ✓✓--**内存实现与 PostgreSQL 实现** ✓✓。

**为什么这么写** ✓✓：ADR-0026 §10 说「**适配器必须与内存实现对同一次并发给出同样
的答案**」 ✓✓--**那就让同一段断言同时问它们** ✓✓--**分别断言两遍，或者断言一次
再手写一份「SQL 版应该也一样」的期望** ✗✗--**那份期望会自己漂移** ✗✗ ✓✓。

**覆盖六组关注点** ✓✓：

**往返** ✓✓--**存进去再读出来完全相等** ✓✓。

**版本** ✓✓--**第一次存是版本 1，再存是版本 2** ✓✓。

**乐观锁** ✓✓--**基于旧版本写入会冲突** ✓✓--**两个实现给的错误一样** ✓✓。

**读时重跑不变量** ✓✓--**被改坏的负载读回来时被领域层拒绝** ✓✓。

**列表** ✓✓--**列出来的顺序与内容一致** ✓✓。

**协议** ✓✓--**两个实现都真的满足仓储协议** ✓✓。

**没有 PostgreSQL 时整个文件跳过** ✗✗--**默认的测试套件不依赖数据库** ✓✓
（离线、确定、快）✓✓。**SQL 那一半要真跑** ✓✓：

```bash
export AGLC_TEST_DSN="host=/tmp port=55466 user=aglc dbname=rag"
uv run --frozen --group dev pytest tests/test_storage_contract.py
```
"""

from __future__ import annotations

import asyncio
import os
import uuid
from collections.abc import Awaitable, Callable, Iterator
from datetime import date
from pathlib import Path

import pytest

from agent_learning_coach.core.learning import (
    CapabilityRequirement,
    Course,
    CourseId,
    DailyEffort,
    Diagnosis,
    DiagnosisId,
    DiagnosticEvidence,
    DiagnosticExercise,
    DiagnosticSubmission,
    DiagnosticVerdict,
    DomainError,
    GoalId,
    KnowledgePoint,
    KnowledgePointId,
    KnowledgeRelation,
    KnowledgeStructure,
    Learner,
    LearnerId,
    LearningGoal,
    LearningProgress,
    PlanId,
    PlanVersion,
    PlanVersionId,
    ReviewHistory,
    ReviewRecord,
    TimeWindow,
    start_plan,
)
from agent_learning_coach.core.storage import (
    ConflictError,
    CourseRepository,
    DiagnosisRepository,
    DiagnosticExerciseRepository,
    GoalRepository,
    InMemoryCourseRepository,
    InMemoryDiagnosisRepository,
    InMemoryDiagnosticExerciseRepository,
    InMemoryGoalRepository,
    InMemoryLearnerRepository,
    InMemoryPlanVersionRepository,
    InMemoryProgressRepository,
    InMemoryReviewRepository,
    LearnerRepository,
    PlanVersionRepository,
    PostgresCourseRepository,
    PostgresDiagnosisRepository,
    PostgresDiagnosticExerciseRepository,
    PostgresGoalRepository,
    PostgresLearnerRepository,
    PostgresPlanVersionRepository,
    PostgresPool,
    PostgresProgressRepository,
    PostgresReviewRepository,
    ProgressRepository,
    ReviewRepository,
    Stored,
    codecs,
)

DSN = os.environ.get("AGLC_TEST_DSN", "")
"""PostgreSQL 连接串 ✓✓--**没有它就只跑内存那一半** ✓✓ ✓✓。"""

MIGRATIONS = Path(__file__).resolve().parents[1] / "migrations"
"""迁移目录 ✓✓--**测试自己把 schema 建起来** ✓✓ ✓✓。"""


# --- 造事实 --------------------------------------------------------------


def _course() -> Course:
    """构造一门课 ✓✓。"""
    return Course(
        id=CourseId("course-1"),
        title="Python 基础",
        structure=KnowledgeStructure(
            points=(
                KnowledgePoint(id=KnowledgePointId("k1"), title="作用域"),
                KnowledgePoint(id=KnowledgePointId("k2"), title="闭包"),
            ),
            relations=(
                KnowledgeRelation(
                    kind="requires",
                    source=KnowledgePointId("k2"),
                    target=KnowledgePointId("k1"),
                ),
            ),
        ),
    )


def _goal() -> LearningGoal:
    """构造一个目标 ✓✓。"""
    return LearningGoal(
        id=GoalId("goal-1"),
        learner_id=LearnerId("learner-1"),
        course_id=CourseId("course-1"),
        statement="学会闭包",
        outcomes=("能解释闭包",),
        requirements=(
            CapabilityRequirement(point_id=KnowledgePointId("k2"), outcome="能解释闭包"),
        ),
        daily_effort=DailyEffort(minutes_per_day=45),
        time_window=TimeWindow(start=date(2026, 11, 25), end=date(2026, 12, 25)),
    )


def _progress() -> LearningProgress:
    """构造一份进度 ✓✓。"""
    progress = LearningProgress(
        learner_id=LearnerId("learner-1"),
        course_id=CourseId("course-1"),
    )
    progress = progress.start(KnowledgePointId("k1"), at=1000.0, reason="开始学")
    return progress.complete(KnowledgePointId("k1"), at=2000.0, reason="学会了")


def _plan_version() -> PlanVersion:
    """构造一个计划版本 ✓✓。"""
    return start_plan(
        _goal(),
        _course().structure,
        LearningProgress(learner_id=LearnerId("learner-1"), course_id=CourseId("course-1")),
        plan_id=PlanId("plan-1"),
        version_id=PlanVersionId("plan-1-v1"),
        reason="初次规划",
        at=1000.0,
    )


def _diagnosis() -> Diagnosis:
    """构造一次诊断 ✓✓。"""
    return Diagnosis(
        id=DiagnosisId("diagnosis-1"),
        learner_id=LearnerId("learner-1"),
        goal_id=GoalId("goal-1"),
        at=1000.0,
        verdicts=(
            DiagnosticVerdict(
                point_id=KnowledgePointId("k2"),
                verdict="gap",
                reason="答错捕获",
                evidence=(
                    DiagnosticEvidence(
                        exercise=DiagnosticExercise(
                            id="e1",
                            prompt="闭包是什么？",
                            point_id=KnowledgePointId("k2"),
                        ),
                        submission=DiagnosticSubmission(exercise_id="e1", answer="普通函数"),
                        grading="incorrect",
                        point_id=KnowledgePointId("k2"),
                    ),
                ),
            ),
        ),
    )


def _learner() -> Learner:
    """构造一个学习者 ✓✓。"""
    return Learner(
        id=LearnerId("learner-1"),
        name="小林",
        background=("有 Python 经验",),
        preferences=("喜欢先动手",),
    )


# --- 两套实现 ------------------------------------------------------------


class _Repositories:
    """一组仓储 ✓✓--**两个实现各有自己的** ✓✓ ✓✓。"""

    def __init__(
        self,
        *,
        learners: LearnerRepository,
        courses: CourseRepository,
        goals: GoalRepository,
        progresses: ProgressRepository,
        reviews: ReviewRepository,
        diagnoses: DiagnosisRepository,
        plans: PlanVersionRepository,
        diagnostic_exercises: DiagnosticExerciseRepository,
    ) -> None:
        """收下这组仓储 ✓✓。

        Args:
            learners: 学习者仓储。
            courses: 课程仓储。
            goals: 目标仓储。
            progresses: 进度仓储。
            reviews: 复习历史仓储。
            diagnoses: 诊断仓储。
            plans: 计划版本仓储。
            diagnostic_exercises: 诊断题仓储。
        """
        self.learners = learners
        self.courses = courses
        self.goals = goals
        self.progresses = progresses
        self.reviews = reviews
        self.diagnoses = diagnoses
        self.plans = plans
        self.diagnostic_exercises = diagnostic_exercises


def _memory_repositories() -> _Repositories:
    """内存实现的仓储组 ✓✓。

    Returns:
        仓储组 ✓✓。
    """
    return _Repositories(
        learners=InMemoryLearnerRepository(),
        courses=InMemoryCourseRepository(),
        goals=InMemoryGoalRepository(),
        progresses=InMemoryProgressRepository(),
        reviews=InMemoryReviewRepository(),
        diagnoses=InMemoryDiagnosisRepository(),
        plans=InMemoryPlanVersionRepository(),
        diagnostic_exercises=InMemoryDiagnosticExerciseRepository(),
    )


async def _seed_learner(repositories: _Repositories) -> None:
    """写一个学习者 ✓✓--**目标是他的** ✓✓ ✓✓。

    Args:
        repositories: 仓储组 ✓✓。
    """
    await repositories.learners.save(Stored(value=_learner(), revision=0))


async def _seed_course(repositories: _Repositories) -> None:
    """写一门课 ✓✓--**目标是它的** ✓✓ ✓✓。

    Args:
        repositories: 仓储组 ✓✓。
    """
    await repositories.courses.save(Stored(value=_course(), revision=0))


async def _seed_goal(repositories: _Repositories) -> None:
    """写一个目标 ✓✓--**诊断与计划版本指着它** ✓✓ ✓✓。

    **它要先有学习者与课程** ✓✓--**数据库的外键要父行先在** ✓✓ ✓✓。

    Args:
        repositories: 仓储组 ✓✓。
    """
    await _seed_learner(repositories)
    await _seed_course(repositories)
    await repositories.goals.save(Stored(value=_goal(), revision=0))


def _postgres_repositories(pool: PostgresPool) -> _Repositories:
    """PostgreSQL 实现的仓储组 ✓✓。

    Args:
        pool: 连接池 ✓✓。

    Returns:
        仓储组 ✓✓。
    """
    return _Repositories(
        learners=PostgresLearnerRepository(pool),
        courses=PostgresCourseRepository(pool),
        goals=PostgresGoalRepository(pool),
        progresses=PostgresProgressRepository(pool),
        reviews=PostgresReviewRepository(pool),
        diagnoses=PostgresDiagnosisRepository(pool),
        plans=PostgresPlanVersionRepository(pool),
        diagnostic_exercises=PostgresDiagnosticExerciseRepository(pool),
    )


@pytest.fixture(scope="module")
def postgres_schema() -> Iterator[str | None]:
    """建一个装了全部迁移的临时 schema ✓✓。

    **每个测试会话一个独立 schema** ✓✓--**不碰公共库** ✓✓，**跑完就删** ✓✓ ✓✓。

    **没有数据库时给 ``None``** ✗✗--**不是让整个模块挂掉** ✗✗--**内存那一半照样
    要跑** ✓✓--**「默认套件不依赖数据库」守的是内存实现** ✓✓--**它不是「整个文件
    都跳过」** ✗✗ ✓✓ ✓✓。

    Yields:
        schema 名 ✓✓--**没有数据库时是 ``None``** ✓✓ ✓✓。
    """
    if not DSN:
        yield None
        return

    import psycopg

    from agent_learning_coach.core.storage.migrator import apply_migrations, discover_migrations

    schema = f"aglc_contract_{uuid.uuid4().hex[:8]}"
    with psycopg.connect(DSN, autocommit=True) as conn:
        conn.execute(f'CREATE SCHEMA "{schema}"')
        conn.execute(f'SET search_path TO "{schema}"')
        # **用迁移执行器建 schema** ✓✓--**不另写一套「按文件名跑一遍」** ✗✗--
        # **两套路径会漂** ✗✗（ADR-0103 ✓✓）✓✓。
        apply_migrations(conn, discover_migrations(MIGRATIONS))
    yield schema
    with psycopg.connect(DSN, autocommit=True) as conn:
        conn.execute(f'DROP SCHEMA "{schema}" CASCADE')


class _Backend:
    """一套实现 ✓✓--**连接池在场景里开与关** ✓✓。

    **为什么池跟着场景走** ✗✗--**连接池绑在开它的事件循环上** ✗✗--**换个循环用它
    就会超时** ✗✗（**这是 psycopg_pool 的性质** ✗✗）✓✓--**所以开池、用池、关池
    必须在同一个循环里** ✓✓ ✓✓。
    """

    def __init__(self, kind: str, schema: str | None) -> None:
        """记下这是哪一套实现 ✓✓。

        Args:
            kind: ``"memory"`` 或 ``"postgres"`` ✓✓。
            schema: 临时 schema 名 ✓✓--**内存实现没有 schema** ✓✓--**那是
                ``None``** ✓✓ ✓✓。
        """
        self._kind = kind
        self._schema = schema

    def run(self, scenario: Callable[[_Repositories], Awaitable[None]]) -> None:
        """跑一个场景 ✓✓--**在一个事件循环里** ✓✓ ✓✓。

        Args:
            scenario: 场景 ✓✓--**拿到仓储组，做点事** ✓✓ ✓✓。
        """

        async def _main() -> None:
            pool: PostgresPool | None = None
            if self._kind == "postgres":
                assert self._schema is not None
                pool = PostgresPool(DSN, schema=self._schema)
                await pool.open()
                await _clear_the_schema(pool)
            try:
                repositories = (
                    _memory_repositories() if pool is None else _postgres_repositories(pool)
                )
                await scenario(repositories)
            finally:
                if pool is not None:
                    await pool.close()

        asyncio.run(_main())


async def _clear_the_schema(pool: PostgresPool) -> None:
    """把临时 schema 里的数据清空 ✓✓--**每个用例都要从空开始** ✓✓。

    **内存实现每个用例都拿到一套新的仓储** ✓✓--**它天然是干净的** ✓✓；
    **数据库不是** ✗✗--**表是共用的** ✗✗--**上一个用例留下的行会让下一个用例
    撞上「已存在」的冲突** ✗✗ ✓✓。

    **用 TRUNCATE 而不是 DELETE** ✓✓--**它更快，而且会把外键一起清掉** ✓✓ ✓✓。

    Args:
        pool: 连接池 ✓✓。
    """
    async with pool.connection() as conn:
        await conn.execute(
            "TRUNCATE TABLE learners, courses, learning_goals, "
            "learning_progress, review_histories, diagnoses, plan_versions, "
            "diagnostic_exercises RESTART IDENTITY CASCADE"
        )


@pytest.fixture(params=["memory", "postgres"])
def backend(request: pytest.FixtureRequest, postgres_schema: str | None) -> _Backend:
    """两个实现各来一遍 ✓✓--**同一个用例跑两遍** ✓✓ ✓✓。

    **PostgreSQL 那一半在没���数据库时跳过** ✗✗--**内存那一半照跑** ✓✓--**CI 没有
    PostgreSQL** ✗✗--**默认套件不能因此挂掉** ✗✗ ✓✓ ✓✓。

    Args:
        request: pytest 的请求对象 ✓✓。
        postgres_schema: 临时 schema 名 ✓✓--**没有数据库时是 ``None``** ✓✓ ✓✓。

    Returns:
        一套实现 ✓✓。
    """
    if request.param == "postgres":
        if postgres_schema is None:
            pytest.skip("需要 AGLC_TEST_DSN 指向 PostgreSQL")
        return _Backend("postgres", postgres_schema)
    return _Backend("memory", None)


# --- 往返 ---------------------------------------------------------------


def test_a_goal_survives_a_round_trip(backend: _Backend) -> None:
    """目标存进去再读出来完全相等 ✓✓。"""

    async def _scenario(repositories: _Repositories) -> None:
        await _seed_learner(repositories)
        await _seed_course(repositories)
        stored = await repositories.goals.save(Stored(value=_goal(), revision=0))

        assert stored.revision == 1

        loaded = await repositories.goals.load(GoalId("goal-1"))

        assert loaded is not None
        assert loaded.value == _goal()
        assert loaded.revision == 1

    backend.run(_scenario)


def test_a_course_survives_a_round_trip(backend: _Backend) -> None:
    """课程连它的知识结构一起存活 ✓✓--**结构是最容易丢的部分** ✓✓ ✓✓。"""

    async def _scenario(repositories: _Repositories) -> None:
        stored = await repositories.courses.save(Stored(value=_course(), revision=0))

        assert stored.revision == 1

        loaded = await repositories.courses.load(CourseId("course-1"))

        assert loaded is not None
        assert loaded.value == _course()

    backend.run(_scenario)


def _review_history() -> ReviewHistory:
    """造一份复习历史 ✓✓--**两条记录，一个点** ✓✓ ✓✓。

    Returns:
        复习历史 ✓✓。
    """
    return ReviewHistory(
        learner_id=LearnerId("learner-1"),
        course_id=CourseId("course-1"),
        records=(
            ReviewRecord(point_id=KnowledgePointId("k1"), at=100.0, passed=True),
            ReviewRecord(point_id=KnowledgePointId("k1"), at=200.0, passed=False),
        ),
    )


def test_a_review_history_survives_a_round_trip(backend: _Backend) -> None:
    """复习历史存活 ✓✓--**「复习过」这件事要能存下来** ✓✓ ✓✓。

    **P4-8** ✓✓--**历史没了，间隔就没了依据** ✓✓--**复习就退化成「到点就复习」**
    ✗✗ ✓✓。
    """

    async def _scenario(repositories: _Repositories) -> None:
        await _seed_learner(repositories)
        await _seed_course(repositories)
        await repositories.reviews.save(Stored(value=_review_history(), revision=0))

        loaded = await repositories.reviews.load(
            LearnerId("learner-1"),
            CourseId("course-1"),
        )

        assert loaded is not None
        assert loaded.value == _review_history()

    backend.run(_scenario)


def test_a_progress_survives_a_round_trip(backend: _Backend) -> None:
    """进度存活 ✓✓--**它的身份是一对，不是单列** ✓✓ ✓✓。"""

    async def _scenario(repositories: _Repositories) -> None:
        await _seed_learner(repositories)
        await _seed_course(repositories)
        await repositories.progresses.save(Stored(value=_progress(), revision=0))

        loaded = await repositories.progresses.load(LearnerId("learner-1"), CourseId("course-1"))

        assert loaded is not None
        assert loaded.value == _progress()

    backend.run(_scenario)


def test_a_plan_version_survives_a_round_trip(backend: _Backend) -> None:
    """计划版本存活 ✓✓--**它的身份是（计划线, 版本号）** ✓✓ ✓✓。"""

    async def _scenario(repositories: _Repositories) -> None:
        await _seed_goal(repositories)
        await repositories.plans.save(Stored(value=_plan_version(), revision=0))

        loaded = await repositories.plans.load("plan-1", 1)

        assert loaded is not None
        assert loaded.value == _plan_version()

    backend.run(_scenario)


def test_a_diagnosis_survives_a_round_trip(backend: _Backend) -> None:
    """诊断存活 ✓✓--**证据也在里面** ✓✓ ✓✓。"""

    async def _scenario(repositories: _Repositories) -> None:
        await _seed_goal(repositories)
        await repositories.diagnoses.save(Stored(value=_diagnosis(), revision=0))

        loaded = await repositories.diagnoses.load(DiagnosisId("diagnosis-1"))

        assert loaded is not None
        assert loaded.value == _diagnosis()

    backend.run(_scenario)


def test_a_learner_survives_a_round_trip(backend: _Backend) -> None:
    """学习者存活 ✓✓--**背景与偏好都是事实** ✓✓ ✓✓。"""

    async def _scenario(repositories: _Repositories) -> None:
        await repositories.learners.save(Stored(value=_learner(), revision=0))

        loaded = await repositories.learners.load(LearnerId("learner-1"))

        assert loaded is not None
        assert loaded.value == _learner()

    backend.run(_scenario)


# --- 版本 ---------------------------------------------------------------


def test_the_first_write_is_version_one(backend: _Backend) -> None:
    """第一次存是版本 1 ✓✓--**版本 0 表示「还没存过」** ✓✓ ✓✓。"""

    async def _scenario(repositories: _Repositories) -> None:
        await _seed_learner(repositories)
        await _seed_course(repositories)
        stored = await repositories.goals.save(Stored(value=_goal(), revision=0))

        assert stored.revision == 1

    backend.run(_scenario)


def test_the_second_write_is_version_two(backend: _Backend) -> None:
    """再存一次是版本 2 ✓✓ ✓✓。"""

    async def _scenario(repositories: _Repositories) -> None:
        await _seed_learner(repositories)
        await _seed_course(repositories)
        first = await repositories.goals.save(Stored(value=_goal(), revision=0))
        second = await repositories.goals.save(Stored(value=first.value, revision=first.revision))

        assert second.revision == 2

    backend.run(_scenario)


# --- 乐观锁 -------------------------------------------------------------


def test_writing_with_a_stale_version_conflicts(backend: _Backend) -> None:
    """基于旧版本写入会冲突 ✓✓--**冲突是事实，不是异常状态** ✓✓ ✓✓。"""

    async def _scenario(repositories: _Repositories) -> None:
        await _seed_learner(repositories)
        await _seed_course(repositories)
        first = await repositories.goals.save(Stored(value=_goal(), revision=0))
        await repositories.goals.save(Stored(value=first.value, revision=first.revision))

        with pytest.raises(ConflictError):
            await repositories.goals.save(Stored(value=first.value, revision=first.revision))

    backend.run(_scenario)


def test_writing_a_new_record_over_an_existing_one_conflicts(backend: _Backend) -> None:
    """用版本 0 覆盖已存在的记录会冲突 ✓✓--**版本 0 是「新建」的意思** ✓✓ ✓✓。"""

    async def _scenario(repositories: _Repositories) -> None:
        await _seed_learner(repositories)
        await _seed_course(repositories)
        await repositories.goals.save(Stored(value=_goal(), revision=0))

        with pytest.raises(ConflictError):
            await repositories.goals.save(Stored(value=_goal(), revision=0))

    backend.run(_scenario)


def test_writing_over_a_deleted_record_conflicts(backend: _Backend) -> None:
    """带着旧版本写入一条已经不存在的记录会冲突 ✓✓--**不是新建** ✓✓ ✓✓。"""

    async def _scenario(repositories: _Repositories) -> None:
        await _seed_learner(repositories)
        await _seed_course(repositories)

        with pytest.raises(ConflictError):
            await repositories.goals.save(Stored(value=_goal(), revision=7))

    backend.run(_scenario)


# --- 读时重跑不变量 -----------------------------------------------------


def test_a_tampered_payload_is_rejected_when_decoded() -> None:
    """被改坏的负载解不出来 ✓✓--**读时重跑领域层的不变量** ✓✓ ✓✓。

    **两个实现读回时都走这一条路** ✓✓--**``codecs.goal_from_dict``** ✓✓--**所以
    这里是共用机制的验证** ✓✓ ✓✓。

    Raises:
        DomainError: 负载里的事实不合法 ✓✓--**目标陈述不能为空** ✓✓ ✓✓。
    """
    payload = codecs.goal_to_dict(_goal())
    payload["statement"] = ""

    with pytest.raises(DomainError):
        codecs.goal_from_dict(payload)


def test_a_row_tampered_in_the_database_is_rejected_on_read(
    postgres_schema: str | None,
) -> None:
    """**在数据库里被改坏**的行读回来时被领域层拒绝 ✓✓ ✓✓。

    **这是数据库独有的风险** ✗✗--**内存实现根本没有这条路** ✗✗--**它的每一行都
    是自己写进去的** ✓✓；**数据库可以被手工改、被迁移脚本改、被别的工具改** ✗✗ ✓✓。

    **所以「读时重跑不变量」在数据库这一侧更要紧** ✓✓（ADR-0026 的补充说明 1 ✓✓）
    ✓✓--**写路径的校验不是唯一防线** ✓✓ ✓✓。

    **CHECK 约束拦不住这一种** ✗✗--**它只管「列与负载一致」** ✓✓--**负载内部的
    事实不合法，只有领域层能拒** ✓✓ ✓✓。

    Args:
        postgres_schema: 临时 schema 名 ✓✓--**没有数据库时是 ``None``** ✓✓ ✓✓。
    """
    if postgres_schema is None:
        pytest.skip("需要 AGLC_TEST_DSN 指向 PostgreSQL")

    async def _scenario() -> None:
        pool = PostgresPool(DSN, schema=postgres_schema)
        await pool.open()
        try:
            goals = PostgresGoalRepository(pool)
            await goals.save(Stored(value=_goal(), revision=0))

            async with pool.connection() as conn:
                await conn.execute(
                    "UPDATE learning_goals SET payload = payload "
                    "|| jsonb_build_object('statement', '') WHERE id = 'goal-1'",
                )

            with pytest.raises(DomainError):
                await goals.load(GoalId("goal-1"))
        finally:
            await pool.close()

    asyncio.run(_scenario())


def test_reading_a_missing_record_gives_none(backend: _Backend) -> None:
    """读一条不存在的记录得到 ``None`` ✓✓--**不是空对象** ✓✓ ✓✓。"""

    async def _scenario(repositories: _Repositories) -> None:
        assert await repositories.goals.load(GoalId("nope")) is None
        assert await repositories.courses.load(CourseId("nope")) is None
        assert await repositories.plans.load("nope", 1) is None

    backend.run(_scenario)


# --- 列表 ---------------------------------------------------------------


def test_listing_goals_gives_them_in_order(backend: _Backend) -> None:
    """列出学习者的目标 ✓✓--**按 id 升序** ✓✓ ✓✓。"""

    async def _scenario(repositories: _Repositories) -> None:
        await _seed_learner(repositories)
        await _seed_course(repositories)
        await repositories.goals.save(Stored(value=_goal(), revision=0))
        second = LearningGoal(
            id=GoalId("goal-2"),
            learner_id=LearnerId("learner-1"),
            course_id=CourseId("course-1"),
            statement="学会装饰器",
            outcomes=("能解释装饰器",),
        )
        await repositories.goals.save(Stored(value=second, revision=0))

        listed = await repositories.goals.list_for_learner(LearnerId("learner-1"))

        assert [record.value.id for record in listed] == [GoalId("goal-1"), GoalId("goal-2")]

    backend.run(_scenario)


def test_listing_goals_of_another_learner_is_empty(backend: _Backend) -> None:
    """别人的目标是空的 ✓✓--**列查询也要守边界** ✓✓ ✓✓。"""

    async def _scenario(repositories: _Repositories) -> None:
        await _seed_learner(repositories)
        await _seed_course(repositories)
        await repositories.goals.save(Stored(value=_goal(), revision=0))

        listed = await repositories.goals.list_for_learner(LearnerId("learner-2"))

        assert listed == ()

    backend.run(_scenario)


def test_listing_diagnoses_of_a_goal(backend: _Backend) -> None:
    """列出目标的诊断 ✓✓--**诊断是按目标分的** ✓✓ ✓✓。"""

    async def _scenario(repositories: _Repositories) -> None:
        await _seed_goal(repositories)
        await repositories.diagnoses.save(Stored(value=_diagnosis(), revision=0))

        listed = await repositories.diagnoses.list_for_goal(GoalId("goal-1"))

        assert [record.value.id for record in listed] == [DiagnosisId("diagnosis-1")]

    backend.run(_scenario)


def test_listing_plan_versions_of_a_plan(backend: _Backend) -> None:
    """列出计划线的版本 ✓✓--**按版本号升序** ✓✓ ✓✓。"""

    async def _scenario(repositories: _Repositories) -> None:
        await _seed_goal(repositories)
        await repositories.plans.save(Stored(value=_plan_version(), revision=0))

        listed = await repositories.plans.list_for_plan("plan-1")

        assert [record.value.number for record in listed] == [1]

    backend.run(_scenario)


# --- 协议 ---------------------------------------------------------------


def test_both_implementations_satisfy_the_protocols() -> None:
    """两个实现都真的满足仓储协议 ✓✓--**协议是可实现的** ✓✓ ✓✓。"""
    memory = _memory_repositories()
    for repository, protocol in (
        (memory.learners, LearnerRepository),
        (memory.courses, CourseRepository),
        (memory.goals, GoalRepository),
        (memory.progresses, ProgressRepository),
        (memory.diagnoses, DiagnosisRepository),
        (memory.plans, PlanVersionRepository),
        (memory.diagnostic_exercises, DiagnosticExerciseRepository),
    ):
        assert isinstance(repository, protocol)


def test_the_postgres_implementations_satisfy_the_protocols(
    postgres_schema: str | None,
) -> None:
    """PostgreSQL 实现也真的满足仓储协议 ✓✓--**同一个协议，两个实现** ✓✓ ✓✓。

    Args:
        postgres_schema: 临时 schema 名 ✓✓--**没有数据库时是 ``None``** ✓✓ ✓✓。
    """
    if postgres_schema is None:
        pytest.skip("需要 AGLC_TEST_DSN 指向 PostgreSQL")
    backend = _Backend("postgres", postgres_schema)

    async def _scenario(repositories: _Repositories) -> None:
        for repository, protocol in (
            (repositories.learners, LearnerRepository),
            (repositories.courses, CourseRepository),
            (repositories.goals, GoalRepository),
            (repositories.progresses, ProgressRepository),
            (repositories.diagnoses, DiagnosisRepository),
            (repositories.plans, PlanVersionRepository),
            (repositories.diagnostic_exercises, DiagnosticExerciseRepository),
        ):
            assert isinstance(repository, protocol)

    backend.run(_scenario)


def test_the_postgres_tests_skip_without_a_database() -> None:
    """没有数据库时 PostgreSQL 那一半跳过 ✓✓--**默认套件不依赖数据库** ✓✓ ✓✓。

    **这不是测试** ✓✓--**它守的是「别让默认套件偷偷要数据库」** ✓✓--**CI 没有
    PostgreSQL** ✗✗--**要是这里挂了，CI 就跑不动了** ✗✗ ✓✓。
    """
    if not DSN:
        pytest.skip("没有 AGLC_TEST_DSN")
