"""OpenAI-compatible Chat Provider 测试。"""

from __future__ import annotations

from collections.abc import AsyncIterator
from types import SimpleNamespace
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import StreamingResponse
from httpx import ASGITransport, AsyncClient
from openai import AsyncOpenAI

from app.modules.chat.providers import ChatProviderRequest


class FakeCompletions:
    """记录 Chat Completions 请求并返回可控流。"""

    def __init__(self) -> None:
        self.last_kwargs: dict[str, Any] | None = None

    async def create(self, **kwargs: Any) -> AsyncIterator[Any]:
        """返回包含两个文本增量的假流。"""
        self.last_kwargs = kwargs

        async def stream() -> AsyncIterator[Any]:
            yield SimpleNamespace(
                id="chatcmpl-test",
                choices=[
                    SimpleNamespace(delta=SimpleNamespace(content="组合", reasoning_content=None))
                ],
            )
            yield SimpleNamespace(
                id="chatcmpl-test",
                choices=[
                    SimpleNamespace(
                        delta=SimpleNamespace(content="保持防守", reasoning_content=None)
                    )
                ],
            )

        return stream()


class FakeOpenAIClient:
    """模拟 AsyncOpenAI 的 chat.completions 接口。"""

    def __init__(self) -> None:
        self.chat = SimpleNamespace(completions=FakeCompletions())


async def test_openai_compatible_provider_streams_configured_model() -> None:
    """Provider 应使用数据库模型 ID，并把上游流映射为统一事件。"""
    from app.modules.chat.providers import OpenAICompatibleChatProvider

    client = FakeOpenAIClient()
    provider = OpenAICompatibleChatProvider(
        base_url="https://api.deepseek.com",
        api_key="sk-secret",
        model_id="deepseek-v4-flash",
        supports_thinking=False,
        client=client,
    )
    request = ChatProviderRequest(
        session_id="session-1",
        user_id="user-1",
        prompt="今天组合如何处理？",
        conversation=[],
        citations=[],
    )

    events = [event async for event in provider.stream_response(request)]

    assert [event.type for event in events] == ["meta", "delta", "delta"]
    assert "".join(event.delta or "" for event in events) == "组合保持防守"
    assert client.chat.completions.last_kwargs is not None
    assert client.chat.completions.last_kwargs["model"] == "deepseek-v4-flash"
    assert client.chat.completions.last_kwargs["stream"] is True
    assert "extra_body" not in client.chat.completions.last_kwargs


async def test_thinking_capability_is_sent_only_when_enabled() -> None:
    """思考模式必须由模型能力配置控制，不能对所有兼容接口盲目发送。"""
    from app.modules.chat.providers import OpenAICompatibleChatProvider

    client = FakeOpenAIClient()
    provider = OpenAICompatibleChatProvider(
        base_url="https://api.deepseek.com",
        api_key="sk-secret",
        model_id="deepseek-v4-pro",
        supports_thinking=True,
        client=client,
    )
    request = ChatProviderRequest(
        session_id="session-2",
        user_id="user-2",
        prompt="深度分析",
        conversation=[],
        citations=[],
    )

    _ = [event async for event in provider.stream_response(request)]

    assert client.chat.completions.last_kwargs is not None
    assert client.chat.completions.last_kwargs["extra_body"]["thinking"] == {"type": "enabled"}


async def test_provider_integrates_with_real_openai_sdk_stream_parser() -> None:
    """用本地假兼容服务验证 SDK HTTP 请求与 SSE 解析的完整链路。"""
    from app.modules.chat.providers import OpenAICompatibleChatProvider

    fake_upstream = FastAPI()
    received: dict[str, Any] = {}

    @fake_upstream.post("/chat/completions")
    async def create_completion(request: Request) -> StreamingResponse:
        received.update(await request.json())

        async def body() -> AsyncIterator[str]:
            yield (
                'data: {"id":"chatcmpl-http","object":"chat.completion.chunk",'
                '"choices":[{"index":0,"delta":{"content":"HTTP链路"},'
                '"finish_reason":null}]}\n\n'
            )
            yield (
                'data: {"id":"chatcmpl-http","object":"chat.completion.chunk",'
                '"choices":[{"index":0,"delta":{"content":"已跑通"},'
                '"finish_reason":"stop"}]}\n\n'
            )
            yield "data: [DONE]\n\n"

        return StreamingResponse(body(), media_type="text/event-stream")

    http_client = AsyncClient(
        transport=ASGITransport(app=fake_upstream),
        base_url="http://model.test",
    )
    openai_client = AsyncOpenAI(
        api_key="sk-local-test",
        base_url="http://model.test",
        http_client=http_client,
    )
    provider = OpenAICompatibleChatProvider(
        base_url="http://model.test",
        api_key="sk-local-test",
        model_id="deepseek-v4-flash",
        supports_thinking=False,
        client=openai_client,
    )
    request = ChatProviderRequest(
        session_id="session-http",
        user_id="user-http",
        prompt="本地联调",
        conversation=[],
        citations=[],
    )

    try:
        events = [event async for event in provider.stream_response(request)]
    finally:
        await openai_client.close()

    assert received["model"] == "deepseek-v4-flash"
    assert received["stream"] is True
    assert "".join(event.delta or "" for event in events) == "HTTP链路已跑通"
