"""PostgreSQL 适配器——**存储层的第二个实现**（Day 68 · ADR-0071）。

**它不是「另一套存储」** ✓✓--**是同一套仓储协议的另一种实现** ✓✓（ADR-0026 ✓✓）：
**同一份领域对象、同一份不变量、同一条乐观锁规则** ✓✓--**只有「事实放在哪儿」变了**
✗✗ ✓✓。

**三条规矩** ✓✓：

1. **负载是形状，列是索引** ✓✓--**列里的值一律从负载投影出来** ✗✗--**不是各写一遍**
   ✗✗（**两处各写一遍就会漂移** ✗✗）✓✓。**数据库的 CHECK 约束会当场抓住漂移**
   ✓✓--**列与负载不一致的行根本写不进去** ✓✓ ✓✓。
2. **乐观锁规则只有一处** ✓✓--``ensure_writable`` ✓✓（ADR-0026 §6 ✓✓）：**内存实现
   与这里共用它** ✓✓--**同一次并发，两个实现给出同样的答案** ✓✓ ✓✓。
3. **排序必须与内存实现一致** ✓✓--**Python 按码位排，PostgreSQL 按排序规则排** ✗✗--
   **数据库的排序规则随 locale 变** ✗✗--**所以显式 ``COLLATE "C"``** ✓✓（**字节序 =
   码位序** ✓✓）✓✓ ✓✓。

**为什么用 psycopg** ✓✓--**它已经是主依赖** ✓✓--**向量存储（``PgVectorStore`` ✓✓）
就在用它** ✓✓--**再引一个驱动就是第三套方言** ✗✗ ✓✓。
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, ClassVar, Literal, cast

from agent_learning_coach.core.learning.assessment_record import AssessmentRecord
from agent_learning_coach.core.learning.diagnosis import Diagnosis, DiagnosticExercise
from agent_learning_coach.core.learning.documents import CourseDocument
from agent_learning_coach.core.learning.domain import (
    Course,
    CourseId,
    DiagnosisId,
    GoalId,
    KnowledgePoint,
    KnowledgePointId,
    KnowledgeRelation,
    KnowledgeStructure,
    Learner,
    LearnerId,
    RelationKind,
)
from agent_learning_coach.core.learning.evidence import AssessmentEvidence
from agent_learning_coach.core.learning.exercise import Exercise
from agent_learning_coach.core.learning.goal import LearningGoal
from agent_learning_coach.core.learning.progress import LearningProgress
from agent_learning_coach.core.learning.review import ReviewHistory
from agent_learning_coach.core.learning.rubric import Rubric
from agent_learning_coach.core.learning.session import LearningSession
from agent_learning_coach.core.learning.submission import Submission
from agent_learning_coach.core.learning.versions import PlanVersion
from agent_learning_coach.core.storage import codecs
from agent_learning_coach.core.storage.errors import ConflictError
from agent_learning_coach.core.storage.protocols import Stored, ensure_writable
from agent_learning_coach.core.tasks.types import Task, TaskId

if TYPE_CHECKING:
    from psycopg import AsyncConnection

__all__ = [
    "PostgresCourseDocumentRepository",
    "PostgresCourseRepository",
    "PostgresDiagnosisRepository",
    "PostgresDiagnosticExerciseRepository",
    "PostgresEvidenceRepository",
    "PostgresExerciseRepository",
    "PostgresGoalRepository",
    "PostgresLearnerRepository",
    "PostgresLearningSessionRepository",
    "PostgresPlanVersionRepository",
    "PostgresPool",
    "PostgresProgressRepository",
    "PostgresRepository",
    "PostgresReviewRepository",
    "PostgresRubricRepository",
    "PostgresSubmissionRepository",
    "PostgresTaskRepository",
]


_Kind = Literal["text", "jsonb", "int", "float", "text[]"]
"""一列的存储类型 ✓✓--**决定怎么绑定参数** ✓✓。"""


@dataclass(frozen=True)
class _Column:
    """一列怎么从负载里投影出来 ✓✓。

    **路径用点号分隔** ✓✓--``"evaluation.learner_id"`` 说的是**负载里嵌套的那个值**
    ✓✓（**评估记录的负载把学习者放在 evaluation 下面** ✓✓）✓✓。
    """

    name: str
    """列名 ✓✓。"""

    path: str
    """负载里的路径 ✓✓--**点号分隔** ✓✓。"""

    kind: _Kind = "text"
    """存储类型 ✓✓。"""


def _conflict(message: str) -> ConflictError:
    """造一个冲突错误 ✓✓--**和内存实现给的是同一种错误** ✓✓ ✓✓。

    Args:
        message: 说明 ✓✓。

    Returns:
        冲突错误 ✓✓。
    """
    return ConflictError(message)


def _jsonb(value: Any) -> Any:
    """把一个值包成 JSONB 参数 ✓✓。

    **为什么在这里才 import psycopg** ✓✓--**顶层 import 会让没装驱动的环境直接起不来**
    ✓✓--**而驱动只该在存储层出现** ✓✓（ADR-0026 的同一条理由 ✓✓）✓✓。

    Args:
        value: 要存进 JSONB 的值。

    Returns:
        psycopg 的 JSONB 包装 ✓✓。
    """
    from psycopg.types.json import Jsonb

    return Jsonb(value)


def _extract(payload: dict[str, Any], column: _Column) -> Any:
    """从负载里取出一列的值 ✓✓。

    Args:
        payload: 负载字典。
        column: 这一列的投影说明。

    Returns:
        列的值 ✓✓。

    Raises:
        KeyError: 负载里没有这条路径 ✗✗--**那是形状变了** ✗✗ ✓✓。
    """
    current: Any = payload
    for part in column.path.split("."):
        current = current[part]
    return current


def _bind(column: _Column, value: Any) -> Any:
    """把列的值绑成参数 ✓✓。

    Args:
        column: 这一列的投影说明。
        value: 列的值。

    Returns:
        能直接绑给 psycopg 的参数 ✓✓。
    """
    if value is None:
        return None
    if column.kind == "jsonb":
        return _jsonb(value)
    if column.kind == "int":
        return int(value)
    if column.kind == "float":
        return float(value)
    if column.kind == "text[]":
        return [str(item) for item in value]
    return str(value)


class PostgresPool:
    """PostgreSQL 连接池 ✓✓--**仓储们从这里借连接** ✓✓。

    **为什么要有池** ✓✓--**每个操作开一条连接会把连接数打到数据库的承受上限**
    ✗✗--**而学习闭环一次请求要读好几个仓储** ✗✗ ✓✓。

    **它只管连接** ✓✓--**事务由仓储自己开** ✓✓（**一次写入是一个事务** ✓✓--
    **乐观锁的读与写必须在同一个事务里** ✗✗ ✓✓）✓✓。
    """

    def __init__(
        self,
        dsn: str,
        *,
        min_size: int = 1,
        max_size: int = 10,
        schema: str | None = None,
    ) -> None:
        """建一个连接池 ✓✓。

        **连接池在这里就建好** ✗✗--**不立刻连** ✗✗--**``open()`` 才连** ✓✓--
        **免得建池就占着连接** ✗✗ ✓✓。

        **schema 是每条连接都要设的** ✓✓--**连接池会复用连接** ✗✗--**只在第一条连接
        上设 search_path 是不够的** ✗✗ ✓✓。

        Args:
            dsn: 连接串 ✓✓。
            min_size: 常驻连接数 ✓✓。
            max_size: 连接数上限 ✓✓。
            schema: 表所在的 schema ✓✓--**不给就用连接的默认 search_path** ✓✓ ✓✓。
        """
        from psycopg_pool import AsyncConnectionPool

        self._schema = schema
        self._pool = AsyncConnectionPool(
            dsn,
            min_size=min_size,
            max_size=max_size,
            open=False,
            configure=self._configure,
        )

    async def _configure(self, conn: AsyncConnection) -> None:
        """给每条新连接设 search_path ✓✓。

        **设完要提交** ✓✓--**连接池不要一个还开着事务的连接** ✗✗--**它会把这条
        连接丢掉** ✗✗（**日志里会刷「left in status INTRANS」** ✗✗）✓✓。

        Args:
            conn: 新建的连接 ✓✓。
        """
        if self._schema is None:
            return
        await conn.execute(f'SET search_path TO "{self._schema}"')
        await conn.commit()

    async def open(self) -> None:
        """把池打开 ✓✓--**连上数据库** ✓✓。

        **等连接真的可用** ✓✓--**不等的话，第一次请求可能撞上还没连好的池** ✗✗ ✓✓。
        """
        await self._pool.open(wait=True)

    async def close(self) -> None:
        """把池关掉 ✓✓--**进程退出前调用** ✓✓ ✓✓。"""
        await self._pool.close()

    def connection(self) -> Any:
        """借一条连接 ✓✓。

        Returns:
            异步上下文管理器 ✓✓--**退出时连接归还池子** ✓✓ ✓✓。
        """
        return self._pool.connection()


class PostgresRepository[T]:
    """负载型仓储的公共骨架 ✓✓--**十三个仓储共用同一套读写** ✓✓。

    **「负载型」是什么意思** ✓✓--**事实存在 ``payload`` 列里** ✓✓--**别的列是从负载
    投影出来的索引与外键** ✓✓（**课程与学习者是例外** ✓✓--**它们本来就是列式的**
    ✓✓）✓✓。

    **子类要回答四个问题** ✓✓：**表名** ✓✓、**主键怎么取** ✓✓、**哪些列从负载里
    投影** ✓✓、**负载怎么编解码** ✓✓ ✓✓。
    """

    table: ClassVar[str]
    """表名 ✓✓。"""

    keys: ClassVar[tuple[_Column, ...]]
    """主键列 ✓✓--**它们从负载里取** ✓✓ ✓✓。"""

    columns: ClassVar[tuple[_Column, ...]]
    """除主键外的列 ✓✓--**也从负载里取** ✓✓ ✓✓。"""

    def _encode(self, value: T) -> dict[str, Any]:
        """领域对象 → 负载 ✓✓。

        Args:
            value: 领域对象。

        Returns:
            负载字典 ✓✓。

        Raises:
            NotImplementedError: 子类没有实现 ✓✓。
        """
        raise NotImplementedError

    def _decode(self, payload: dict[str, Any]) -> T:
        """负载 → 领域对象 ✓✓--**读时重跑领域层的不变量** ✓✓。

        Args:
            payload: 负载字典。

        Returns:
            领域对象 ✓✓。

        Raises:
            NotImplementedError: 子类没有实现 ✓✓。
        """
        raise NotImplementedError

    def __init__(self, pool: PostgresPool) -> None:
        """建一个仓储 ✓✓。

        Args:
            pool: 连接池 ✓✓。
        """
        self._pool = pool
        self._where = " AND ".join(f"{column.name} = %s" for column in self.keys)
        self._key_names = [column.name for column in self.keys]
        self._column_names = [column.name for column in self.columns]
        self._all_names = [*self._key_names, *self._column_names]

    # --- 值的取与绑 -------------------------------------------------------

    def _key_params(self, payload: dict[str, Any]) -> list[Any]:
        """主键的值 ✓✓。

        Args:
            payload: 负载字典。

        Returns:
            绑定参数 ✓✓。
        """
        return [_bind(column, _extract(payload, column)) for column in self.keys]

    def _row_params(self, payload: dict[str, Any]) -> list[Any]:
        """整行的值 ✓✓--**主键在前，其余列在后** ✓✓。

        Args:
            payload: 负载字典。

        Returns:
            绑定参数 ✓✓。
        """
        return [
            *(_bind(column, _extract(payload, column)) for column in self.keys),
            *(_bind(column, _extract(payload, column)) for column in self.columns),
        ]

    # --- 读 ---------------------------------------------------------------

    async def _read_revision(
        self,
        conn: AsyncConnection,
        key_params: Sequence[Any],
    ) -> int | None:
        """读当前版本号 ✓✓--**并把这一行锁住** ✓✓。

        **锁是必需的** ✗✗--**没有锁，两个并发写会都读到同一个版本号** ✗✗--**然后都
        认为自己能写** ✗✗ ✓✓。

        Args:
            conn: 连接。
            key_params: 主键的值。

        Returns:
            当前版本号 ✓✓--**行不存在时是 ``None``** ✓✓。
        """
        row = await (
            await conn.execute(
                f"SELECT revision FROM {self.table} WHERE {self._where} FOR UPDATE",
                tuple(key_params),
            )
        ).fetchone()
        if row is None:
            return None
        return int(row[0])

    async def _load_by(self, key_params: Sequence[Any]) -> Stored[T] | None:
        """按主键读一条记录 ✓✓。

        Args:
            key_params: 主键的值。

        Returns:
            记录 ✓✓--**不存在时是 ``None``** ✓✓。
        """
        async with self._pool.connection() as conn:
            row = await (
                await conn.execute(
                    f"SELECT payload, revision FROM {self.table} WHERE {self._where}",
                    tuple(key_params),
                )
            ).fetchone()
        if row is None:
            return None
        return Stored(value=self._decode(row[0]), revision=int(row[1]))

    async def _list_rows(
        self,
        where: str,
        params: Sequence[Any],
        order: str,
    ) -> tuple[Stored[T], ...]:
        """按条件列一组记录 ✓✓。

        Args:
            where: 条件 ✓✓。
            params: 条件里的值 ✓✓。
            order: 排序 ✓✓。

        Returns:
            记录元组 ✓✓。
        """
        async with self._pool.connection() as conn:
            rows = await (
                await conn.execute(
                    f"SELECT payload, revision FROM {self.table} WHERE {where} ORDER BY {order}",
                    tuple(params),
                )
            ).fetchall()
        return tuple(Stored(value=self._decode(row[0]), revision=int(row[1])) for row in rows)

    # --- 写 ---------------------------------------------------------------

    async def save(self, record: Stored[T]) -> Stored[T]:
        """写入一条记录 ✓✓--**新建或整体替换** ✓✓。

        **乐观锁在这里生效** ✓✓--**读的版本与写的版本必须一致** ✓✓ ✓✓。

        Args:
            record: 待写入的记录 ✓✓--**``revision`` 为 0 表示新建** ✓✓。

        Returns:
            写入后的记录 ✓✓。

        Raises:
            ConflictError: 版本冲突 ✓✓--**别人先写了** ✓✓ ✓✓。
        """
        payload = self._encode(record.value)
        key_params = self._key_params(payload)
        row_params = self._row_params(payload)
        async with self._pool.connection() as conn, conn.transaction():
            current = await self._read_revision(conn, key_params)
            ensure_writable(record.revision, current)
            if current is None:
                from psycopg.errors import UniqueViolation

                try:
                    await conn.execute(
                        f"INSERT INTO {self.table} "
                        f"({', '.join(self._all_names)}, payload, revision) "
                        f"VALUES ({', '.join(['%s'] * len(self._all_names))}, %s, 1)",
                        (*row_params, _jsonb(payload)),
                    )
                except UniqueViolation as exc:
                    raise _conflict(
                        f"记录 {self.table} 的主键已存在——别人先写了",
                    ) from exc
                revision = 1
            else:
                assignments = ", ".join(
                    [f"{name} = %s" for name in self._column_names]
                    + ["payload = %s", "revision = revision + 1"]
                )
                await conn.execute(
                    f"UPDATE {self.table} SET {assignments} WHERE {self._where}",
                    (
                        *(_bind(column, _extract(payload, column)) for column in self.columns),
                        _jsonb(payload),
                        *key_params,
                    ),
                )
                revision = current + 1
        return Stored(value=self._decode(payload), revision=revision)


class PostgresGoalRepository(PostgresRepository[LearningGoal]):
    """学习目标的 PostgreSQL 仓储 ✓✓ ✓✓。"""

    table: ClassVar[str] = "learning_goals"
    keys: ClassVar[tuple[_Column, ...]] = (_Column("id", "id"),)
    columns: ClassVar[tuple[_Column, ...]] = (
        _Column("learner_id", "learner_id"),
        _Column("course_id", "course_id"),
    )

    def _encode(self, value: LearningGoal) -> dict[str, Any]:
        """领域对象 → 负载 ✓✓。"""
        return codecs.goal_to_dict(value)

    def _decode(self, payload: dict[str, Any]) -> LearningGoal:
        """负载 → 领域对象 ✓✓。"""
        return codecs.goal_from_dict(payload)

    async def load(self, goal_id: GoalId) -> Stored[LearningGoal] | None:
        """按 id 读取目标 ✓✓。

        Args:
            goal_id: 目标标识。

        Returns:
            记录 ✓✓--**不存在时是 ``None``** ✓✓。
        """
        return await self._load_by([str(goal_id)])

    async def list_for_learner(self, learner_id: LearnerId) -> tuple[Stored[LearningGoal], ...]:
        """列出某个学习者的全部目标 ✓✓。

        Args:
            learner_id: 学习者标识。

        Returns:
            记录元组 ✓✓--**按 id 升序** ✓✓。
        """
        return await self._list_rows("learner_id = %s", [str(learner_id)], 'id COLLATE "C"')


class PostgresProgressRepository(PostgresRepository[LearningProgress]):
    """学习进度的 PostgreSQL 仓储 ✓✓ ✓✓。"""

    table: ClassVar[str] = "learning_progress"
    keys: ClassVar[tuple[_Column, ...]] = (
        _Column("learner_id", "learner_id"),
        _Column("course_id", "course_id"),
    )
    columns: ClassVar[tuple[_Column, ...]] = ()

    def _encode(self, value: LearningProgress) -> dict[str, Any]:
        """领域对象 → 负载 ✓✓。"""
        return codecs.progress_to_dict(value)

    def _decode(self, payload: dict[str, Any]) -> LearningProgress:
        """负载 → 领域对象 ✓✓。"""
        return codecs.progress_from_dict(payload)

    async def load(
        self,
        learner_id: LearnerId,
        course_id: CourseId,
    ) -> Stored[LearningProgress] | None:
        """读取某学习者在某门课上的进度 ✓✓。

        Args:
            learner_id: 学习者标识。
            course_id: 课程标识。

        Returns:
            记录 ✓✓--**不存在时是 ``None``** ✓✓。
        """
        return await self._load_by([str(learner_id), str(course_id)])


class PostgresReviewRepository(PostgresRepository[ReviewHistory]):
    """复习历史的 PostgreSQL 仓储 ✓✓ ✓✓。

    **它和进度一个形状** ✓✓--**身份是（学习者, 课程）这一对** ✓✓（ADR-0018 ✓✓）✓✓。

    **历史整块存一个 JSONB 文档** ✓✓--**领域层是整块替换** ✓✓--**存储更细就要
    引入 diff 机制** ✗✗ ✓✓（**同进度** ✓✓）✓✓。
    """

    table: ClassVar[str] = "review_histories"
    keys: ClassVar[tuple[_Column, ...]] = (
        _Column("learner_id", "learner_id"),
        _Column("course_id", "course_id"),
    )
    columns: ClassVar[tuple[_Column, ...]] = ()

    def _encode(self, value: ReviewHistory) -> dict[str, Any]:
        """领域对象 → 负载 ✓✓。"""
        return codecs.review_history_to_dict(value)

    def _decode(self, payload: dict[str, Any]) -> ReviewHistory:
        """负载 → 领域对象 ✓✓。"""
        return codecs.review_history_from_dict(payload)

    async def load(
        self,
        learner_id: LearnerId,
        course_id: CourseId,
    ) -> Stored[ReviewHistory] | None:
        """读取某学习者在某门课上的复习历史 ✓✓。

        Args:
            learner_id: 学习者标识。
            course_id: 课程标识。

        Returns:
            记录 ✓✓--**不存在时是 ``None``** ✓✓。
        """
        return await self._load_by([str(learner_id), str(course_id)])


class PostgresDiagnosisRepository(PostgresRepository[Diagnosis]):
    """诊断的 PostgreSQL 仓储 ✓✓ ✓✓。"""

    table: ClassVar[str] = "diagnoses"
    keys: ClassVar[tuple[_Column, ...]] = (_Column("id", "id"),)
    columns: ClassVar[tuple[_Column, ...]] = (
        _Column("learner_id", "learner_id"),
        _Column("goal_id", "goal_id"),
    )

    def _encode(self, value: Diagnosis) -> dict[str, Any]:
        """领域对象 → 负载 ✓✓。"""
        return codecs.diagnosis_to_dict(value)

    def _decode(self, payload: dict[str, Any]) -> Diagnosis:
        """负载 → 领域对象 ✓✓。"""
        return codecs.diagnosis_from_dict(payload)

    async def load(self, diagnosis_id: DiagnosisId) -> Stored[Diagnosis] | None:
        """按 id 读取诊断 ✓✓。

        Args:
            diagnosis_id: 诊断标识。

        Returns:
            记录 ✓✓--**不存在时是 ``None``** ✓✓。
        """
        return await self._load_by([str(diagnosis_id)])

    async def list_for_goal(self, goal_id: GoalId) -> tuple[Stored[Diagnosis], ...]:
        """列出某个目标的全部诊断 ✓✓。

        Args:
            goal_id: 目标标识。

        Returns:
            记录元组 ✓✓--**按 id 升序** ✓✓。
        """
        return await self._list_rows("goal_id = %s", [str(goal_id)], 'id COLLATE "C"')


class PostgresPlanVersionRepository(PostgresRepository[PlanVersion]):
    """计划版本的 PostgreSQL 仓储 ✓✓ ✓✓。"""

    table: ClassVar[str] = "plan_versions"
    keys: ClassVar[tuple[_Column, ...]] = (
        _Column("plan_id", "plan_id"),
        _Column("number", "number", "int"),
    )
    columns: ClassVar[tuple[_Column, ...]] = (_Column("goal_id", "plan.goal_id"),)

    def _encode(self, value: PlanVersion) -> dict[str, Any]:
        """领域对象 → 负载 ✓✓。"""
        return codecs.plan_version_to_dict(value)

    def _decode(self, payload: dict[str, Any]) -> PlanVersion:
        """负载 → 领域对象 ✓✓。"""
        return codecs.plan_version_from_dict(payload)

    async def load(self, plan_id: str, number: int) -> Stored[PlanVersion] | None:
        """按计划线与版本号读取 ✓✓。

        Args:
            plan_id: 计划线标识。
            number: 版本号。

        Returns:
            记录 ✓✓--**不存在时是 ``None``** ✓✓。
        """
        return await self._load_by([plan_id, number])

    async def list_for_plan(self, plan_id: str) -> tuple[Stored[PlanVersion], ...]:
        """列出某条计划线的全部版本 ✓✓。

        Args:
            plan_id: 计划线标识。

        Returns:
            记录元组 ✓✓--**按版本号升序** ✓✓。
        """
        return await self._list_rows("plan_id = %s", [plan_id], "number")

    async def list_for_goal(self, goal_id: GoalId) -> tuple[Stored[PlanVersion], ...]:
        """列出某个目标的全部计划版本 ✓✓。

        Args:
            goal_id: 目标标识。

        Returns:
            记录元组 ✓✓--**按（计划线, 版本号）升序** ✓✓。
        """
        return await self._list_rows(
            "goal_id = %s",
            [str(goal_id)],
            'plan_id COLLATE "C", number',
        )


class PostgresDiagnosticExerciseRepository(PostgresRepository[DiagnosticExercise]):
    """诊断题的 PostgreSQL 仓储 ✓✓ ✓✓。"""

    table: ClassVar[str] = "diagnostic_exercises"
    keys: ClassVar[tuple[_Column, ...]] = (_Column("id", "id"),)
    columns: ClassVar[tuple[_Column, ...]] = (_Column("point_id", "point_id"),)

    def _encode(self, value: DiagnosticExercise) -> dict[str, Any]:
        """领域对象 → 负载 ✓✓。"""
        return codecs.diagnostic_exercise_to_dict(value)

    def _decode(self, payload: dict[str, Any]) -> DiagnosticExercise:
        """负载 → 领域对象 ✓✓。"""
        return codecs.diagnostic_exercise_from_dict(payload)

    async def load(self, exercise_id: str) -> Stored[DiagnosticExercise] | None:
        """按 id 读取题目 ✓✓。

        Args:
            exercise_id: 题目标识。

        Returns:
            记录 ✓✓--**不存在时是 ``None``** ✓✓。
        """
        return await self._load_by([exercise_id])

    async def list_for_point(
        self,
        point_id: KnowledgePointId,
    ) -> tuple[Stored[DiagnosticExercise], ...]:
        """列出某个知识点的全部题目 ✓✓。

        Args:
            point_id: 知识点标识。

        Returns:
            记录元组 ✓✓--**按 id 升序** ✓✓。
        """
        return await self._list_rows("point_id = %s", [str(point_id)], 'id COLLATE "C"')


class PostgresCourseDocumentRepository(PostgresRepository[CourseDocument]):
    """课程文档的 PostgreSQL 仓储 ✓✓ ✓✓。"""

    table: ClassVar[str] = "course_documents"
    keys: ClassVar[tuple[_Column, ...]] = (_Column("id", "id"),)
    columns: ClassVar[tuple[_Column, ...]] = (
        _Column("course_id", "course_id"),
        _Column("title", "title"),
        _Column("kind", "document_kind"),
        _Column("source", "source"),
        _Column("content", "content"),
        _Column("point_ids", "point_ids", "jsonb"),
    )

    def _encode(self, value: CourseDocument) -> dict[str, Any]:
        """领域对象 → 负载 ✓✓。"""
        return codecs.course_document_to_dict(value)

    def _decode(self, payload: dict[str, Any]) -> CourseDocument:
        """负载 → 领域对象 ✓✓。"""
        return codecs.course_document_from_dict(payload)

    async def load(self, document_id: str) -> Stored[CourseDocument] | None:
        """按 id 读取文档 ✓✓。

        Args:
            document_id: 文档标识。

        Returns:
            记录 ✓✓--**不存在时是 ``None``** ✓✓。
        """
        return await self._load_by([document_id])

    async def list_for_course(self, course_id: CourseId) -> tuple[Stored[CourseDocument], ...]:
        """列出某门课的全部文档 ✓✓。

        Args:
            course_id: 课程标识。

        Returns:
            记录元组 ✓✓--**按 id 升序** ✓✓。
        """
        return await self._list_rows("course_id = %s", [str(course_id)], 'id COLLATE "C"')


class PostgresLearningSessionRepository(PostgresRepository[LearningSession]):
    """学习会话的 PostgreSQL 仓储 ✓✓ ✓✓。"""

    table: ClassVar[str] = "learning_sessions"
    keys: ClassVar[tuple[_Column, ...]] = (_Column("id", "session_id"),)
    columns: ClassVar[tuple[_Column, ...]] = (
        _Column("learner_id", "learner_id"),
        _Column("course_id", "course_id"),
        _Column("focus_point_id", "focus_point_id"),
        _Column("mode", "mode"),
        _Column("messages", "messages", "jsonb"),
        _Column("created_at", "created_at", "float"),
        _Column("updated_at", "updated_at", "float"),
    )

    def _encode(self, value: LearningSession) -> dict[str, Any]:
        """领域对象 → 负载 ✓✓。"""
        return codecs.learning_session_to_dict(value)

    def _decode(self, payload: dict[str, Any]) -> LearningSession:
        """负载 → 领域对象 ✓✓。"""
        return codecs.learning_session_from_dict(payload)

    async def load(self, session_id: str) -> Stored[LearningSession] | None:
        """按 id 读取会话 ✓✓。

        Args:
            session_id: 会话标识。

        Returns:
            记录 ✓✓--**不存在时是 ``None``** ✓✓。
        """
        return await self._load_by([session_id])

    async def list_for_learner(
        self,
        learner_id: LearnerId,
    ) -> tuple[Stored[LearningSession], ...]:
        """列出某个学习者的全部会话 ✓✓。

        **按最近更新排序** ✓✓--**和内存实现一样** ✓✓--**更新时间相同的按 id 升序**
        ✓✓（**稳定排序** ✓✓）✓✓。

        Args:
            learner_id: 学习者标识。

        Returns:
            记录元组 ✓✓。
        """
        return await self._list_rows(
            "learner_id = %s",
            [str(learner_id)],
            'updated_at DESC, id COLLATE "C"',
        )


class PostgresExerciseRepository(PostgresRepository[Exercise]):
    """练习的 PostgreSQL 仓储 ✓✓ ✓✓。"""

    table: ClassVar[str] = "exercises"
    keys: ClassVar[tuple[_Column, ...]] = (_Column("id", "id"),)
    columns: ClassVar[tuple[_Column, ...]] = (
        _Column("course_id", "course_id"),
        _Column("type", "type"),
        _Column("prompt", "prompt"),
        _Column("difficulty", "difficulty"),
        _Column("knowledge", "knowledge", "jsonb"),
        _Column("choices", "choices", "jsonb"),
        _Column("correct_choices", "correct_choices", "jsonb"),
        _Column("expected_answer", "expected_answer"),
        _Column("language", "language"),
        _Column("starter_code", "starter_code"),
    )

    def _encode(self, value: Exercise) -> dict[str, Any]:
        """领域对象 → 负载 ✓✓。"""
        return codecs.exercise_to_dict(value)

    def _decode(self, payload: dict[str, Any]) -> Exercise:
        """负载 → 领域对象 ✓✓。"""
        return codecs.exercise_from_dict(payload)

    async def load(self, exercise_id: str) -> Stored[Exercise] | None:
        """按 id 读取练习 ✓✓。

        Args:
            exercise_id: 题目标识。

        Returns:
            记录 ✓✓--**不存在时是 ``None``** ✓✓。
        """
        return await self._load_by([exercise_id])

    async def list_for_point(self, point_id: KnowledgePointId) -> tuple[Stored[Exercise], ...]:
        """列出考某个知识点的全部练习 ✓✓。

        **按 JSONB 包含查** ✓✓--**练习的考点映射存在 JSONB 里** ✓✓--**数组包含用的是
        「元素包含」** ✓✓（**``[{"point_id": "p1"}]`` 被 ``[{"point_id": "p1", ...}]``
        包含** ✓✓）✓✓。

        Args:
            point_id: 知识点标识。

        Returns:
            记录元组 ✓✓--**按 id 升序** ✓✓。
        """
        return await self._list_rows(
            "knowledge @> %s::jsonb",
            [_jsonb([{"point_id": str(point_id)}])],
            'id COLLATE "C"',
        )

    async def list_for_course(self, course_id: CourseId) -> tuple[Stored[Exercise], ...]:
        """列出某门课的全部练习 ✓✓。

        Args:
            course_id: 课程标识。

        Returns:
            记录元组 ✓✓--**按 id 升序** ✓✓。
        """
        return await self._list_rows("course_id = %s", [str(course_id)], 'id COLLATE "C"')


class PostgresRubricRepository(PostgresRepository[Rubric]):
    """评分标准的 PostgreSQL 仓储 ✓✓ ✓✓。"""

    table: ClassVar[str] = "rubrics"
    keys: ClassVar[tuple[_Column, ...]] = (_Column("id", "id"),)
    columns: ClassVar[tuple[_Column, ...]] = (
        _Column("course_id", "course_id"),
        _Column("exercise_id", "exercise_id"),
        _Column("structure", "structure"),
        _Column("level", "level"),
        _Column("criteria", "criteria", "jsonb"),
    )

    def _encode(self, value: Rubric) -> dict[str, Any]:
        """领域对象 → 负载 ✓✓。"""
        return codecs.rubric_to_dict(value)

    def _decode(self, payload: dict[str, Any]) -> Rubric:
        """负载 → 领域对象 ✓✓。"""
        return codecs.rubric_from_dict(payload)

    async def load(self, rubric_id: str) -> Stored[Rubric] | None:
        """按 id 读取评分标准 ✓✓。

        Args:
            rubric_id: 评分标准标识。

        Returns:
            记录 ✓✓--**不存在时是 ``None``** ✓✓。
        """
        return await self._load_by([rubric_id])

    async def list_for_exercise(self, exercise_id: str) -> tuple[Stored[Rubric], ...]:
        """列出某道题的评分标准 ✓✓。

        Args:
            exercise_id: 题目标识。

        Returns:
            记录元组 ✓✓--**按 id 升序** ✓✓。
        """
        return await self._list_rows("exercise_id = %s", [exercise_id], 'id COLLATE "C"')


class PostgresSubmissionRepository(PostgresRepository[Submission]):
    """提交的 PostgreSQL 仓储 ✓✓ ✓✓。"""

    table: ClassVar[str] = "submissions"
    keys: ClassVar[tuple[_Column, ...]] = (_Column("id", "id"),)
    columns: ClassVar[tuple[_Column, ...]] = (
        _Column("learner_id", "learner_id"),
        _Column("exercise_id", "exercise_id"),
        _Column("attempt", "attempt", "int"),
        _Column("status", "status"),
        _Column("answer", "answer", "jsonb"),
        _Column("process", "process", "jsonb"),
        _Column("error_message", "error_message"),
        _Column("submitted_at", "submitted_at", "float"),
    )

    def _encode(self, value: Submission) -> dict[str, Any]:
        """领域对象 → 负载 ✓✓。"""
        return codecs.submission_to_dict(value)

    def _decode(self, payload: dict[str, Any]) -> Submission:
        """负载 → 领域对象 ✓✓。"""
        return codecs.submission_from_dict(payload)

    async def load(self, submission_id: str) -> Stored[Submission] | None:
        """按 id 读取提交 ✓✓。

        Args:
            submission_id: 提交标识。

        Returns:
            记录 ✓✓--**不存在时是 ``None``** ✓✓。
        """
        return await self._load_by([submission_id])

    async def list_for_learner(self, learner_id: LearnerId) -> tuple[Stored[Submission], ...]:
        """列出某个学习者的全部提交 ✓✓。

        Args:
            learner_id: 学习者标识。

        Returns:
            记录元组 ✓✓--**按 id 升序** ✓✓。
        """
        return await self._list_rows("learner_id = %s", [str(learner_id)], 'id COLLATE "C"')

    async def list_for_learner_exercise(
        self,
        learner_id: LearnerId,
        exercise_id: str,
    ) -> tuple[Stored[Submission], ...]:
        """列出某个学习者对某道题的全部尝试 ✓✓。

        Args:
            learner_id: 学习者标识。
            exercise_id: 题目标识。

        Returns:
            记录元组 ✓✓--**按 id 升序** ✓✓。
        """
        return await self._list_rows(
            "learner_id = %s AND exercise_id = %s",
            [str(learner_id), exercise_id],
            'id COLLATE "C"',
        )


class PostgresAssessmentRepository(PostgresRepository[AssessmentRecord]):
    """评估记录的 PostgreSQL 仓储 ✓✓ ✓✓。"""

    table: ClassVar[str] = "assessments"
    keys: ClassVar[tuple[_Column, ...]] = (_Column("id", "id"),)
    columns: ClassVar[tuple[_Column, ...]] = (
        _Column("learner_id", "evaluation.learner_id"),
        _Column("course_id", "evaluation.course_id"),
        _Column("submission_id", "evaluation.submission_id"),
        _Column("exercise_id", "evaluation.exercise_id"),
        _Column("rubric_id", "evaluation.rubric_id"),
        _Column("source", "source"),
        _Column("evaluator", "evaluation.evaluator"),
        _Column("total_score", "evaluation.total_score", "float"),
        _Column("at", "evaluation.at", "float"),
        _Column("criteria", "evaluation.criteria", "jsonb"),
    )

    def _encode(self, value: AssessmentRecord) -> dict[str, Any]:
        """领域对象 → 负载 ✓✓。"""
        return codecs.assessment_to_dict(value)

    def _decode(self, payload: dict[str, Any]) -> AssessmentRecord:
        """负载 → 领域对象 ✓✓。"""
        return codecs.assessment_from_dict(payload)

    async def load(self, assessment_id: str) -> Stored[AssessmentRecord] | None:
        """按 id 读取评估记录 ✓✓。

        Args:
            assessment_id: 评估记录标识。

        Returns:
            记录 ✓✓--**不存在时是 ``None``** ✓✓。
        """
        return await self._load_by([assessment_id])

    async def list_for_learner_course(
        self,
        learner_id: LearnerId,
        course_id: CourseId,
    ) -> tuple[Stored[AssessmentRecord], ...]:
        """列出某个学习者在某门课上的全部评估记录 ✓✓。

        Args:
            learner_id: 学习者标识。
            course_id: 课程标识。

        Returns:
            记录元组 ✓✓--**按 id 升序** ✓✓。
        """
        return await self._list_rows(
            "learner_id = %s AND course_id = %s",
            [str(learner_id), str(course_id)],
            'id COLLATE "C"',
        )


class PostgresEvidenceRepository(PostgresRepository[AssessmentEvidence]):
    """学习证据的 PostgreSQL 仓储 ✓✓ ✓✓。"""

    table: ClassVar[str] = "assessment_evidence"
    keys: ClassVar[tuple[_Column, ...]] = (_Column("id", "id"),)
    columns: ClassVar[tuple[_Column, ...]] = (
        _Column("learner_id", "learner_id"),
        _Column("course_id", "course_id"),
        _Column("point_id", "point_id"),
        _Column("source", "source"),
        _Column("score", "score", "float"),
        _Column("weight", "weight", "float"),
        _Column("at", "at", "float"),
        _Column("submission_id", "submission_id"),
        _Column("exercise_id", "exercise_id"),
        _Column("rubric_id", "rubric_id"),
        _Column("evaluator", "evaluator"),
    )

    def _encode(self, value: AssessmentEvidence) -> dict[str, Any]:
        """领域对象 → 负载 ✓✓。"""
        return codecs.evidence_to_dict(value)

    def _decode(self, payload: dict[str, Any]) -> AssessmentEvidence:
        """负载 → 领域对象 ✓✓。"""
        return codecs.evidence_from_dict(payload)

    async def load(self, evidence_id: str) -> Stored[AssessmentEvidence] | None:
        """按 id 读取证据 ✓✓。

        Args:
            evidence_id: 证据标识。

        Returns:
            记录 ✓✓--**不存在时是 ``None``** ✓✓。
        """
        return await self._load_by([evidence_id])

    async def list_for_learner_course(
        self,
        learner_id: LearnerId,
        course_id: CourseId,
    ) -> tuple[Stored[AssessmentEvidence], ...]:
        """列出某个学习者在某门课上的全部证据 ✓✓。

        Args:
            learner_id: 学习者标识。
            course_id: 课程标识。

        Returns:
            记录元组 ✓✓--**按 id 升序** ✓✓。
        """
        return await self._list_rows(
            "learner_id = %s AND course_id = %s",
            [str(learner_id), str(course_id)],
            'id COLLATE "C"',
        )

    async def list_for_point(
        self,
        learner_id: LearnerId,
        course_id: CourseId,
        point_id: KnowledgePointId,
    ) -> tuple[Stored[AssessmentEvidence], ...]:
        """列出某个学习者在某个知识点上的全部证据 ✓✓。

        Args:
            learner_id: 学习者标识。
            course_id: 课程标识。
            point_id: 知识点标识。

        Returns:
            记录元组 ✓✓--**按 id 升序** ✓✓。
        """
        return await self._list_rows(
            "learner_id = %s AND course_id = %s AND point_id = %s",
            [str(learner_id), str(course_id), str(point_id)],
            'id COLLATE "C"',
        )


class PostgresTaskRepository(PostgresRepository[Task]):
    """异步任务的 PostgreSQL 仓储 ✓✓ ✓✓。"""

    table: ClassVar[str] = "tasks"
    keys: ClassVar[tuple[_Column, ...]] = (_Column("id", "id"),)
    columns: ClassVar[tuple[_Column, ...]] = (
        _Column("task_kind", "task_kind"),
        _Column("subject", "subject"),
    )

    def _encode(self, value: Task) -> dict[str, Any]:
        """领域对象 → 负载 ✓✓。"""
        return codecs.task_to_dict(value)

    def _decode(self, payload: dict[str, Any]) -> Task:
        """负载 → 领域对象 ✓✓。"""
        return codecs.task_from_dict(payload)

    async def load(self, task_id: TaskId) -> Stored[Task] | None:
        """按 id 读取任务 ✓✓。

        Args:
            task_id: 任务标识。

        Returns:
            记录 ✓✓--**不存在时是 ``None``** ✓✓。
        """
        return await self._load_by([str(task_id)])


class PostgresLearnerRepository:
    """学习者的 PostgreSQL 仓储 ✓✓--**它是列式的** ✓✓。

    **为什么它不走负载** ✓✓--**学习者就是几列** ✓✓（**名字、背景、偏好、凭证哈希**
    ✓✓）--**塞进 JSONB 再投影出来只是绕一圈** ✗✗ ✓✓。

    **但校验一样不少** ✓✓--**读回来时照样过一遍领域层的构造校验** ✓✓
    （ADR-0026 §5 ✓✓）✓✓。
    """

    _table = "learners"
    """表名 ✓✓。"""

    def __init__(self, pool: PostgresPool) -> None:
        """建一个仓储 ✓✓。

        Args:
            pool: 连接池 ✓✓。
        """
        self._pool = pool

    async def load(self, learner_id: LearnerId) -> Stored[Learner] | None:
        """按 id 读取学习者 ✓✓。

        Args:
            learner_id: 学习者标识。

        Returns:
            记录 ✓✓--**不存在时是 ``None``** ✓✓。
        """
        async with self._pool.connection() as conn:
            row = await (
                await conn.execute(
                    "SELECT id, name, background, preferences, credential_hash, revision "
                    f"FROM {self._table} WHERE id = %s",
                    (str(learner_id),),
                )
            ).fetchone()
        if row is None:
            return None
        return Stored(value=_learner_from_row(row), revision=int(row[5]))

    async def save(self, record: Stored[Learner]) -> Stored[Learner]:
        """写入一个学习者 ✓✓--**新建或整体替换** ✓✓。

        Args:
            record: 待写入的记录 ✓✓。

        Returns:
            写入后的记录 ✓✓。

        Raises:
            ConflictError: 版本冲突 ✓✓ ✓✓。
        """
        learner = record.value
        key = [str(learner.id)]
        values = [
            str(learner.id),
            learner.name,
            list(learner.background),
            list(learner.preferences),
            learner.credential_hash,
        ]
        async with self._pool.connection() as conn, conn.transaction():
            current = await self._read_revision(conn, key)
            ensure_writable(record.revision, current)
            if current is None:
                await conn.execute(
                    f"INSERT INTO {self._table} "
                    "(id, name, background, preferences, credential_hash, revision) "
                    "VALUES (%s, %s, %s, %s, %s, 1)",
                    tuple(values),
                )
                revision = 1
            else:
                await conn.execute(
                    f"UPDATE {self._table} SET name = %s, background = %s, preferences = %s, "
                    "credential_hash = %s, revision = revision + 1 WHERE id = %s",
                    (values[1], values[2], values[3], values[4], key[0]),
                )
                revision = current + 1
        return Stored(value=learner, revision=revision)

    async def _read_revision(self, conn: AsyncConnection, key: Sequence[Any]) -> int | None:
        """读当前版本号并锁住这一行 ✓✓。

        Args:
            conn: 连接。
            key: 主键的值。

        Returns:
            当前版本号 ✓✓--**行不存在时是 ``None``** ✓✓。
        """
        row = await (
            await conn.execute(
                f"SELECT revision FROM {self._table} WHERE id = %s FOR UPDATE",
                tuple(key),
            )
        ).fetchone()
        if row is None:
            return None
        return int(row[0])


class PostgresCourseRepository:
    """课程的 PostgreSQL 仓储 ✓✓--**它跨三张表** ✓✓。

    **课程不是一份负载** ✓✓--**它的结构被规范化了** ✓✓（ADR-0026 §7 ✓✓）：
    **课程一行、知识点一行、关系一行** ✓✓--**好查、好建外键** ✓✓。

    **代价是顺序要自己存** ✓✓--**规范化把声明顺序弄丢了** ✓✓--**所以补了
    ``ordinal`` 列** ✓✓（迁移 0011 ✓✓）✓✓。
    """

    _table = "courses"
    """课程表 ✓✓。"""

    _points_table = "knowledge_points"
    """知识点表 ✓✓。"""

    _relations_table = "knowledge_relations"
    """关系表 ✓✓。"""

    def __init__(self, pool: PostgresPool) -> None:
        """建一个仓储 ✓✓。

        Args:
            pool: 连接池 ✓✓。
        """
        self._pool = pool

    async def load(self, course_id: CourseId) -> Stored[Course] | None:
        """按 id 读取课程 ✓✓--**连它的结构一起** ✓✓。

        Args:
            course_id: 课程标识。

        Returns:
            记录 ✓✓--**不存在时是 ``None``** ✓✓。
        """
        async with self._pool.connection() as conn:
            row = await (
                await conn.execute(
                    f"SELECT id, title, revision FROM {self._table} WHERE id = %s",
                    (str(course_id),),
                )
            ).fetchone()
            if row is None:
                return None
            points = await (
                await conn.execute(
                    f"SELECT id, title, summary FROM {self._points_table} "
                    'WHERE course_id = %s ORDER BY ordinal, id COLLATE "C"',
                    (str(course_id),),
                )
            ).fetchall()
            relations = await (
                await conn.execute(
                    f"SELECT kind, source, target FROM {self._relations_table} "
                    "WHERE course_id = %s ORDER BY ordinal, kind, source, target",
                    (str(course_id),),
                )
            ).fetchall()
        structure = KnowledgeStructure(
            points=tuple(
                KnowledgePoint(id=KnowledgePointId(item[0]), title=item[1], summary=item[2])
                for item in points
            ),
            relations=tuple(
                KnowledgeRelation(
                    kind=_relation_kind(item[0]),
                    source=KnowledgePointId(item[1]),
                    target=KnowledgePointId(item[2]),
                )
                for item in relations
            ),
        )
        course = Course(id=CourseId(row[0]), title=row[1], structure=structure)
        return Stored(value=course, revision=int(row[2]))

    async def save(self, record: Stored[Course]) -> Stored[Course]:
        """写入一门课 ✓✓--**连它的结构一起** ✓✓。

        **三张表在同一个事务里** ✓✓--**结构写到一半失败会留下半门课** ✗✗ ✓✓。

        Args:
            record: 待写入的记录 ✓✓。

        Returns:
            写入后的记录 ✓✓。

        Raises:
            ConflictError: 版本冲突 ✓✓ ✓✓。
        """
        course = record.value
        key = [str(course.id)]
        async with self._pool.connection() as conn, conn.transaction():
            current = await self._read_revision(conn, key)
            ensure_writable(record.revision, current)
            if current is None:
                from psycopg.errors import UniqueViolation

                try:
                    await conn.execute(
                        f"INSERT INTO {self._table} (id, title, revision) VALUES (%s, %s, 1)",
                        (str(course.id), course.title),
                    )
                except UniqueViolation as exc:
                    raise _conflict(
                        f"课程 {course.id} 已经存在——别人先写了",
                    ) from exc
                revision = 1
            else:
                await conn.execute(
                    f"UPDATE {self._table} SET title = %s, revision = revision + 1 WHERE id = %s",
                    (course.title, key[0]),
                )
                revision = current + 1
            await self._replace_structure(conn, course)
        return Stored(value=course, revision=revision)

    async def _replace_structure(self, conn: AsyncConnection, course: Course) -> None:
        """整块替换知识结构 ✓✓--**先删关系再删点，然后按顺序写回** ✓✓。

        **为什么先删关系** ✓✓--**关系外键指着知识点** ✗✗--**先删点会被外键挡住**
        ✗✗ ✓✓。

        Args:
            conn: 连接。
            course: 课程 ✓✓。
        """
        await conn.execute(
            f"DELETE FROM {self._relations_table} WHERE course_id = %s",
            (str(course.id),),
        )
        await conn.execute(
            f"DELETE FROM {self._points_table} WHERE course_id = %s",
            (str(course.id),),
        )
        for ordinal, point in enumerate(course.structure.points):
            await conn.execute(
                f"INSERT INTO {self._points_table} (course_id, id, title, summary, ordinal) "
                "VALUES (%s, %s, %s, %s, %s)",
                (str(course.id), str(point.id), point.title, point.summary, ordinal),
            )
        for ordinal, relation in enumerate(course.structure.relations):
            await conn.execute(
                f"INSERT INTO {self._relations_table} "
                "(course_id, kind, source, target, ordinal) VALUES (%s, %s, %s, %s, %s)",
                (
                    str(course.id),
                    relation.kind,
                    str(relation.source),
                    str(relation.target),
                    ordinal,
                ),
            )

    async def _read_revision(self, conn: AsyncConnection, key: Sequence[Any]) -> int | None:
        """读当前版本号并锁住这一行 ✓✓。

        Args:
            conn: 连接。
            key: 主键的值。

        Returns:
            当前版本号 ✓✓--**行不存在时是 ``None``** ✓✓。
        """
        row = await (
            await conn.execute(
                f"SELECT revision FROM {self._table} WHERE id = %s FOR UPDATE",
                tuple(key),
            )
        ).fetchone()
        if row is None:
            return None
        return int(row[0])


def _learner_from_row(row: Sequence[Any]) -> Learner:
    """一行还原成一个学习者 ✓✓--**构造期校验照跑** ✓✓。

    Args:
        row: 一行 ✓✓。

    Returns:
        学习者 ✓✓。
    """
    return Learner(
        id=LearnerId(str(row[0])),
        name=str(row[1]),
        background=tuple(str(item) for item in row[2]),
        preferences=tuple(str(item) for item in row[3]),
        credential_hash=str(row[4]),
    )


def _relation_kind(value: str) -> RelationKind:
    """把文本还原成关系种类 ✓✓。

    Args:
        value: 文本 ✓✓。

    Returns:
        关系种类 ✓✓。
    """
    return cast("RelationKind", value)
