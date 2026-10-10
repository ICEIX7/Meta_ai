from app.memory.models import MemoryType
from app.memory.service import memory_service
from app.tools.base import Tool


class ConversationTool(Tool):
    name = "conversation"
    capability = "conversation_control"
    description = "Cancel the current subject or reset temporary conversation context"
    schema = {"required": ["action"]}

    async def execute(self, arguments: dict):
        action = str(arguments.get("action") or "").strip().lower()
        if action in {"cancel", "reset_topic"}:
            memory_service.clear()
            removed = 0
            for item in memory_service.long_term():
                if item.memory_type in {MemoryType.TEMPORARY, MemoryType.TASK}:
                    removed += int(memory_service.delete_long_term(item.id))
            return {"status": "reset", "removed_context_items": removed}
        raise ValueError(f"Unknown conversation action: {action}")


conversation_tool = ConversationTool()
