from app.capability.registry import CapabilityRegistry
from app.tools.registry import ToolRegistry


class FakeTool:

    def __init__(
        self,
        name: str,
        capability: str,
    ):
        self.name = name
        self.capability = capability


def test_capability_registry_lists_tools_by_capability():
    tools = ToolRegistry()
    tools.register(FakeTool("browser", "browser"))
    tools.register(FakeTool("filesystem", "filesystem"))

    registry = CapabilityRegistry(tools)

    assert registry.list()[0].name == "browser"
    assert registry.get("filesystem").tools == ["filesystem"]
    assert registry.get("missing") is None
