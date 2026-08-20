"""模型配置模块测试夹具。"""

from collections.abc import AsyncIterator

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import Settings
from app.db import models as _models  # noqa: F401 - 注册全部 ORM 表
from app.db.base import Base


@pytest.fixture
async def model_session(
    test_settings: Settings,
) -> AsyncIterator[AsyncSession]:
    """创建隔离模型配置数据库会话。"""
    engine = create_async_engine(test_settings.database_url, future=True)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    async with session_factory() as session:
        yield session
    await engine.dispose()
