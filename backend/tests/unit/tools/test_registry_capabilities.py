from app.tools.registry import ToolRegistry


class FakeTool:

    def __init__(
        self,
        name,
        capability,
    ):
        self.name = name
        self.capability = capability


def test_registry_capabilities():

    registry = ToolRegistry()

    registry.register(
        FakeTool(
            "browser.tabs",
            "browser",
        )
    )

    registry.register(
        FakeTool(
            "browser.open",
            "browser",
        )
    )

    registry.register(
        FakeTool(
            "vscode.read_file",
            "vscode",
        )
    )

    capabilities = registry.capabilities()

    assert capabilities == {
        "browser": [
            "browser.tabs",
            "browser.open",
        ],
        "vscode": [
            "vscode.read_file",
        ],
    }
