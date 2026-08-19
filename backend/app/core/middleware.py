"""请求上下文与基础安全中间件。"""

from collections.abc import Awaitable, Callable
from time import perf_counter
from typing import Any
from uuid import uuid4

import structlog
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.modules.audit.service import record_audit

logger = structlog.get_logger(__name__)


class RequestContextMiddleware(BaseHTTPMiddleware):
    """为每个请求生成或透传请求编号，并写入结构化日志上下文。"""

    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        request_id = request.headers.get("x-request-id") or str(uuid4())
        request.state.request_id = request_id
        structlog.contextvars.clear_contextvars()
        structlog.contextvars.bind_contextvars(request_id=request_id)
        try:
            response = await call_next(request)
        except Exception:
            await logger.aexception("request_failed", method=request.method, path=request.url.path)
            raise
        response.headers["x-request-id"] = request_id
        return response


class AuditMiddleware(BaseHTTPMiddleware):
    """为所有业务API追加不记录请求体的审计记录。"""

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        api_prefix: str = request.app.state.settings.api_prefix
        if not request.url.path.startswith(f"{api_prefix.rstrip('/')}/"):
            return await call_next(request)

        started_at = perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            await self._write_entry(
                request,
                status_code=500,
                duration_ms=(perf_counter() - started_at) * 1_000,
            )
            raise

        await self._write_entry(
            request,
            status_code=response.status_code,
            duration_ms=(perf_counter() - started_at) * 1_000,
        )
        return response

    async def _write_entry(
        self,
        request: Request,
        *,
        status_code: int,
        duration_ms: float,
    ) -> None:
        """使用独立短事务写入审计，审计故障不会覆盖原业务响应。"""
        database: Any = request.app.state.database
        principal = getattr(request.state, "principal", None)
        user_id = getattr(principal, "user_id", None)
        if status_code in {401, 403}:
            audit_status = "denied"
        elif status_code >= 500:
            audit_status = "error"
        else:
            audit_status = "success"

        try:
            async with database.session_factory() as session:
                await record_audit(
                    session,
                    action=f"HTTP_{request.method.upper()}",
                    resource_type="http_endpoint",
                    resource_id=request.url.path,
                    user_id=user_id,
                    status=audit_status,
                    request_id=getattr(request.state, "request_id", None),
                    ip_address=request.client.host if request.client is not None else None,
                    user_agent=request.headers.get("user-agent"),
                    metadata={
                        "status_code": status_code,
                        "duration_ms": round(duration_ms, 3),
                        # 只保留查询键名，避免URL中的令牌或搜索内容落入审计库。
                        "query_keys": sorted(request.query_params.keys()),
                    },
                )
                await session.commit()
        except Exception:
            await logger.aexception(
                "audit_write_failed",
                method=request.method,
                path=request.url.path,
                status_code=status_code,
            )


class SecurityHeadersMiddleware:
    """添加移动API需要的通用安全响应头。"""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        async def send_with_headers(message: Message) -> None:
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                headers.extend(
                    [
                        (b"x-content-type-options", b"nosniff"),
                        (b"x-frame-options", b"DENY"),
                        (b"referrer-policy", b"no-referrer"),
                        (b"cache-control", b"no-store"),
                    ]
                )
                message["headers"] = headers
            await send(message)

        await self.app(scope, receive, send_with_headers)
