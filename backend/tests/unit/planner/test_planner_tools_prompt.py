from app.tools.metadata import ToolMetadata
from app.tools.registry import ToolRegistry
from app.planner.prompt import PlannerPrompt


class FakeTool:

    name = "browser.tabs"


def test_planner_tools_prompt():

    registry = ToolRegistry()

    registry.register(
        FakeTool(),
        ToolMetadata(
            name="browser.tabs",
            capability="browser",
            description="List browser tabs",
            input_schema={
                "window": "current",
            },
            output_schema={
                "tabs": "list",
            },
        ),
    )

    prompt = PlannerPrompt(registry=registry)

    tools = prompt.tools()

    assert "browser.tabs" in tools
    assert "List browser tabs" in tools
    assert "window" in tools
    assert "tabs" in tools
