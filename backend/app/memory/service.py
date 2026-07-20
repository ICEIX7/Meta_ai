from app.memory.models import MemoryMessage
from app.memory.policy import memory_policy
from app.memory.repository import memory_repository


class MemoryService:

    def add_user(
        self,
        content: str,
    ):

        memory_repository.add(
            MemoryMessage(
                role="user",
                content=content,
            )
        )

    def add_assistant(
        self,
        content: str,
    ):

        memory_repository.add(
            MemoryMessage(
                role="assistant",
                content=content,
            )
        )

    def history(
        self,
    ):

        return memory_repository.history()

    def clear(
        self,
    ):

        memory_repository.clear()

    def recent(
        self,
        limit: int = 10,
    ):

        return memory_policy.recent(
            self.history(),
            limit,
        )

    def remember(
        self,
        content: str,
        tags: list[str] | None = None,
        metadata: dict | None = None,
    ):

        return memory_repository.remember(
            content,
            tags,
            metadata,
        )

    def long_term(
        self,
    ):

        return memory_repository.long_term()

    def search(
        self,
        query: str,
    ):

        return memory_repository.search(query)

    def clear_long_term(
        self,
    ):

        memory_repository.clear_long_term()


memory_service = MemoryService()
