import pytest

from app.tools.base import Tool


class FakeTool(Tool):

    name = "fake"

    description = "Fake Tool"

    async def execute(
        self,
        arguments: dict,
    ):
        return "OK"


@pytest.mark.asyncio
async def test_base_tool():

    tool = FakeTool()

    assert tool.name == "fake"

    assert tool.description == "Fake Tool"

    result = await tool.execute({})

    assert result == "OK"
