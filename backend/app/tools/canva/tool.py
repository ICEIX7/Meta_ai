from app.integrations.canva import canva_service
from app.tools.base import Tool


class CanvaTool(Tool):
    name = "canva"
    capability = "canva_design"
    description = "Direct authorized Canva API: list designs, read a design, generate presentations and check job results. Generation is preview/credit-consuming and requires approval. Never claim arbitrary element editing."
    schema = {"required": ["action"], "properties": {
        "action": {"enum": ["status", "list", "get", "generate", "generation_status"]},
        "brief": {"type": "string"}, "id": {"type": "string"}, "approved": {"type": "boolean"},
    }}

    async def execute(self, arguments):
        action = arguments.get("action")
        if action == "status":
            return canva_service.status()
        if action == "list":
            return await canva_service.request("GET", "/designs")
        if action == "get":
            return await canva_service.request("GET", "/designs/" + canva_service.identifier(arguments.get("id")))
        if action == "generate":
            return await canva_service.generate(arguments.get("brief"), arguments.get("approved") is True)
        if action == "generation_status":
            return await canva_service.generation_status(arguments.get("id"))
        raise ValueError("Unknown Canva action")


canva_tool = CanvaTool()
