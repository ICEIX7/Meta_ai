import pytest

from app.context.manager import context_manager
from app.prompt.formatter import prompt_formatter
from app.prompt.renderer import prompt_renderer


@pytest.mark.asyncio
async def test_prompt_renderer():

    context = await context_manager.snapshot()

    context_text = prompt_formatter.format_context(context)

    prompt = prompt_renderer.render(
        system="You are AI OS.",
        guidance="",
        context=context_text,
        history="",
        tool_results="",
        user="สรุปเว็บที่ผมกำลังเปิด",
    )

    print(prompt)

    assert prompt is not None
