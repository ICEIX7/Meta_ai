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
from app.tools.memory import memory_tool
from app.tools.conversation import conversation_tool
from app.tools.integrations import integrations_tool
from app.tools.calendar import calendar_tool
from app.tools.weather import weather_tool
from app.tools.traffic import traffic_tool
from app.tools.system import system_tool
from app.tools.notifications import notifications_tool
from app.tools.github import github_tool
from app.tools.routine import routine_tool
from app.tools.screen import screen_tool
from app.tools.knowledge import knowledge_tool
from app.tools.project import project_tool
from app.tools.project_agent import project_agent_tool
from app.tools.canva import canva_tool

tool_registry.register(canva_tool, ToolMetadata(name="canva", capability="canva_design",
    description=canva_tool.description, input_schema=canva_tool.schema))

tool_registry.register(
    browser_tool,
    ToolMetadata(
        name="browser",
        capability="browser",
        description="Inspect tabs/pages, click elements, type text, and verify browser state",
        input_schema={
            "action": "tabs | active_tab | inspect | click | type | verify",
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

tool_registry.register(
    memory_tool,
    ToolMetadata(
        name="memory",
        capability="memory",
        description="Create, retrieve, update, forget, and clear typed memories",
        input_schema={"action": "remember | search | list | update | forget | clear_temporary"},
        output_schema={"result": "typed memory object or operation status"},
    ),
)

tool_registry.register(
    conversation_tool,
    ToolMetadata(
        name="conversation",
        capability="conversation_control",
        description="Cancel a pending subject or reset temporary/task context when the user changes their mind",
        input_schema={"action": "cancel | reset_topic"},
        output_schema={"status": "reset", "removed_context_items": "integer"},
    ),
)

tool_registry.register(
    integrations_tool,
    ToolMetadata(
        name="integrations",
        capability="integration_status",
        description="Check whether Calendar, Maps, weather, GitHub, vision, and voice are configured",
        input_schema={"action": "status"},
        output_schema={"calendar": "object", "maps": "object", "weather": "object", "github": "object"},
    ),
)

for tool, metadata in (
    (calendar_tool, ToolMetadata(name="calendar", capability="calendar", description="List, create, update, or delete Google Calendar events", input_schema={"action": "list | create | update | delete"})),
    (weather_tool, ToolMetadata(name="weather", capability="weather", description="Read current weather, forecast, or derived alerts", input_schema={"action": "current | forecast | alerts"})),
    (traffic_tool, ToolMetadata(name="traffic", capability="realtime_traffic", description="Read Longdo incidents, floods, congestion, roadworks, and route-map context", input_schema={"action": "events | current | route | map"})),
    (system_tool, ToolMetadata(name="system", capability="system_metrics", description="Read CPU load, memory, battery, and thermal state", input_schema={"action": "metrics"})),
    (notifications_tool, ToolMetadata(name="notifications", capability="notifications", description="Read visible macOS notifications, including Instagram", input_schema={"action": "read"})),
    (github_tool, ToolMetadata(name="github", capability="github", description="Read status, commit, or push a Git repository", input_schema={"action": "status | commit | push"})),
    (routine_tool, ToolMetadata(name="routine", capability="routine", description="Create a routine plan, list it, or record a check-in", input_schema={"action": "plan | list | check_in"})),
    (screen_tool, ToolMetadata(name="screen", capability="screen_accessibility", description="Read focused app and accessibility text", input_schema={"action": "accessibility_snapshot"})),
    (knowledge_tool, ToolMetadata(name="knowledge", capability="knowledge_search", description="Search memory and readable workspace documents", input_schema={"action": "search", "query": "string"})),
    (project_tool, ToolMetadata(name="project", capability="project_intelligence", description="Index and understand code architecture, symbols, dependencies, context, and change impact", input_schema={"action": "index | architecture | status | search | symbols | dependencies | context | impact_analysis"})),
    (project_agent_tool, ToolMetadata(name="project_agent", capability="project_management", description="Start, plan, resume, execute, verify, and repair persistent project work", input_schema={"action": "start | status | set_mode | plan | execute | repair_loop | finish"})),
):
    tool_registry.register(tool, metadata)
