"""主应用API聚合测试。"""

from httpx import ASGITransport, AsyncClient

from app.core.config import Settings
from app.main import create_app


async def test_auth_router_is_mounted_and_protected(client: AsyncClient) -> None:
    """主应用必须挂载认证路由，且未登录访问会被拒绝。"""
    response = await client.get("/api/v1/auth/me")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "AUTH_MISSING_ACCESS_TOKEN"
    assert response.headers["www-authenticate"] == "Bearer"


async def test_internal_content_routes_require_login(client: AsyncClient) -> None:
    """时间线、早报和研报都是私募内部资料，未登录不得访问。"""
    requests = (
        ("/api/v1/home?trade_date=2026-08-19", "HOME"),
        ("/api/v1/timeline/events?date=2026-08-19", "TIMELINE"),
        ("/api/v1/briefs", "BRIEFS"),
        ("/api/v1/reports", "REPORTS"),
        ("/api/v1/audit-logs", "AUDIT"),
    )

    for path, label in requests:
        response = await client.get(path)
        assert response.status_code == 401, label
        assert response.json()["error"]["code"] == "AUTH_MISSING_ACCESS_TOKEN"


async def test_api_rate_limit_returns_retry_after_header() -> None:
    """全局API超额时应返回429和标准Retry-After响应头。"""
    settings = Settings(
        environment="test",
        secret_key="test-secret-key-that-is-longer-than-thirty-two-characters",
        trusted_hosts=["test"],
        rate_limit_per_minute=1,
    )
    app = create_app(settings)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as value:
        first = await value.get("/api/v1/auth/me")
        second = await value.get("/api/v1/auth/me")

    assert first.status_code == 401
    assert second.status_code == 429
    assert second.json()["error"]["code"] == "RATE_LIMITED"
    assert second.headers["retry-after"] == "60"


async def test_document_and_chat_routes_require_login(client: AsyncClient) -> None:
    """文档库和Chat必须经过真实JWT鉴权，不接受自报身份请求头。"""
    documents_response = await client.get("/api/v1/documents")
    chat_response = await client.post(
        "/api/v1/chat/sessions",
        json={"title": "盘前交流"},
    )

    assert documents_response.status_code == 401
    assert documents_response.json()["error"]["code"] == "AUTH_MISSING_ACCESS_TOKEN"
    assert chat_response.status_code == 401
    assert chat_response.json()["error"]["code"] == "AUTH_MISSING_ACCESS_TOKEN"
