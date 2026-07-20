import pytest

from app.core import llm as core_llm_module
from app.core.llm import LLM


@pytest.mark.asyncio
async def test_core_llm_delegates_to_llm_service(monkeypatch):
    calls = []

    async def fake_chat(messages):
        calls.append(messages)
        return "ok"

    monkeypatch.setattr(core_llm_module.llm_service, "chat", fake_chat)

    response = await LLM().chat("hello")

    assert response == "ok"
    assert calls == [
        [
            {
                "role": "user",
                "content": "hello",
            }
        ]
    ]
