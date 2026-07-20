from app.tools.metadata import ToolMetadata


def test_tool_examples():

    metadata = ToolMetadata(
        name="browser.open",
        capability="browser",
        description="Open website",
        examples=[
            {
                "input": {
                    "url": "https://google.com",
                },
                "output": {
                    "title": "Google",
                },
            }
        ],
    )

    assert len(metadata.examples) == 1

    assert metadata.examples[0]["input"]["url"] == "https://google.com"

    assert metadata.examples[0]["output"]["title"] == "Google"
