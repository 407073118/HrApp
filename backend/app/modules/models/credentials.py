"""模型 API Key 的服务端加密与脱敏。"""

from __future__ import annotations

import base64
import hashlib

from cryptography.fernet import Fernet, InvalidToken

from app.core.config import Settings
from app.core.errors import AppError


class ModelCredentialCipher:
    """使用部署主密钥派生 Fernet Key，避免明文 API Key 落库。"""

    def __init__(self, settings: Settings) -> None:
        configured_key = settings.model_credential_key or settings.secret_key
        source = configured_key.get_secret_value().encode("utf-8")
        derived = hashlib.sha256(source).digest()
        self._fernet = Fernet(base64.urlsafe_b64encode(derived))

    def encrypt(self, api_key: str) -> str:
        """加密并返回可存储字符串。"""
        return self._fernet.encrypt(api_key.encode("utf-8")).decode("ascii")

    def decrypt(self, ciphertext: str) -> str:
        """解密模型密钥，主密钥不匹配时返回稳定业务错误。"""
        try:
            return self._fernet.decrypt(ciphertext.encode("ascii")).decode("utf-8")
        except (InvalidToken, UnicodeDecodeError, ValueError) as error:
            raise AppError(
                code="MODEL_CREDENTIAL_DECRYPT_FAILED",
                message="模型凭据无法解密，请重新填写 API Key",
                status_code=500,
            ) from error

    @staticmethod
    def mask(api_key: str) -> str:
        """只保留密钥首尾少量字符供管理员辨识。"""
        if len(api_key) <= 8:
            return f"{api_key[:2]}...{api_key[-2:]}"
        return f"{api_key[:4]}...{api_key[-4:]}"
