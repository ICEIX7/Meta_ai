from app.memory.models import MemoryType
from app.memory.service import memory_service
from app.tools.base import Tool


class MemoryTool(Tool):
    name = "memory"
    capability = "memory"
    description = "Create, search, list, update, forget, or clear typed NIVA memories"
    schema = {"required": ["action"]}

    async def execute(self, arguments: dict):
        action = str(arguments.get("action") or "").strip().lower()
        if action == "remember":
            content = str(arguments.get("content") or "").strip()
            memory_type = str(arguments.get("memory_type") or MemoryType.NOTE)
            metadata = {"source": "memory_tool"}
            if arguments.get("topic"):
                metadata["topic"] = arguments["topic"]
            if arguments.get("project"):
                metadata["project"] = str(arguments["project"])
            return memory_service.remember(
                content,
                tags=list(arguments.get("tags") or []),
                metadata=metadata,
                memory_type=memory_type,
                ttl_minutes=arguments.get("ttl_minutes"),
            ).model_dump()
        if action == "search":
            return [item.model_dump() for item in memory_service.relevant(
                str(arguments.get("query") or ""),
                int(arguments.get("limit") or 6),
                str(arguments.get("project") or "") or None,
            )]
        if action == "list":
            requested_type = str(arguments.get("memory_type") or "")
            memories = memory_service.long_term()
            if requested_type:
                memories = [item for item in memories if item.memory_type == requested_type]
            return [item.model_dump() for item in memories]
        if action == "update":
            item = memory_service.update_long_term(
                int(arguments["memory_id"]),
                str(arguments.get("content") or ""),
                arguments.get("tags"),
            )
            return item.model_dump() if item else None
        if action == "forget":
            return {"deleted": memory_service.delete_long_term(int(arguments["memory_id"]))}
        if action == "clear_temporary":
            deleted = 0
            for item in memory_service.long_term():
                if item.memory_type == MemoryType.TEMPORARY and memory_service.delete_long_term(item.id):
                    deleted += 1
            return {"deleted": deleted}
        raise ValueError(f"Unknown memory action: {action}")


memory_tool = MemoryTool()
