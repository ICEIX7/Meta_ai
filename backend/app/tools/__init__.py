from app.tools.registry import tool_registry

from app.tools.browser import browser_tool
from app.tools.desktop import desktop_tool
from app.tools.filesystem import filesystem_tool
from app.tools.llm import llm_tool
from app.tools.research import research_tool
from app.tools.metadata import ToolMetadata
from app.tools.terminal import terminal_tool
from app.tools.vscode import vscode_tool
from app.tools.coding import coding_tool
from app.tools.intelligence import intelligence_tool
from app.tools.rubase import rubase_tool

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
    intelligence_tool,
    ToolMetadata(
        name="intelligence",
        capability="personal_intelligence",
        description="Inspect timeline, world model, workflows, audit log, diagnostics, and dry-run simulations",
        input_schema={"action": "timeline | world_model | workflows | audit | diagnostics | simulate"},
    ),
)

tool_registry.register(
    coding_tool,
    ToolMetadata(
        name="coding",
        capability="coding",
        description="Inspect, search, edit, test, and diff code inside the workspace with dry-run support",
        input_schema={"action": "inspect | search | write | patch | rollback | test | diff"},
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

tool_registry.register(
    research_tool,
    ToolMetadata(
        name="research",
        capability="web_research",
        description="Read and summarize public web pages or rank YouTube videos by verified view count",
        input_schema={"action": "string"},
    ),
)

tool_registry.register(
    rubase_tool,
    ToolMetadata(
        name="rubase",
        capability="media_generation",
        description="Generate image, video, audio, or 3D media through Rubase after user approval",
        input_schema={"action": "status | generate"},
        examples=[
            {"action": "status"},
            {"action": "generate", "kind": "image", "prompt": "ภาพเมืองอนาคตในกรุงเทพ", "approved": True},
        ],
    ),
)
