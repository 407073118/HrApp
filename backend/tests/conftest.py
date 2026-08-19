"""跨模块测试夹具。"""

from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.db.base import Base
from app.main import create_app


@pytest.fixture
def test_settings(tmp_path: Path) -> Settings:
    """为每个测试创建隔离数据库与存储目录。"""
    return Settings(
        environment="test",
        database_url=f"sqlite+aiosqlite:///{tmp_path / 'test.db'}",
        storage_path=str(tmp_path / "storage"),
        secret_key="test-secret-key-that-is-longer-than-thirty-two-characters",
        trusted_hosts=["test"],
    )


@pytest.fixture
async def client(test_settings: Settings) -> AsyncIterator[AsyncClient]:
    """返回连接到内存ASGI应用的异步HTTP客户端。"""
    app = create_app(test_settings)
    async with app.state.database.engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as value:
        yield value
    await app.state.database.dispose()
