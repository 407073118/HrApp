"""可替换的请求限流器。

本地开发和单机部署可使用内存实现；多实例生产环境应使用Redis实现，
确保所有进程共享同一份计数状态。
"""

from __future__ import annotations

import asyncio
import hashlib
import math
import secrets
from collections import defaultdict, deque
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Protocol, cast

from fastapi import Request
from redis.asyncio import Redis

from app.core.config import Settings
from app.core.errors import AppError


class RateLimiter(Protocol):
    """限流器统一接口。"""

    async def enforce(self, subject: str) -> None:
        """记录一次请求，超额时抛出429领域错误。"""
        ...


def _rate_limited_error(retry_after: int) -> AppError:
    """构造移动端可统一识别的限流错误。"""
    return AppError(
        code="RATE_LIMITED",
        message="请求过于频繁，请稍后再试",
        status_code=429,
        details={"retry_after": max(1, retry_after)},
    )


class InMemoryRateLimiter:
    """基于滑动时间窗口的线程安全内存限流器。"""

    def __init__(
        self,
        *,
        limit: int,
        window_seconds: int,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        if limit <= 0:
            raise ValueError("limit必须大于0")
        if window_seconds <= 0:
            raise ValueError("window_seconds必须大于0")
        self._limit = limit
        self._window_seconds = window_seconds
        self._clock = clock or (lambda: datetime.now(UTC))
        self._requests: defaultdict[str, deque[float]] = defaultdict(deque)
        # asyncio.Lock保护判断和写入的原子性，防止并发请求穿透限额。
        self._lock = asyncio.Lock()

    async def enforce(self, subject: str) -> None:
        """根据主体标识执行滑动窗口限流。"""
        if not subject.strip():
            raise ValueError("subject不能为空")

        now = self._clock().timestamp()
        window_start = now - self._window_seconds
        async with self._lock:
            timestamps = self._requests[subject]
            while timestamps and timestamps[0] <= window_start:
                timestamps.popleft()

            if len(timestamps) >= self._limit:
                retry_after = math.ceil(timestamps[0] + self._window_seconds - now)
                raise _rate_limited_error(retry_after)

            timestamps.append(now)

    async def clear(self) -> None:
        """清空本地计数，主要用于测试和运维重置。"""
        async with self._lock:
            self._requests.clear()


class RedisRateLimiter:
    """基于Redis有序集合的分布式滑动窗限流器。"""

    # Lua脚本将清理、计数、写入和设置过期时间放在同一原子操作中。
    _SCRIPT = """
local key = KEYS[1]
local now = tonumber(ARGV[1])
local window = tonumber(ARGV[2])
local limit = tonumber(ARGV[3])
local member = ARGV[4]
redis.call('ZREMRANGEBYSCORE', key, '-inf', now - window)
local count = redis.call('ZCARD', key)
if count >= limit then
  local first = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')
  return {0, first[2]}
end
redis.call('ZADD', key, now, member)
redis.call('PEXPIRE', key, window)
return {1, 0}
"""

    def __init__(
        self,
        redis: Redis,
        *,
        limit: int,
        window_seconds: int,
        key_prefix: str = "herun:rate-limit",
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        if limit <= 0 or window_seconds <= 0:
            raise ValueError("限额和时间窗必须大于0")
        self._redis = redis
        self._limit = limit
        self._window_milliseconds = window_seconds * 1000
        self._key_prefix = key_prefix.rstrip(":")
        self._clock = clock or (lambda: datetime.now(UTC))

    async def enforce(self, subject: str) -> None:
        """以Redis服务器中的共享窗口执行限流。"""
        if not subject.strip():
            raise ValueError("subject不能为空")
        now_ms = int(self._clock().timestamp() * 1000)
        # 使用密码安全随机成员名，避免多进程同毫秒请求在有序集合中覆盖。
        member = f"{now_ms}:{secrets.token_hex(12)}"
        # Redis键不保留用户名或IP明文，同时限制攻击者可控键长度。
        subject_digest = hashlib.sha256(subject.encode("utf-8")).hexdigest()
        raw_result = self._redis.eval(
            self._SCRIPT,
            1,
            f"{self._key_prefix}:{subject_digest}",
            str(now_ms),
            str(self._window_milliseconds),
            str(self._limit),
            member,
        )
        # redis-py的共享命令类型同时覆盖同步和异步客户端，此处明确收窄为异步返回值。
        result = await cast(Awaitable[Any], raw_result)
        allowed = int(result[0])
        if allowed:
            return
        first_ms = int(float(result[1]))
        retry_after = math.ceil((first_ms + self._window_milliseconds - now_ms) / 1000)
        raise _rate_limited_error(retry_after)


@dataclass(slots=True)
class RateLimiterRegistry:
    """按业务场景保存不同强度的限流器。"""

    api: RateLimiter
    login: RateLimiter
    chat: RateLimiter


def build_rate_limiters(settings: Settings) -> tuple[RateLimiterRegistry, Redis | None]:
    """根据运行环境创建单机或分布式限流器。"""
    redis: Redis | None = None
    if settings.redis_url:
        redis = Redis.from_url(settings.redis_url)
        registry = RateLimiterRegistry(
            api=RedisRateLimiter(
                redis,
                limit=settings.rate_limit_per_minute,
                window_seconds=60,
                key_prefix="herun:rate-limit:api",
            ),
            login=RedisRateLimiter(
                redis,
                limit=settings.login_rate_limit_per_minute,
                window_seconds=60,
                key_prefix="herun:rate-limit:login",
            ),
            chat=RedisRateLimiter(
                redis,
                limit=settings.chat_rate_limit_per_minute,
                window_seconds=60,
                key_prefix="herun:rate-limit:chat",
            ),
        )
        return registry, redis

    return (
        RateLimiterRegistry(
            api=InMemoryRateLimiter(
                limit=settings.rate_limit_per_minute,
                window_seconds=60,
            ),
            login=InMemoryRateLimiter(
                limit=settings.login_rate_limit_per_minute,
                window_seconds=60,
            ),
            chat=InMemoryRateLimiter(
                limit=settings.chat_rate_limit_per_minute,
                window_seconds=60,
            ),
        ),
        None,
    )


def _client_ip(request: Request) -> str:
    """返回由受信代理层解析后的客户端IP。"""
    if request.client is None:
        return "unknown"
    return request.client.host


async def enforce_api_rate_limit(request: Request) -> None:
    """所有业务API先按客户端IP执行基础限流。"""
    registry: RateLimiterRegistry = request.app.state.rate_limiters
    await registry.api.enforce(f"ip:{_client_ip(request)}")


def get_login_rate_limiter(request: Request) -> RateLimiter:
    """获取登录专用的严格限流器。"""
    registry: RateLimiterRegistry = request.app.state.rate_limiters
    return registry.login


def get_chat_rate_limiter(request: Request) -> RateLimiter:
    """获取大模型调用专用限流器。"""
    registry: RateLimiterRegistry = request.app.state.rate_limiters
    return registry.chat
