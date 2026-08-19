"""聊天与文档模块的测试夹具。"""

from collections.abc import AsyncIterator
from uuid import uuid4

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import Settings
from app.core.errors import register_exception_handlers
from app.core.rate_limit import build_rate_limiters
from app.db.base import Base
from app.db.session import get_db_session
from app.modules.auth.dependencies import get_current_principal
from app.modules.auth.schemas import AuthenticatedPrincipal
from app.modules.chat.dependencies import get_chat_settings
from app.modules.chat.router import chat_router
from app.modules.documents.router import documents_router


@pytest.fixture
async def db_session_factory(
    test_settings: Settings,
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    """为聊天测试创建隔离数据库，并初始化模块表结构。"""
    engine = create_async_engine(test_settings.database_url, future=True)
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
    """直接暴露数据库会话，便于测试预置文档和会话数据。"""
    async with db_session_factory() as session:
        yield session


@pytest.fixture
def authenticated_principal() -> AuthenticatedPrincipal:
    """默认返回具备文档与聊天权限的真实认证主体。"""
    return AuthenticatedPrincipal(
        user_id=uuid4(),
        username="analyst",
        is_active=True,
        clearance_level=10,
        permissions={"document:read", "document:write", "chat:use"},
        roles=["research"],
    )


@pytest.fixture
async def chat_client(
    test_settings: Settings,
    db_session_factory: async_sessionmaker[AsyncSession],
    authenticated_principal: AuthenticatedPrincipal,
) -> AsyncIterator[AsyncClient]:
    """构造仅挂载聊天与文档模块的测试应用。"""
    app = FastAPI()
    app.state.rate_limiters, _ = build_rate_limiters(test_settings)
    register_exception_handlers(app)
    app.include_router(documents_router, prefix="/api/v1")
    app.include_router(chat_router, prefix="/api/v1")

    async def override_db_session() -> AsyncIterator[AsyncSession]:
        async with db_session_factory() as session:
            try:
                yield session
            finally:
                await session.rollback()

    app.dependency_overrides[get_db_session] = override_db_session
    app.dependency_overrides[get_chat_settings] = lambda: test_settings
    app.dependency_overrides[get_current_principal] = lambda: authenticated_principal

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client
