"""API 层的应用工厂——**把路由、错误处理与依赖装成一个应用**。

**它提供两个入口** ✓✓：

- ``create_app`` ✓✓——**自己带一套内存仓储** ✓✓：**开箱即用** ✓✓，
  **测试与演示直接用它** ✓✓；
- ``create_app_with`` ✓✓——**自带仓储** ✓✓：**生产环境用它接真实数据库** ✓✓
  （**PostgreSQL 适配器尚未交付** ✗✗——**所以现在只有内存版能跑** ✗✗）✓✓。

**「API 层不依赖 FastAPI 之外的东西」** ✓✓——**它只调应用层** ✓✓，
**领域层与应用层完全不知道 HTTP 的存在** ✓✓（ADR-0001 原则 1、4 ✓✓）✓✓。

**「为什么 API 层放在 ``core`` 外面」** ✓✓：**``core`` 是框架无关的确定性内核**
✓✓——**领域层与应用层不该为了「能跑起来」而装上 web 框架** ✓✓；**API 层是
外壳** ✓✓，**它可以依赖框架** ✓✓，**但内核不能** ✓✓ ✓✓。
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.types import Lifespan

from agent_learning_coach.api.dependencies import (
    Repositories,
    Services,
    build_postgres_repositories,
    build_services,
)
from agent_learning_coach.api.errors import install_error_handlers
from agent_learning_coach.api.routers import (
    course_router,
    dashboard_router,
    diagnosis_router,
    exercise_router,
    goal_router,
    learner_router,
    plan_router,
    progress_router,
    review_router,
    rubric_router,
    session_router,
    submission_router,
    task_router,
)
from agent_learning_coach.core.llm.mock import MockLLMClient
from agent_learning_coach.core.llm.models import LLMRequest, LLMResponse
from agent_learning_coach.core.llm.protocol import LLMClient
from agent_learning_coach.core.llm.structured import extract_text
from agent_learning_coach.core.llm.types import Message
from agent_learning_coach.core.storage import (
    InMemoryAssessmentRepository,
    InMemoryCourseRepository,
    InMemoryDiagnosisRepository,
    InMemoryDiagnosticExerciseRepository,
    InMemoryEvidenceRepository,
    InMemoryExerciseRepository,
    InMemoryGoalRepository,
    InMemoryLearnerRepository,
    InMemoryLearningSessionRepository,
    InMemoryPlanVersionRepository,
    InMemoryProgressRepository,
    InMemoryReviewRepository,
    InMemoryRubricRepository,
    InMemorySubmissionRepository,
    InMemoryTaskRepository,
    PostgresPool,
)

STORAGE_MEMORY = "memory"
"""**数据在内存里** ✓✓--**进程一退就没了** ✗✗ ✗✗ ✓✓。"""

STORAGE_POSTGRES = "postgres"
"""**数据在 PostgreSQL 里** ✓✓--**活过进程重启** ✓✓ ✓✓。"""

DATABASE_DSN_ENV = "AGLC_DATABASE_DSN"
"""**数据库连接串的环境变量名** ✓✓--**给了就用 PostgreSQL** ✓✓--**不给就用内存**
✓✓ ✓✓。"""

API_PREFIX = "/api/v1"
"""接口前缀 ✓✓——**带版本号** ✓✓：**接口一发布就改不动** ✗✗，
**改不动的东西必须一开始就带版本** ✓✓ ✓✓。"""

UI_PREFIX = "/ui"
"""**界面挂载点** ✓✓——**与接口分开** ✓✓。

**为什么不用一个前缀装下全部** ✗✗——**接口一发布就改不动** ✗✗，
**界面随时能改** ✓✓，**两者混在一个前缀里，改界面就像在改接口** ✗✗ ✓✓。

