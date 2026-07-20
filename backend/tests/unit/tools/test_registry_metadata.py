from app.tools.metadata import ToolMetadata
from app.tools.registry import ToolRegistry


class FakeTool:

    name = "browser.tabs"


def test_registry_metadata():

    registry = ToolRegistry()

    tool = FakeTool()

    metadata = ToolMetadata(
        name="browser.tabs",
        capability="browser",
        description="List browser tabs",
    )

    registry.register(
        tool,
        metadata,
    )

    assert registry.get("browser.tabs") is tool

    assert registry.metadata("browser.tabs") == metadata
