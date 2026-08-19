"""FastAPI应用工厂与进程入口。"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.routing import APIRouter
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api.router import api_router
from app.core.config import Settings, get_settings
from app.core.errors import AppError, register_exception_handlers
from app.core.logging import configure_logging
from app.core.middleware import AuditMiddleware, RequestContextMiddleware, SecurityHeadersMiddleware
from app.core.rate_limit import build_rate_limiters
from app.db.session import DatabaseManager


def create_app(settings: Settings | None = None) -> FastAPI:
    """创建可测试、可多环境配置的FastAPI应用。"""
    active_settings = settings or get_settings()
    active_settings.validate_runtime_safety()
    configure_logging(debug=active_settings.debug)
    database = DatabaseManager(active_settings)
    rate_limiters, redis = build_rate_limiters(active_settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        await database.dispose()
        if redis is not None:
            await redis.aclose()

    app = FastAPI(
        title=active_settings.app_name,
        version="0.1.0",
        description="合润内部移动投研平台API",
        debug=active_settings.debug,
        lifespan=lifespan,
        docs_url=None if active_settings.environment == "production" else "/docs",
        redoc_url=None if active_settings.environment == "production" else "/redoc",
        openapi_url=None if active_settings.environment == "production" else "/openapi.json",
    )
    # 运行配置和资源统一挂载到app.state，测试应用与生产应用不会串库。
    app.state.settings = active_settings
    app.state.database = database
    app.state.rate_limiters = rate_limiters
    app.state.redis = redis
    # FastAPI依赖覆盖确保每个应用工厂实例使用自己的强类型配置。
    app.dependency_overrides[get_settings] = lambda: active_settings
    register_exception_handlers(app)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(AuditMiddleware)
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=active_settings.trusted_hosts)
    if active_settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=active_settings.cors_origins,
            allow_credentials=True,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
            allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
        )

    health_router = APIRouter(tags=["系统健康"])

    @health_router.get("/health/live", summary="存活探针")
    async def liveness() -> dict[str, str]:
        """只检查Web进程是否可以响应请求。"""
        return {"status": "ok", "service": "herun-backend"}

    @health_router.get("/health/ready", summary="就绪探针")
    async def readiness(request: Request) -> dict[str, str | dict[str, str]]:
        """确认应用依赖已可接收业务流量。"""
        if not await database.is_ready():
            raise AppError(
                code="SERVICE_NOT_READY",
                message="数据库暂不可用",
                status_code=503,
                details={"database": "unavailable"},
            )
        checks = {"database": "ok"}
        redis_client = request.app.state.redis
        if redis_client is not None:
            try:
                await redis_client.ping()
            except Exception as error:
                raise AppError(
                    code="SERVICE_NOT_READY",
                    message="Redis暂不可用",
                    status_code=503,
                    details={"database": "ok", "redis": "unavailable"},
                ) from error
            checks["redis"] = "ok"
        return {"status": "ready", "checks": checks}

    app.include_router(health_router)
    app.include_router(api_router, prefix=active_settings.api_prefix)
    return app


app = create_app()
