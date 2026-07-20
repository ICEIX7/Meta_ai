import pytest

from app.agent.service import agent_service

from app.llm.factory import (
    set_llm_provider,
    reset_llm_provider,
)
from tests.fakes.fake_llm_provider import FakeLLMProvider


@pytest.mark.asyncio
async def test_agent():

    set_llm_provider(FakeLLMProvider())

    try:

        response = await agent_service.ask("สรุปเว็บที่ผมกำลังเปิด")

        print(response)

        assert response is not None

    finally:

        reset_llm_provider()
