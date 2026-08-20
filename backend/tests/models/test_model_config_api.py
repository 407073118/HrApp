"""模型配置管理与 Chat 可用模型 API 测试。"""

from __future__ import annotations

from collections.abc import AsyncIterator
from uuid import uuid4

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import Settings, get_settings
from app.core.errors import register_exception_handlers
from app.db import models as _models  # noqa: F401 - 注册全部 ORM 表
from app.db.base import Base
from app.db.session import get_db_session
from app.modules.auth.dependencies import get_current_principal
from app.modules.auth.schemas import AuthenticatedPrincipal


@pytest.fixture
async def model_api_client(
    test_settings: Settings,
) -> AsyncIterator[tuple[AsyncClient, FastAPI]]:
    """构造隔离模型管理 API。"""
    from app.modules.models.router import admin_router, chat_models_router

    engine = create_async_engine(test_settings.database_url, future=True)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

    async def override_session() -> AsyncIterator[AsyncSession]:
        async with session_factory() as session:
            yield session

    admin_principal = AuthenticatedPrincipal(
        user_id=uuid4(),
        username="model-admin",
        is_active=True,
        clearance_level=30,
        permissions={"model:manage", "chat:use"},
        roles=["admin"],
    )
    app = FastAPI()
    register_exception_handlers(app)
    app.include_router(admin_router, prefix="/api/v1")
    app.include_router(chat_models_router, prefix="/api/v1")
    app.dependency_overrides[get_db_session] = override_session
    app.dependency_overrides[get_settings] = lambda: test_settings
    app.dependency_overrides[get_current_principal] = lambda: admin_principal
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        yield client, app
    await engine.dispose()


async def test_admin_crud_masks_model_api_key(
    model_api_client: tuple[AsyncClient, FastAPI],
) -> None:
    """管理员可以维护模型，但任何响应都不能出现密钥或密文。"""
    client, _ = model_api_client
    create_response = await client.post(
        "/api/v1/admin/models",
        json={
            "name": "DeepSeek 快速问答",
            "provider_type": "openai_compatible",
            "base_url": "https://api.deepseek.com",
            "model_id": "deepseek-v4-flash",
            "api_key": "sk-api-secret-12345678",
            "supports_streaming": True,
            "supports_tools": True,
            "is_enabled": True,
            "is_default": True,
        },
    )
    created = create_response.json()
    list_response = await client.get("/api/v1/admin/models")
    patch_response = await client.patch(
        f"/api/v1/admin/models/{created['id']}",
        json={"api_key": "sk-replaced-secret-87654321"},
    )

    assert create_response.status_code == 201
    assert created["api_key_hint"] == "sk-a...5678"
    assert "api_key" not in created
    assert "ciphertext" not in str(created)
    assert list_response.status_code == 200
    assert list_response.json()["items"][0]["model_id"] == "deepseek-v4-flash"
    assert patch_response.status_code == 200
    assert patch_response.json()["api_key_hint"] == "sk-r...4321"


async def test_model_management_requires_admin_permission(
    model_api_client: tuple[AsyncClient, FastAPI],
) -> None:
    """仅有 Chat 权限的普通用户不能读取或修改模型凭据配置。"""
    client, app = model_api_client
    viewer = AuthenticatedPrincipal(
        user_id=uuid4(),
        username="viewer",
        is_active=True,
        clearance_level=10,
        permissions={"chat:use"},
        roles=["viewer"],
    )
    app.dependency_overrides[get_current_principal] = lambda: viewer

    response = await client.get("/api/v1/admin/models")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "AUTH_INSUFFICIENT_PERMISSIONS"


async def test_chat_model_catalog_only_returns_enabled_safe_fields(
    model_api_client: tuple[AsyncClient, FastAPI],
) -> None:
    """手机端模型列表只返回启用模型和可展示能力，不返回地址或密钥提示。"""
    client, _ = model_api_client
    first = await client.post(
        "/api/v1/admin/models",
        json={
            "name": "快速问答",
            "base_url": "https://api.deepseek.com",
            "model_id": "deepseek-v4-flash",
            "api_key": "sk-enabled-12345678",
            "is_enabled": True,
            "is_default": True,
        },
    )
    await client.post(
        "/api/v1/admin/models",
        json={
            "name": "停用模型",
            "base_url": "https://disabled.example.com",
            "model_id": "disabled-model",
            "api_key": "sk-disabled-12345678",
            "is_enabled": False,
        },
    )

    response = await client.get("/api/v1/chat/models")
    item = response.json()["items"][0]

    assert response.status_code == 200
    assert [entry["id"] for entry in response.json()["items"]] == [first.json()["id"]]
    assert set(item) == {
        "id",
        "name",
        "model_id",
        "execution_mode",
        "is_default",
        "supports_streaming",
        "supports_tools",
        "supports_thinking",
    }


async def test_admin_cannot_enable_unimplemented_agent_execution_mode(
    model_api_client: tuple[AsyncClient, FastAPI],
) -> None:
    """未接入 Harness 前，后台不得把 agent 模式伪装成可用功能。"""
    client, _ = model_api_client

    response = await client.post(
        "/api/v1/admin/models",
        json={
            "name": "尚未实现的 Agent",
            "base_url": "https://api.deepseek.com",
            "model_id": "deepseek-v4-pro",
            "api_key": "sk-agent-mode-12345678",
            "execution_mode": "agent",
            "is_enabled": True,
        },
    )

    assert response.status_code == 422
