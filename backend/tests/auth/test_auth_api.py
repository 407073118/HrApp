"""认证与RBAC接口测试。"""

import pytest
from httpx import AsyncClient

from app.core.rate_limit import InMemoryRateLimiter
from app.modules.auth.schemas import UserCreate
from app.modules.auth.services import UserService


@pytest.mark.asyncio
async def test_login_returns_access_and_refresh_tokens(
    auth_client: AsyncClient,
    user_service: UserService,
) -> None:
    """正确用户名密码应返回访问令牌、刷新令牌和当前用户信息。"""
    await user_service.create_user(
        UserCreate(
            username="alice",
            password="StrongerPassword123!",
            full_name="Alice Zhang",
            role_names=["analyst"],
            permissions=["report:read"],
        )
    )

    response = await auth_client.post(
        "/api/v1/auth/login",
        json={"username": "alice", "password": "StrongerPassword123!"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["token_type"] == "bearer"
    assert payload["access_token"]
    assert payload["refresh_token"]
    assert payload["user"]["username"] == "alice"
    assert "analyst" in payload["user"]["roles"]


@pytest.mark.asyncio
async def test_login_rejects_wrong_password(
    auth_client: AsyncClient,
    user_service: UserService,
) -> None:
    """错误密码必须被拒绝，不能泄露用户是否存在。"""
    await user_service.create_user(
        UserCreate(
            username="bob",
            password="CorrectPassword123!",
            full_name="Bob Li",
        )
    )

    response = await auth_client.post(
        "/api/v1/auth/login",
        json={"username": "bob", "password": "WrongPassword123!"},
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "AUTH_INVALID_CREDENTIALS"


@pytest.mark.asyncio
async def test_disabled_user_cannot_login(
    auth_client: AsyncClient,
    user_service: UserService,
) -> None:
    """已禁用用户必须被阻止登录。"""
    created_user = await user_service.create_user(
        UserCreate(
            username="carol",
            password="CorrectPassword123!",
            full_name="Carol Wang",
        )
    )
    await user_service.disable_user(created_user.id)

    response = await auth_client.post(
        "/api/v1/auth/login",
        json={"username": "carol", "password": "CorrectPassword123!"},
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "AUTH_USER_DISABLED"


@pytest.mark.asyncio
async def test_me_returns_current_user_from_access_token(
    auth_client: AsyncClient,
    user_service: UserService,
) -> None:
    """访问令牌应能读取当前登录用户信息。"""
    await user_service.create_user(
        UserCreate(
            username="david",
            password="CorrectPassword123!",
            full_name="David Chen",
            role_names=["portfolio_manager"],
            permissions=["report:read", "report:write"],
        )
    )
    login_response = await auth_client.post(
        "/api/v1/auth/login",
        json={"username": "david", "password": "CorrectPassword123!"},
    )
    access_token = login_response.json()["access_token"]

    response = await auth_client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["username"] == "david"
    assert set(payload["permissions"]) == {"report:read", "report:write"}


@pytest.mark.asyncio
async def test_refresh_rotates_refresh_token_and_revokes_old_one(
    auth_client: AsyncClient,
    user_service: UserService,
) -> None:
    """刷新接口必须轮换刷新令牌，并拒绝已轮换掉的旧令牌再次使用。"""
    await user_service.create_user(
        UserCreate(
            username="eric",
            password="CorrectPassword123!",
            full_name="Eric Xu",
        )
    )
    login_response = await auth_client.post(
        "/api/v1/auth/login",
        json={"username": "eric", "password": "CorrectPassword123!"},
    )
    first_refresh_token = login_response.json()["refresh_token"]

    refresh_response = await auth_client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": first_refresh_token},
    )

    assert refresh_response.status_code == 200
    rotated_refresh_token = refresh_response.json()["refresh_token"]
    assert rotated_refresh_token != first_refresh_token

    replay_response = await auth_client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": first_refresh_token},
    )

    assert replay_response.status_code == 401
    assert replay_response.json()["error"]["code"] == "AUTH_REFRESH_TOKEN_REVOKED"


@pytest.mark.asyncio
async def test_logout_revokes_refresh_token(
    auth_client: AsyncClient,
    user_service: UserService,
) -> None:
    """注销后，已发出的刷新令牌必须立即失效。"""
    await user_service.create_user(
        UserCreate(
            username="frank",
            password="CorrectPassword123!",
            full_name="Frank Zhou",
        )
    )
    login_response = await auth_client.post(
        "/api/v1/auth/login",
        json={"username": "frank", "password": "CorrectPassword123!"},
    )
    refresh_token = login_response.json()["refresh_token"]
    access_token = login_response.json()["access_token"]

    logout_response = await auth_client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": refresh_token},
        headers={"Authorization": f"Bearer {access_token}"},
    )
    reuse_response = await auth_client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": refresh_token},
    )

    assert logout_response.status_code == 204
    assert reuse_response.status_code == 401
    assert reuse_response.json()["error"]["code"] == "AUTH_REFRESH_TOKEN_REVOKED"