**同源** ✓✓——**界面与接口在同一个应用里** ✓✓，**所以不需要 CORS** ✓✓ ✓✓。
"""

UI_DIR = Path(__file__).resolve().parent.parent / "ui"
"""**界面资源目录** ✓✓——**跟着包走** ✓✓（**打包时一并带进去** ✓✓）✓✓。"""


_MOCK_DIFFICULTY_BY_LABEL = {"基础": "basic", "进阶": "intermediate", "高级": "advanced"}
"""**难度标签 → 字面量** ✓✓--**请求里写的是标签** ✓✓--**答案里要写字面量** ✓✓ ✓✓。"""

_MOCK_TYPE_BY_LABEL = {
    "选择题": "choice",
    "简答题": "short_answer",
    "编程题": "code",
    "开放题": "open",
}
"""**题型标签 → 字面量** ✓✓--**同上** ✓✓ ✓✓。"""


def _mock_exercise_payload(text: str) -> dict[str, Any]:
    """**按出题请求拼一份合格的题目** ✓✓。

    **它读的是请求里写明的事实** ✓✓--**难度、题型、考点数** ✓✓--**不然质量闸会
    把它拦下来** ✗✗--**拦下来就等于没有生成入口** ✗✗ ✓✓。

    Args:
        text: 出题请求的正文 ✓✓。

    Returns:
        符合结构层要求的输出 ✓✓。

    Raises:
        ValueError: 请求里读不出难度或考点数 ✗✗--**那是格式变了** ✗✗--**要让
            演示立刻坏掉，而不是悄悄出一道错的题** ✗✗ ✓✓。
    """
    difficulty_match = re.search(r"要求难度：(\S+)", text)
    type_match = re.search(r"请出一道\*\*(\S+?)\*\*", text)
    count_match = re.search(r"请给出 (\d+) 条出题理由", text)
    if difficulty_match is None or type_match is None or count_match is None:
        raise ValueError(f"mock 出题看不懂这个请求：{text[:120]}")
    difficulty = _MOCK_DIFFICULTY_BY_LABEL[difficulty_match.group(1)]
    exercise_type = _MOCK_TYPE_BY_LABEL[type_match.group(1)]
    count = int(count_match.group(1))
    point_titles = re.findall(r"^- (.+?)（权重", text, re.MULTILINE)

    payload: dict[str, Any] = {
        "prompt": (
            f"围绕「{point_titles[0] if point_titles else '这个知识点'}」："
            "下面这段代码里的变量在外层函数里还能访问到吗？请说明理由。"
        ),
        "difficulty": difficulty,
        "choices": [],
        "correct_choices": [],
        "expected_answer": "",
        "language": "",
        "starter_code": "",
        "rationales": [
            f"要求解释 {title} 的可见范围，暴露是否理解它的作用域规则。"
            for title in point_titles[:count]
        ],
    }
    while len(payload["rationales"]) < count:
        payload["rationales"].append("要求说出结论并给理由，暴露是否真的理解了这一点。")
    if exercise_type == "choice":
        payload["choices"] = [
            {"id": "a", "text": "不能访问"},
            {"id": "b", "text": "能访问"},
            {"id": "c", "text": "取决于是不是严格模式"},
            {"id": "d", "text": "取决于有没有用 var 声明"},
        ]
        payload["correct_choices"] = ["a"]
    elif exercise_type == "short_answer":
        payload["expected_answer"] = "不能访问——变量只在定义它的函数里可见。"
    elif exercise_type == "code":
        payload["language"] = "python"
        payload["starter_code"] = "def outer():\n    pass\n"
    return payload


def _mock_llm() -> MockLLMClient:
    """**造一个能说教学话的 mock 客户端** ✓✓。

    **它返回合法的教学结构** ✓✓——**「模型输出不是合法 JSON」会让教学直接崩**
    ✗✗ ✓✓。

    **它把学习者的问题带回来** ✓✓——**这样界面上看得出「问了一句、答了一句」
    ** ✓✓，**而不是一段固定的文字** ✗✗ ✓✓。

    **它也会出题** ✓✓--**「出一道练习」那条路要能演示** ✓✓--**不然那条路在演示里
    永远是坏的** ✗✗ ✓✓。

    **它不是模型** ✓✓--**接真模型要配 API key** ✗✗ ✓✓。

    Returns:
        客户端 ✓✓。
    """

    def handler(request: LLMRequest) -> LLMResponse:
        """按提问拼一份教学输出 ✓✓。

        **出题的请求走另一条路** ✓✓--**它要的是题目结构，不是教学结构** ✓✓。

        Args:
            request: 模型请求 ✓✓。

        Returns:
            模型响应 ✓✓。
        """
        text = extract_text(request.contents)
        if "课程出题老师" in " ".join(request.instructions):
            payload: dict[str, Any] = _mock_exercise_payload(text)
            model = "mock-exercise"
        else:
            payload = {
                "explanation": f"（mock 模型的答复）你问的是：{text}",
                "examples": [],
                "citations": [],
                "follow_up": "接着说说你卡在哪一步？",
            }
            model = "mock-teaching"
        return LLMResponse(
            model=model,
            contents=[
                Message(role="assistant", content=json.dumps(payload, ensure_ascii=False)),
            ],
        )

    return MockLLMClient(handler=handler)


def _memory_repositories() -> Repositories:
    """造一套内存仓储 ✓✓。

    Returns:
        仓储盒子 ✓✓。
    """
    return Repositories(
        learners=InMemoryLearnerRepository(),
        courses=InMemoryCourseRepository(),
        goals=InMemoryGoalRepository(),
        progresses=InMemoryProgressRepository(),
        reviews=InMemoryReviewRepository(),
        diagnoses=InMemoryDiagnosisRepository(),
        plans=InMemoryPlanVersionRepository(),
        diagnostic_exercises=InMemoryDiagnosticExerciseRepository(),
        tasks=InMemoryTaskRepository(),
        exercises=InMemoryExerciseRepository(),
        rubrics=InMemoryRubricRepository(),
        submissions=InMemorySubmissionRepository(),
        assessments=InMemoryAssessmentRepository(),
        evidences=InMemoryEvidenceRepository(),
        sessions=InMemoryLearningSessionRepository(),
    )


def create_app_with(
    repositories: Repositories,
    *,
    title: str = "AI 学习教练 API",
    llm: LLMClient | None = None,
    lifespan: Lifespan[FastAPI] | None = None,
    storage: str = STORAGE_MEMORY,
) -> FastAPI:
    """用给定的仓储造一个应用 ✓✓。

    **lifespan 管的是「应用活着这段时间」** ✓✓--**连接池要在这段时间里开着**
    ✓✓--**它归应用管，不归调用方管** ✓✓ ✓✓。

    Args:
        repositories: 仓储盒子 ✓✓。
        title: 应用标题 ✓✓。
        llm: 模型客户端 ✓✓--**不给就用 mock** ✓✓。
        lifespan: 应用的生命周期钩子 ✓✓。
        storage: **数据存在哪** ✓✓--**``memory`` 或 ``postgres``** ✓✓--**部署该说
            得出来** ✓✓ ✓✓。

    Returns:
        应用 ✓✓。
    """
    app = FastAPI(
        title=title,
        version="0.1.0",
        description=(
            "AI 学习教练的 HTTP 接口。**它只做翻译**——业务规则在领域层，"
            "编排顺序在应用层（ADR-0015）。"
        ),
        lifespan=lifespan,
    )
    services: Services = build_services(repositories, llm=llm or _mock_llm())
    app.state.services = services

    install_error_handlers(app)

    app.include_router(learner_router, prefix=API_PREFIX)
    app.include_router(course_router, prefix=API_PREFIX)
    app.include_router(goal_router, prefix=API_PREFIX)
    app.include_router(diagnosis_router, prefix=API_PREFIX)
    app.include_router(plan_router, prefix=API_PREFIX)
    app.include_router(progress_router, prefix=API_PREFIX)
    app.include_router(review_router, prefix=API_PREFIX)
    app.include_router(dashboard_router, prefix=API_PREFIX)
    app.include_router(task_router, prefix=API_PREFIX)
    app.include_router(session_router, prefix=API_PREFIX)
    app.include_router(exercise_router, prefix=API_PREFIX)
    app.include_router(submission_router, prefix=API_PREFIX)
    app.include_router(rubric_router, prefix=API_PREFIX)

    @app.get("/", include_in_schema=False)
    async def root() -> RedirectResponse:
        """**根路径跳到界面** ✓✓——**打开就是能看的东西** ✓✓。

        Returns:
            重定向 ✓✓。
        """
        return RedirectResponse(url=f"{UI_PREFIX}/index.html")

    app.mount(UI_PREFIX, StaticFiles(directory=UI_DIR, html=True), name="ui")

    @app.get("/health", tags=["运维"], summary="健康检查")
    async def health() -> dict[str, str]:
        """健康检查 ✓✓--**给部署用的探针** ✓✓。

        **它说清数据存在哪** ✓✓--**「数据在内存里」和「数据在数据库里」不是同一
        个承诺** ✗✗ ✗✗--**运维该一眼看出来** ✗✗ ✗✗ ✓✓。

        Returns:
            状态与存储位置 ✓✓。
        """
        return {"status": "ok", "storage": storage}

    return app


def create_app_with_postgres(
    dsn: str,
    *,
    title: str = "AI 学习教练 API",
    llm: LLMClient | None = None,
    schema: str | None = None,
) -> FastAPI:
    """用 PostgreSQL 造一个应用 ✓✓--**数据活过进程重启** ✓✓。

    **连接池跟着应用走** ✓✓--**应用开时开、应用关时关** ✓✓--**连接池绑在事件
    循环上** ✗✗--**换个循环用它会超时** ✗✗ ✓✓。

    **表要先建好** ✓✓--**迁移在 ``migrations/``** ✓✓--**这个函数不建表** ✗✗--
    **建表是部署的事** ✗✗ ✓✓。

    Args:
        dsn: PostgreSQL 连接串 ✓✓。
        title: 应用标题 ✓✓。
        llm: 模型客户端 ✓✓--**不给就用 mock** ✓✓。
        schema: 表所在的 schema ✓✓--**不给就用连接的默认 search_path** ✓✓。

    Returns:
        应用 ✓✓。
    """
    pool = PostgresPool(dsn, schema=schema)

    @asynccontextmanager
    async def _lifespan(app: FastAPI) -> AsyncIterator[None]:
        """管理连接池的生命周期 ✓✓--**开时开，关时关** ✓✓ ✓✓。

        **连接池必须在应用自己的循环里开，在同一个循环里关** ✓✓--**换个循环用它
        会超时** ✗✗ ✓✓。

        Args:
            app: 应用 ✓✓。

        Yields:
            空 ✓✓--**产出的是「应用活着」这段时间** ✓✓ ✓✓。
        """
        await pool.open()
        app.state.pool = pool
        try:
            yield
        finally:
            await pool.close()

    return create_app_with(
        build_postgres_repositories(pool),
        title=title,
        llm=llm,
        lifespan=_lifespan,
        storage=STORAGE_POSTGRES,
    )


def create_app(*, title: str = "AI 学习教练 API") -> FastAPI:
    """用内存仓储造一个应用 ✓✓——**开箱即用** ✓✓。

    **它适合测试与演示** ✓✓--**但数据活不过进程重启** ✗✗ ✗✗--**要留住数据就用
    ``create_app_with_postgres``** ✓✓（**SQL 适配器已交付** ✓✓，ADR-0071 ✓✓）
    ✓✓。

    Args:
        title: 应用标题 ✓✓。

    Returns:
        应用 ✓✓。
    """
    return create_app_with(_memory_repositories(), title=title)


def create_app_from_env(*, title: str = "AI 学习教练 API") -> FastAPI:
    """**按环境变量造一个应用** ✓✓--**部署用这个** ✓✓ ✓✓。

    **给了 ``AGLC_DATABASE_DSN`` 就用 PostgreSQL** ✓✓--**数据活过进程重启** ✓✓；
    **不给就用内存仓储** ✓✓--**演示与测试不必装数据库** ✓✓ ✓✓。

    **为什么要有它** ✗✗ ✗✗--**部署不该在命令行里写连接串** ✗✗ ✗✗--**连接串是
    秘密** ✗✗ ✗✗--**它该在环境里** ✓✓ ✓✓。

    **它不做「是不是生产环境」的判断** ✗✗ ✗✗--**给了连接串就用数据库** ✓✓
    --**没给就是内存** ✓✓--**两条路都在明处** ✓✓--**不猜** ✓✓ ✓✓。

    Args:
        title: 应用标题 ✓✓。

    Returns:
        应用 ✓✓。
    """
    dsn = os.environ.get(DATABASE_DSN_ENV, "").strip()
    if not dsn:
        return create_app(title=title)
    return create_app_with_postgres(dsn, title=title)


__all__ = [
    "API_PREFIX",
    "DATABASE_DSN_ENV",
    "STORAGE_MEMORY",
    "STORAGE_POSTGRES",
    "UI_DIR",
    "UI_PREFIX",
    "create_app",
    "create_app_from_env",
    "create_app_with",
    "create_app_with_postgres",
]
