# syntax=docker/dockerfile:1.7

# 锁定uv版本，使依赖安装在开发机和服务器上保持一致。
FROM ghcr.io/astral-sh/uv:0.12.5 AS uv

FROM python:3.12.4-slim-bookworm AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    FORWARDED_ALLOW_IPS="127.0.0.1" \
    PATH="/app/.venv/bin:${PATH}"

WORKDIR /app

# 先安装锁定依赖，业务代码变更时可复用Docker缓存。
COPY --from=uv /uv /uvx /bin/
COPY pyproject.toml uv.lock README.md ./
RUN uv sync --frozen --no-dev --no-install-project

COPY app ./app
COPY alembic.ini ./alembic.ini
COPY alembic ./alembic
RUN uv sync --frozen --no-dev

# 生产进程使用无登录权限的普通用户，降低容器逃逸后的影响。
RUN addgroup --system herun \
    && adduser --system --ingroup herun --home /app herun \
    && mkdir -p /app/storage \
    && chown -R herun:herun /app

USER herun

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health/ready', timeout=3)"]

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--proxy-headers"]
