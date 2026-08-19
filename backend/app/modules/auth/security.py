"""认证模块的密码与令牌安全工具。"""

from __future__ import annotations

import hashlib
import hmac
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import jwt
from jwt import InvalidTokenError
from pwdlib import PasswordHash
from pydantic import ValidationError

from app.core.config import Settings
from app.core.errors import AppError
from app.modules.auth.schemas import TokenClaims


@dataclass(slots=True)
class AccessTokenBundle:
    """访问令牌与过期秒数。"""

    token: str
    expires_in: int


class PasswordManager:
    """统一管理密码哈希与验证。"""

    # 这是固定占位密码，仅用于未知用户时执行一次Argon2虚拟校验，并非真实密钥。
    _DUMMY_PASSWORD_SEED = "herun-auth-dummy-password"  # noqa: S105  # nosec B105
    _dummy_password_hash: str | None = None

    def __init__(self) -> None:
        self._password_hash = PasswordHash.recommended()
        if type(self)._dummy_password_hash is None:
            type(self)._dummy_password_hash = self._password_hash.hash(self._DUMMY_PASSWORD_SEED)

    def hash_password(self, plain_password: str) -> str:
        """使用Argon2生成密码哈希。"""
        return self._password_hash.hash(plain_password)

    def verify_password(self, plain_password: str, hashed_password: str) -> tuple[bool, str | None]:
        """验证密码，并在算法参数升级时返回新的哈希。"""
        return self._password_hash.verify_and_update(plain_password, hashed_password)

    def verify_password_against_dummy_hash(self, plain_password: str) -> None:
        """对不存在用户执行一次虚拟校验，减少基于时间差的用户名枚举。"""
        dummy_password_hash = type(self)._dummy_password_hash
        if dummy_password_hash is None:
            raise RuntimeError("虚拟密码哈希未初始化")
        self._password_hash.verify(plain_password, dummy_password_hash)


class TokenManager:
    """负责访问令牌签发、校验与刷新令牌哈希。"""

    # 下列字符串是JWT协议常量，并非硬编码密钥。
    ACCESS_TOKEN_TYPE = "access"  # noqa: S105  # nosec B105
    ACCESS_TOKEN_ALGORITHM = "HS256"  # noqa: S105  # nosec B105

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._secret_key = settings.secret_key.get_secret_value()

    def create_access_token(self, user_id: UUID) -> AccessTokenBundle:
        """签发短期JWT访问令牌。"""
        issued_at = datetime.now(UTC)
        expires_at = issued_at + timedelta(minutes=self._settings.access_token_minutes)
        payload = {
            "sub": str(user_id),
            "jti": str(uuid4()),
            "type": self.ACCESS_TOKEN_TYPE,
            "iat": int(issued_at.timestamp()),
            "exp": int(expires_at.timestamp()),
            "iss": self._settings.jwt_issuer,
            "aud": self._settings.jwt_audience,
        }
        token = jwt.encode(payload, self._secret_key, algorithm=self.ACCESS_TOKEN_ALGORITHM)
        return AccessTokenBundle(
            token=token,
            expires_in=int((expires_at - issued_at).total_seconds()),
        )

    def decode_access_token(self, token: str) -> TokenClaims:
        """解码并严格校验访问令牌。"""
        try:
            payload = jwt.decode(
                token,
                self._secret_key,
                algorithms=[self.ACCESS_TOKEN_ALGORITHM],
                issuer=self._settings.jwt_issuer,
                audience=self._settings.jwt_audience,
                options={"require": ["sub", "jti", "type", "iat", "exp", "iss", "aud"]},
            )
            return TokenClaims.model_validate(payload)
        except (InvalidTokenError, ValidationError) as exc:
            raise AppError(
                code="AUTH_INVALID_ACCESS_TOKEN",
                message="访问令牌无效或已过期",
                status_code=401,
            ) from exc

    def generate_refresh_token(self) -> str:
        """生成高熵随机刷新令牌。"""
        return secrets.token_urlsafe(48)

    def hash_refresh_token(self, refresh_token: str) -> str:
        """对刷新令牌做带密钥的摘要，数据库只落库存根哈希。"""
        # 使用服务端密钥参与HMAC，避免数据库泄漏后可直接离线枚举原始令牌。
        return hmac.new(
            self._secret_key.encode("utf-8"),
            refresh_token.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
