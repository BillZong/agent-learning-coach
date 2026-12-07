# AI 学习教练的运行镜像 ✓✓
#
# **为什么要这个文件** ✓✓--**「能跑起来」是交付的一部分** ✓✓--**不是「代码在
# 仓库里」就算交付** ✗✗ ✓✓。
#
# **版本都钉死** ✓✓--**镜像不钉就是不可复现** ✗✗ ✓✓：
# - **Python 3.13** ✓✓（`pyproject.toml` 要求 `>=3.13` ✓✓）；
# - **uv 0.13.0** ✓✓（与本地同一版 ✓✓--**锁文件才认它** ✗✗）✓✓。
#
# **默认不装开发依赖** ✓✓--**运行镜像里不该有 pytest** ✗✗ ✓✓。

FROM python:3.13-slim AS base

COPY --from=ghcr.io/astral-sh/uv:0.13.0 /uv /usr/local/bin/uv

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/app/.venv \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app

# **先装依赖再拷源码** ✓✓--**改代码不用重装依赖** ✓✓（**层缓存** ✓✓）✓✓。
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project

COPY src ./src
COPY migrations ./migrations

# **不装项目本身** ✗✗--**源码直接以 ``PYTHONPATH`` 提供** ✓✓：
# **改代码不用重新装** ✓✓--**开发时挂载源码就能热改** ✓✓ ✓✓。
ENV PYTHONPATH=/app/src

RUN useradd --create-home --uid 10001 appuser
USER appuser

EXPOSE 8000

# **默认跑 API** ✓✓--**界面在 ``/ui``** ✓✓--**打开就是能看的东西** ✓✓ ✓✓。
#
# **用 ``create_app_from_env``** ✓✓--**给了 ``AGLC_DATABASE_DSN`` 就用 PostgreSQL**
# ✓✓--**数据活过容器重启** ✓✓；**不给就用内存仓储** ✓✓--**演示不必装数据库** ✓✓
# ✓✓。
CMD ["uvicorn", "agent_learning_coach.api.app:create_app_from_env", "--factory", "--host", "0.0.0.0", "--port", "8000"]
