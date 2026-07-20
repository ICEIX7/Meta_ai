import pytest

from app.agent.service import agent_service
from app.memory.service import memory_service
from app.llm.factory import (
    set_llm_provider,
    reset_llm_provider,
)
from tests.fakes.fake_llm_provider import FakeLLMProvider


@pytest.mark.asyncio
async def test_agent_memory():

    memory_service.clear()

    set_llm_provider(
        FakeLLMProvider(),
    )

    try:

        await agent_service.ask("Hello")

        history = memory_service.history()

        assert len(history) == 2

        assert history[0].role == "user"
        assert history[0].content == "Hello"

        assert history[1].role == "assistant"

        assert history[1].content != ""

    finally:

        reset_llm_provider()
