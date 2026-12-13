"""学习领域负载与 PostgreSQL 约束的一致性测试（Day 43 补）。

**为什么要有这个测试** ✓✓：迁移里的 CHECK 约束是照着**列**写的 ✓✓，编码器产出的
负载是照着**领域对象**写的 ✓✓——**两者对不上的时候，没有人会发现** ✓✗。

Day 43 就这样写错过一次 ✓✓：`assessments_payload_learner` 读的是顶层
``learner_id`` ✓✗，而评估负载里的学习者住在 ``evaluation`` 下面 ✓✓——于是
**每一条评估记录都写不进去** ✓✗，而当时的验证只跑了 DDL 与手写的反例 ✓✓，
**没有插过一条编码器产出的负载** ✓✗ ✓✓。

所以这个测试做两件事 ✓✓：

1. **编码器产出的负载必须真的能插进数据库** ✓✓；
2. **负载与列不一致时必须被拒** ✓✓（约束不是摆设 ✓✓）。

需要 PostgreSQL：

```bash
export AGLC_TEST_DSN="host=/tmp port=55443 user=aglc dbname=aglc"
uv run pytest tests/test_learning_payloads_postgres.py
```

没有环境变量时整个文件跳过——**默认的测试套件不依赖数据库** ✓✓（离线、确定、快
✓✓）。
"""

from __future__ import annotations

import os
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from agent_learning_coach.core.learning.assessment_record import AssessmentRecord
from agent_learning_coach.core.learning.domain import CourseId, KnowledgePointId, LearnerId
from agent_learning_coach.core.learning.evaluation import (
    CriterionEvaluation,
    RubricEvaluation,
)
from agent_learning_coach.core.learning.evidence import (
    AssessmentEvidence,
    derive_evidence_id,
)
from agent_learning_coach.core.learning.exercise import Exercise, KnowledgeMapping
from agent_learning_coach.core.learning.rubric import (
    PerformanceLevel,
    Rubric,
    RubricCriterion,
    derive_rubric_id,
)
from agent_learning_coach.core.learning.submission import (
    Submission,
    SubmittedAnswer,
    derive_submission_id,
)
from agent_learning_coach.core.storage.codecs import (
    assessment_to_dict,
    evidence_to_dict,
    exercise_to_dict,
    rubric_to_dict,
    submission_to_dict,
)

pytest.importorskip("psycopg")

from psycopg.types.json import Jsonb

DSN = os.environ.get("AGLC_TEST_DSN", "")
pytestmark = pytest.mark.skipif(not DSN, reason="需要 AGLC_TEST_DSN 指向 PostgreSQL")

MIGRATIONS = Path(__file__).resolve().parents[1] / "migrations"
"""迁移目录 ✓✓——测试自己把 schema 建起来 ✓✓。"""

LEARNER = LearnerId("l1")
COURSE = CourseId("c1")
POINT = KnowledgePointId("p1")


