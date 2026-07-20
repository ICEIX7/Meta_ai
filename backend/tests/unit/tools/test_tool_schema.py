from app.tools.metadata import ToolMetadata


def test_tool_schema():

    metadata = ToolMetadata(
        name="browser.open",
        capability="browser",
        description="Open website",
        input_schema={
            "url": "string",
        },
        output_schema={
            "title": "string",
        },
    )

    assert metadata.input_schema == {
        "url": "string",
    }

    assert metadata.output_schema == {
        "title": "string",
    }
