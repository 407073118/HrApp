"""认证服务安全加固测试。"""

from __future__ import annotations

from uuid import uuid4

import pytest
from httpx import AsyncClient
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.config import Settings
from app.core.errors import AppError
from app.modules.auth.schemas import UserCreate
from app.modules.auth.security import PasswordManager, TokenManager
from app.modules.auth.services import AuthService, UserService


class SpyPasswordManager(PasswordManager):
    """记录虚拟密码校验调用，验证未知用户也会走一次Argon2路径。"""

    def __init__(self) -> None:
        super().__init__()
        self.dummy_verify_passwords: list[str] = []

    def verify_password_against_dummy_hash(self, plain_password: str) -> None:
        """记录调用，再执行真实的Argon2虚拟校验。"""
        self.dummy_verify_passwords.append(plain_password)
        super().verify_password_against_dummy_hash(plain_password)


@pytest.mark.asyncio
async def test_unknown_user_still_runs_dummy_password_verify(
    db_session_factory: async_sessionmaker[AsyncSession],
    auth_test_settings: Settings,
) -> None:
    """不存在的用户名也必须执行一次虚拟Argon2校验，降低时序枚举风险。"""
    spy_password_manager = SpyPasswordManager()

    async with db_session_factory() as session:
        auth_service = AuthService(
            session=session,
            settings=auth_test_settings,
            password_manager=spy_password_manager,
        )

        with pytest.raises(AppError) as exc_info:
            await auth_service.authenticate(
                username="missing-user",
                password="AnyPassword123!",
            )

    assert exc_info.value.code == "AUTH_INVALID_CREDENTIALS"
    assert spy_password_manager.dummy_verify_passwords == ["AnyPassword123!"]


@pytest.mark.asyncio
async def test_refresh_token_replay_revokes_all_other_active_tokens(
    auth_client: AsyncClient,
    user_service: UserService,
) -> None:
    """已撤销刷新令牌被重放时，应把该用户剩余活跃刷新令牌全部撤销。"""
    await user_service.create_user(
        UserCreate(
            username="ivy",
            password="CorrectPassword123!",
        )
    )

    first_login = await auth_client.post(
        "/api/v1/auth/login",
        json={"username": "ivy", "password": "CorrectPassword123!"},
    )
    first_refresh_token = first_login.json()["refresh_token"]

    rotated_response = await auth_client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": first_refresh_token},
    )
    rotated_refresh_token = rotated_response.json()["refresh_token"]

    second_login = await auth_client.post(
        "/api/v1/auth/login",
        json={"username": "ivy", "password": "CorrectPassword123!"},
    )
    second_refresh_token = second_login.json()["refresh_token"]

    replay_response = await auth_client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": first_refresh_token},
    )
    rotated_reuse_response = await auth_client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": rotated_refresh_token},
    )
    second_reuse_response = await auth_client.post(
        "/api/v1/auth/refresh",
        json={"refresh_token": second_refresh_token},
    )

    assert replay_response.status_code == 401
    assert replay_response.json()["error"]["code"] == "AUTH_REFRESH_TOKEN_REVOKED"
    assert rotated_reuse_response.status_code == 401
    assert rotated_reuse_response.json()["error"]["code"] == "AUTH_REFRESH_TOKEN_REVOKED"
    assert second_reuse_response.status_code == 401
    assert second_reuse_response.json()["error"]["code"] == "AUTH_REFRESH_TOKEN_REVOKED"


@pytest.mark.asyncio
async def test_create_user_translates_unique_conflict_to_domain_error(
    db_session_factory: async_sessionmaker[AsyncSession],
    auth_test_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """数据库唯一约束冲突必须被转换为稳定领域错误。"""
    rollback_called = False

    async with db_session_factory() as session:
        user_service = UserService(session=session, settings=auth_test_settings)

        async def fake_commit() -> None:
            raise IntegrityError(
                "insert into auth_users ...",
                params={},
                orig=Exception("UNIQUE constraint failed: auth_users.username"),
            )

        async def fake_rollback() -> None:
            nonlocal rollback_called
            rollback_called = True

        monkeypatch.setattr(session, "commit", fake_commit)
        monkeypatch.setattr(session, "rollback", fake_rollback)

        with pytest.raises(AppError) as exc_info:
            await user_service.create_user(
                UserCreate(
                    username="jack",
                    password="CorrectPassword123!",
                )
            )

    assert exc_info.value.code == "AUTH_USERNAME_ALREADY_EXISTS"
    assert rollback_called is True


@pytest.mark.asyncio
async def test_refresh_lookup_statement_uses_for_update_on_postgresql(
    auth_test_settings: Settings,
) -> None:
    """PostgreSQL 下刷新令牌查询必须带 FOR UPDATE，避免并发重复轮换。"""
    postgres_engine = create_async_engine(
        "postgresql+asyncpg://user:pass@127.0.0.1:5432/herun_test",
        future=True,
    )
    postgres_session_factory = async_sessionmaker(
        postgres_engine,
        expire_on_commit=False,
        class_=AsyncSession,
    )

    try:
        async with postgres_session_factory() as session:
            auth_service = AuthService(session=session, settings=auth_test_settings)
            statement = auth_service._build_refresh_token_lookup_statement("hashed-token")
            compiled = str(statement.compile(dialect=postgres_engine.dialect))
    finally:
        await postgres_engine.dispose()

    assert "FOR UPDATE" in compiled


def test_access_token_is_bound_to_issuer_and_audience(
    auth_test_settings: Settings,
) -> None:
    """JWT必须绑定合润签发方和移动端受众，避免跨服务令牌混用。"""
    manager = TokenManager(auth_test_settings)
    bundle = manager.create_access_token(uuid4())
    claims = manager.decode_access_token(bundle.token)
    wrong_audience_manager = TokenManager(
        auth_test_settings.model_copy(update={"jwt_audience": "another-service"})
    )

    assert claims.iss == auth_test_settings.jwt_issuer
    assert claims.aud == auth_test_settings.jwt_audience
    with pytest.raises(AppError) as error:
        wrong_audience_manager.decode_access_token(bundle.token)
    assert error.value.code == "AUTH_INVALID_ACCESS_TOKEN"