@pytest.fixture(scope="module")
def connection() -> Iterator[Any]:
    """建一个装了全部迁移的临时 schema ✓✓。

    **每个测试会话一个独立 schema** ✓✓——不碰公共库 ✓✓，跑完就删 ✓✓。

    Yields:
        数据库连接 ✓✓。
    """
    import psycopg

    from agent_learning_coach.core.storage.migrator import apply_migrations, discover_migrations

    schema = f"aglc_payload_{uuid.uuid4().hex[:8]}"
    with psycopg.connect(DSN, autocommit=True) as conn:
        conn.execute(f'CREATE SCHEMA "{schema}"')
        conn.execute(f'SET search_path TO "{schema}"')
        # **用迁移执行器建 schema** ✓✓--**不另写一套「按文件名跑一遍」** ✗✗--
        # **两套路径会漂** ✗✗（ADR-0103 ✓✓）✓✓。
        apply_migrations(conn, discover_migrations(MIGRATIONS))
        conn.execute("INSERT INTO learners (id, name) VALUES ('l1', '测试')")
        conn.execute("INSERT INTO courses (id, title) VALUES ('c1', '测试')")
        conn.execute(
            "INSERT INTO knowledge_points (course_id, id, title) VALUES ('c1', 'p1', '点')",
        )
        exercise = Exercise(
            id="ex-1",
            course_id=COURSE,
            type="short_answer",
            prompt="什么是闭包？",
            difficulty="basic",
            knowledge=(KnowledgeMapping(point_id=POINT, weight=1.0, rationale="考定义。"),),
            expected_answer="闭包是函数加上它定义时的环境。",
        )
        exercise_payload = exercise_to_dict(exercise)
        conn.execute(
            """
            INSERT INTO exercises (
                id, course_id, type, prompt, difficulty, knowledge, payload
            ) VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (
                exercise.id,
                str(COURSE),
                exercise.type,
                exercise.prompt,
                exercise.difficulty,
                Jsonb(exercise_payload["knowledge"]),
                Jsonb(exercise_payload),
            ),
        )
        yield conn
        conn.execute(f'DROP SCHEMA "{schema}" CASCADE')


def _submission() -> Submission:
    """构造一条提交 ✓✓。

    Returns:
        提交 ✓✓。
    """
    return Submission(
        id=derive_submission_id(LEARNER, "ex-1", 1),
        learner_id=LEARNER,
        exercise_id="ex-1",
        attempt=1,
        answer=SubmittedAnswer(kind="text", text="闭包是函数加作用域"),
        status="submitted",
        submitted_at=1.0,
        process=("先想作用域",),
    )


def _rubric() -> Rubric:
    """构造一份评分标准 ✓✓。

    Returns:
        评分标准 ✓✓。
    """
    return Rubric(
        id=derive_rubric_id(COURSE, "ex-1"),
        course_id=COURSE,
        exercise_id="ex-1",
        structure="holistic",
        level="output",
        criteria=(
            RubricCriterion(
                id="c1",
                name="定义",
                description="定义说清没有。",
                weight=1.0,
                levels=(
                    PerformanceLevel(id="l1", score=0.0, descriptor="只提到", required=("闭包",)),
                    PerformanceLevel(id="l2", score=0.5, descriptor="说了一半", required=("定义",)),
                    PerformanceLevel(id="l3", score=1.0, descriptor="说清了", required=("作用域",)),
                ),
                point_ids=(POINT,),
            ),
        ),
    )


def _evidence() -> AssessmentEvidence:
    """构造一条证据 ✓✓。

    Returns:
        证据 ✓✓。
    """
    return AssessmentEvidence(
        id=derive_evidence_id(LEARNER, "sub-1", POINT),
        learner_id=LEARNER,
        course_id=COURSE,
        point_id=POINT,
        source="practice",
        score=0.5,
        weight=1.0,
        at=1.0,
        submission_id="sub-1",
        exercise_id="ex-1",
        rubric_id="r1",
        evaluator="rule",
    )


def _assessment() -> AssessmentRecord:
    """构造一条评估记录 ✓✓。

    Returns:
        评估记录 ✓✓。
    """
    evaluation = RubricEvaluation(
        learner_id=LEARNER,
        course_id=COURSE,
        exercise_id="ex-1",
        at=1.0,
        submission_id="sub-1",
        rubric_id="r1",
        total_score=0.5,
        criteria=(
            CriterionEvaluation(
                criterion_id="c1",
                level_id="l2",
                score=0.5,
                weight=1.0,
                verdict="partially_met",
                feedback="说了一半",
                evidence=("闭包",),
            ),
        ),
        feedback=("说了一半",),
        evaluator="rule",
    )
    return AssessmentRecord(id="as-1", evaluation=evaluation, source="practice")


def test_the_submission_payload_is_accepted(connection: Any) -> None:
    """提交负载能插进去 ✓✓。"""
    submission = _submission()
    payload = submission_to_dict(submission)
    with connection.cursor() as cur:
        cur.execute(
            """
            INSERT INTO submissions (
                id, learner_id, exercise_id, attempt, status, answer, process,
                error_message, submitted_at, payload
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                submission.id,
                str(LEARNER),
                submission.exercise_id,
                submission.attempt,
                submission.status,
                Jsonb(payload["answer"]),
                Jsonb(payload["process"]),
                submission.error_message,
                submission.submitted_at,
                Jsonb(payload),
            ),
        )


def test_the_rubric_payload_is_accepted(connection: Any) -> None:
    """评分标准负载能插进去 ✓✓。"""
    rubric = _rubric()
    payload = rubric_to_dict(rubric)
    with connection.cursor() as cur:
        cur.execute(
            """
            INSERT INTO rubrics (id, course_id, exercise_id, structure, level, criteria, payload)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            """,
            (
                rubric.id,
                str(COURSE),
                rubric.exercise_id,
                rubric.structure,
                rubric.level,
                Jsonb(payload["criteria"]),
                Jsonb(payload),
            ),
        )


