"""OpenAICompatibleProvider — one adapter for every OpenAI-compatible backend.

OpenAI, Ollama (`/v1`), vLLM, and OpenRouter all speak the OpenAI Chat Completions
protocol, so a single `base_url`-configurable adapter reaches all of them (brief
§7, ADR-010 D3). This is the ONLY module that knows the wire protocol; it lazily
imports `httpx` (the `[generation]` extra) so importing the package never pulls in
an HTTP client. Every backend failure is normalized into `app.generation.errors`
so callers degrade to the refusal uniformly (brief §19). The API key is never
logged.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

from app.core.logging import get_logger
from app.generation.errors import (
    GenerationTimeoutError,
    MalformedResponseError,
    ProviderUnavailableError,
    RateLimitError,
)
from app.generation.provider import LLMProvider
from app.generation.types import GenerationConfig, LLMCompletion, LLMMessage

_logger = get_logger(__name__)


class OpenAICompatibleProvider(LLMProvider):
    def __init__(self, *, provider_name: str, model: str, base_url: str, api_key: str) -> None:
        self._provider = provider_name
        self._model = model
        self._base_url = base_url.rstrip("/")
        self._api_key = api_key

    @property
    def name(self) -> str:
        return self._provider

    @property
    def model(self) -> str:
        return self._model

    # --- helpers ------------------------------------------------------------

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"
        return headers

    def _payload(
        self, messages: list[LLMMessage], config: GenerationConfig, *, stream: bool
    ) -> dict[str, Any]:
        return {
            "model": self._model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "temperature": config.temperature,
            "top_p": config.top_p,
            "max_tokens": config.max_output_tokens,
            "stream": stream,
        }

    def _client(self, timeout_ms: int) -> Any:
        try:
            import httpx
        except ImportError as exc:  # pragma: no cover - extra always present in tests
            raise ProviderUnavailableError(
                "generation requires the `generation` extra (pip install '.[generation]')."
            ) from exc
        return httpx.AsyncClient(timeout=timeout_ms / 1000)

    # --- inference ----------------------------------------------------------

    async def generate(self, messages: list[LLMMessage], config: GenerationConfig) -> LLMCompletion:
        import httpx

        url = f"{self._base_url}/chat/completions"
        try:
            async with self._client(config.timeout_ms) as client:
                resp = await client.post(
                    url, json=self._payload(messages, config, stream=False), headers=self._headers()
                )
        except httpx.TimeoutException as exc:
            raise GenerationTimeoutError("LLM generation timed out") from exc
        except httpx.HTTPError as exc:
            raise ProviderUnavailableError(f"LLM provider unreachable: {exc}") from exc

        self._raise_for_status(resp.status_code)
        return self._parse(resp.json())

    async def stream(
        self, messages: list[LLMMessage], config: GenerationConfig
    ) -> AsyncIterator[str]:
        import httpx

        url = f"{self._base_url}/chat/completions"
        payload = self._payload(messages, config, stream=True)
        try:
            async with (
                self._client(config.timeout_ms) as client,
                client.stream("POST", url, json=payload, headers=self._headers()) as resp,
            ):
                self._raise_for_status(resp.status_code)
                async for line in resp.aiter_lines():
                    delta = self._parse_sse(line)
                    if delta:
                        yield delta
        except httpx.TimeoutException as exc:
            raise GenerationTimeoutError("LLM streaming timed out") from exc
        except httpx.HTTPError as exc:
            raise ProviderUnavailableError(f"LLM provider unreachable: {exc}") from exc

    async def health_check(self) -> bool:
        try:
            async with self._client(5_000) as client:
                resp = await client.get(f"{self._base_url}/models", headers=self._headers())
            return resp.status_code < 500
        except Exception:  # noqa: BLE001 - health check never raises
            return False

    # --- parsing ------------------------------------------------------------

    @staticmethod
    def _raise_for_status(status: int) -> None:
        if status == 429:
            raise RateLimitError("LLM provider rate-limited the request")
        if status >= 400:
            raise ProviderUnavailableError(f"LLM provider returned status {status}")

    def _parse(self, data: dict[str, Any]) -> LLMCompletion:
        try:
            choice = data["choices"][0]
            text = choice["message"]["content"] or ""
            usage = data.get("usage") or {}
            return LLMCompletion(
                text=text,
                prompt_tokens=int(usage.get("prompt_tokens", 0)),
                completion_tokens=int(usage.get("completion_tokens", 0)),
                model=str(data.get("model", self._model)),
                finish_reason=str(choice.get("finish_reason", "")),
            )
        except (KeyError, IndexError, TypeError) as exc:
            raise MalformedResponseError(f"unparseable LLM response: {exc}") from exc

    @staticmethod
    def _parse_sse(line: str) -> str:
        if not line.startswith("data:"):
            return ""
        payload = line[len("data:") :].strip()
        if not payload or payload == "[DONE]":
            return ""
        import json

        try:
            data = json.loads(payload)
            return str(data["choices"][0]["delta"].get("content") or "")
        except (KeyError, IndexError, ValueError, TypeError):
            return ""
