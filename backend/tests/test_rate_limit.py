"""限流器行为测试。"""

from datetime import UTC, datetime, timedelta

import pytest

from app.core.errors import AppError
from app.core.rate_limit import InMemoryRateLimiter


async def test_rate_limiter_rejects_after_limit() -> None:
    """同一主体超过窗口限额后应收到429领域错误。"""
    now = datetime(2026, 8, 19, tzinfo=UTC)
    limiter = InMemoryRateLimiter(limit=2, window_seconds=60, clock=lambda: now)

    await limiter.enforce("user-1")
    await limiter.enforce("user-1")

    with pytest.raises(AppError) as error:
        await limiter.enforce("user-1")

    assert error.value.status_code == 429
    assert error.value.code == "RATE_LIMITED"
    assert error.value.details["retry_after"] == 60


async def test_rate_limiter_resets_after_window() -> None:
    """窗口结束后计数应重新开始。"""
    current = [datetime(2026, 8, 19, tzinfo=UTC)]
    limiter = InMemoryRateLimiter(limit=1, window_seconds=10, clock=lambda: current[0])
    await limiter.enforce("user-1")

    current[0] += timedelta(seconds=11)

    await limiter.enforce("user-1")
