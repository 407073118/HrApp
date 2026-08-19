"""聊天模块依赖。"""

from app.core.config import Settings, get_settings


def get_chat_settings() -> Settings:
    """提供可被测试覆盖的聊天配置依赖。"""
    return get_settings()
