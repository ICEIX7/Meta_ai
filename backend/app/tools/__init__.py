from app.tools.registry import tool_registry

from app.tools.browser import browser_tool
from app.tools.desktop import desktop_tool
from app.tools.filesystem import filesystem_tool
from app.tools.llm import llm_tool
from app.tools.metadata import ToolMetadata
from app.tools.terminal import terminal_tool
from app.tools.vscode import vscode_tool

tool_registry.register(
    browser_tool,
    ToolMetadata(
        name="browser",
        capability="browser",
        description="Inspect browser tabs and active tab",
        input_schema={
            "action": "string",
        },
    ),
)

tool_registry.register(
    filesystem_tool,
    ToolMetadata(
        name="filesystem",
        capability="filesystem",
        description="Read, write, list, and check local files",
        input_schema={
            "action": "string",
        },
    ),
)

tool_registry.register(
    terminal_tool,
    ToolMetadata(
        name="terminal",
        capability="terminal",
        description="Run shell commands",
        input_schema={
            "command": "string",
        },
    ),
)

tool_registry.register(
    desktop_tool,
    ToolMetadata(
        name="desktop",
        capability="desktop",
        description="Inspect and control desktop applications",
        input_schema={
            "action": "string",
        },
    ),
)

tool_registry.register(
    vscode_tool,
    ToolMetadata(
        name="vscode",
        capability="vscode",
        description="Inspect Visual Studio Code state",
        input_schema={
            "action": "string",
        },
    ),
)

tool_registry.register(
    llm_tool,
    ToolMetadata(
        name="llm",
        capability="llm",
        description="Run LLM-powered text operations",
        input_schema={
            "action": "string",
        },
    ),
)
