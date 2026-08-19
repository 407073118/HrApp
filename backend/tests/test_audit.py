"""审计元数据安全测试。"""

from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from app.core.config import Settings
from app.db.base import Base
from app.main import create_app
from app.modules.audit.model import AuditLog
from app.modules.audit.service import sanitize_audit_metadata


def test_sensitive_values_are_redacted_recursively() -> None:
    """密码、令牌和模型密钥不得写入审计日志。"""
    sanitized = sanitize_audit_metadata(
        {
            "username": "analyst",
            "password": "plain-secret",
            "nested": {
                "access_token": "token-value",
                "document_id": "doc-1",
                "api_key": "key-value",
            },
        }
    )

    assert sanitized["username"] == "analyst"
    assert sanitized["password"] == "[REDACTED]"
    assert sanitized["nested"]["access_token"] == "[REDACTED]"
    assert sanitized["nested"]["api_key"] == "[REDACTED]"
    assert sanitized["nested"]["document_id"] == "doc-1"


async def test_api_request_writes_audit_log(test_settings: Settings) -> None:
    """业务API请求即使被拒绝，也应写入不含请求体的审计记录。"""
    app = create_app(test_settings)
    async with app.state.database.engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/api/v1/auth/me")

    async with app.state.database.session_factory() as session:
        entries = list((await session.scalars(select(AuditLog))).all())
    await app.state.database.dispose()

    assert response.status_code == 401
    assert len(entries) == 1
    assert entries[0].action == "HTTP_GET"
    assert entries[0].resource_id == "/api/v1/auth/me"
    assert entries[0].status == "denied"
    assert entries[0].metadata_json["status_code"] == 401
