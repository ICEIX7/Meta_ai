from typing import Any

from app.project_agent import project_agent_service
from app.tools.base import Tool


class ProjectAgentTool(Tool):
    name = "project_agent"
    capability = "project_management"
    description = "Manage a persistent coding session and execute scoped, verified project work"
    schema = {"type": "object", "required": ["action"], "properties": {
        "action": {"enum": ["start", "status", "set_mode", "plan", "execute", "repair_loop", "run_goal", "finish"]},
        "objective": {"type": "string"}, "mode": {"enum": ["observe", "plan", "execute", "autopilot"]},
        "scope": {"type": "array"}, "constraints": {"type": "array"},
        "steps": {"type": "array"}, "actions": {"type": "array"},
        "approved": {"type": "boolean"}, "summary": {"type": "string"},
        "attempts": {"type": "array"}, "max_attempts": {"type": "integer"},
    }}

    async def execute(self, arguments: dict[str, Any]):
        action = str(arguments.get("action") or "")
        if action == "start":
            return project_agent_service.start(
                str(arguments.get("objective") or ""), mode=str(arguments.get("mode") or "plan"),
                scope=list(arguments.get("scope") or ["."]), constraints=list(arguments.get("constraints") or []),
                autopilot_approved=bool(arguments.get("approved")),
            )
        if action == "status":
            return project_agent_service.status()
        if action == "set_mode":
            return project_agent_service.set_mode(
                str(arguments.get("mode") or ""), approved=bool(arguments.get("approved")),
                scope=list(arguments["scope"]) if "scope" in arguments else None,
            )
        if action == "plan":
            return project_agent_service.plan(list(arguments.get("steps") or []))
        if action == "execute":
            return await project_agent_service.execute(list(arguments.get("actions") or []))
        if action == "repair_loop":
            return await project_agent_service.repair_loop(
                list(arguments.get("attempts") or []), max_attempts=int(arguments.get("max_attempts") or 3),
            )
        if action == "run_goal":
            return await project_agent_service.run_goal(str(arguments.get("objective") or ""))
        if action == "finish":
            return project_agent_service.finish(str(arguments.get("summary") or ""))
        raise ValueError(f"Unknown project agent action: {action}")


project_agent_tool = ProjectAgentTool()