@pytest.mark.asyncio
async def test_permission_dependency_allows_authorized_user(
    auth_client: AsyncClient,
    user_service: UserService,
) -> None:
    """具备权限的用户应通过RBAC保护接口。"""
    await user_service.create_user(
        UserCreate(
            username="grace",
            password="CorrectPassword123!",
            permissions=["report:read"],
        )
    )
    login_response = await auth_client.post(
        "/api/v1/auth/login",
        json={"username": "grace", "password": "CorrectPassword123!"},
    )
    access_token = login_response.json()["access_token"]

    response = await auth_client.get(
        "/api/v1/rbac/protected",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 200
    assert response.json() == {"status": "allowed"}


@pytest.mark.asyncio
async def test_permission_dependency_rejects_user_without_permission(
    auth_client: AsyncClient,
    user_service: UserService,
) -> None:
    """缺少权限的用户必须收到403拒绝。"""
    await user_service.create_user(
        UserCreate(
            username="harry",
            password="CorrectPassword123!",
            permissions=["report:write"],
        )
    )
    login_response = await auth_client.post(
        "/api/v1/auth/login",
        json={"username": "harry", "password": "CorrectPassword123!"},
    )
    access_token = login_response.json()["access_token"]

    response = await auth_client.get(
        "/api/v1/rbac/protected",
        headers={"Authorization": f"Bearer {access_token}"},
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "AUTH_INSUFFICIENT_PERMISSIONS"


@pytest.mark.asyncio
async def test_login_returns_user_clearance_level(
    auth_client: AsyncClient,
    user_service: UserService,
) -> None:
    """登录响应应带回用户密级，供早报、研报和文档统一鉴权。"""
    await user_service.create_user(
        UserCreate(
            username="investment-manager",
            password="CorrectPassword123!",
            clearance_level=20,
        )
    )

    response = await auth_client.post(
        "/api/v1/auth/login",
        json={"username": "investment-manager", "password": "CorrectPassword123!"},
    )

    assert response.status_code == 200
    assert response.json()["user"]["clearance_level"] == 20


@pytest.mark.asyncio
async def test_login_has_stricter_brute_force_rate_limit(auth_client: AsyncClient) -> None:
    """登录接口应使用独立的严格限流，阻断密码暴力猜测。"""
    # ASGITransport的app在测试中是可控对象，这里将登录配额收紧到1次。
    auth_client._transport.app.state.rate_limiters.login = InMemoryRateLimiter(  # type: ignore[attr-defined]
        limit=1,
        window_seconds=60,
    )

    first = await auth_client.post(
        "/api/v1/auth/login",
        json={"username": "unknown-user", "password": "WrongPassword123!"},
    )
    second = await auth_client.post(
        "/api/v1/auth/login",
        json={"username": "unknown-user", "password": "WrongPassword123!"},
    )

    assert first.status_code == 401
    assert second.status_code == 429
    assert second.json()["error"]["code"] == "RATE_LIMITED"


@pytest.mark.asyncio
async def test_user_manager_can_create_and_disable_internal_user(
    auth_client: AsyncClient,
    user_service: UserService,
) -> None:
    """具备用户管理权限的管理员应能创建和停用内部账号。"""
    await user_service.create_user(
        UserCreate(
            username="user-manager",
            password="CorrectPassword123!",
            permissions=["user:manage"],
        )
    )
    login_response = await auth_client.post(
        "/api/v1/auth/login",
        json={"username": "user-manager", "password": "CorrectPassword123!"},
    )
    headers = {"Authorization": f"Bearer {login_response.json()['access_token']}"}

    create_response = await auth_client.post(
        "/api/v1/admin/users",
        headers=headers,
        json={
            "username": "new-analyst",
            "password": "AnotherPassword123!",
            "full_name": "新研究员",
            "clearance_level": 10,
            "role_names": ["researcher"],
        },
    )
    user_id = create_response.json()["id"]
    disable_response = await auth_client.patch(
        f"/api/v1/admin/users/{user_id}/active",
        headers=headers,
        json={"is_active": False},
    )
    disabled_login = await auth_client.post(
        "/api/v1/auth/login",
        json={"username": "new-analyst", "password": "AnotherPassword123!"},
    )

    assert create_response.status_code == 201
    assert disable_response.status_code == 200
    assert disable_response.json()["is_active"] is False
    assert disabled_login.status_code == 403
