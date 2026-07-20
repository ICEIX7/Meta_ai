from app.tools.metadata import ToolMetadata


def test_tool_metadata():

    metadata = ToolMetadata(
        name="browser.tabs",
        capability="browser",
        description="List browser tabs",
    )

    assert metadata.name == "browser.tabs"
    assert metadata.capability == "browser"
    assert metadata.description == "List browser tabs"
