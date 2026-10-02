from app.memory.models import MemoryMessage
from app.memory.policy import memory_policy
from app.memory.repository import memory_repository
import re
from datetime import UTC, datetime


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

    def relevant(self, query: str, limit: int = 8):
        """Rank long-term memories by token overlap, confidence and recency."""
        terms = set(re.findall(r"[\w\u0E00-\u0E7F]+", query.lower()))
        if not terms:
            return []
        ranked = []
        now = datetime.now(UTC)
        for memory in memory_repository.long_term():
            expires_at = memory.metadata.get("expires_at")
            if expires_at:
                try:
                    if datetime.fromisoformat(str(expires_at)) <= now:
                        continue
                except ValueError:
                    pass
            haystack = " ".join([memory.content, *memory.tags]).lower()
            memory_terms = set(re.findall(r"[\w\u0E00-\u0E7F]+", haystack))
            overlap = len(terms & memory_terms)
            if not overlap:
                continue
            score = overlap / max(1, len(terms))
            score *= max(0.1, min(1.0, memory.confidence))
            if memory.memory_type == "preference":
                score += 0.15
            ranked.append((score, memory))
        ranked.sort(key=lambda item: (item[0], item[1].id), reverse=True)
        return [memory for _, memory in ranked[:limit]]

    def clear_long_term(
        self,
    ):

        memory_repository.clear_long_term()

    def update_long_term(self, memory_id: int, content: str, tags: list[str] | None = None):
        normalized = content.strip()
        if not normalized:
            raise ValueError("Memory content cannot be empty")
        return memory_repository.update_long_term(memory_id, normalized, tags)

    def delete_long_term(self, memory_id: int) -> bool:
        return memory_repository.delete_long_term(memory_id)


memory_service = MemoryService()
