from typing import Any

from app.decision.jev import jev_decision_service
from app.project_intelligence import project_intelligence_service
from app.tools.base import Tool


class ProjectTool(Tool):
    name = "project"
    capability = "project_intelligence"
    description = "Index, search, understand, and assess changes across the current codebase"
    schema = {"required": ["action"]}

    async def execute(self, arguments: dict[str, Any]):
        action = str(arguments.get("action") or "")
        if action == "index":
            index = project_intelligence_service.index()
            return {
                "workspace": index["workspace"],
                "generated_at": index["generated_at"],
                "summary": index["summary"],
            }
        if action == "status":
            return {**project_intelligence_service.status(), "jev": jev_decision_service.status()}
        if action == "search":
            return project_intelligence_service.search(str(arguments.get("query") or ""), int(arguments.get("limit", 40)))
        if action == "symbols":
            return project_intelligence_service.symbols(str(arguments.get("query") or ""), int(arguments.get("limit", 100)))
        if action == "dependencies":
            return project_intelligence_service.dependencies(arguments.get("path"))
        if action == "dependency_graph":
            return project_intelligence_service.dependency_graph()
        if action == "adapters":
            return project_intelligence_service.adapters()
        if action == "lsp_status":
            return project_intelligence_service.lsp_status()
        if action == "context":
            return project_intelligence_service.context(str(arguments.get("query") or ""), int(arguments.get("limit", 12)))
        if action == "architecture":
            return {**project_intelligence_service.architecture(),
                    "review_evidence": project_intelligence_service.review_evidence()}
        if action == "code_health":
            return project_intelligence_service.code_health(int(arguments.get("limit", 80)))
        if action == "impact_analysis":
            impact = project_intelligence_service.impact(
                str(arguments.get("path") or ""), str(arguments.get("symbol") or ""),
            )
            return await jev_decision_service.assess_project_change(impact)
        raise ValueError(f"Unknown project action: {action}")


project_tool = ProjectTool()
