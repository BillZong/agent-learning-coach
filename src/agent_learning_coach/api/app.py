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

import hashlib
import json
import os
import re
import secrets
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Lifespan, Receive, Scope, Send
from starlette.types import Message as ASGIMessage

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
from agent_learning_coach.api.tickets import TicketSigner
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
TICKET_SECRET_ENV = "AGLC_TICKET_SECRET"  # noqa: S105 -- 这是环境变量名，不是密钥
TICKET_SECRET_PREVIOUS_ENV = "AGLC_TICKET_SECRET_PREVIOUS"  # noqa: S105 -- 环境变量名
"""**正在退役的旧票据密钥** ✓✓--**轮换时给** ✓✓--**宽限期内照样认** ✓✓ ✓✓。"""

TICKET_SECRET_PREVIOUS_EXPIRES_AT_ENV = "AGLC_TICKET_SECRET_PREVIOUS_EXPIRES_AT"  # noqa: S105 -- 环境变量名
"""**旧密钥的死期（epoch 秒）** ✓✓--**绝对时刻** ✓✓--**到点就死，重启也复活不了**
✓✓--**不给就不给旧密钥** ✓✓--**给了旧密钥却没给死期 → 开工报错** ✓✓ ✓✓。"""
"""**票据密钥的环境变量名** ✓✓--**多 worker 必须给同一个** ✓✓--**不给就每个
进程自己随机一把** ✗✗（**单进程够用，多 worker 不行** ✗✗--**`/health` 会说清
是哪种** ✓✓）✓✓。"""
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


def _mock_diagnostic_payload(text: str) -> dict[str, Any]:
    """**按出题请求拼一份合格的诊断题** ✓✓。

    **它读的是请求里写明的事实** ✓✓--**知识点与难度** ✓✓--**不然质量闸会把它
    拦下来** ✗✗--**拦下来就等于没有生成入口** ✗✗ ✓✓。

    **题面里必须提到那个知识点** ✓✓--**领域层据此判断「题目针对这个点」**
    ✓✓--**提不到就是跑题** ✗✗ ✓✓。

    Args:
        text: 出题请求的正文 ✓✓。

    Returns:
        符合结构层与领域层要求的输出 ✓✓。

    Raises:
        ValueError: 请求里读不出知识点或难度 ✗✗--**那是格式变了** ✗✗--**要让
            演示立刻坏掉，而不是悄悄出一道错的题** ✗✗ ✓✓。
    """
    point_match = re.search(r"^知识点：(.+)$", text, re.MULTILINE)
    difficulty_match = re.search(r"要求难度：(\S+)", text)
    if point_match is None or difficulty_match is None:
        raise ValueError(f"mock 出诊断题看不懂这个请求：{text[:120]}")
    title = point_match.group(1).strip()
    difficulty = _MOCK_DIFFICULTY_BY_LABEL[difficulty_match.group(1)]
    return {
        "prompt": f"围绕「{title}」：请用自己的话解释它是什么，以及它为什么重要。",
        "expected_answer": f"能说清「{title}」的定义与作用，而不是只背结论。",
        "difficulty": difficulty,
        "rationale": f"要求解释 {title} 的含义，暴露是否真的理解它而不是只记得结论。",
    }


def _mock_socratic_payload(text: str) -> dict[str, Any]:
    """**按提问请求拼一个苏格拉底式的问题** ✓✓。

    **它必须是一个问题** ✗✗--**苏格拉底式的全部要点就是「不给答案，先问」** ✗✗--
    **mock 给了讲解结构，那一问就是空的** ✗✗--**学习者收到一条空消息** ✗✗ ✗✗。

    Args:
        text: 提问请求的正文 ✓✓--**学习者问的那一句在里面** ✓✓ ✓✓。

    Returns:
        符合 ``SocraticQuestion`` 结构的输出 ✓✓。
    """
    asked = text.strip().splitlines()[-1].strip() if text.strip() else ""
    topic = asked[:40]
    return {
        "question": f"（mock 苏格拉底式）先别急着要答案——关于「{topic}」，你觉得关键在哪一步？",
        "rationale": "先让学习者自己定位卡点，再决定给不给提示。",
        "hint": "试着把问题拆成两三步，先说你确定的那一步。",
        "citations": [],
    }


