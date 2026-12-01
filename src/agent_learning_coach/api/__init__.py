"""API 层——**HTTP 边界**。

**这个包是外壳** ✓✓——**领域层与应用层完全不知道 HTTP 的存在** ✓✓
（ADR-0001 原则 1、4 ✓✓）：**领域层不 import FastAPI** ✓✓，
**应用层也不 import** ✓✓——**依赖方向永远是「外向内」** ✓✓ ✓✓。

**四个模块各管一件事** ✓✓：

| 模块 | 管什么 |
| ---- | ------ |
| ``app`` | **把路由与错误处理装成应用** ✓✓ |
| ``routers`` | **HTTP ↔ 用例的翻译** ✓✓ |
| ``schemas`` | **请求与响应的形状** ✓✓ |
| ``errors`` | **错误 → 统一响应体** ✓✓ |

**还有 ``dependencies``** ✓✓——**仓储与应用服务的装配** ✓✓ ✓✓。

导入约定：调用方统一从 ``agent_learning_coach.api`` 导入公开符号。
"""

from agent_learning_coach.api.app import API_PREFIX, create_app, create_app_with
from agent_learning_coach.api.dependencies import Repositories, Services, build_services
from agent_learning_coach.api.errors import install_error_handlers

__all__ = [
    "API_PREFIX",
    "Repositories",
    "Services",
    "build_services",
    "create_app",
    "create_app_with",
    "install_error_handlers",
]
