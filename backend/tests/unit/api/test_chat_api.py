import pytest
import httpx

from app.api import chat as chat_module
from app.schemas.chat import ChatRequest


@pytest.mark.asyncio
async def test_chat_api_uses_llm_service(monkeypatch):
    calls = []

    async def fake_chat(messages):
        calls.append(messages)
        return "hello"

    monkeypatch.setattr(chat_module.llm_service, "chat", fake_chat)

    response = await chat_module.chat(
        ChatRequest(
            message="Hi",
        )
    )

    assert response.response == "hello"
    assert calls == [
        [
            {
                "role": "user",
                "content": "Hi",
            }
        ]
    ]


@pytest.mark.asyncio
async def test_chat_stream_returns_streaming_response(monkeypatch):
    async def fake_chat(messages):
        return "hello world"

    monkeypatch.setattr(chat_module.llm_service, "chat", fake_chat)

    response = await chat_module.chat_stream(
        ChatRequest(
            message="Hi",
        )
    )

    assert response.media_type == "text/plain"


@pytest.mark.asyncio
async def test_chat_api_returns_friendly_error_when_llm_times_out(monkeypatch):
    async def fake_chat(messages):
        raise httpx.ReadTimeout("slow model")

    monkeypatch.setattr(chat_module.llm_service, "chat", fake_chat)
    monkeypatch.setattr(chat_module.settings, "llm_provider", "ollama")
    monkeypatch.setattr(chat_module.settings, "ollama_model", "qwen3:8b")

    response = await chat_module.chat(
        ChatRequest(
            message="สวัสดี",
        )
    )

    assert "Ollama ตอบช้าเกินเวลา" in response.response
    assert "qwen3:8b" in response.response


@pytest.mark.asyncio
async def test_chat_api_explains_missing_ollama_model(monkeypatch):
    request = httpx.Request("POST", "http://127.0.0.1:11434/api/chat")
    response = httpx.Response(404, request=request)

    async def fake_chat(messages):
        raise httpx.HTTPStatusError("not found", request=request, response=response)

    monkeypatch.setattr(chat_module.llm_service, "chat", fake_chat)
    monkeypatch.setattr(chat_module.settings, "llm_provider", "ollama")
    monkeypatch.setattr(chat_module.settings, "ollama_model", "qwen3:8b")

    result = await chat_module.chat(
        ChatRequest(
            message="สวัสดี",
        )
    )

    assert "ollama pull qwen3:8b" in result.response
