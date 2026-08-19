"""异步数据库引擎、会话工厂与请求依赖。"""

from collections.abc import AsyncIterator
from typing import Any

from fastapi import Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import Settings, get_settings


class DatabaseManager:
    """管理单个FastAPI应用实例的数据库资源。"""

    def __init__(self, settings: Settings) -> None:
        engine_options: dict[str, Any] = {
            "echo": settings.database_echo,
            "pool_pre_ping": True,
        }
        if not settings.database_url.startswith("sqlite"):
            engine_options.update(
                pool_size=settings.database_pool_size,
                max_overflow=settings.database_max_overflow,
                pool_timeout=settings.database_pool_timeout_seconds,
                pool_recycle=settings.database_pool_recycle_seconds,
            )
        self.engine = create_async_engine(settings.database_url, **engine_options)
        self.session_factory = async_sessionmaker(
            self.engine,
            expire_on_commit=False,
            class_=AsyncSession,
        )

    async def session(self) -> AsyncIterator[AsyncSession]:
        """创建独立会话，异常时回滚当前事务。"""
        async with self.session_factory() as session:
            try:
                yield session
            except Exception:
                await session.rollback()
                raise

    async def is_ready(self) -> bool:
        """执行最小查询确认连接池和数据库均可用。"""
        try:
            async with self.engine.connect() as connection:
                await connection.execute(text("SELECT 1"))
        except Exception:
            return False
        return True

    async def dispose(self) -> None:
        """释放连接池内的所有连接。"""
        await self.engine.dispose()


# 保留进程级默认管理器，便于非HTTP的命令行任务使用。
default_database = DatabaseManager(get_settings())
engine = default_database.engine
SessionFactory = default_database.session_factory


async def get_db_session(request: Request) -> AsyncIterator[AsyncSession]:
    """从当前应用获取隔离的数据库会话。"""
    database: DatabaseManager = request.app.state.database
    async for session in database.session():
        yield session


async def dispose_engine() -> None:
    """兼容命令行脚本的默认引擎释放函数。"""
    await default_database.dispose()
