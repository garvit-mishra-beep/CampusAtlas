"""OpenAICompatibleProvider, exercised against a fake httpx client."""

from __future__ import annotations

import httpx
import pytest
from app.generation.errors import (
    GenerationTimeoutError,
    MalformedResponseError,
    ProviderUnavailableError,
    RateLimitError,
)
from app.generation.openai_compatible import OpenAICompatibleProvider
from app.generation.types import GenerationConfig, LLMMessage

pytestmark = pytest.mark.asyncio

CONFIG = GenerationConfig(
    temperature=0.0,
    top_p=1.0,
    max_output_tokens=128,
    timeout_ms=5000,
    grounding_threshold=0.5,
    max_retries=1,
)
MESSAGES = [LLMMessage(role="user", content="hi")]


class _Resp:
    def __init__(self, *, status_code=200, json_data=None, lines=None):
        self.status_code = status_code
        self._json = json_data or {}
        self._lines = lines or []

    def json(self):
        return self._json

    async def aiter_lines(self):
        for line in self._lines:
            yield line

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False


class _Client:
    def __init__(self, *, resp=None, raise_exc=None):
        self._resp = resp
        self._raise = raise_exc

    async def __aenter__(self):
        return self

    async def __aexit__(self, *a):
        return False

    async def post(self, url, json=None, headers=None):
        if self._raise:
            raise self._raise
        return self._resp

    def stream(self, method, url, json=None, headers=None):
        if self._raise:
            raise self._raise
        return self._resp

    async def get(self, url, headers=None):
        if self._raise:
            raise self._raise
        return self._resp


def _provider() -> OpenAICompatibleProvider:
    return OpenAICompatibleProvider(
        provider_name="openai", model="m", base_url="http://x/v1", api_key="secret"
    )


def _patch(monkeypatch, *, resp=None, raise_exc=None):
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: _Client(resp=resp, raise_exc=raise_exc))


async def test_generate_parses_completion(monkeypatch) -> None:
    resp = _Resp(
        json_data={
            "choices": [{"message": {"content": "Hello [1]"}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 5, "completion_tokens": 2},
            "model": "m",
        }
    )
    _patch(monkeypatch, resp=resp)
    out = await _provider().generate(MESSAGES, CONFIG)
    assert out.text == "Hello [1]"
    assert out.prompt_tokens == 5
    assert out.completion_tokens == 2


async def test_rate_limit(monkeypatch) -> None:
    _patch(monkeypatch, resp=_Resp(status_code=429))
    with pytest.raises(RateLimitError):
        await _provider().generate(MESSAGES, CONFIG)


async def test_server_error(monkeypatch) -> None:
    _patch(monkeypatch, resp=_Resp(status_code=500))
    with pytest.raises(ProviderUnavailableError):
        await _provider().generate(MESSAGES, CONFIG)


async def test_malformed_response(monkeypatch) -> None:
    _patch(monkeypatch, resp=_Resp(json_data={"nope": True}))
    with pytest.raises(MalformedResponseError):
        await _provider().generate(MESSAGES, CONFIG)


async def test_timeout(monkeypatch) -> None:
    _patch(monkeypatch, raise_exc=httpx.TimeoutException("slow"))
    with pytest.raises(GenerationTimeoutError):
        await _provider().generate(MESSAGES, CONFIG)


async def test_connect_error(monkeypatch) -> None:
    _patch(monkeypatch, raise_exc=httpx.ConnectError("down"))
    with pytest.raises(ProviderUnavailableError):
        await _provider().generate(MESSAGES, CONFIG)


async def test_stream_yields_deltas(monkeypatch) -> None:
    lines = [
        'data: {"choices":[{"delta":{"content":"Hel"}}]}',
        'data: {"choices":[{"delta":{"content":"lo"}}]}',
        "data: [DONE]",
    ]
    _patch(monkeypatch, resp=_Resp(lines=lines))
    chunks = [c async for c in _provider().stream(MESSAGES, CONFIG)]
    assert chunks == ["Hel", "lo"]


async def test_health_check(monkeypatch) -> None:
    _patch(monkeypatch, resp=_Resp(status_code=200))
    assert await _provider().health_check() is True
    _patch(monkeypatch, raise_exc=httpx.ConnectError("down"))
    assert await _provider().health_check() is False