def _mock_socratic_assessment_payload(contents: list[Any]) -> dict[str, Any]:
    """**按学习者的回答拼一份判断** ✓✓。

    **它读的是请求里写明的事实** ✓✓--**学习者的回答就在「我的回答：…」那条消息
    里** ✓✓--**不然判断的是空气** ✗✗ ✓✓（Day 75 的规矩 ✓✓）。

    **默认给「partial + probe」** ✓✓--**「问不动就揭示」不是默认** ✗✗--**默认
    揭示会让演示变成直接讲** ✗✗ ✓✓。

    Args:
        contents: 模型请求的内容 ✓✓。

    Returns:
        符合 ``SocraticAssessment`` 结构的输出 ✓✓。
    """
    answer = ""
    for item in reversed(contents):
        if (
            isinstance(item, Message)
            and item.role == "user"
            and item.content.startswith("我的回答：")
        ):
            answer = item.content.removeprefix("我的回答：").strip()
            break
    topic = answer[:40] or "这一点"
    return {
        "understanding": "partial",
        "reasoning": f"（mock 评估）你提到了「{topic}」--方向对，但还没说全。",
        "next_step": "probe",
        "follow_up_question": "（mock 评估）再具体一点：这一步为什么成立？",
    }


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
        instructions = " ".join(request.instructions)
        if "课程出题老师" in instructions:
            payload: dict[str, Any] = _mock_exercise_payload(text)
            model = "mock-exercise"
        elif "诊断题" in instructions:
            # **诊断题与练习题是两种结构** ✓✓--**诊断题要的是「题面 + 参考答案 +
            # 出题理由」** ✓✓--**不给对结构，生成层就会把它拒掉** ✗✗ ✓✓。
            payload = _mock_diagnostic_payload(text)
            model = "mock-diagnostic"
        elif "判断学习者" in instructions:
            # **评估要的是「判断 + 下一步」** ✓✓--**不是一个问题** ✗✗--**给了
            # 提问结构，那次判断就是空的** ✗✗--**生产里没有调用方** ✗✗ ✓✓。
            payload = _mock_socratic_assessment_payload(request.contents)
            model = "mock-socratic-assessment"
        elif "提问的方式" in instructions:
            # **苏格拉底式要的是「一个问题」** ✓✓--**不是一段讲解** ✗✗--**给了讲解
            # 结构，那一问就是空的** ✗✗--**学习者看到一条空消息** ✗✗ ✓✓。
            payload = _mock_socratic_payload(text)
            model = "mock-socratic"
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


def _without_conditional_headers(headers: list[tuple[bytes, bytes]]) -> list[tuple[bytes, bytes]]:
    """**摘掉条件请求的头** ✓✓--**``If-None-Match`` 与 ``If-Modified-Since``**
    ✓✓ ✓✓。

    **为什么** ✗✗--**静态文件服务按磁盘上的文件算 ``ETag``** ✗✗--**浏览器拿着
    旧 ``ETag`` 来问，它就回 304** ✗✗--**而我们要改写的内容在它之后** ✗✗
    ✗✗。

    Args:
        headers: 请求头 ✓✓。

    Returns:
        摘掉条件头之后的请求头 ✓✓。
    """
    return [
        (name, value)
        for name, value in headers
        if name.lower() not in (b"if-none-match", b"if-modified-since")
    ]


def _asset_fingerprint(path: Path) -> str:
    """**一个资源文件的指纹** ✓✓--**内容变了指纹就变** ✓✓ ✓✓。

    Args:
        path: 文件路径 ✓✓。

    Returns:
        短指纹 ✓✓--**够区分版本就行** ✓✓。
    """
    return hashlib.sha256(path.read_bytes()).hexdigest()[:12]


