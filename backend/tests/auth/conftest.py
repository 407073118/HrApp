"""认证模块测试夹具。"""

from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from fastapi import APIRouter, Depends, FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import Settings, get_settings
from app.db.base import Base
from app.db.session import get_db_session
from app.main import create_app
from app.modules.auth.dependencies import require_permissions
from app.modules.auth.router import admin_router
from app.modules.auth.router import router as auth_router
from app.modules.auth.services import AuthService, UserService


@pytest.fixture
def auth_test_settings(tmp_path: Path) -> Settings:
    """为认证模块测试生成独立配置。"""
    return Settings(
        environment="test",
        database_url=f"sqlite+aiosqlite:///{tmp_path / 'auth-test.db'}",
        storage_path=str(tmp_path / "storage"),
        secret_key="test-secret-key-that-is-longer-than-thirty-two-characters",
        trusted_hosts=["test"],
        access_token_minutes=30,
        refresh_token_days=7,
    )


@pytest.fixture
async def db_session_factory(
    auth_test_settings: Settings,
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    """为每个测试提供干净的异步数据库会话工厂。"""
    engine = create_async_engine(auth_test_settings.database_url, future=True)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    try:
        yield session_factory
    finally:
        await engine.dispose()


@pytest.fixture
def auth_app(
    auth_test_settings: Settings,
    db_session_factory: async_sessionmaker[AsyncSession],
) -> FastAPI:
    """创建只挂载认证模块的测试应用。"""
    app = create_app(auth_test_settings)
    app.include_router(auth_router, prefix=auth_test_settings.api_prefix)
    app.include_router(admin_router, prefix=auth_test_settings.api_prefix)

    protected_router = APIRouter(tags=["认证权限测试"])

    async def override_db_session() -> AsyncIterator[AsyncSession]:
        async with db_session_factory() as session:
            yield session

    app.dependency_overrides[get_settings] = lambda: auth_test_settings
    app.dependency_overrides[get_db_session] = override_db_session

    @protected_router.get(
        "/rbac/protected",
        dependencies=[Depends(require_permissions("report:read"))],
        summary="权限保护样例",
    )
    async def protected_endpoint() -> dict[str, str]:
        """验证权限依赖是否正确拦截。"""
        return {"status": "allowed"}

    app.include_router(protected_router, prefix=auth_test_settings.api_prefix)
    return app


@pytest.fixture
async def auth_client(auth_app: FastAPI) -> AsyncIterator[AsyncClient]:
    """返回认证模块专用HTTP客户端。"""
    async with AsyncClient(transport=ASGITransport(app=auth_app), base_url="http://test") as client:
        yield client


@pytest.fixture
async def auth_service(
    db_session_factory: async_sessionmaker[AsyncSession],
    auth_test_settings: Settings,
) -> AsyncIterator[AuthService]:
    """提供认证服务实例，用于准备测试数据。"""
    async with db_session_factory() as session:
        yield AuthService(session=session, settings=auth_test_settings)


@pytest.fixture
async def user_service(
    db_session_factory: async_sessionmaker[AsyncSession],
    auth_test_settings: Settings,
) -> AsyncIterator[UserService]:
    """提供内部用户服务，用于创建测试用户。"""
    async with db_session_factory() as session:
        yield UserService(session=session, settings=auth_test_settings)
