"""API 层的错误处理：**把领域与应用层的错误翻译成统一的响应体**。

**为什么要有统一错误响应** ✓✓：**前端不该为每类错误写一套解析** ✓✓——**五种错误
五种形状，客户端就得写五段解析** ✗✗；**一个形状，客户端只写一段** ✓✓ ✓✓。

**错误体长什么样** ✓✓：

```json
{
  "error": {
    "code": "not_found",
    "message": "目标 g1 不存在",
    "detail": {"goal_id": "g1"}
  }
}
```

**三个字段各有分工** ✓✓：

| 字段 | 给谁看 | 是什么 |
| ---- | ------ | ------ |
| ``code`` | **程序** ✓✓ | 稳定的机器可读标识 ✓✓——**前端按它分支** ✓✓ |
| ``message`` | **人** ✓✓ | 一句话说明 ✓✓——**保留原始错误的事实** ✓✓（ADR-0022 ✓✓） |
| ``detail`` | **排查的人** ✓✓ | 可选的结构化补充 ✓✓——**原始事实在这里** ✓✓ |

**ADR-0022 的三层在这里也成立** ✓✓：**原始错误不被压缩掉** ✓✓——**领域层抛什么，
``message`` 就是什么** ✓✓，**不重新措辞** ✓✓；**``code`` 是归一化后的稳定字段**
✓✓；**``detail`` 是可选的第三层** ✓✓ ✓✓。

**状态码的对应** ✓✓：

| 异常 | 状态码 | 语义 |
| ---- | ------ | ---- |
| ``RequestValidationError`` | 422 | 请求体不合法 ✓✓ |
| ``DomainError`` | 422 | **内容违反领域规则** ✓✓——**请求本身合法，事实不合法** ✓✓ |
| ``NotFoundError`` | 404 | 引用的记录不存在 ✓✓ |
| ``WorkflowError`` | 409 | **用例执行失败** ✓✓——**状态冲突** ✓✓ |
| ``ConflictError`` | 409 | **乐观锁冲突** ✓✓--**别人先改了** ✓✓ |
| ``ExerciseGenerationError`` | 503 | **模型没能产出合格的题目** ✓✓--**上游不可用** ✓✓ |
| ``PracticeExerciseGenerationError`` | 503 | **模型没能产出合格的练习** ✓✓ |
| 其它 | 500 | 服务端问题 ✓✓ |

**为什么领域错误是 422 而不是 400** ✓✓：**400 是「请求语法错了」** ✓✓，
**422 是「请求语法对，但内容不合法」** ✓✓——**「目标的时间范围结束早于开始」就是
后者** ✓✓ ✓✓。
"""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from agent_learning_coach.core.application.authentication import UnauthorizedError
from agent_learning_coach.core.application.submission import ExerciseNotFoundError
from agent_learning_coach.core.application.workflow import NotFoundError, WorkflowError
from agent_learning_coach.core.learning.domain import DomainError
from agent_learning_coach.core.learning.exercise_generation import (
    PracticeExerciseGenerationError,
)
from agent_learning_coach.core.learning.generation import ExerciseGenerationError
from agent_learning_coach.core.storage.errors import ConflictError

VALIDATION_ERROR = "validation_error"
"""请求体不合法 ✓✓。"""

DOMAIN_ERROR = "domain_error"
"""内容违反领域规则 ✓✓。"""

NOT_FOUND = "not_found"
"""引用的记录不存在 ✓✓。"""

WORKFLOW_ERROR = "workflow_error"
"""用例执行失败 ✓✓。"""

CONFLICT = "conflict"
"""乐观锁冲突 ✓✓。"""

UNAUTHORIZED = "unauthorized"
"""**凭证不对** ✓✓--**401** ✓✓。

**它只有一个 code** ✓✓--**「密钥错了」与「这个凭证不是那个学习者的」不分开** ✗✗
（**分开就成了枚举口** ✗✗）✓✓ ✓✓。
"""

INTERNAL_ERROR = "internal_error"
"""服务端问题 ✓✓。"""

GENERATION_FAILED = "generation_failed"
"""**模型没能产出合格的题目** ✓✓--**503** ✓✓--**上游不可用，不是请求错了**
✓✓--**空壳 500 会让人以为是自己写错了** ✗✗ ✓✓。"""


