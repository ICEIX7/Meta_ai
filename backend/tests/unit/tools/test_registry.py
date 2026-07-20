from app.tools.registry import ToolRegistry


class FakeTool:

    name = "browser.open_url"


class Tool1:

    name = "browser.open_url"


class Tool2:

    name = "browser.open_url"


def test_register():

    registry = ToolRegistry()

    tool = FakeTool()

    registry.register(tool)

    assert registry.get("browser.open_url") is tool


def test_unknown():

    registry = ToolRegistry()

    assert registry.get("unknown") is None


def test_override():

    registry = ToolRegistry()

    registry.register(Tool1())

    tool = Tool2()

    registry.register(tool)

    assert registry.get("browser.open_url") is tool