class _UiAssetsMiddleware:
    """**界面资源的版本要跟着内容走** ✓✓--**升级之后旧 JS 不会再配新 HTML**
    ✓✓ ✓✓。

    **问题是什么** ✗✗--**HTML 与 JS 是两个文件** ✗✗--**浏览器分别缓存它们**
    ✗✗--**升级之后可能拿着旧的 ``app.js`` 去配新的 ``session.html``** ✗✗--**模块
    ``import`` 一个不存在的导出** ✗✗--**整页白屏** ✗✗--**而且用户看不到任何
    报错** ✗✗ ✗✗。

    **只发 ``Cache-Control`` 治不了** ✗✗--**URL 没变，浏览器压根不问服务器**
    ✗✗--**它手上那个旧条目照样能用** ✗✗ ✗✗。

    **所以给资源地址加内容指纹** ✓✓--``app.js?v=9f2c1a0b4d3e`` ✓✓--**内容变了
    地址就变** ✓✓--**浏览器一定重新取** ✓✓ ✓✓。

    **页面本身每次都问服务器** ✓✓--**HTML 里有指纹了，它不用缓存** ✓✓--**而
    指纹化过的资源可以放心缓存很久** ✓✓ ✓✓。

    Args:
        app: 被包的应用 ✓✓。
        ui_dir: 界面目录 ✓✓。
    """

    def __init__(self, app: ASGIApp, ui_dir: Path) -> None:
        """**记下要包的应用与界面目录** ✓✓。

        Args:
            app: 被包的应用 ✓✓。
            ui_dir: 界面目录 ✓✓。
        """
        self._app = app
        self._ui_dir = ui_dir
        self._fingerprints: dict[str, str] = {}
        self._stamps: dict[str, float] = {}

    def _fingerprint(self, name: str) -> str:
        """**某个资源当前的指纹** ✓✓--**文件改了就算新的** ✓✓ ✓✓。

        **按修改时间重算** ✓✓--**不用每次读文件** ✓✓--**改了立刻生效** ✓✓ ✓✓。

        Args:
            name: 资源文件名 ✓✓。

        Returns:
            指纹 ✓✓--**文件不在就空着** ✓✓。
        """
        path = self._ui_dir / "assets" / name
        if not path.is_file():
            return ""
        stamp = path.stat().st_mtime
        if self._stamps.get(name) != stamp:
            self._stamps[name] = stamp
            self._fingerprints[name] = _asset_fingerprint(path)
        return self._fingerprints[name]

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        """**放请求过去** ✓✓--**HTML 里的资源地址换成带指纹的** ✓✓ ✓✓。

        Args:
            scope: ASGI 作用域 ✓✓。
            receive: 收消息的通道 ✓✓。
            send: 发消息的通道 ✓✓。
        """
        if scope["type"] != "http" or not scope["path"].startswith(UI_PREFIX):
            await self._app(scope, receive, send)
            return

        # **条件请求一律摘掉** ✗✗--**静态文件服务按磁盘上的文件算 ``ETag``**
        # ✗✗--**命中就直接回 304** ✗✗--**而改写发生在那之后** ✗✗--**浏览器就
        # 继续用那份没有指纹的旧 HTML** ✗✗--**指纹白加了** ✗✗ ✓✓。
        #
        # **资源也一样** ✓✓--**地址里已经有内容指纹了** ✓✓--**内容变了地址就变
        # 了** ✓✓--**条件请求没有意义** ✓✓ ✓✓。
        scope = {**scope, "headers": _without_conditional_headers(scope.get("headers", []))}

        is_asset = scope["path"].startswith(f"{UI_PREFIX}/assets/")
        chunks: list[bytes] = []
        started: ASGIMessage | None = None

        async def collect(message: ASGIMessage) -> None:
            """**先把响应攒起来** ✓✓--**HTML 要改写，所以得看全** ✓✓ ✓✓。

            Args:
                message: ASGI 消息 ✓✓。
            """
            nonlocal started
            if message["type"] == "http.response.start":
                started = message
            elif message["type"] == "http.response.body":
                chunks.append(message.get("body", b""))
                if message.get("more_body"):
                    return
                await flush()

        async def flush() -> None:
            """**把改写过的响应发出去** ✓✓ ✓✓。

            Raises:
                RuntimeError: 响应没有头 ✗✗--**那不可能** ✗✗。
            """
            if started is None:
                raise RuntimeError("响应没有头")
            body = b"".join(chunks)
            headers = MutableHeaders(scope=started)
            content_type = headers.get("content-type", "")
            if "text/html" in content_type:
                body = self._rewrite(body.decode("utf-8")).encode("utf-8")
                headers["content-length"] = str(len(body))
                # **HTML 不许被条件请求** ✗✗--**``ETag`` 是按磁盘上的文件算的**
                # ✗✗--**而改写发生在之后** ✗✗--**浏览器拿旧 ``ETag`` 来问，服
                # 务务说「没变」** ✗✗--**它就继续用那份没有指纹的旧 HTML** ✗✗
                # ✗✗--**指纹白加了** ✗✗ ✓✓。
                for name in ("etag", "last-modified"):
                    if name in headers:
                        del headers[name]
                headers["cache-control"] = "no-store"
            elif is_asset:
                headers["cache-control"] = "public, max-age=31536000, immutable"
            await send(started)
            await send({"type": "http.response.body", "body": body, "more_body": False})

        await self._app(scope, receive, collect)

    def _rewrite(self, html: str) -> str:
        """**把页面里的资源地址换成带指纹的** ✓✓ ✓✓。

        Args:
            html: 页面源码 ✓✓。

        Returns:
            改写后的页面源码 ✓✓。
        """
        for name in ("app.js", "app.css"):
            fingerprint = self._fingerprint(name)
            if fingerprint:
                html = html.replace(f"/ui/assets/{name}", f"/ui/assets/{name}?v={fingerprint}")
        return html


