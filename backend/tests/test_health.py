"""健康检查接口测试。"""

from pathlib import Path

from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.main import create_app


class FakeRedis:
    """就绪探针使用的Redis假实现。"""

    async def ping(self) -> bool:
        """模拟Redis PING成功。"""
        return True


async def test_liveness_returns_request_id() -> None:
    """存活探针应返回服务状态，并把请求编号同步到响应头。"""
    app = create_app()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/health/live")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.headers["x-request-id"]


async def test_security_headers_are_present() -> None:
    """所有接口都应返回基础安全响应头。"""
    app = create_app()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/health/live")

    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"


async def test_readiness_checks_database(client: AsyncClient) -> None:
    """就绪探针应确认数据库可连接。"""
    response = await client.get("/health/ready")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ready",
        "checks": {"database": "ok"},
    }


async def test_readiness_checks_configured_redis(tmp_path: Path) -> None:
    """配置Redis后，就绪探针必须同时验证Redis。"""
    settings = Settings(
        environment="test",
        database_url=f"sqlite+aiosqlite:///{tmp_path / 'ready.db'}",
        redis_url="redis://127.0.0.1:1/0",
        secret_key="test-secret-key-that-is-longer-than-thirty-two-characters",
        trusted_hosts=["test"],
    )
    app = create_app(settings)
    original_redis = app.state.redis
    app.state.redis = FakeRedis()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as value:
        response = await value.get("/health/ready")
    await original_redis.aclose()
    await app.state.database.dispose()

    assert response.status_code == 200
    assert response.json()["checks"] == {"database": "ok", "redis": "ok"}
