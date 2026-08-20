"""内容模块的测试夹具。"""

from __future__ import annotations

import importlib
from collections.abc import AsyncIterator, Callable
from typing import Any
from uuid import uuid4

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import Settings, get_settings
from app.core.errors import register_exception_handlers
from app.db.base import Base
from app.db.session import get_db_session
from app.modules.auth.dependencies import get_current_principal
from app.modules.auth.schemas import AuthenticatedPrincipal


def load_symbol(module_name: str, symbol_name: str) -> Any:
    """按名称加载符号，缺失时将其转为清晰的测试失败。"""
    try:
        module = importlib.import_module(module_name)
    except ModuleNotFoundError as exc:  # pragma: no cover - 红灯阶段需要清晰报错
        pytest.fail(f"缺少模块 {module_name}：{exc}")

    try:
        return getattr(module, symbol_name)
    except AttributeError as exc:  # pragma: no cover - 红灯阶段需要清晰报错
        pytest.fail(f"模块 {module_name} 中缺少符号 {symbol_name}：{exc}")


@pytest.fixture
async def db_session_factory(tmp_path: Any) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    """创建只供内容模块使用的隔离会话工厂。"""
    load_symbol("app.modules.timeline.models", "TimelineEvent")
    load_symbol("app.modules.briefs.models", "Brief")
    load_symbol("app.modules.reports.models", "Report")

    database_url = f"sqlite+aiosqlite:///{tmp_path / 'content.db'}"
    engine = create_async_engine(database_url, future=True)

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    try:
        yield session_factory
    finally:
        await engine.dispose()


@pytest.fixture
async def db_session(
    db_session_factory: async_sessionmaker[AsyncSession],
) -> AsyncIterator[AsyncSession]:
    """为单个测试提供独立数据库会话。"""
    async with db_session_factory() as session:
        yield session
        await session.rollback()


@pytest.fixture
async def content_app(
    db_session_factory: async_sessionmaker[AsyncSession],
    tmp_path: Any,
) -> AsyncIterator[tuple[FastAPI, Callable[[], AsyncIterator[AsyncSession]]]]:
    """构造仅挂载内容模块路由的测试应用。"""
    timeline_router = load_symbol("app.modules.timeline.router", "router")
    briefs_router = load_symbol("app.modules.briefs.router", "router")
    briefs_admin_router = load_symbol("app.modules.briefs.router", "admin_router")
    reports_router = load_symbol("app.modules.reports.router", "router")

    async def override_session() -> AsyncIterator[AsyncSession]:
        async with db_session_factory() as session:
            yield session

    app = FastAPI()
    settings = Settings(
        environment="test",
        storage_path=str(tmp_path / "storage"),
    )
    register_exception_handlers(app)
    app.include_router(timeline_router, prefix="/api/v1")
    app.include_router(briefs_router, prefix="/api/v1")
    app.include_router(briefs_admin_router, prefix="/api/v1")
    app.include_router(reports_router, prefix="/api/v1")
    app.dependency_overrides[get_db_session] = override_session
    app.dependency_overrides[get_settings] = lambda: settings
    # 内容模块已统一接入JWT权限，模块测试使用已鉴权的高密级研究员。
    principal = AuthenticatedPrincipal(
        user_id=uuid4(),
        username="content-tester",
        is_active=True,
        clearance_level=30,
        roles=["researcher"],
        permissions={
            "timeline:read",
            "brief:read",
            "brief:write",
            "brief:review",
            "brief:publish",
            "report:read",
            "report:write",
            "report:publish",
        },
    )
    app.dependency_overrides[get_current_principal] = lambda: principal
    yield app, override_session


@pytest.fixture
async def content_client(
    content_app: tuple[FastAPI, Callable[[], AsyncIterator[AsyncSession]]],
) -> AsyncIterator[AsyncClient]:
    """返回挂载内容模块路由的HTTP客户端。"""
    app, _ = content_app
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client