def test_the_evidence_payload_is_accepted(connection: Any) -> None:
    """证据负载能插进去 ✓✓。"""
    evidence = _evidence()
    payload = evidence_to_dict(evidence)
    with connection.cursor() as cur:
        cur.execute(
            """
            INSERT INTO assessment_evidence (
                id, learner_id, course_id, point_id, source, score, weight, at,
                submission_id, exercise_id, rubric_id, evaluator, payload
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                evidence.id,
                str(LEARNER),
                str(COURSE),
                str(POINT),
                evidence.source,
                evidence.score,
                evidence.weight,
                evidence.at,
                evidence.submission_id,
                evidence.exercise_id,
                evidence.rubric_id,
                evidence.evaluator,
                Jsonb(payload),
            ),
        )


def test_the_assessment_payload_is_accepted(connection: Any) -> None:
    """评估记录负载能插进去 ✓✓。

    **这条测试就是 Day 43 那个 bug 的守门人** ✓✓——负载里的学习者住在
    ``evaluation`` 下面 ✓✓，约束必须顺着嵌套路径取 ✓✓。
    """
    record = _assessment()
    payload = assessment_to_dict(record)
    with connection.cursor() as cur:
        cur.execute(
            """
            INSERT INTO assessments (
                id, learner_id, course_id, submission_id, exercise_id, rubric_id,
                source, evaluator, total_score, at, criteria, payload
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                record.id,
                str(LEARNER),
                str(COURSE),
                record.evaluation.submission_id,
                record.evaluation.exercise_id,
                record.evaluation.rubric_id,
                record.source,
                record.evaluation.evaluator,
                record.evaluation.total_score,
                record.evaluation.at,
                Jsonb(payload["evaluation"]["criteria"]),
                Jsonb(payload),
            ),
        )


@pytest.mark.parametrize(
    ("table", "columns", "values", "payload"),
    [
        (
            "submissions",
            "id, learner_id, exercise_id, attempt, status, answer, process,"
            " error_message, submitted_at, payload",
            (
                "sub-1",
                "l1",
                "ex-1",
                1,
                "submitted",
                Jsonb({"kind": "text", "text": "x"}),
                Jsonb([]),
                "",
                1.0,
            ),
            {"id": "sub-1", "learner_id": "别人", "exercise_id": "ex-1", "attempt": 1},
        ),
        (
            "rubrics",
            "id, course_id, exercise_id, structure, level, criteria, payload",
            ("rub-1", "c1", "ex-1", "holistic", "output", Jsonb([])),
            {"id": "rub-1", "course_id": "别的课", "exercise_id": "ex-1"},
        ),
        (
            "assessment_evidence",
            "id, learner_id, course_id, point_id, source, score, weight, at,"
            " submission_id, exercise_id, rubric_id, evaluator, payload",
            (
                "ev-1",
                "l1",
                "c1",
                "p1",
                "practice",
                0.5,
                1.0,
                1.0,
                "sub-1",
                "ex-1",
                "r1",
                "rule",
            ),
            {"id": "ev-1", "learner_id": "别人", "course_id": "c1", "point_id": "p1"},
        ),
        (
            "assessments",
            "id, learner_id, course_id, submission_id, exercise_id, rubric_id,"
            " source, evaluator, total_score, at, criteria, payload",
            (
                "as-1",
                "l1",
                "c1",
                "sub-1",
                "ex-1",
                "r1",
                "practice",
                "rule",
                0.5,
                1.0,
                Jsonb([]),
            ),
            {
                "id": "as-1",
                "source": "practice",
                "evaluation": {"learner_id": "别人", "course_id": "c1"},
            },
        ),
    ],
    ids=["submissions", "rubrics", "assessment_evidence", "assessments"],
)
def test_a_payload_that_disagrees_with_the_columns_is_rejected(
    connection: Any,
    table: str,
    columns: str,
    values: tuple[Any, ...],
    payload: dict[str, Any],
) -> None:
    """负载与列不一致时**必须被拒** ✓✓。

    **约束不是摆设** ✓✓——它挡的是「负载说的和列说的不是一回事」 ✓✓，那正是
    「绕过守门人」的入口 ✓✓（ADR-0026 ✓✓）。
    """
    import psycopg

    placeholders = ", ".join(["%s"] * (len(values) + 1))
    with pytest.raises(psycopg.errors.CheckViolation):
        with connection.cursor() as cur:
            cur.execute(
                f"INSERT INTO {table} ({columns}) VALUES ({placeholders})",  # noqa: S608
                (*values, Jsonb(payload)),
            )
        connection.rollback()
