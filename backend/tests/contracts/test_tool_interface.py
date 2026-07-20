from app.interfaces.tool import Tool


def test_tool_interface():

    assert hasattr(Tool, "execute")
    assert hasattr(Tool, "capability")