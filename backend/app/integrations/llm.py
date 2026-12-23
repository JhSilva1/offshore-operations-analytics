"""Client for a chat model behind any OpenAI-compatible endpoint (ADR-0012, decision D17).

The default is a local Ollama server, free and with no data leaving the machine; hosted free
tiers (Groq, Gemini) speak the same protocol. Tests and CI use `FakeLlm`, never a real model.

This module only moves messages. It does not decide what the model may see or do: the
assistant (steps 6.4 and 6.5) gives it fixed read-only tools, runs them itself, and checks
every number in the answer. The model never gets a database connection.
"""

import json
import time
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any, Protocol

import httpx

from app.core.config import Settings

Message = dict[str, Any]
ToolSpec = dict[str, Any]


class LlmError(Exception):
    """The model answered with something unusable (HTTP error, bad JSON, no choice)."""


class LlmUnavailableError(LlmError):
    """The endpoint could not be reached or did not answer in time."""


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True)
class LlmReply:
    content: str
    tool_calls: tuple[ToolCall, ...] = ()
    model: str = ""
    seconds: float = 0.0


class LlmClient(Protocol):
    model: str

    def chat(self, messages: Sequence[Message], tools: Sequence[ToolSpec] = ()) -> LlmReply: ...


def _tool_call(raw: Any) -> ToolCall:
    try:
        function = raw["function"]
        name = function["name"]
        arguments = function.get("arguments") or {}
        if isinstance(arguments, str):
            arguments = json.loads(arguments) if arguments.strip() else {}
    except (KeyError, TypeError, json.JSONDecodeError) as error:
        raise LlmError(f"unreadable tool call from the model: {error}") from None
    if not isinstance(name, str) or not isinstance(arguments, dict):
        raise LlmError("unreadable tool call from the model: name or arguments of the wrong type")
    return ToolCall(id=str(raw.get("id") or name), name=name, arguments=arguments)


def parse_reply(body: Any, seconds: float = 0.0) -> LlmReply:
    """The first choice of an OpenAI-style chat completion."""
    try:
        message = body["choices"][0]["message"]
    except KeyError, IndexError, TypeError:
        raise LlmError("the model's answer has no choices[0].message") from None
    calls = tuple(_tool_call(raw) for raw in message.get("tool_calls") or ())
    return LlmReply(
        content=(message.get("content") or "").strip(),
        tool_calls=calls,
        model=str(body.get("model") or ""),
        seconds=round(seconds, 2),
    )


class OpenAICompatibleClient:
    """POST {base_url}/chat/completions, temperature 0, no streaming, a cap on the reply."""

    def __init__(
        self,
        base_url: str,
        model: str,
        api_key: str | None = None,
        timeout_seconds: float = 120,
        transport: httpx.BaseTransport | None = None,
        max_tokens: int = 600,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self._api_key = api_key
        self._timeout = timeout_seconds
        self._transport = transport
        self.max_tokens = max_tokens

    def __repr__(self) -> str:  # never show the key
        return f"OpenAICompatibleClient(base_url={self.base_url!r}, model={self.model!r})"

    def chat(self, messages: Sequence[Message], tools: Sequence[ToolSpec] = ()) -> LlmReply:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": list(messages),
            "temperature": 0,
            "stream": False,
            # A cap on the reply: a small model can otherwise repeat itself until the timeout.
            "max_tokens": self.max_tokens,
        }
        if tools:
            payload["tools"] = list(tools)
        headers = {"Authorization": f"Bearer {self._api_key}"} if self._api_key else {}
        started = time.perf_counter()
        try:
            with httpx.Client(timeout=self._timeout, transport=self._transport) as client:
                response = client.post(
                    f"{self.base_url}/chat/completions", json=payload, headers=headers
                )
        except httpx.TimeoutException:
            raise LlmUnavailableError(f"no answer from the model in {self._timeout:g} s") from None
        except httpx.HTTPError as error:
            raise LlmUnavailableError(
                f"cannot reach {self.base_url}: {type(error).__name__}"
            ) from None
        if response.status_code >= 400:
            # The body may echo the request; keep only the status in the message.
            raise LlmError(f"the model endpoint answered HTTP {response.status_code}")
        try:
            body = response.json()
        except ValueError:
            raise LlmError("the model endpoint did not answer JSON") from None
        return parse_reply(body, time.perf_counter() - started)


@dataclass
class FakeLlm:
    """Scripted model for tests: returns the replies in order and records what it was sent."""

    replies: list[LlmReply]
    model: str = "fake"
    calls: list[tuple[list[Message], list[ToolSpec]]] = field(default_factory=list)

    def chat(self, messages: Sequence[Message], tools: Sequence[ToolSpec] = ()) -> LlmReply:
        self.calls.append((list(messages), list(tools)))
        if not self.replies:
            raise LlmError("FakeLlm has no reply left")
        return self.replies.pop(0)


def llm_from_settings(settings: Settings) -> OpenAICompatibleClient | None:
    """The configured client, or None when LLM_BASE_URL is empty (assistant off)."""
    if not settings.llm_base_url:
        return None
    key = settings.llm_api_key.get_secret_value() if settings.llm_api_key else None
    return OpenAICompatibleClient(
        settings.llm_base_url,
        settings.llm_model,
        api_key=key or None,
        timeout_seconds=settings.llm_timeout_seconds,
        max_tokens=settings.llm_max_tokens,
    )