def _error_body(
    code: str,
    message: str,
    detail: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """构造统一错误体 ✓✓。

    Args:
        code: 机器可读标识 ✓✓。
        message: 一句话说明 ✓✓——**原始错误的事实** ✓✓。
        detail: 可选的结构化补充 ✓✓。

    Returns:
        响应体 ✓✓。
    """
    body: dict[str, Any] = {"code": code, "message": message}
    if detail is not None:
        body["detail"] = detail
    return {"error": body}


def install_error_handlers(app: FastAPI) -> None:
    """装上统一错误处理器 ✓✓。

    **每类错误一个处理器** ✓✓——**不用 ``except`` 在每个路由里包** ✓✓：
    **路由只管成功路径** ✓✓，**错误一律在这里翻译** ✓✓ ✓✓。

    Args:
        app: FastAPI 应用 ✓✓。
    """

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError) -> JSONResponse:
        """请求体不合法 ✓✓。

        Args:
            request: 请求 ✓✓。
            exc: 校验异常 ✓✓。

        Returns:
            422 响应 ✓✓。
        """
        return JSONResponse(
            status_code=422,
            content=_error_body(
                VALIDATION_ERROR,
                "请求体不合法",
                {"errors": _jsonable(exc.errors())},
            ),
        )

    @app.exception_handler(DomainError)
    async def _domain(request: Request, exc: DomainError) -> JSONResponse:
        """内容违反领域规则 ✓✓。

        Args:
            request: 请求 ✓✓。
            exc: 领域异常 ✓✓。

        Returns:
            422 响应 ✓✓。
        """
        return JSONResponse(
            status_code=422,
            content=_error_body(DOMAIN_ERROR, str(exc)),
        )

    @app.exception_handler(UnauthorizedError)
    async def _unauthorized(request: Request, exc: UnauthorizedError) -> JSONResponse:
        """**凭证不对** ✓✓。

        Args:
            request: 请求 ✓✓。
            exc: 认证异常 ✓✓。

        Returns:
            401 响应 ✓✓。
        """
        return JSONResponse(
            status_code=401,
            content=_error_body(UNAUTHORIZED, str(exc)),
            headers={"WWW-Authenticate": "Bearer"},
        )

    @app.exception_handler(NotFoundError)
    async def _not_found(request: Request, exc: NotFoundError) -> JSONResponse:
        """引用的记录不存在 ✓✓。

        Args:
            request: 请求 ✓✓。
            exc: 应用异常 ✓✓。

        Returns:
            404 响应 ✓✓。
        """
        return JSONResponse(
            status_code=404,
            content=_error_body(NOT_FOUND, str(exc)),
        )

    @app.exception_handler(ExerciseNotFoundError)
    async def _exercise_not_found(
        request: Request,
        exc: ExerciseNotFoundError,
    ) -> JSONResponse:
        """**引用的练习不存在** ✓✓--**它跟「记录不存在」是一回事** ✓✓ ✓✓。

        Args:
            request: 请求 ✓✓。
            exc: 应用异常 ✓✓。

        Returns:
            404 响应 ✓✓。
        """
        return JSONResponse(
            status_code=404,
            content=_error_body(NOT_FOUND, str(exc)),
        )

    @app.exception_handler(WorkflowError)
    async def _workflow(request: Request, exc: WorkflowError) -> JSONResponse:
        """用例执行失败 ✓✓。

        Args:
            request: 请求 ✓✓。
            exc: 应用异常 ✓✓。

        Returns:
            409 响应 ✓✓。
        """
        return JSONResponse(
            status_code=409,
            content=_error_body(WORKFLOW_ERROR, str(exc)),
        )

    @app.exception_handler(ConflictError)
    async def _conflict(request: Request, exc: ConflictError) -> JSONResponse:
        """乐观锁冲突 ✓✓。

        Args:
            request: 请求 ✓✓。
            exc: 存储异常 ✓✓。

        Returns:
            409 响应 ✓✓。
        """
        return JSONResponse(
            status_code=409,
            content=_error_body(CONFLICT, str(exc)),
        )

    @app.exception_handler(ExerciseGenerationError)
    async def _generation_failed(
        request: Request,
        exc: ExerciseGenerationError,
    ) -> JSONResponse:
        """**模型没能产出合格的题目** ✓✓。

        **上游不可用，不是请求错了** ✓✓--**所以是 503 而不是 422** ✓✓--**空壳
        500 会让人以为是自己写错了** ✗✗ ✓✓。

        Args:
            request: 当前请求 ✓✓。
            exc: 生成异常 ✓✓。

        Returns:
            503 响应 ✓✓。
        """
        return JSONResponse(
            status_code=503,
            content=_error_body(GENERATION_FAILED, str(exc)),
        )

    @app.exception_handler(PracticeExerciseGenerationError)
    async def _practice_generation_failed(
        request: Request,
        exc: PracticeExerciseGenerationError,
    ) -> JSONResponse:
        """**模型没能产出合格的练习** ✓✓--**同一件事，同一个回答** ✓✓。

        Args:
            request: 当前请求 ✓✓。
            exc: 生成异常 ✓✓。

        Returns:
            503 响应 ✓✓。
        """
        return JSONResponse(
            status_code=503,
            content=_error_body(GENERATION_FAILED, str(exc)),
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        """框架自己抛的 HTTP 错误 ✓✓——**也用同一个形状** ✓✓。

        **不这么做的话，404 路由不存在会返回另一种形状** ✗✗——**客户端又要写
        第二段解析** ✗✗ ✓✓。

        Args:
            request: 请求 ✓✓。
            exc: HTTP 异常 ✓✓。

        Returns:
            对应状态的响应 ✓✓。
        """
        return JSONResponse(
            status_code=exc.status_code,
            content=_error_body("http_error", str(exc.detail)),
        )


def _jsonable(value: Any) -> Any:
    """把异常里的内容变成可 JSON 序列化的形状 ✓✓。

    **pydantic 的错误里可能带非 JSON 的对象** ✓✓（**比如 ``ValueError`` 实例**
    ✓✓）——**直接塞进响应会崩** ✗✗ ✓✓。

    Args:
        value: 原始内容 ✓✓。

    Returns:
        可序列化的内容 ✓✓。
    """
    if isinstance(value, dict):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


__all__ = [
    "CONFLICT",
    "DOMAIN_ERROR",
    "GENERATION_FAILED",
    "INTERNAL_ERROR",
    "NOT_FOUND",
    "UNAUTHORIZED",
    "VALIDATION_ERROR",
    "WORKFLOW_ERROR",
    "install_error_handlers",
]
