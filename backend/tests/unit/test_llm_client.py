"""LLM client (app/integrations/llm.py) against a fake HTTP server: no model, no network."""

import json

import httpx
import pytest
from pydantic import ValidationError

from app.cli import main as cli
from app.core.config import Settings
from app.integrations.llm import (
    FakeLlm,
    LlmError,
    LlmReply,
    LlmUnavailableError,
    OpenAICompatibleClient,
    ToolCall,
    llm_from_settings,
    parse_reply,
)

TOOL = {
    "type": "function",
    "function": {"name": "get_kpis", "parameters": {"type": "object", "properties": {}}},
}
BASE = {"postgres_db": "ooad", "postgres_user": "u", "postgres_password": "p"}


def answer(message: dict, status: int = 200):
    """A transport that records the request and answers one chat completion."""
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        body = {"model": "qwen3:4b", "choices": [{"index": 0, "message": message}]}
        return httpx.Response(status, json=body)

    return httpx.MockTransport(handler), seen


def client(transport, key: str | None = None) -> OpenAICompatibleClient:
    return OpenAICompatibleClient(
        "http://llm.test/v1/", "qwen3:4b", api_key=key, transport=transport
    )


def test_sends_an_openai_style_request_at_temperature_zero():
    transport, seen = answer({"role": "assistant", "content": " Hello. "})

    reply = client(transport).chat([{"role": "user", "content": "hi"}], [TOOL])

    assert reply.content == "Hello."
    assert reply.tool_calls == ()
    assert reply.model == "qwen3:4b"
    request = seen[0]
    assert str(request.url) == "http://llm.test/v1/chat/completions"
    assert "authorization" not in request.headers  # no key, no header
    sent = json.loads(request.content)
    assert sent == {
        "model": "qwen3:4b",
        "messages": [{"role": "user", "content": "hi"}],
        "temperature": 0,
        "stream": False,
        "max_tokens": 600,
        "tools": [TOOL],
    }


def test_the_key_goes_only_in_the_header_and_never_in_repr():
    transport, seen = answer({"role": "assistant", "content": "ok"})
    llm = client(transport, key="sk-secret-123")

    llm.chat([{"role": "user", "content": "hi"}])

    assert seen[0].headers["authorization"] == "Bearer sk-secret-123"
    assert "tools" not in json.loads(seen[0].content)  # no tools, no field
    assert "sk-secret" not in repr(llm)


def test_reads_tool_calls_with_json_text_or_object_arguments():
    transport, _ = answer(
        {
            "role": "assistant",
            "content": None,
            "tool_calls": [
                {
                    "id": "call_1",
                    "type": "function",
                    "function": {"name": "get_kpis", "arguments": '{"start": "2026-03-01"}'},
                },
                {"type": "function", "function": {"name": "list_vessels", "arguments": {}}},
            ],
        }
    )

    reply = client(transport).chat([{"role": "user", "content": "kpis"}], [TOOL])

    assert reply.content == ""
    assert reply.tool_calls == (
        ToolCall("call_1", "get_kpis", {"start": "2026-03-01"}),
        ToolCall("list_vessels", "list_vessels", {}),
    )


@pytest.mark.parametrize(
    "body",
    [
        {},
        {"choices": []},
        {"choices": [{"message": {"tool_calls": [{"function": {"arguments": "{}"}}]}}]},
        {"choices": [{"message": {"tool_calls": [{"function": {"name": "x", "arguments": "{"}}]}}]},
        {
            "choices": [
                {"message": {"tool_calls": [{"function": {"name": "x", "arguments": "[1]"}}]}}
            ]
        },
    ],
    ids=["no choices", "empty choices", "tool without name", "broken JSON", "arguments not object"],
)
def test_unusable_answers_raise_llm_error(body):
    with pytest.raises(LlmError):
        parse_reply(body)


def test_http_errors_keep_only_the_status():
    transport, _ = answer({"content": "echo of the prompt"}, status=500)
    with pytest.raises(LlmError, match="HTTP 500") as error:
        client(transport).chat([{"role": "user", "content": "private question"}])
    assert "private question" not in str(error.value)


def test_unreachable_and_slow_endpoints_are_unavailable():
    def refuse(request):
        raise httpx.ConnectError("refused", request=request)

    def slow(request):
        raise httpx.ReadTimeout("slow", request=request)

    with pytest.raises(LlmUnavailableError, match="cannot reach"):
        client(httpx.MockTransport(refuse)).chat([{"role": "user", "content": "hi"}])
    with pytest.raises(LlmUnavailableError, match="no answer"):
        client(httpx.MockTransport(slow)).chat([{"role": "user", "content": "hi"}])


def test_fake_llm_plays_its_script_and_records_the_calls():
    fake = FakeLlm([LlmReply("first"), LlmReply("", (ToolCall("1", "get_kpis", {}),))])

    assert fake.chat([{"role": "user", "content": "a"}]).content == "first"
    assert fake.chat([{"role": "user", "content": "b"}], [TOOL]).tool_calls[0].name == "get_kpis"
    assert [messages[0]["content"] for messages, _ in fake.calls] == ["a", "b"]
    assert fake.calls[1][1] == [TOOL]
    with pytest.raises(LlmError):
        fake.chat([{"role": "user", "content": "c"}])


def test_empty_base_url_turns_the_assistant_off():
    assert llm_from_settings(Settings(**BASE, llm_base_url="")) is None
    assert llm_from_settings(Settings(**BASE, llm_base_url="   ")) is None


def test_settings_build_the_client_without_a_trailing_slash():
    settings = Settings(
        **BASE, llm_base_url="http://localhost:11434/v1/", llm_model="qwen3:4b", llm_api_key=""
    )
    llm = llm_from_settings(settings)
    assert llm is not None
    assert (llm.base_url, llm.model) == ("http://localhost:11434/v1", "qwen3:4b")
    assert llm._api_key is None  # an empty key is no key


def test_base_url_must_be_http():
    with pytest.raises(ValidationError, match="http"):
        Settings(**BASE, llm_base_url="localhost:11434/v1")


def test_check_llm_says_the_assistant_is_off(monkeypatch, capsys):
    monkeypatch.setattr("app.cli.get_settings", lambda: Settings(**BASE, llm_base_url=None))
    assert cli(["check-llm"]) == 1
    assert "assistant is off" in capsys.readouterr().err
