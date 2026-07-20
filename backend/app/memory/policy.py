from app.memory.models import MemoryMessage


class MemoryPolicy:

    def recent(
        self,
        messages: list[MemoryMessage],
        limit: int = 10,
    ) -> list[MemoryMessage]:

        return messages[-limit:]


memory_policy = MemoryPolicy()
