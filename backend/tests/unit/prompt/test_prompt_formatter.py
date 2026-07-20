import pytest

from app.context.manager import context_manager
from app.prompt.formatter import prompt_formatter


@pytest.mark.asyncio
async def test_prompt_formatter():

    context = await context_manager.snapshot()

    text = prompt_formatter.format_context(context)

    print(text)

    assert text is not None

