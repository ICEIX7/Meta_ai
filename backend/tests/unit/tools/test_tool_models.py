from app.tools.models import ToolCall


def test_tool_call():

    call = ToolCall(
        tool="browser.open",
        arguments={
            "url": "https://google.com",
        },
    )

    assert call.tool == "browser.open"
    assert call.arguments["url"] == "https://google.com"
