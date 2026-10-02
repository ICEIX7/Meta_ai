import pytest

from app.context.manager import context_manager
from app.prompt.builder import prompt_builder


@pytest.mark.asyncio
async def test_prompt_builder():

    context = await context_manager.snapshot()

    prompt = prompt_builder.build(
        context=context,
        history=[],
        tool_results="",
        user="ช่วยสรุปเว็บที่ผมกำลังเปิด",
    )

    print(prompt)

    assert prompt is not None
    assert any('named "ไอซ์"' in message["content"] for message in prompt)
