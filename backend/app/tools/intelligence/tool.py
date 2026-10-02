from app.permissions import audit_log
from app.privacy import privacy_service
from app.runtime.advanced import advanced_runtime_service
from app.runtime.intelligence import intelligence_store
from app.tools.base import Tool


class IntelligenceTool(Tool):
    name = "intelligence"
    capability = "personal_intelligence"
    description = "Inspect NIVA timeline, world model, workflows, audit log, diagnostics, and safe simulations"
    schema = {"required": ["action"]}

    async def execute(self, arguments: dict):
        action = str(arguments.get("action") or "")
        if action == "timeline":
            return intelligence_store.timeline(int(arguments.get("limit", 50)), str(arguments.get("query") or ""))
        if action == "world_model":
            return intelligence_store.graph(str(arguments.get("query") or ""))
        if action == "workflows":
            return intelligence_store.workflows()
        if action == "diagnostics":
            return advanced_runtime_service.diagnostics()
        if action == "simulate":
            return advanced_runtime_service.sandbox_preview(
                str(arguments.get("goal") or "Preview actions"),
                list(arguments.get("actions") or []),
            )
        if action == "audit":
            return [privacy_service.redact(event.model_dump(mode="json")) for event in audit_log.events()[-100:]]
        raise ValueError(f"Unknown intelligence action: {action}")


intelligence_tool = IntelligenceTool()