def create_app_with(
    repositories: Repositories,
    *,
    title: str = "AI 学习教练 API",
    llm: LLMClient | None = None,
    lifespan: Lifespan[FastAPI] | None = None,
    ticket_secret: bytes | None = None,
    previous_secret: bytes | None = None,
    previous_expires_at: float | None = None,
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
    # **事件流的票是无状态签名票** ✓✓（ADR-0096 ✓✓）--**多 worker 用同一把密钥**
    # ✓✓--**不给密钥就每个进程自己一把** ✗✗（**`/health` 会说清** ✓✓）✓✓。
    if previous_secret is not None and ticket_secret is None:
        # **没给当前密钥就给旧密钥** ✗✗--**那不是轮换，是没配** ✗✗--**开工就报错**
        # ✗✗ ✓✓。
        raise ValueError("给了旧密钥就得给当前密钥--轮换是换一把，不是多一把")
    secret = ticket_secret if ticket_secret is not None else secrets.token_bytes(32)
    app.state.tickets = TicketSigner(
        secret=secret,
        previous_secret=previous_secret,
        previous_expires_at=previous_expires_at,
    )
    app.state.ticket_secret_shared = ticket_secret is not None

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

    # **界面资源带指纹** ✓✓--**升级之后旧 JS 不会再配新 HTML** ✓✓--**否则整页
    # 白屏，而用户看不到任何报错** ✗✗ ✓✓。
    app.mount(
        UI_PREFIX,
        _UiAssetsMiddleware(StaticFiles(directory=UI_DIR, html=True), UI_DIR),
        name="ui",
    )

    @app.get("/health", tags=["运维"], summary="健康检查")
    async def health() -> dict[str, str]:
        """健康检查 ✓✓--**给部署用的探针** ✓✓。

        **它说清数据存在哪** ✓✓--**「数据在内存里」和「数据在数据库里」不是同一
        个承诺** ✗✗ ✗✗--**运维该一眼看出来** ✗✗ ✗✗ ✓✓。

        Returns:
            状态与存储位置 ✓✓。
        """
        mode = "shared" if app.state.ticket_secret_shared else "per-process"
        return {
            "status": "ok",
            "storage": storage,
            "ticket_secret": mode,
            "ticket_rotation": app.state.tickets.rotation_state(),
        }

    return app


def create_app_with_postgres(
    dsn: str,
    *,
    title: str = "AI 学习教练 API",
    llm: LLMClient | None = None,
    schema: str | None = None,
    ticket_secret: bytes | None = None,
    previous_secret: bytes | None = None,
    previous_expires_at: float | None = None,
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
        ticket_secret=ticket_secret,
        previous_secret=previous_secret,
        previous_expires_at=previous_expires_at,
    )


def create_app(
    *,
    title: str = "AI 学习教练 API",
    ticket_secret: bytes | None = None,
    previous_secret: bytes | None = None,
    previous_expires_at: float | None = None,
) -> FastAPI:
    """用内存仓储造一个应用 ✓✓——**开箱即用** ✓✓。

    **它适合测试与演示** ✓✓--**但数据活不过进程重启** ✗✗ ✗✗--**要留住数据就用
    ``create_app_with_postgres``** ✓✓（**SQL 适配器已交付** ✓✓，ADR-0071 ✓✓）
    ✓✓。

    Args:
        title: 应用标题 ✓✓。

    Returns:
        应用 ✓✓。
    """
    return create_app_with(
        _memory_repositories(),
        title=title,
        ticket_secret=ticket_secret,
        previous_secret=previous_secret,
        previous_expires_at=previous_expires_at,
    )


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
    secret = os.environ.get(TICKET_SECRET_ENV, "").strip()
    ticket_secret = secret.encode("utf-8") if secret else None
    previous = os.environ.get(TICKET_SECRET_PREVIOUS_ENV, "").strip()
    previous_secret = previous.encode("utf-8") if previous else None
    expires = os.environ.get(TICKET_SECRET_PREVIOUS_EXPIRES_AT_ENV, "").strip()
    previous_expires_at = float(expires) if expires else None
    if not dsn:
        return create_app(
            title=title,
            ticket_secret=ticket_secret,
            previous_secret=previous_secret,
            previous_expires_at=previous_expires_at,
        )
    return create_app_with_postgres(
        dsn,
        title=title,
        ticket_secret=ticket_secret,
        previous_secret=previous_secret,
        previous_expires_at=previous_expires_at,
    )


__all__ = [
    "API_PREFIX",
    "DATABASE_DSN_ENV",
    "STORAGE_MEMORY",
    "STORAGE_POSTGRES",
    "TICKET_SECRET_ENV",
    "TICKET_SECRET_PREVIOUS_ENV",
    "TICKET_SECRET_PREVIOUS_EXPIRES_AT_ENV",
    "UI_DIR",
    "UI_PREFIX",
    "create_app",
    "create_app_from_env",
    "create_app_with",
    "create_app_with_postgres",
]
