import pytest

from app.planner.service import planner_service

from app.llm.factory import (
    set_llm_provider,
    reset_llm_provider,
)
from tests.fakes.fake_llm_provider import FakeLLMProvider


@pytest.mark.asyncio
async def test_planner_service():

    set_llm_provider(FakeLLMProvider())

    try:

        plan = await planner_service.plan("เปิดเว็บไซต์ Facebook")

        assert plan.goal != ""

        assert len(plan.tasks) >= 0

    finally:

        reset_llm_provider()
