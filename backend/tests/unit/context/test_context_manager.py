import pytest

from app.context.manager import context_manager


@pytest.mark.asyncio
async def test_context_manager():
    context = await context_manager.snapshot()

    print(context)

    assert context is not None

