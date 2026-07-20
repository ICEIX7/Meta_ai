import pytest

from app.llm.service import llm_service

from app.llm.factory import (
    set_llm_provider,
    reset_llm_provider,
)
from tests.fakes.fake_llm_provider import FakeLLMProvider


@pytest.mark.asyncio
async def test_llm_client():

    set_llm_provider(FakeLLMProvider())

    try:

        response = await llm_service.chat(
            [
                {
                    "role": "user",
                    "content": "Say Hello",
                }
            ]
        )

        print(response)

        assert response is not None

    finally:

        reset_llm_provider()
